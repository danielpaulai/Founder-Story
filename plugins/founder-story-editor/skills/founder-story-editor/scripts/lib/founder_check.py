"""Delivery check for a finished founder film: picture, sound, pace and on-screen reading time.

Reports PASS, WARN or FAIL per line so Claude can fix a problem before the founder sees the film.
"""
import json
import re
import subprocess
from pathlib import Path

from .founder_tools import probe

PLATFORMS = {
    # frame, frames per second, loudness target and the longest a Reel/TikTok should run
    "reels": {"size": (1080, 1920), "fps": (24, 60), "lufs": -14.0, "peak": -1.0, "max_seconds": 180},
    "tiktok": {"size": (1080, 1920), "fps": (24, 60), "lufs": -14.0, "peak": -1.0, "max_seconds": 600},
    "shorts": {"size": (1080, 1920), "fps": (24, 60), "lufs": -14.0, "peak": -1.0, "max_seconds": 180},
}


def loudness(path):
    run = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    text = run.stderr
    summary = text[text.rfind("Summary:"):] if "Summary:" in text else text
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    return (float(lufs[1]) if lufs else None, float(peak[1]) if peak else None)


def dead_air(path, floor=-40, longest=0.45):
    """Quiet stretches in the voice longer than `longest` seconds (the Three Cuts house rule: 0.45 s at -40 dB)."""
    run = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0",
         "-af", f"silencedetect=noise={floor}dB:d={longest}", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", run.stderr)]
    ends = [(float(a), float(b)) for a, b in re.findall(r"silence_end: (-?[\d.]+) \| silence_duration: ([\d.]+)", run.stderr)]
    return [(max(0, s), d) for s, (_, d) in zip(starts, ends)]


def story_checks(state, seconds, add):
    """Opening, rhythm and B-roll rules learned on Three Cuts edits."""
    from .founder import cue_time

    take = state.get("take") or {}
    words = take.get("words") or []
    if words:
        first = words[0]["s"]
        add("PASS" if first <= 0.35 else "WARN" if first <= 0.6 else "FAIL",
            f"first word at {first:.2f} s (start on the word: aim under 0.3 s)")
    used = [c for c in state.get("cues", []) if c.get("status") == "used"]
    spans = []
    for cue in used:
        at = cue_time(cue, take) if take else None
        if at is not None:
            spans.append((at, at + float(cue["duration"]), cue))
    spans.sort(key=lambda s: s[0])
    moves = [(m["start"], m["end"]) for m in state.get("motion", []) if isinstance(m, dict) and "start" in m]
    moods = [(m["start"], m["end"]) for m in state.get("moods", [])]
    early = [a for a, _, _ in spans if a <= 1.0] + [a for a, _ in moves + moods if a <= 1.0]
    add("PASS" if early else "WARN",
        "the picture changes in the first second" if early else
        "nothing changes in the first second; add a push-in (motion), a cut or a graphic there")
    for (a1, b1, c1), (a2, _, c2) in zip(spans, spans[1:]):
        gap = a2 - b1
        if gap < -0.05:
            add("FAIL", f"cues {c1['id']} and {c2['id']} overlap by {-gap:.1f} s; shorten the first or move the second")
        elif 0.25 < gap < 3:
            # cutaways that touch read as one sequence; a short flash of the founder between them reads as a glitch
            add("WARN", f"the founder is back for only {gap:.1f} s between cues {c1['id']} and {c2['id']}; "
                        "join them (lengthen the first) or leave 3 s")
    marks = sorted({0.0, seconds} | {x for a, b, _ in spans for x in (a, b)} | {x for a, b in moves + moods for x in (a, b)})
    hold, where = max(((b - a, a) for a, b in zip(marks, marks[1:])), default=(0, 0))
    add("PASS" if hold <= 10 else "WARN", f"longest stretch with no change of picture {hold:.1f} s at {where:.1f} s (keep under 10 s)")
    for a, b, cue in spans:
        if cue.get("graphic"):
            continue
        try:
            info = probe(cue["file"])
        except Exception:
            continue
        if info.get("duration") and not str(cue["file"]).lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".heic")):
            room = info["duration"] - float(cue.get("clip_in", 0))
            if room + 0.05 < b - a:
                add("WARN", f"cue {cue['id']} B-roll is {room:.1f} s but fills {b - a:.1f} s (it will freeze); shorten the cue or pick a longer clip")
        w, h = info.get("width", 0), info.get("height", 0)
        if cue.get("layout", "full") == "full" and w > h > 0:
            up = max(1080 / w, 1920 / h) * float(cue.get("zoom", 1))
            if up > 1.6:
                add("WARN", f"cue {cue['id']} is a landscape {w}x{h} shot blown up {up:.1f}x to fill the phone; use split layout or a vertical shot")


