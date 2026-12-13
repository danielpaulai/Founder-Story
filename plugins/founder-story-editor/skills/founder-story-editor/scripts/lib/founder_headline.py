"""Headline Cut, based on the creator's Reel DgUdcKztM1G.

A small accent lead reveals into a larger uppercase payoff. Landscape evidence can
keep its full frame over its own darkened moving backdrop.
"""

import math
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

from . import founder_brand as brands
from . import founder_media as media
from . import founder_style as styles
from .founder_tools import probe

NAME = "headline-cut"
NUMBERS = {"one": "01", "two": "02", "three": "03", "four": "04", "five": "05",
           "first": "01", "second": "02", "third": "03", "fourth": "04", "fifth": "05"}


def phrases(words):
    """Keep punctuation and short clauses together so the two lines read as one thought."""
    rows, group = [], []
    for word in words:
        if group:
            line = " ".join(w["w"] for w in group)
            punctuation = line.endswith((",", ".", "!", "?", ";", ":"))
            number_cue = bool(re.fullmatch(r"(?:(?:step|point|number)\s+)?(?:[a-z]+|[1-9])[,.:]", line, re.I)
                              and list_number(line))
            new_clause = len(group) >= 5 and word["w"].casefold() == "to"
            if ((punctuation and not number_cue) or new_clause or len(group) >= 7
                    or word["s"] - group[-1]["e"] > 0.48 or len(line) + len(word["w"]) + 1 > 36):
                rows.append((group[0]["s"], group[-1]["e"], line))
                group = []
        group.append(word)
    if group:
        rows.append((group[0]["s"], group[-1]["e"], " ".join(w["w"] for w in group)))
    return rows


def list_number(text):
    """An explicit spoken list cue can earn a number. 'My first post' cannot."""
    match = re.match(r"^(?:(?:step|point|number)\s+([a-z]+|[1-9])\b|([a-z]+|[1-9])[,.:](?:\s|$))", text, re.I)
    if not match:
        return None
    word = (match.group(1) or match.group(2)).casefold()
    return word.zfill(2) if word.isdigit() else NUMBERS.get(word)


def phrase_split(words):
    """Keep an article or possessive with the noun it introduces on the payoff line."""
    halfway = min(len(words) - 1, (len(words) + 1) // 2)
    determiners = {"a", "an", "the", "my", "our", "your", "their", "his", "her", "its"}
    starts = [i for i in range(1, len(words) - 1)
              if abs(i - halfway) <= 1 and words[i].casefold() in determiners]
    return min(starts, key=lambda i: abs(i - halfway)) if starts else halfway


def foreground(background):
    """Choose ink by contrast when a client supplies a lighter accent for the hook."""
    rgb = [v / 255 for v in ImageColor.getrgb(background)[:3]]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]
    luma = sum(w * v for w, v in zip((.2126, .7152, .0722), linear))
    return "#131313" if luma > .20 else "#FFFFFF"


@lru_cache(maxsize=32)
def face(font_data, role, size, weight):
    return brands.font({role + ".ttf": font_data}, role, size, weight)


def lettering(text, font_data, role, point, weight, color, width, slant=False, all_text=None):
    """Reserve the final word size for the whole reveal, including a long single token."""
    full = all_text or text
    f = face(font_data, role, point, weight)
    full_width = f.getlength(full) + (point * .18 if slant else 0) + 10
    fit = min(1., width / full_width)
    bounds = f.getbbox(text, stroke_width=2)
    w, h = max(1, bounds[2]-bounds[0]), max(1, bounds[3]-bounds[1])
    skew = math.ceil(h * .16) if slant else 0
    layer = Image.new("RGBA", (w + 10 + skew, h + 10))
    draw = ImageDraw.Draw(layer)
    draw.text((5 - bounds[0], 5 - bounds[1] + 2), text, font=f, fill=(16,14,18,170),
              stroke_width=2, stroke_fill=(16,14,18,170))
    draw.text((5 - bounds[0], 5 - bounds[1]), text, font=f, fill=color,
              stroke_width=2 if slant else 1, stroke_fill=(24,18,20,205))
    if slant:
        layer = layer.transform(layer.size, Image.Transform.AFFINE,
                                (1, .16, -skew, 0, 1, 0), Image.Resampling.BICUBIC)
    if fit < 1:
        layer = layer.resize((max(1, round(layer.width * fit)), max(1, round(layer.height * fit))), Image.Resampling.LANCZOS)
    return layer


def current_line(words, visible, font, room):
    """Reveal each word at its timestamp and page a long line before its type has to shrink."""
    first = 0
    for end in range(1, len(words) + 1):
        if end > first + 1 and font.getlength(" ".join(words[first:end])) > room:
            if visible < end:
                return " ".join(words[first:visible]), " ".join(words[first:end - 1])
            first = end - 1
    return " ".join(words[first:visible]), " ".join(words[first:])


def caption(image, profile, assets, text, y, hot):
    words = text.split()
    if hot < 0 or not words:
        return
    split = phrase_split(words)
    # Keep the last phrase prominent; a one-word interjection can fill the headline.
    lead, punch = words[:split], words[split:]
    count = min(len(words), hot + 1)
    width = styles.CAPTION_WIDTH - 8
    center = image.width // 2
    y = min(styles.TEXT_BOTTOM - 105, max(styles.TEXT_TOP + 145, y - 45))

    def put(layer, middle):
        image.alpha_composite(layer, (center - layer.width // 2, middle - layer.height // 2))

    number = list_number(text)
    heading = assets.get("heading.ttf")
    if number:
        put(lettering(number, heading, "heading", 42, 800, "white", width), y - 116)
    if lead:
        italic = assets.get("heading-italic.ttf")
        lead_face = italic or heading
        line, full = current_line(lead, min(count, split), face(lead_face, "heading", 72, 780), width - 25)
        put(lettering(line, lead_face, "heading", 72, 780, profile["accent"],
                      width, slant=italic is None, all_text=full), y - 40)
    if count > split:
        upper = [w.upper() for w in punch]
        line, full = current_line(upper, count - split, face(heading, "heading", 117, 850), width - 12)
        put(lettering(line, heading, "heading", 117, 850, "white", width, all_text=full),
            y + (45 if lead else 0))


def evidence_shots(shots):
    """Preserve tall footage and explicit layouts; display wide evidence without losing its edges."""
    dimensions, styled = {}, []
    for shot in shots:
        path = shot["file"]
        directed_crop = (shot.get("zoom", 1) != 1 or shot.get("focus_x", .5) != .5
                         or shot.get("focus_y", .5) != .5)
        if shot["mode"] == "full" and not directed_crop and Path(path).suffix.lower() not in media.STILL:
            if path not in dimensions:
                info = probe(path)
                dimensions[path] = info["width"] > info["height"]
            if dimensions[path]:
                shot = dict(shot, mode="headline-evidence")
        styled.append(shot)
    return styled
