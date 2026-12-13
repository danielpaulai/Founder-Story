"""Plan a soundtrack on the words, build stems and audition it against the actual voice."""

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .common import Anchors
from .founder_tools import ffmpeg
from .founder_studio import digest

CATALOG = {
    "reawakening": ("Reawakening", "2023/05/Reawakening.mp3", "59923ffab0832c3ab240cfa5465f9f6eb2cf3e8c6c3912e0eac554bd3e027393", 14),
    "undertow": ("Undertow", "2019/12/sb_undertow.mp3", "4652007dad67295f1f5c87c8cbc8e2df1a530e7671266a29f693a084375d3910", 10),
    "catalyst": ("Catalyst", "2020/06/sb_catalyst.mp3", "8dabdc650ed2db00c9b5b685e5c9ddbc9e14e5d9f4a8dcd3f87db3ccf139e41e", 9),
}
LIBRARY = "https://www.scottbuckley.com.au/library/"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
# Relative gain on the score stem, in dB. The dialogue drives a second, gentler duck.
MOODS = {"reflection": -1, "tension": 0, "vulnerability": -5, "decision": -1, "momentum": 2, "resolve": 1}
PATTERNS = [
    ("vulnerability", r"\b(couldn.t afford|couldn.t even|daughter|terrified|ashamed|afraid|grieving|scared|exhausted)\b"),
    ("tension", r"\b(lost|disappear|failed|shut down|bankrupt|no clients|debt|laid off|ran out)\b"),
    ("decision", r"\b(decided|opened|first step|chose|quit|took a chance|signed up)\b"),
    ("momentum", r"\b(first (post|sale|customer)|grew|landed|launched|built|trained|hired|breakthrough|scaled)\b"),
    ("resolve", r"\b(learned|years later|today|proud|finally|you can|starting over|realized|realised)\b"),
]
EFFECTS = ("keys", "air", "lift", "click", "whoosh", "impact")


def audio(args):
    result = subprocess.run([ffmpeg(), "-nostdin", "-v", "error", "-y", *map(str, args)],
                            capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"Soundtrack processing failed. {result.stderr[-1100:].strip()}")


def download(directory, key):
    title, remote, expected, _ = CATALOG[key]
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (key + ".mp3")
    if target.is_file() and digest(target) == expected:
        return target
    curl = shutil.which("curl")
    if not curl:
        raise ValueError("The licensed download needs curl. Use --source original for an offline score.")
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        part = Path(tmp) / "download.mp3"
        cmd = [curl, "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
               "--proto-redir", "=https", "--max-time", "120", "--retry", "2", "--max-filesize", "67108864",
               "--user-agent", "Founder Story Editor/1.9", "--referer", LIBRARY + key + "/",
               "--output", str(part), LIBRARY + "wp-content/uploads/" + remote]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode or not part.is_file() or digest(part) != expected:
            raise ValueError(f"The artist's verified recording of {title} could not be downloaded. "
                             "Retry or choose --source original for an offline composition.")
        audio(["-i", part, "-map", "0:a:0", "-t", "1", "-f", "null", "-"])
        os.replace(part, target)
    return target


def auto_beats(words):
    sentences, group = [], []
    for item in words:
        group.append(item)
        if re.search(r"[.!?][’'\"]?$", item["w"]) or len(group) >= 18:
            sentences.append(group)
            group = []
    if group:
        sentences.append(group)
    beats = []
    for group in sentences:
        quote = " ".join(w["w"] for w in group)
        mood = next((name for name, rx in PATTERNS if re.search(rx, quote, re.I)), None)
        if mood is None:
            if beats:
                continue
            mood = "reflection"
        if beats and (beats[-1]["mood"] == mood or group[0]["s"] - beats[-1]["at"] < 2):
            continue
        beats.append({"quote": quote, "at": group[0]["s"], "mood": mood})
    return beats


