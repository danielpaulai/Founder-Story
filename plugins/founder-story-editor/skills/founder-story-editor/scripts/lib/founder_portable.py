"""Branded founder-story renders using FFmpeg and Pillow, including in a Claude chat sandbox."""

import io
import json
import math
import os
import tempfile
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from . import founder_brand as brands
from . import founder_color as color
from . import founder_collage as collage
from . import founder_headline as headline
from . import founder_media as media
from . import founder_style as styles
from .common import FPS
from .founder_tools import probe, sh

W, H = 1080, 1920


def tidy_words(words):
    """Caption hygiene after cuts: rejoin split tokens ("in" "-laws") and capitalise a sentence start."""
    out = []
    for word in words:
        text = word["w"].strip()
        if not text:
            continue
        if out and text.startswith("-") and len(text) > 1:
            out[-1] = dict(out[-1], w=out[-1]["w"] + text, e=word["e"])
            continue
        if (not out or out[-1]["w"].endswith((".", "!", "?"))) and text[0].islower():
            text = text[0].upper() + text[1:]
        out.append(dict(word, w=text))
    return out


def word_captions(words, compact=False):
    groups, group = [], []
    for word in tidy_words(words):
        if group and (
            word["s"] - group[-1]["e"] > 0.48
            or len(group) >= (4 if compact else 6)
            or len(" ".join(w["w"] for w in [*group, word])) > (27 if compact else 36)
            or group[-1]["w"].endswith((".", "!", "?"))
            or (compact and len(group) >= 2 and group[-1]["w"].endswith(","))
        ):
            groups.append((group[0]["s"], group[-1]["e"], " ".join(w["w"] for w in group)))
            group = []
        group.append(word)
    if group:
        groups.append((group[0]["s"], group[-1]["e"], " ".join(w["w"] for w in group)))
    return groups