def reading_time(spec, beats_end):
    """A graphic's last beat must stay up long enough to read: characters / 15 + 1 s after it lands."""
    labels = spec.get("items") or ([spec["text"]] if spec.get("text") else [])
    last = labels[-1] if labels else ""
    need = len(last.replace("|", " ")) / 15 + 1.0
    return need, beats_end


def check(film, state=None, platform="reels"):
    rules = PLATFORMS[platform]
    rows = []

    def add(level, what):
        rows.append((level, what))

    info = probe(str(film))
    size = (info["width"], info["height"])
    add("PASS" if size == rules["size"] else "FAIL", f"frame {size[0]}x{size[1]} (want {rules['size'][0]}x{rules['size'][1]})")
    lo, hi = rules["fps"]
    add("PASS" if lo <= info["fps"] <= hi else "FAIL", f"{info['fps']:.2f} fps")
    seconds = info["duration"]
    add("PASS" if seconds <= rules["max_seconds"] else "WARN", f"length {seconds:.1f} s")
    if info.get("audio_tracks"):
        lufs, peak = loudness(film)
        if lufs is not None:
            off = abs(lufs - rules["lufs"])
            add("PASS" if off <= 1.5 else "WARN" if off <= 3 else "FAIL", f"loudness {lufs:.1f} LUFS (target {rules['lufs']:.0f})")
        if peak is not None:
            add("PASS" if peak <= rules["peak"] + 0.05 else "WARN", f"true peak {peak:.1f} dBTP (max {rules['peak']:.0f})")
    else:
        add("FAIL", "no audio track")
    if state:
        story_checks(state, seconds, add)
        source = (state.get("take") or {}).get("video") or (state.get("take") or {}).get("file")
        if source and Path(source).is_file():
            gaps = dead_air(source)
            add("PASS" if not gaps else "WARN",
                "no dead air over 0.45 s in the voice" if not gaps else
                f"{len(gaps)} pause(s) over 0.45 s in the voice, longest {max(d for _, d in gaps):.2f} s at "
                f"{max(gaps, key=lambda g: g[1])[0]:.1f} s; trim with prepare --cut-pauses")
        used = [c for c in state.get("cues", []) if c.get("status") == "used"]
        graphics = [c for c in used if c.get("graphic")]
        for cue in graphics:
            spec = cue["graphic"]
            last = max(spec.get("beats") or [0])
            need, landed = reading_time(spec, last)
            held = float(cue["duration"]) - landed
            add("PASS" if held >= need else "WARN",
                f"cue {cue['id']} {spec['kind']}: last beat on screen {held:.1f} s (needs {need:.1f} s to read)")
        add("PASS" if len(graphics) <= max(2, round(seconds / 15)) else "WARN",
            f"{len(graphics)} drawn graphics (keep about one per 15 s so the founder stays the story)")
        if used:
            covered = sum(float(c["duration"]) for c in used)
            share = covered / seconds
            add("PASS" if 0.15 <= share <= 0.6 else "WARN", f"cutaways cover {share:.0%} of the film (aim 15-60 %)")
    return rows


def report(rows):
    worst = "FAIL" if any(r[0] == "FAIL" for r in rows) else "WARN" if any(r[0] == "WARN" for r in rows) else "PASS"
    lines = [f"{level:4}  {what}" for level, what in rows]
    lines.append(f"RESULT {worst}")
    return "\n".join(lines), worst


def latest_export(directory):
    films = sorted(Path(directory).glob("exports/**/*.mp4"), key=lambda p: p.stat().st_mtime)
    films = [f for f in films if "dialogue" not in f.name and "clean" not in f.name] or films
    if not films:
        raise ValueError("No exported film yet. Run export first or pass --film.")
    return films[-1]


def run(directory, state, film=None, platform="reels"):
    film = Path(film).expanduser() if film else latest_export(directory)
    text, worst = report(check(film, state, platform))
    out = Path(directory) / "delivery-check.txt"
    out.write_text(f"{film}\n{text}\n")
    return f"{film}\n{text}", worst


def as_json(rows):
    return json.dumps([{"level": a, "check": b} for a, b in rows], indent=2)