def plan(state, brief=None, track=None, source="licensed", effects=True, offset=None):
    take = state.get("take") or {}
    timed = take.get("words") or []
    script = (state.get("story", {}).get("spoken") or "").split()
    if not timed and not script:
        raise ValueError("Add a script or a transcribed take before spotting the score.")
    words = timed or [{"w": word, "s": i, "e": i + 1} for i, word in enumerate(script)]
    duration = take.get("probe", {}).get("duration") if timed else None
    clock = Anchors(words)
    explicit = brief is not None
    if explicit and (not isinstance(brief, dict) or not isinstance(brief.get("beats"), list) or not brief["beats"]):
        raise ValueError("A score brief needs a nonempty beats array.")
    beats = []
    for spec in (brief["beats"] if explicit else auto_beats(words)):
        if not isinstance(spec, dict) or spec.get("mood") not in MOODS or not isinstance(spec.get("quote"), str) or not spec["quote"].strip():
            raise ValueError("Each beat needs a verbatim quote and a supported mood.")
        if explicit and (not isinstance(spec.get("nth", 1), int) or spec.get("nth", 1) < 1):
            raise ValueError("A repeated phrase needs a positive occurrence number.")
        try:
            at = clock({"phrase": spec["quote"], "nth": spec.get("nth", 1)}) if explicit else spec["at"]
        except KeyError as exc:
            raise ValueError(f"Could not find this score cue in the transcript: {spec['quote']}") from exc
        if (beats and at <= beats[-1]["at"]) or (duration is not None and not 0 <= at < duration):
            raise ValueError("Score cues must appear in order inside the current take.")
        effect = spec.get("effect")
        if effect is not None and effect not in EFFECTS:
            raise ValueError(f"Choose an effect from {', '.join(EFFECTS)}.")
        mood = spec["mood"]
        beats.append({"quote": spec["quote"], "at": at, "mood": mood, "gain_db": MOODS[mood],
                      "effect": effect if effects else None})
    if not beats:
        raise ValueError("The score needs at least one spoken beat.")
    moods = {b["mood"] for b in beats}
    key = track or ("reawakening" if moods & {"tension", "vulnerability"} and moods & {"resolve", "momentum", "decision"}
                    else "catalyst" if "momentum" in moods else "undertow")
    if not explicit and effects and timed:
        # Attach tactile sound only when selected moving footage actually depicts typing.
        for cue in state.get("cues", []):
            if cue.get("status") != "used" or not re.search(r"keyboard|typing", Path(cue.get("file") or "").stem, re.I):
                continue
            from .founder import cue_time
            at = cue_time(cue, take)
            if at is None:
                continue
            for b in beats:
                if at <= b["at"] < at + cue["duration"] and b["mood"] != "vulnerability":
                    b["effect"] = "keys"
                    break
            if any(b["effect"] for b in beats):
                break
    if not timed:
        for b in beats:
            b["at"] = None
    if offset is not None and (not math.isfinite(offset) or offset < 0):
        raise ValueError("Use a nonnegative finite recording in-point.")
    if source == "original" and (track or offset):
        raise ValueError("Use --track and --in-point with a licensed recording.")
    title = CATALOG[key][0] if source == "licensed" else "Original founder score"
    credit = (f"‘{title}’ by Scott Buckley — released under CC BY 4.0. www.scottbuckley.com.au\n"
              f"{LIBRARY}{key}/\n{LICENSE}\nExcerpt trimmed, level-automated and mixed with dialogue and effects."
              if source == "licensed" else "Original instrumental and sound design composed locally for this edit.")
    return {"source": source, "track": key if source == "licensed" else None, "title": title,
            "in_point": (CATALOG[key][3] if offset is None else offset) if source == "licensed" else 0,
            "duration": duration, "beats": beats, "credit": credit}


def gain_filter(beats):
    previous = beats[0]["gain_db"]
    expression = str(previous)
    for beat in beats[1:]:
        delta = beat["gain_db"] - previous
        if delta:
            expression += f"+({delta})*clip((t-{beat['at']:.4f})/0.8,0,1)"
        previous = beat["gain_db"]
    return f"volume='pow(10,({expression})/20)':eval=frame"


def mix_filter(voice, bed):
    return (f"{voice}aresample=48000,aformat=channel_layouts=stereo,asplit=2[voice][side];"
            f"{bed}aresample=48000,aformat=channel_layouts=stereo[underscore];"
            "[underscore][side]sidechaincompress=threshold=0.11:ratio=1.7:attack=25:release=280[ducked];"
            "[voice][ducked]amix=inputs=2:duration=first:normalize=0,"
            "alimiter=limit=0.89:level=0:latency=1[mix]")


