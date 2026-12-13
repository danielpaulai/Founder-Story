"""Write a foreground headline and compare alternatives on the same opening frame."""

import io
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from . import founder_brand as brands
from . import founder_style as styles
from .common import FPS
from .founder_tools import ffmpeg

SIZE = (1080, 1920)
DEFAULT_TOP = 0.155


def wording(value):
    text = " ".join(value.split())
    if not text or len(text) > 95:
        raise ValueError("Use an opening between 1 and 95 characters.")
    return text


def position(value):
    if not math.isfinite(value) or not DEFAULT_TOP <= value <= 0.40:
        raise ValueError("Choose a top edge between 0.155 and 0.40 of the vertical frame.")
    return value


def plate(text, top=DEFAULT_TOP, logo=False, variation="classic", profile=None, brand_assets=None):
    """Fit one or two sentence-case lines inside the shared Instagram/TikTok safe area."""
    text = wording(text)
    top = position(top)
    art = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(art)
    start_size = 56
    if variation == "headline-cut":
        if profile is None or brand_assets is None:
            profile, brand_assets = brands.unpack(brands.builtin())
        from .founder_headline import foreground
        start_size = 84
    elif variation == "story-collage":
        from .founder_collage import face as collage_font
    else:
        assets = {"body.ttf": (brands.HOUSE / "founder-fonts/Inter.ttf").read_bytes()}
    words = text.split()
    width = 680 if variation == "headline-cut" else styles.TEXT_RIGHT - styles.TEXT_LEFT - 36
    for size in range(start_size, 27, -2):
        if variation == "story-collage":
            face = collage_font(size)
        elif variation == "headline-cut":
            face = brands.font(brand_assets, "heading", size, 800)
        else:
            face = brands.font(assets, "body", size, 760)
        measure = lambda s: draw.textlength(s, font=face)
        if measure(text) <= width:
            lines = [text]
            break
        candidates = []
        for i in range(1, len(words)):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            w1, w2 = measure(a), measure(b)
            if max(w1, w2) <= width:
                candidates.append((not a.endswith((".", "!", "?", "…")), abs(w1 - w2), a, b))
        if candidates:
            lines = min(candidates)[2:]
            break
    else:
        raise ValueError("Shorten the opening so it fits in two readable lines.")
    # The upper headline shares the picture center with subtitles and has its own width.
    center = SIZE[0] // 2
    y = max(round(top * SIZE[1]), styles.TEXT_TOP + (105 if logo else 0))
    if variation == "headline-cut":
        height = size + 8
        card_width = max(SIZE[0] * .61, max(draw.textlength(line, font=face) for line in lines) + 44)
        draw.rounded_rectangle((center - card_width / 2, y, center + card_width / 2,
                                y + len(lines) * height + 12), radius=16, fill=profile["accent"])
        text_color = foreground(profile["accent"])
        for index, line in enumerate(lines):
            bounds = draw.textbbox((0, 0), line, font=face)
            w, h = bounds[2] - bounds[0], bounds[3] - bounds[1]
            draw.text((center - w / 2 - bounds[0], y + index * height + 6 + (height-h)/2 - bounds[1]),
                      line, font=face, fill=text_color)
        return art
    for line in lines:
        bounds = draw.textbbox((0, 0), line, font=face)
        w, h = bounds[2] - bounds[0], bounds[3] - bounds[1]
        height = size + 8
        draw.rounded_rectangle((center - w / 2 - 15, y, center + w / 2 + 15, y + height - 1),
                               radius=11, fill="white")
        draw.text((center - w / 2 - bounds[0], y + (height - h) / 2 - bounds[1]),
                  line, fill="#131313", font=face)
        y += height + 2
    return art


