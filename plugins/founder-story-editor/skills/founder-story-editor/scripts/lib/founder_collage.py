"""Reel-style word highlights and a three-shot reveal on a real spoken list."""

from functools import lru_cache
from itertools import combinations
from pathlib import Path

from PIL import ImageDraw, ImageFont

from . import founder_brand as brands
from . import founder_media as media
from .common import FPS, norm

BERRY = "#B7184F"
PANEL_TOPS = (300, 608, 916)
PANEL_W, PANEL_H = 976, 300


@lru_cache(maxsize=32)
def face(size):
    font = ImageFont.truetype(str(brands.HOUSE / "founder-fonts/Manrope.ttf"), size)
    font.set_variation_by_axes([800])
    return font


def list_reveal(words, shots, duration):
    candidates = []
    for i, word in enumerate(words):
        stem = norm(word["w"])
        if stem not in {"no", "never", "without", "more", "less"}:
            continue
        chunk = []
        for w in words[i:i + 4]:
            chunk.append(w)
            if w["w"].rstrip().endswith((",", ".", "!", "?", ";")):
                break
        if chunk[-1]["w"][-1:] not in ",.!?;" or len(chunk) < 2:
            continue
        candidates.append((i, stem, chunk))
    for (i, stem, a), (j, second, b), (k, third, c) in zip(candidates, candidates[1:], candidates[2:]):
        if stem != second or stem != third or j != i+len(a) or k != j+len(b):
            continue
        start = a[0]["s"]
        next_word = words[k+len(c)]["s"] if k+len(c) < len(words) else duration
        end = min(duration, max(c[-1]["e"]+.12, min(next_word, c[-1]["e"]+.6)))
        # Keep the reveal in this part of the story. A short last insert only has to
        # cover its own panel, so future achievements never displace nearby footage.
        nearby = [shot for shot in shots if shot.get("type") == "broll"
                  and Path(shot["file"]).suffix.lower() not in media.STILL
                  and shot["in"] <= end + .35 and shot["out"] >= start - 8]
        nearby = sorted(sorted(nearby, key=lambda shot: abs(shot["in"]-start))[:12],
                        key=lambda shot: shot["in"])
        starts = [group[0]["s"] for group in (a, b, c)]
        options = [selection for selection in combinations(nearby, 3)
                   if len({shot["file"] for shot in selection}) == 3 and
                   all(shot.get("source_seconds",0) >= end-at for shot,at in zip(selection,starts))]
        if options:
            ordered = min(options, key=lambda sel: sum(abs(shot["in"]-at) for shot,at in zip(sel,starts)))
            return {"end": end, "panels": [
                {"at": group[0]["s"], "label": " ".join(w["w"] for w in group).upper(), "shot": shot}
                for group, shot in zip((a, b, c), ordered)]}
    return None


def labels(image, reveal, frame):
    if not reveal or frame >= round(reveal["end"]*FPS):
        return False
    draw = ImageDraw.Draw(image)
    drawn = False
    for top, panel in zip(PANEL_TOPS, reveal["panels"]):
        if frame < round(panel["at"]*FPS):
            continue
        label = panel["label"]
        size = 49
        while size > 22 and draw.textlength(label, font=face(size)) > 425:
            size -= 2
        draw.text((540, top+PANEL_H-46), label, font=face(size), anchor="mm", fill="white",
                  stroke_width=2, stroke_fill="#231D20")
        drawn = True
    return drawn


def panel_filters(reveal, matches, colour, start_index, previous, command, filters):
    from .founder_portable import scale
    for idx, (top, panel) in enumerate(zip(PANEL_TOPS, reveal["panels"])):
        shot = panel["shot"]
        at = round(panel["at"]*FPS)
        length = max(1, round(reveal["end"]*FPS)-at)
        command += ["-threads", "1", "-ss", str(shot.get("ss", 0)), "-t", f"{(length+1)/FPS:.8f}", "-i", shot["file"]]
        match = matches.get((shot["file"], shot["in"]), "")
        grade = ("," + match if match else "") + colour
        crop = scale(PANEL_W, PANEL_H, True, focus=shot.get("focus_x", .5), focus_y=shot.get("focus_y", .5))
        filters.extend([
            f"[{start_index+idx}:v]fps={FPS}:start_time=0,trim=end_frame={length}{grade},{crop},"
            f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.72:t=3,format=rgba,"
            f"fade=t=in:s=0:n=3:alpha=1,settb=1/{FPS},setpts=N+{at}[panel{idx}]",
            f"[{previous}][panel{idx}]overlay=52:{top}:eof_action=pass:"
            f"enable='between(round(t*{FPS}),{at},{at+length-1})'[panels{idx}]"
        ])
        previous = f"panels{idx}"
    return previous