def build(directory, state, score, effect_files=None):
    from . import founder_synthesis as synth
    duration = score["duration"]
    if duration is None:
        raise ValueError("Attach a timed take to build the soundtrack. The script can already be planned.")
    take = state["take"]
    key = score["track"]
    root = directory / "sound"
    root.mkdir(exist_ok=True)
    saved = state.get("treatments", {}).get("spoken", {}).get("score", {})
    previous = saved.get("assets", {}).get("recording")
    recording = None
    if key:
        if previous and saved.get("track") == key and Path(previous).is_file() and digest(Path(previous)) == CATALOG[key][2]:
            recording = Path(previous)
        else:
            recording = download(root / "sources", key)
    effect_files = effect_files or {}
    signature = json.dumps([3, score, take.get("identity") or digest(Path(take["file"])),
                            {k:digest(v) for k,v in effect_files.items()}], sort_keys=True)
    folder = root / hashlib.sha256(signature.encode()).hexdigest()[:20]
    names = ("music.wav", "effects.wav", "underscore.wav", "audition.m4a")
    if not all((folder / name).is_file() and (folder / name).stat().st_size > 44 for name in names):
        with tempfile.TemporaryDirectory(dir=root) as temp:
            stage = Path(temp) / "stems"
            stage.mkdir()
            if recording:
                source_args = ["-ss", str(score["in_point"]), "-i", recording]
                # Check that the selected section covers the whole film before building stems.
                import wave
                audio([*source_args, "-t", duration, "-map", "0:a:0", "-ac", "1", "-ar", "1000",
                       "-c:a", "pcm_s16le", stage / "length.wav"])
                with wave.open(str(stage / "length.wav")) as audio_file:
                    if audio_file.getnframes() / audio_file.getframerate() + 0.06 < duration:
                        raise ValueError("The licensed excerpt is too short. Choose an earlier in-point or an original score.")
                (stage / "length.wav").unlink()
            else:
                synth.compose(stage / "composition.wav", score)
                source_args = ["-i", stage / "composition.wav"]
            fade = min(1.2, duration / 4)
            music_filter = (f"atrim=duration={duration},asetpts=PTS-STARTPTS,loudnorm=I=-25:LRA=8:TP=-3,"
                            f"aresample=48000,{gain_filter(score['beats'])},afade=in:d={min(.35, fade)},"
                            f"afade=out:st={duration-fade}:d={fade}")
            audio([*source_args, "-map", "0:a:0", "-af", music_filter, "-t", duration,
                   "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", stage / "music.wav"])
            from . import founder_foley
            founder_foley.mix(stage, score, effect_files, audio)
            audio(["-i", stage / "music.wav", "-i", stage / "effects.wav", "-filter_complex",
                   "[0:a][1:a]amix=inputs=2:duration=first:normalize=0", "-ar", "48000",
                   "-c:a", "pcm_s16le", stage / "underscore.wav"])
            audio(["-i", take["file"], "-i", stage / "underscore.wav", "-filter_complex", mix_filter("[0:a:0]", "[1:a:0]"),
                   "-map", "[mix]", "-t", duration, "-c:a", "aac", "-b:a", "192k", stage / "audition.m4a"])
            (stage / "composition.wav").unlink(missing_ok=True)
            folder.mkdir(exist_ok=True)
            for name in names:
                os.replace(stage / name, folder / name)
    assets = {"music_stem": str(folder / "music.wav"), "effects_stem": str(folder / "effects.wav")}
    assets.update({key:str(path) for key,path in effect_files.items()})
    if recording:
        assets["recording"] = str(recording)
    treatment = state.setdefault("treatments", {}).setdefault("spoken", {})
    treatment.update(music=str(folder / "underscore.wav"), score={**score, "assets": assets})
    return folder / "audition.m4a"


def add_parser(sub):
    search = sub.add_parser("sfx-search", help="find CC0 sound recordings on Openverse")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=6)
    fetch = sub.add_parser("sfx-fetch", help="import up to two minutes of one Openverse recording and its source receipt")
    fetch.add_argument("id")
    fetch.add_argument("folder", type=Path)
    catalog_parser = sub.add_parser("sfx-catalog", help="list audio recordings in your local sound effects folder")
    catalog_parser.add_argument("folder", type=Path)
    p = sub.add_parser("music-score", help="spot story beats, download or compose music, mix sound effects and audition")
    p.add_argument("project")
    p.add_argument("--source", choices=("licensed", "original"), default="licensed")
    p.add_argument("--track", choices=CATALOG)
    p.add_argument("--in-point", type=float)
    p.add_argument("--brief", type=Path, help="JSON with ordered verbatim quotes, moods and optional effects")
    p.add_argument("--sfx-library", type=Path, help="use named audio from a local sound effects library")
    p.add_argument("--no-sfx", action="store_true")
    p.add_argument("--apply", action="store_true", help="build, audition and save the score for export")
