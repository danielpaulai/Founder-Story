"""Word-timed captions, optional in-app text handoff and directed camera moves."""

import math

from PIL import Image, ImageDraw

from . import founder_brand as brands
from .common import FPS


# Shared 1080 x 1920 overlay margins for Meta Reels and TikTok standard LTR.
# Leave extra room inside the lower action rail and both bottom UI bands.
TEXT_LEFT, TEXT_RIGHT, TEXT_TOP, TEXT_BOTTOM = 144, 756, 294, 1220
CAPTION_X, CAPTION_Y = 540, 1140
# Mirror the stricter side of the safe area around the full picture center.
CAPTION_WIDTH = 2 * min(CAPTION_X - TEXT_LEFT, TEXT_RIGHT - CAPTION_X)


def caption(image, profile, assets, text, y, style, hot=-1):
    if not text or not text.strip():
        return
    draw = ImageDraw.Draw(image)
    role = "heading" if style == "custom" else "body"
    from . import founder_collage as collage
    size = {"instagram": 56, "tiktok": 65, "custom": 53, "story-collage": 46}[style]
    face = brands.font(assets, role, size, profile.get("heading_weight", 750) if style == "custom" else 720)
    if style == "story-collage":
        face = collage.face(size)
    words = text.split()
    max_width = CAPTION_WIDTH - 20
    while face.size > 28 and any(draw.textlength(w, font=face) > max_width for w in words):
        face = collage.face(face.size-2) if style == "story-collage" else brands.font(assets, role, face.size - 2, 720)
    space = draw.textlength(" ", font=face)
    widths = [draw.textlength(w, font=face) for w in words]
    lines, line, length = [], [], 0
    for i, width in enumerate(widths):
        if line and length + space + width > max_width:
            lines.append(line)
            line, length = [], 0
        length += (space if line else 0) + width
        line.append(i)
    if line:
        lines.append(line)
    if len(lines) == 2:
        # Balance wrapped phrases while keeping word indices fixed as the highlight moves.
        cuts = []
        for split in range(1, len(words)):
            first = sum(widths[:split]) + (split - 1) * space
            second = sum(widths[split:]) + (len(words) - split - 1) * space
            if max(first, second) <= max_width:
                cuts.append((abs(first - second), split))
        if cuts:
            split = min(cuts)[1]
            lines = [list(range(split)), list(range(split, len(words)))]
    line_height = face.size + 15
    lengths = [sum(widths[i] for i in line) + space * (len(line) - 1) for line in lines]
    layer = Image.new("RGBA", (max(CAPTION_WIDTH, math.ceil(max(lengths)) + 20),
                               max(1, len(lines)) * line_height + 24))
    draw = ImageDraw.Draw(layer)
    for line_no, line in enumerate(lines):
        x = (layer.width - lengths[line_no]) / 2
        baseline = layer.height / 2 + (line_no - (len(lines) - 1) / 2) * line_height
        for i in line:
            if style in ("custom", "story-collage") and i == hot:
                draw.rounded_rectangle(
                    (x - 6, baseline - face.size * 0.64, x + widths[i] + 6, baseline + face.size * 0.62),
                    radius=8,
                    fill=collage.BERRY if style == "story-collage" else profile["accent"],
                )
            stroke = 3 if style == "tiktok" else (0 if style == "custom" and i == hot else 1)
            draw.text(
                (x + 1, baseline + 2),
                words[i],
                font=face,
                anchor="lm",
                fill=(22, 20, 20, 190),
                stroke_width=stroke,
                stroke_fill=(16, 14, 14, 190),
            )
            draw.text(
                (x, baseline),
                words[i],
                font=face,
                anchor="lm",
                fill=profile["paper"] if style == "custom" else "white",
                stroke_width=stroke,
                stroke_fill=(18, 16, 16, 220),
            )
            x += widths[i] + space
    layer.thumbnail((CAPTION_WIDTH, TEXT_BOTTOM - TEXT_TOP), Image.Resampling.LANCZOS)
    top = max(TEXT_TOP, min(round(y - layer.height / 2), TEXT_BOTTOM - layer.height))
    image.alpha_composite(layer, (CAPTION_X - layer.width // 2, top))


def add_move(state, start, end, levels, focus):
    if not state.get("take"):
        raise ValueError("Attach the spoken take before adding camera motion.")
    if not 0 <= start < end <= state["take"]["probe"]["duration"] + 0.001 or round(start * FPS) >= round(
        end * FPS
    ):
        raise ValueError("Choose a camera move of at least one frame inside the take.")
    if not all(1 <= z <= 1.8 for z in levels) or not all(0 <= v <= 1 for v in focus):
        raise ValueError("Choose zooms from 1 to 1.8 and focal points from 0 to 1.")
    moves = [m for m in state.get("motion", []) if (m["start"], m["end"]) != (start, end)]
    if any(start < m["end"] and end > m["start"] for m in moves):
        raise ValueError("Camera moves must occupy separate intervals.")
    moves.append(dict(start=start, end=end, levels=list(levels), focus=list(focus)))
    state["motion"] = sorted(moves, key=lambda m: m["start"])


def camera_filter(moves, width, height):
    """Scale after the depth composite so subject, lighting, and type share the same camera."""
    zoom, x, y = "1", ".5", ".5"
    for m in moves:
        start, end = round(m["start"] * FPS), round(m["end"] * FPS)
        a, b = m["levels"]
        # Half-cosine easing stops smoothly at both ends and holds through the next edit.
        amount = f"min(1,(on-{start})/{max(1, end - start)})"
        ramp = f"{a:.6f}+({b - a:.6f})*(1-cos(PI*{amount}))/2"
        zoom = f"if(gte(on,{start}),{ramp},{zoom})"
        x = f"if(gte(on,{start}),{m['focus'][0]:.6f},{x})"
        y = f"if(gte(on,{start}),{m['focus'][1]:.6f},{y})"
    return (
        f"scale={width * 3 // 2}:{height * 3 // 2}:flags=bicubic,"
        f"zoompan=z='{zoom}':x='(iw-iw/zoom)*({x})':y='(ih-ih/zoom)*({y})':"
        f"d=1:s={width}x{height}:fps={FPS},setsar=1"
    )


def native_timing(platform, rows, effects, format_time, opening=None, editable_opening=False, variation=None):
    title = {"instagram": "Instagram Reels", "tiktok": "TikTok"}[platform]
    lines = [
        f"{title} · in-app text",
        "",
        "Import the clean MP4. Generate captions from its original audio, then use these timings and wording to make corrections.",
        "Snap the center of every subtitle line to 50% across the full video (x = 540 on a 1080-wide frame). Use center text alignment. Start around 59% down, or 48% on a split shot. Wrap longer phrases inside the middle 40% of the width (30% to 70%) and keep the bottom above 65%.",
        "Preview the actual post with its description and buttons. TikTok anchor or shopping placements need their own template.",
        "Text added in the app can be edited before publishing.",
        "",
    ]
    if opening:
        action = "Add this opening in the app" if editable_opening else "Opening already visible in this MP4"
        lines += [f"{action} · {format_time(0)} to {format_time(opening['seconds'])} · {opening['text']}"]
        if editable_opening:
            plate = ("Use the brand accent for one rounded card and a contrasting bold headline" if variation == "headline-cut"
                     else "Use bold black type on a white rounded background")
            lines += [f"{plate}, centered at 50% across. "
                      f"Set the top edge at {opening['top']:.0%} of frame height and check it clears the face."]
        lines.append("")
    if variation == "headline-cut":
        lines += ["Headline Cut · use a small brand-accent lead above a larger uppercase payoff. "
                  "Reveal the words as they are spoken, centered above the platform buttons.", ""]
    if effects.get("title"):
        lines += [
            f"Optional title · {format_time(effects['start'])} to {format_time(effects['end'])} · {effects['title']}",
            "",
        ]
    lines += [f"{format_time(a)} – {format_time(b)}   {text}" for a, b, text in rows]
    return "\n".join(lines) + "\n"