def compare(directory, state, candidates, frame, at, top):
    options = [wording(s) for s in candidates]
    if not 2 <= len(options) <= 5 or len({s.casefold() for s in options}) != len(options):
        raise ValueError("Supply two to five different opening options.")
    profile, assets = brands.selected(directory, state)
    if frame:
        with Image.open(Path(frame).expanduser()) as selected:
            picture = ImageOps.exif_transpose(selected).convert("RGB")
        if abs(picture.width / picture.height - 9 / 16) > 0.014:
            raise ValueError("Use a vertical frame from the edit so the preview matches its composition.")
        picture = ImageOps.fit(picture, SIZE)
    else:
        from .founder_portable import framing_filter
        take = state.get("take")
        if not take:
            raise ValueError("Attach a take or supply a framed still with --frame.")
        duration = take["probe"]["duration"]
        when = min(0.8, duration / 2) if at is None else at
        if not 0 <= when < duration:
            raise ValueError("Choose a frame inside the take.")
        framing = state.get("framing", {})
        vf = framing_filter(framing.get("style", "fit"), framing.get("x", 0.5), profile["ink"],
                            framing.get("zoom", 1), framing.get("y", 0.5))
        raw = subprocess.check_output([ffmpeg(), "-v", "error", "-ss", str(when), "-i", take["file"],
                                       "-vf", vf, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"])
        with Image.open(io.BytesIO(raw)) as selected:
            picture = selected.convert("RGB")
    thumb = (324, 576)
    sheet = Image.new("RGB", (len(options) * 344 + 20, 649), "#172322")
    label = ImageDraw.Draw(sheet)
    face = brands.font({"body.ttf": (brands.HOUSE / "founder-fonts/Inter.ttf").read_bytes()}, "body", 23, 720)
    for i, option in enumerate(options):
        preview = picture.convert("RGBA")
        presentation = state.get("presentation", {})
        preview.alpha_composite(plate(option, top, presentation.get("logo", True),
                                      presentation.get("variation", "classic"), profile, assets))
        x = 20 + i * 344
        sheet.paste(preview.convert("RGB").resize(thumb, Image.Resampling.LANCZOS), (x, 17))
        label.text((x, 605), f"Option {i + 1}", font=face, fill="white")
    data = io.BytesIO()
    sheet.save(data, format="JPEG", quality=94)
    path = brands.atomic(directory / "opening-options.jpg", data.getvalue())
    state["opening_options"] = {"titles": options, "top": top}
    return path


def set_opening(state, args):
    if args.clear:
        state.pop("opening_hook", None)
        return
    choices = state.get("opening_options", {})
    if args.pick is not None:
        options = choices.get("titles", [])
        if not 1 <= args.pick <= len(options):
            raise ValueError("Choose a number from the most recent opening-options sheet.")
        text = options[args.pick - 1]
    else:
        text = wording(args.text)
    top = position(args.top if args.top is not None else choices.get("top", DEFAULT_TOP))
    take = state.get("take")
    seconds = args.seconds if args.seconds is not None else min(3.5, take["probe"]["duration"] if take else 3.5)
    limit = min(10, take["probe"]["duration"] if take else 10)
    if not math.isfinite(seconds) or not 1 / FPS <= seconds <= limit + 0.001:
        raise ValueError("Choose an opening duration inside the take, between one frame and ten seconds.")
    presentation = state.get("presentation", {})
    variation = presentation.get("variation", "classic")
    profile, assets = (brands.selected(Path(args.project).expanduser(), state)
                       if variation == "headline-cut" and state.get("brand") else (None, None))
    plate(text, top, presentation.get("logo", True), variation, profile, assets)
    state["opening_hook"] = {"text": text, "seconds": seconds, "top": top}
    effects = state.get("subject")
    if effects and effects.get("title"):
        if effects.get("light", "off") == "off":
            state.pop("subject")
        else:
            effects["title"] = ""


def add_parser(sub):
    p = sub.add_parser("opening-options", help="compare two to five headlines on one frame")
    p.add_argument("project")
    p.add_argument("--option", action="append", required=True)
    source = p.add_mutually_exclusive_group()
    source.add_argument("--frame", help="already framed and graded vertical still")
    source.add_argument("--at", type=float, help="sample the attached take at this time")
    p.add_argument("--top", type=float, default=DEFAULT_TOP)
    p = sub.add_parser("opening", help="set an Instagram-style foreground headline from frame one")
    p.add_argument("project")
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument("--pick", type=int)
    choice.add_argument("--text")
    choice.add_argument("--clear", action="store_true")
    p.add_argument("--seconds", type=float)
    p.add_argument("--top", type=float)