def timecode(t):
    ms = max(0, round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def srt(rows):
    return "".join(
        f"{i}\n{timecode(a)} --> {timecode(b)}\n{text}\n\n" for i, (a, b, text) in enumerate(rows, 1)
    )


def wrapped(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=font) > width:
            lines.append(line)
            line = ""
        line = f"{line} {word}".strip()
        while len(line) > 1 and draw.textlength(line, font=font) > width:
            n = len(line) - 1
            while n > 1 and draw.textlength(line[:n], font=font) > width:
                n -= 1
            lines.append(line[:n])
            line = line[n:]
    if line:
        lines.append(line)
    return "\n".join(lines)


def label(image, profile, assets, text, y, role="heading", size=64, subtitle=False):
    if not text:
        return
    draw = ImageDraw.Draw(image)
    upper = y < 800
    center = W // 2 if upper else (styles.TEXT_LEFT + styles.TEXT_RIGHT) // 2
    max_width = 740 if upper else styles.TEXT_RIGHT - styles.TEXT_LEFT - 76
    if subtitle:
        center, max_width = styles.CAPTION_X, styles.CAPTION_WIDTH - 76
    for pt in range(size, 27, -3):
        face = brands.font(assets, role, pt, profile.get(role + "_weight"))
        lines = wrapped(draw, text, face, max_width)
        box = draw.multiline_textbbox((0, 0), lines, font=face, spacing=8, align="center")
        if box[3] - box[1] < 335:
            break
    w, h = box[2] - box[0], box[3] - box[1]
    y = max(styles.TEXT_TOP + 24, min(y, styles.TEXT_BOTTOM - h - 24))
    left = center - w // 2
    draw.rounded_rectangle((left - 38, y - 24, left + w + 38, y + h + 24), radius=19, fill=profile["ink"])
    draw.rounded_rectangle((left - 38, y - 16, left - 29, y + h + 16), radius=4, fill=profile["accent"])
    draw.multiline_text(
        (left - box[0], y - box[1]), lines, font=face, fill=profile["paper"], spacing=8, align="center"
    )


def brand_mark(profile, assets):
    canvas = Image.new("RGBA", (W, H))
    logo = None
    if "logo.png" in assets:
        with Image.open(io.BytesIO(assets["logo.png"])) as src:
            logo = src.convert("RGBA")
            logo.thumbnail((112, 78), Image.Resampling.LANCZOS)
    handle = profile["handle"]
    if not logo and not handle:
        return canvas
    draw = ImageDraw.Draw(canvas)
    face = brands.font(assets, "body", 30, profile.get("body_weight"))
    textw = draw.textlength(handle, font=face)
    while textw > 470 and face.size > 14:
        face = brands.font(assets, "body", face.size - 2, profile.get("body_weight"))
        textw = draw.textlength(handle, font=face)
    width = round(textw + (logo.width if logo else 0) + (16 if logo and handle else 0))
    x, y = styles.TEXT_LEFT + 18, styles.TEXT_TOP + 12
    draw.rounded_rectangle((x - 18, y - 12, x + width + 18, y + 82), radius=15, fill=profile["ink"])
    if logo:
        canvas.alpha_composite(logo, (x, y + (70 - logo.height) // 2))
        x += logo.width + 16
    if handle:
        draw.text((x, y + 35), handle, font=face, anchor="lm", fill=profile["paper"])
    return canvas


def overlay_track(
    tmp, profile, assets, rows, opening, duration, spoken, splits=(), presentation=None, words=(), hook=None, reveal=None,
    unbranded=(),
):
    """Emit only pictures at visual changes. The concat input runs on the same frame clock as the take."""
    count = max(1, round(duration * FPS))
    presentation = presentation or {}
    words = tidy_words(words)
    text_style = presentation.get("text") if spoken else None
    variation = presentation.get("variation", "classic")
    if spoken and variation in ("story-collage", headline.NAME):
        text_style = variation
    events = {0: ("", -1), count: ("", -1)}
    for row, (start, end, text) in enumerate(rows):
        a = min(count - 1, max(0, round(start * FPS)))
        b = min(count, max(a + 1, round(end * FPS)))
        events[a] = (text, -1)
        if text_style in ("custom", "story-collage", headline.NAME):
            token = 0
            for w in words:
                if start <= w["s"] < end:
                    frame = min(b - 1, max(a, round(w["s"] * FPS)))
                    next_token = token + len(w["w"].split())
                    events[frame] = (text, next_token - 1 if text_style == headline.NAME else token)
                    token = next_token
        next_start = round(rows[row + 1][0] * FPS) if row + 1 < len(rows) else count
        if row + 1 == len(rows) or next_start - b > 4:
            events.setdefault(b, ("", -1))
    split_frames = [(max(0, round(a * FPS)), min(count, round(b * FPS))) for a, b in splits]
    boundaries = {f for pair in split_frames for f in pair}
    # drawn graphics carry the brand themselves: keep the corner mark off them
    plain_frames = [(max(0, round(a * FPS)), min(count, round(b * FPS))) for a, b in unbranded]
    boundaries.update(f for pair in plain_frames for f in pair)
    if reveal and rows:
        boundaries.update(round(panel["at"] * FPS) for panel in reveal["panels"])
        boundaries.add(round(reveal["end"] * FPS))
    hook_end = min(count, max(1, round(hook["seconds"] * FPS))) if hook else 0
    hook_layer = None
    if hook:
        from .founder_opening import plate
        hook_layer = plate(hook["text"], hook["top"], presentation.get("logo", True), variation, profile, assets)
        boundaries.add(hook_end)
    stops = sorted(set(events) | boundaries | ({min(count, FPS)} if opening and not hook else set()))
    mark = brand_mark(profile, assets) if presentation.get("logo", True) else Image.new("RGBA", (W, H))
    listing, active = [], ("", -1)
    for i, (a, b) in enumerate(pairwise(stops)):
        active = events.get(a, active)
        img = Image.new("RGBA", (W, H)) if any(s <= a < e for s, e in plain_frames) else mark.copy()
        if hook_layer is not None and a < hook_end:
            img.alpha_composite(hook_layer)
        elif opening and not hook and a < FPS:
            label(img, profile, assets, opening, 340, size=65)
        y = (920 if any(start <= a < end for start, end in split_frames) else styles.CAPTION_Y) if spoken else 1080
        panel_text = bool(rows and collage.labels(img, reveal, a))
        if text_style == headline.NAME:
            headline.caption(img, profile, assets, active[0], y, active[1])
        elif text_style and not panel_text:
            styles.caption(img, profile, assets, active[0], y, text_style, active[1])
        elif not panel_text:
            label(
                img,
                profile,
                assets,
                active[0],
                y,
                "body" if spoken else "heading",
                57 if spoken else 68,
                subtitle=spoken,
            )
        name = f"layer-{i:04d}.png"
        img.save(tmp / name, compress_level=1)
        listing += [f"file '{name}'", f"option framerate {FPS}", f"duration {(b - a) / FPS:.9f}"]
    listing += [f"file '{name}'", f"option framerate {FPS}"]
    path = tmp / "layers.ffconcat"
    path.write_text("ffconcat version 1.0\n" + "\n".join(listing) + "\n")
    return path


def scale(width, height, fill=False, color="black", focus=0.5, zoom=1, focus_y=0.5):
    how = "increase" if fill else "decrease"
    if not (0 <= focus <= 1 and 0 <= focus_y <= 1):
        raise ValueError("The subject center must be between 0 and 1.")
    if not 1 <= zoom <= 2.5:
        raise ValueError("Choose a framing zoom from 1 to 2.5.")
    target_w, target_h = (
        (round(width * zoom / 2) * 2, round(height * zoom / 2) * 2) if fill else (width, height)
    )
    crop = (
        f"crop={width}:{height}:x='clip(iw*{focus:.5f}-ow/2,0,iw-ow)':y='clip(ih*{focus_y:.5f}-oh/2,0,ih-oh)'"
    )
    box = crop if fill else f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color={color}"
    return (
        f"scale={target_w}:{target_h}:force_original_aspect_ratio={how}:force_divisible_by=2,{box},setsar=1"
    )


def framing_filter(style, focus, color, zoom=1, focus_y=0.5):
    if style == "backdrop":
        return (
            f"split[wide][blurbg];[blurbg]{scale(W, H, True, focus=focus, focus_y=focus_y)},gblur=sigma=34,"
            "eq=brightness=-0.08[blurred];[wide]scale=1080:1920:force_original_aspect_ratio=decrease:"
            "force_divisible_by=2,setsar=1[window];[blurred][window]overlay=(W-w)/2:(H-h)/2,setsar=1"
        )
    return scale(W, H, fill=style == "fill", color=color, focus=focus, zoom=zoom, focus_y=focus_y)


def shot_schedule(scenes, frames):
    """Use one half-open frame clock. A shared cut dissolves directly into the next picture."""
    shots = []

    def nearest_frame(seconds):
        # Equivalent adjoining times can differ by one float ULP at a half-frame.
        return math.floor(seconds * FPS + 0.5 + 1e-8)

    for scene in sorted(scenes, key=lambda item: item["in"]):
        start = max(0, nearest_frame(scene["in"]))
        end = min(frames, nearest_frame(scene["out"]))
        if end <= start:
            continue
        half = (end - start) // 2
        shots.append(
            dict(
                scene,
                start=start,
                end=end,
                stop=end,
                enter=min(half, round(scene.get("dissolve_in", 0) * FPS)),
                leave=min(half, round(scene.get("dissolve_out", 0) * FPS)),
            )
        )
    for outgoing, incoming in pairwise(shots):
        if outgoing["end"] == incoming["start"]:
            overlap = min(
                (outgoing["end"] - outgoing["start"]) // 2,
                (incoming["end"] - incoming["start"]) // 2,
                max(outgoing["leave"], incoming["enter"]),
            )
            if outgoing.get("source_seconds") is not None:
                tail = max(0, math.floor(outgoing["source_seconds"] * FPS + 1e-6) - (outgoing["end"] - outgoing["start"]))
                overlap = min(overlap, tail)
            outgoing["stop"] += overlap
            outgoing["leave"] = 0
            incoming["enter"] = overlap
    return shots


def mood_filter(mood, ease=0.4):
    """Story mood on the speaker only: the colour drains for the hard part and returns with the turn.
    Graphics and B-roll keep their own colour. The change eases over `ease` seconds at each end."""
    a, b = float(mood["start"]), float(mood["end"])
    ramp = f"clip(min((t-{a:.3f})/{ease},({b:.3f}-t)/{ease}),0,1)"
    if mood.get("look") == "dim":
        return f",eq=brightness='-0.07*{ramp}':saturation='1-0.35*{ramp}':eval=frame"
    return f",hue=s='1-0.85*{ramp}'"


def alpha_fades(length, enter, leave):
    if not (enter or leave):
        return ""
    filters = ["format=yuva420p"]
    if enter:
        filters.append(f"fade=t=in:s=0:n={enter}:alpha=1")
    if leave:
        filters.append(f"fade=t=out:s={max(0, length - leave - 1)}:n={leave}:alpha=1")
    return ",".join(filters) + ","


def composite(source, overlays, scenes, music, spoken, duration, profile, draft, output, state, assets, reveal=None):
    from . import founder_looks as looks
    from . import founder_subject as subject

    work = overlays.parent
    look = state.get("look", "original")
    colour = ""
    if look != "original":
        (work / "selected.cube").write_bytes(looks.pinned_lut(work.parent, state))
        colour = ",lut3d=file=selected.cube:interp=tetrahedral"
    if color.finish(state):
        colour += "," + color.finish(state)
    base_mood = "".join(mood_filter(m) for m in state.get("moods", ()) if spoken)
    framing = state.get("framing", {})
    style, focus = framing.get("style", "fit"), framing.get("x", 0.5)
    zoom = framing.get("zoom", 1)
    focus_y = framing.get("y", 0.5)
    frame_filter = framing_filter(style, focus, profile["ink"], zoom, focus_y)
    effects = state.get("subject", {}) if spoken else {}
    if state.get("native_text") and effects:
        effects = {**effects, "title": ""} if effects["light"] != "off" else {}
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-filter_complex_threads",
        "2",
        "-threads",
        "2",
        "-i",
        str(source),
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(overlays),
    ]
    input_grade = color.normalization(source) if spoken and state.get("color_match", {}).get("strength") else ""
    base_grade = input_grade + "," if input_grade else ""
    filters = [f"[0:v]{base_grade}fps={FPS}:start_time=0,{frame_filter}{colour}{base_mood},format=yuv420p,split[base0][coverframe]"]
    prev = "base0"
    next_input = 2
    if effects:
        frame_for_mask = scale(
            W, H, fill=style == "fill", color="black", focus=focus, zoom=zoom, focus_y=focus_y
        )
        mask_duration = duration if effects["light"] != "off" else min(duration, effects["end"] + 2 / FPS)
        mask = subject.matte(
            source, work / "person.mkv", frame_for_mask, mask_duration, exclude=effects.get("exclude", ())
        )
        cmd += ["-i", str(mask)]
        filters += [
            f"[{next_input}:v]scale={W}:{H}:flags=bicubic,format=gray,gblur=sigma=1.8[mask]",
            "[base0]split[foreground][background]",
        ]
        next_input += 1
        back = "background"
        if effects["title"]:
            art = subject.depth_title(work / "depth.png", effects["title"], profile, assets, effects["y"])
            start = max(0, round(effects["start"] * FPS))
            length = max(1, round(effects["end"] * FPS) - start)
            fade = min(length // 2, round(effects.get("fade", 0) * FPS))
            cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{length / FPS:.9f}", "-i", str(art)]
            opacity = alpha_fades(length, fade, fade)
            filters += [
                f"[{next_input}:v]{opacity}settb=1/{FPS},setpts=N+{start}[depth]",
                f"[{back}][depth]overlay=0:0:enable='between(round(t*{FPS}),{start},{start + length - 1})'[behind]",
            ]
            back = "behind"
            next_input += 1
        light = {"soft": "eq=gamma=1.12:brightness=0.012", "bright": "eq=gamma=1.23:brightness=0.025"}.get(
            effects["light"], "null"
        )
        filters += [
            f"[foreground]{light},format=rgba[lit]",
            "[lit][mask]alphamerge[person]",
            f"[{back}][person]overlay=0:0:eof_action=pass[subjectbase]",
        ]
        prev = "subjectbase"
    if spoken and state.get("motion"):
        filters.append(f"[{prev}]{styles.camera_filter(state['motion'], W, H)}[moving]")
        prev = "moving"
    shots = shot_schedule(scenes, round(duration * FPS))
    partial = [i for i, shot in enumerate(shots, next_input) if shot["mode"] in ("inset", "split")]
    if partial:
        filters.append(
            f"[{prev}]split={1 + len(partial)}[editbase]" + "".join(f"[uncut{i}]" for i in partial)
        )
        prev = "editbase"
    matches = color.analyze(state, shots) if spoken else []
    if matches:
        if (work / "delivery").is_dir():
            (work / "delivery" / "colour-match.json").write_text(json.dumps(matches, indent=2))
    for i, shot in enumerate(shots, next_input):
        match = matches[i - next_input]["filter"] if matches else ""
        # drawn graphics are already in exact brand colours: no camera match or creative LUT on them
        shot_colour = "" if shot.get("graphic") else ("," + match if match else "") + colour
        start, stop = shot["start"], shot["stop"]
        length = stop - start
        if Path(shot["file"]).suffix.lower() in media.STILL:
            cmd += ["-loop", "1", "-framerate", str(FPS)]
        elif shot.get("ss", 0):
            cmd += ["-ss", str(shot["ss"])]
        cmd += ["-threads", "1", "-t", f"{(length + 2) / FPS:.9f}", "-i", shot["file"]]
        filters.append(
            f"[{i}:v]fps={FPS}:start_time=0,tpad=stop_mode=clone:stop=-1,"
            f"trim=end_frame={length},settb=1/{FPS},setpts=N{shot_colour}[src{i}]"
        )
        mode = shot["mode"]
        framing_args = {
            "focus": shot.get("focus_x", 0.5),
            "focus_y": shot.get("focus_y", 0.5),
            "zoom": shot.get("zoom", 1),
        }
        if mode in ("inset", "split"):
            filters.append(
                f"[uncut{i}]trim=start_frame={start}:end_frame={stop},settb=1/{FPS},setpts=N[section{i}]"
            )
        if mode == "split":
            filters += [
                f"[section{i}]{scale(W, H // 2, True)}[bottom{i}]",
                f"[src{i}]{scale(W, H // 2, True, **framing_args)}[top{i}]",
                f"[top{i}][bottom{i}]vstack[layout{i}]",
            ]
        elif mode == "inset":
            w, h = round(W * 890 / 1080 / 2) * 2, round(H * 830 / 1920 / 2) * 2
            filters += [
                f"[src{i}]{scale(w, h, color=profile['ink'])}[small{i}]",
                f"[section{i}][small{i}]overlay=(W-w)/2:{round(H * 435 / 1920)}[layout{i}]",
            ]
        elif mode == "photo":
            w, h = round(W * 916 / 1080 / 2) * 2, round(H * 1136 / 1920 / 2) * 2
            filters += [
                f"[src{i}]split[photo{i}][plate{i}]",
                f"[plate{i}]{scale(W, H, True)},gblur=sigma=30,eq=brightness=-0.16[soft{i}]",
                (
                    f"[photo{i}]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                    f"pad=iw+24:ih+24:12:12:color=white,setsar=1[print{i}]"
                ),
                f"[soft{i}][print{i}]overlay=(W-w)/2:(H-h)/2-{round(H * 75 / 1920)}[layout{i}]",
            ]
        elif mode == "headline-evidence":
            # Keep the entire moving archival insert above the captions, on its own soft moving background.
            w, h = round(W * .93 / 2) * 2, round(H * .45 / 2) * 2
            filters += [
                f"[src{i}]split[plate{i}][insert{i}]",
                f"[plate{i}]{scale(W,H,True,**framing_args)},gblur=sigma=30,eq=brightness=-0.16:saturation=0.76[mat{i}]",
                f"[insert{i}]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[evidence{i}]",
                f"[mat{i}][evidence{i}]overlay=(W-w)/2:({round(H * .33)}-h/2)[layout{i}]",
            ]
        elif mode == "proof-frame":
            filters += [
                f"[src{i}]split[plate{i}][insert{i}]",
                f"[plate{i}]{scale(W,H,True,**framing_args)},gblur=sigma=30,eq=brightness=-0.08:saturation=0.85[mat{i}]",
                f"[insert{i}]scale=944:1120:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                f"pad=iw+12:ih+12:6:6:color=white[proof{i}]",
                f"[mat{i}][proof{i}]overlay=(W-w)/2:(H-h)/2-135[layout{i}]",
            ]
        elif mode == "window":
            side = min(W, H)
            top = min(H - side, round(H * 0.17 / 2) * 2)
            bottom = H - side - top
            filters += [
                f"[src{i}]{scale(W, side, True, **framing_args)},split[window{i}][edges{i}]",
                (
                    f"[edges{i}]pad={W}:{H}:0:{top},fillborders=top={top}:bottom={bottom}:mode=smear,"
                    f"gblur=sigma=30,eq=brightness=-0.12[mat{i}]"
                ),
                f"[mat{i}][window{i}]overlay=0:{top}[layout{i}]",
            ]
        else:
            filters.append(f"[src{i}]{scale(W, H, True, **framing_args)}[layout{i}]")
        opacity = alpha_fades(length, shot["enter"], shot["leave"])
        filters += [
            f"[layout{i}]{opacity}settb=1/{FPS},setpts=N+{start}[shot{i}]",
            (
                f"[{prev}][shot{i}]overlay=0:0:eof_action=repeat:"
                f"enable='between(round(t*{FPS}),{start},{stop - 1})'[v{i}]"
            ),
        ]
        prev = f"v{i}"
    picture_inputs = next_input + len(shots)
    if reveal:
        panels = [dict(panel["shot"], mode="proof-panel", out=panel["shot"]["in"]+reveal["end"]-panel["at"])
                  for panel in reveal["panels"]]
        panel_matches = color.analyze(state, panels)
        grades = {(shot["file"], shot["in"]): row["filter"] for shot, row in zip(panels, panel_matches)}
        if panel_matches and (work / "delivery").is_dir():
            (work / "delivery" / "colour-match.json").write_text(json.dumps(matches + panel_matches, indent=2))
        enable = f"between(n,{round(reveal['panels'][0]['at']*FPS)},{round(reveal['end']*FPS)-1})"
        filters.append(f"[{prev}]gblur=sigma=19:enable='{enable}',eq=brightness=-0.08:enable='{enable}'[panelback]")
        prev = collage.panel_filters(reveal, grades, colour, picture_inputs, "panelback", cmd, filters)
        picture_inputs += len(reveal["panels"])
    matched_sdr = bool(state.get("color_match", {}).get("strength"))
    finish = ("overlay=0:0:format=rgb,scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
              "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
              if matched_sdr else "overlay=0:0:format=auto,format=yuv420p")
    filters += [
        f"[1:v]fps={FPS},format=rgba[layer]",
        (
            f"[{prev}][layer]{finish},"
            f"tpad=stop_mode=clone:stop=2,trim=end_frame={max(1, round(duration * FPS))}[out]"
        ),
    ]
    if music:
        index = picture_inputs
        cmd += ["-stream_loop", "-1"]
        cue = state.get("music_delivery", {})
        offset = cue.get("offset", 0) if cue.get("file") else 0
        if offset:
            cmd += ["-ss", str(offset)]
        cmd += ["-i", str(music)]
        if spoken and state.get("active_score"):
            from .founder_score import mix_filter
            filters.append(mix_filter("[0:a:0]", f"[{index}:a:0]"))
        elif spoken:
            filters.append(
                f"[{index}:a:0]volume=0.1[bed];[0:a:0][bed]amix=inputs=2:duration=first:normalize=0[mix]"
            )
    if spoken and music:
        # a sample-peak ceiling 1.6 dB under full scale keeps the encoded true peak at or below -1 dBTP
        filters.append("[mix]alimiter=limit=0.83:attack=2:release=60:level=false[mixout]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]"]
    if spoken or music:
        audio = "[mixout]" if spoken and music else ("0:a:0" if spoken else f"{index}:a:0")
        cmd += ["-map", audio, "-c:a", "aac", "-b:a", "192k"]
    if matched_sdr:
        cmd += ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0"]
    cmd += [
        "-t",
        f"{duration:.6f}",
        "-c:v",
        "libx264",
        "-threads",
        "4",
        "-preset",
        "veryfast" if draft else "fast",
        "-crf",
        "23" if draft else "19",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output),
    ]
    cmd += ["-map", "[coverframe]", "-frames:v", "1", "-threads", "1", str(work / "cover-frame.png")]
    sh(cmd, cwd=work)


def render(directory, state, mode, draft, scenes, backgrounds, cards, seconds, music):
    profile, assets = brands.selected(directory, state)
    story, spoken = state["story"], mode == "spoken"
    presentation = state.get("presentation", {})
    variation = presentation.get("variation", "classic")
    with tempfile.TemporaryDirectory(prefix=".edit-", dir=directory) as work:
        tmp = Path(work)
        bundle = tmp / "delivery"
        bundle.mkdir()
        if spoken:
            take = state["take"]
            source = take["file"]
            if take.get("identity") and take["identity"] != media.file_identity(source):
                raise ValueError("The take changed. Reattach the recording before rendering.")
            duration = take["probe"]["duration"]
            if variation == headline.NAME:
                rows = headline.phrases(tidy_words(take["words"]))
            else:
                compact = bool(presentation.get("text") or state.get("native_text") or variation == "story-collage")
                rows = word_captions(take["words"], compact=compact)
            caption = story.get("caption") or " ".join(w["w"] for w in take["words"])
        else:
            if (
                not backgrounds
                or not cards
                or not math.isfinite(seconds)
                or round(seconds * FPS) < len(cards)
            ):
                raise ValueError("A Show it edit needs a visual and at least one frame per text card.")
            frame = state.get("framing", {})
            silent_filter = framing_filter(
                frame.get("style", "fit"),
                frame.get("x", 0.5),
                profile["ink"],
                frame.get("zoom", 1),
                frame.get("y", 0.5),
            )
            matches = color.analyze(state, color.background_clips(backgrounds, seconds), backgrounds)
            source = media.silent_base(
                backgrounds, seconds, tmp, matte=profile["ink"], frame_filter=silent_filter,
                source_filters=[row["filter"] for row in matches],
            )
            duration = probe(source)["duration"]
            rows = [
                (i * duration / len(cards), (i + 1) * duration / len(cards), str(c))
                for i, c in enumerate(cards)
            ]
            caption = story.get("silent_caption") or story.get("caption") or "\n".join(cards)
        opening = next((s["text"] for s in scenes if s["type"] == "founder-card"), "")
        cuts = [s for s in scenes if s["type"] == "broll"]
        if cuts and state.get("broll_policy") == "video-first":
            from .founder_motion import moving_scenes
            # a drawn graphic holds its finished picture on purpose; only filmed footage is checked for freezes
            drawn = [c for c in cuts if c.get("graphic")]
            cuts, held = moving_scenes([c for c in cuts if not c.get("graphic")])
            cuts = sorted(cuts + drawn, key=lambda c: c["in"])
            if held:
                (bundle / "motion-review.json").write_text(json.dumps(held, indent=2))
        reveal = None
        if spoken and variation == "story-collage":
            reveal = collage.list_reveal(state["take"]["words"], cuts, duration)
            previous_file, distinct = None, 0
            styled = []
            for shot in cuts:
                if shot["file"] != previous_file:
                    distinct += 1
                previous_file = shot["file"]
                behind_panels = reveal and shot["in"] < reveal["end"] and shot["out"] > reveal["panels"][0]["at"]
                use_frame = distinct % 3 == 2 and shot["mode"] == "full" and not behind_panels
                styled.append(dict(shot, mode="proof-frame") if use_frame else shot)
            cuts = styled
        if spoken and variation == headline.NAME:
            cuts = headline.evidence_shots(cuts)
        split_times = [(c["in"], c["out"]) for c in cuts if c["mode"] == "split"]
        native = state.get("native_text")
        layers = overlay_track(
            tmp,
            profile,
            assets,
            [] if native else rows,
            "" if native else opening,
            duration,
            spoken,
            split_times,
            presentation,
            state["take"]["words"] if spoken else (),
            state.get("opening_hook") if spoken and not state.get("native_opening") else None,
            reveal,
            [(c["in"], c["out"]) for c in cuts if c.get("graphic")],
        )
        video = bundle / "video.mp4"
        composite(source, layers, cuts, music, spoken, duration, profile, draft, video, state, assets, reveal)
        info = probe(str(video))
        if (
            (info["width"], info["height"]) != (W, H)
            or abs(info["duration"] - duration) > 0.15
            or ((spoken or music) and not info["audio_tracks"])
        ):
            raise ValueError("The export failed its picture, duration or audio check.")
        path = story.get("cover_source")
        if path:
            with Image.open(directory / path) as img:
                cover = ImageOps.fit(img.convert("RGBA"), (W, H))
        else:
            with Image.open(tmp / "cover-frame.png") as img:
                cover = img.convert("RGBA")
        if presentation.get("logo", True):
            cover.alpha_composite(brand_mark(profile, assets))
        label(cover, profile, assets, story.get("cover_title") or story["title"], 1060, size=86)
        cover.convert("RGB").save(bundle / "cover.jpg", quality=93)
        if state.get("active_score"):
            score = state["active_score"]
            from .founder_foley import cue_sheet
            (bundle / "sound-cues.csv").write_text(cue_sheet(score))
            (bundle / "music-credits.txt").write_text(score["credit"] + "\n")
            (bundle / "music-plan.json").write_text(json.dumps({k: v for k, v in score.items() if k != "assets"}, ensure_ascii=False, indent=2))
            if score.get("source") == "licensed":
                caption = caption.rstrip() + "\n\n" + score["credit"]
        (bundle / "caption.txt").write_text(caption.rstrip() + "\n")
        (bundle / "captions.srt").write_text(srt(rows))
        if native:
            (bundle / "native-captions.txt").write_text(
                styles.native_timing(native, rows, state.get("subject", {}), timecode,
                                    state.get("opening_hook"), state.get("native_opening", False), presentation.get("variation"))
            )
        if state.get("music_delivery"):
            from .founder_music import cue_text
            (bundle / "music-cue.txt").write_text(cue_text(state["music_delivery"]), encoding="utf-8")
        (bundle / "brand.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n")
        if spoken:
            marks = {0, duration / 2, max(0, duration - 1 / FPS), rows[-1][0]}
            marks.update(t for s in cuts for t in (s["in"], min(s["out"], max(0, duration - 1 / FPS))))
        else:
            marks = {a for a, _, _ in rows}
            marks.update(i * duration / len(backgrounds) for i in range(len(backgrounds)))
            if any(Path(f).suffix.lower() not in media.STILL for f in backgrounds):
                marks.update((duration / 2, max(0, duration - 1 / FPS)))
        times = sorted(marks)
        if len(times) > 9:
            times = [times[round(i * (len(times) - 1) / 8)] for i in range(9)]
        cols = min(3, len(times))
        board = Image.new("RGB", (228 * cols, 414 * ((len(times) + cols - 1) // cols)), profile["ink"])
        draw = ImageDraw.Draw(board)
        small = brands.font(assets, "body", 18, profile.get("body_weight"))
        for i, t in enumerate(times):
            # Sample inside the encoded frame at a transition.
            at = min(max(0, (round(t * FPS) + 0.1) / FPS), max(0, info["duration"] - 1 / FPS))
            tile = media.frame(video, at, 210)
            x, y = 228 * (i % cols) + 9, 414 * (i // cols) + 5
            board.paste(tile, (x, y))
            draw.text((x, y + 378), f"{t:.1f} s", font=small, fill=profile["paper"])
        board.save(bundle / "review.jpg", quality=88)
        root = directory / ("previews" if draft else "exports") / mode
        root.mkdir(parents=True, exist_ok=True)
        index = 1 + max((int(p.name) for p in root.iterdir() if p.is_dir() and p.name.isdigit()), default=0)
        dest = root / f"{index:03d}"
        os.replace(bundle, dest)
        return str(dest / "video.mp4")
