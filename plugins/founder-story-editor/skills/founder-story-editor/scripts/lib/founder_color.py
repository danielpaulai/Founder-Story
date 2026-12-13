"""Balance each source against the interview before applying the project's creative LUT."""

import json
import math
import statistics
import subprocess
import tempfile
import shutil
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from . import founder_looks as looks
from . import founder_media as media
from .founder_tools import ffmpeg, probe


def limit(value, radius):
    return min(radius, max(-radius, value))


def quantile(values, fraction):
    ordered = sorted(values)
    return ordered[round((len(ordered) - 1) * fraction)]


def measure(image):
    small = ImageOps.contain(image.convert("RGB"), (144, 144))
    width, height = small.size
    crop = small.crop((width // 18, height // 18, width - width // 18, height - height // 18))
    luma, chroma, neutral = [], [], []
    for pixel in crop.getdata():
        r, g, b = [v / 255 for v in pixel]
        y = 0.2126 * r + 0.7152 * g + 0.0722 * b
        if not 0.035 < y < 0.965:
            continue
        spread = max(r, g, b) - min(r, g, b)
        luma.append(y)
        chroma.append(spread)
        if 0.18 < y < 0.84 and spread < 0.16 and spread / y < 0.34:
            neutral.append((r - y, g - y, b - y))
    if len(luma) < 20:
        return None
    enough = len(neutral) >= max(18, len(luma) * 0.04)
    return {
        "levels": [quantile(luma, q) for q in (0.25, 0.50, 0.75)],
        "neutral": [statistics.median(c) for c in zip(*neutral)] if enough else None,
        "chroma": quantile(chroma, 0.70),
    }


def presentation_crop(image, framing):
    """Match the visible source area of the full, window or split composition."""
    mode = framing.get("mode", framing.get("style", "fit"))
    ratio = {"full": 9 / 16, "fill": 9 / 16, "split": 1080 / 960, "window": 1, "proof-panel": 976 / 300}.get(mode)
    if ratio is None:
        return image
    w, h = image.size
    zoom = framing.get("zoom", 1)
    cw = min(w, h * ratio) / zoom
    ch = cw / ratio
    x = framing.get("focus_x", framing.get("x", .5))
    y = framing.get("focus_y", framing.get("y", .5))
    left = min(max(0, w*x - cw/2), w-cw)
    top = min(max(0, h*y - ch/2), h-ch)
    return image.crop((round(left), round(top), max(round(left)+1, round(left+cw)), max(round(top)+1, round(top+ch))))


@lru_cache(maxsize=256)
def _normalization(path, size, modified):
    binary = shutil.which("ffprobe")
    if not binary or Path(path).suffix.lower() in media.STILL:
        return ""
    run = subprocess.run([binary, "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=color_space,color_transfer,color_primaries", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True)
    stream = json.loads(run.stdout)["streams"][0]
    tags = [stream.get(name) for name in ("color_space", "color_transfer", "color_primaries")]
    sdr = {"bt709", "bt470bg", "bt470m", "smpte170m", "smpte240m", "bt2020", "bt2020nc", "bt2020-10", "bt2020-12",
           "gamma22", "gamma28", "iec61966-2-1"}
    if all(t in sdr for t in tags) and tags != ["bt709"] * 3:
        return "colorspace=all=bt709:range=tv:format=yuv420p"
    return ""


def normalization(source):
    meta = Path(source).stat()
    return _normalization(str(source), meta.st_size, meta.st_mtime_ns)


def finish(state):
    selected = state.get("color_match", {}).get("finish")
    if selected == "cinema-print":
        # Working in limited-range Rec.709 luma keeps the neutral axis and skin hue stable.
        # Map 16/54/128/177/209/235 to 18/49/128/181/208/230 with continuous slopes.
        curve = ("if(lte(val,16),18,if(lt(val,54),18+(val-16)*31/38,"
                 "if(lt(val,128),49+(val-54)*79/74,if(lt(val,177),128+(val-128)*53/49,"
                 "if(lt(val,209),181+(val-177)*27/32,min(230,208+(val-209)*22/26))))))")
        return ("scale=out_color_matrix=bt709:out_range=tv,format=yuv444p,"
                f"lutyuv=y='{curve}':u='128+(val-128)*0.97':v='128+(val-128)*0.97',"
                "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709")
    if selected == "cinematic":
        return "curves=all='0/0.009 0.12/0.103 0.48/0.49 0.74/0.765 0.92/0.915 1/0.978',eq=saturation=0.97"
    return ""


def samples(source, start, span, at=None, framing=None):
    if Path(source).suffix.lower() in media.STILL:
        times = [0]
    elif at is not None:
        times = [at]
    else:
        fractions = (.08, .28, .5, .72, .92) if span >= 1 else (.15, .5, .85)
        times = [start + span * f for f in fractions]
    conversion = normalization(source)
    frames = [presentation_crop(media.frame(source, t, 480, conversion), framing or {}) for t in times]
    stats = [v for im in frames if (v := measure(im))]
    if not stats:
        return None, times[len(times) // 2]
    neutral = [s["neutral"] for s in stats if s["neutral"] is not None]
    return {
        "levels": [statistics.median(c) for c in zip(*(s["levels"] for s in stats))],
        "neutral": [statistics.median(c) for c in zip(*neutral)] if neutral else None,
        "chroma": statistics.median(s["chroma"] for s in stats),
        "sample_times": times,
    }, times[len(times) // 2]


def correction(reference, shot, strength):
    if not reference or not shot or strength <= 0:
        return ""
    # Place tonal anchors at the shot's actual quartiles. Limit shifts and preserve ordering
    # so dark stage lighting and bright exteriors retain their characteristic contrast.
    shifts = [strength * limit((a-b)*.73, bound) for a, b, bound in
              zip(reference["levels"], shot["levels"], (.10, .145, .105))]
    offset = [0.0] * 3
    if reference["neutral"] is not None and shot["neutral"] is not None:
        offset = [strength * limit((a-b)*.82, .044) for a, b in zip(reference["neutral"], shot["neutral"])]
    saturation = 1 + strength * limit((reference["chroma"] - shot["chroma"]) / max(.19, shot["chroma"]) * .48, .24)
    if max(map(abs, shifts + offset + [saturation-1])) < .001:
        return ""
    anchors = []
    for x, change in zip(shot["levels"], shifts):
        if .025 < x < .975 and (not anchors or x - anchors[-1][0] >= .035):
            anchors.append((x, change))
    curves = []
    for channel, cast in zip("rgb", offset):
        points, last_x, last_y = [], 0, 0
        for x, dy in anchors:
            y = min(1 - .40*(1-x), max(last_y + .40*(x-last_x), x + dy + cast * 4*x*(1-x)))
            points.append(f"{x:.5f}/{y:.5f}")
            last_x, last_y = x, y
        curves.append(f"{channel}='0/0 " + " ".join(points) + " 1/1'")
    return "curves=" + ":".join(curves) + f",eq=saturation={saturation:.5f}"


def reference_source(state, backgrounds=()):
    if state.get("take"):
        return state["take"]["file"]
    return backgrounds[0] if backgrounds else None


def analyze(state, clips, backgrounds=()):
    config = state.get("color_match", {})
    strength = float(config.get("strength", 0))
    if not math.isfinite(strength) or not 0 <= strength <= 1:
        raise ValueError("Colour-match strength must be between 0 and 1.")
    if not strength or not clips:
        return []
    source = reference_source(state, backgrounds)
    if source is None:
        raise ValueError("Choose an interview or a first background to anchor the colour.")
    still = Path(source).suffix.lower() in media.STILL
    duration = 0 if still else probe(source)["duration"]
    at = config.get("at")
    if at is not None and (not math.isfinite(at) or (at != 0 if still else not 0 <= at < duration)):
        raise ValueError("Choose a colour reference time within the reference source.")
    framing = state.get("framing", {})
    ref, anchor_time = samples(source, 0, duration, at, framing)
    region = config.get("neutral")
    if region and ref:
        if len(region) != 4 or not (0 <= region[0] < region[2] <= 1 and 0 <= region[1] < region[3] <= 1):
            raise ValueError("The reference neutral patch must be a rectangle inside the source.")
        raw = media.frame(source, anchor_time, 480, normalization(source))
        box = tuple(round(v * (raw.width if i % 2 == 0 else raw.height)) for i, v in enumerate(region))
        if box[0] >= box[2] or box[1] >= box[3]:
            raise ValueError("Select a larger neutral patch.")
        patch = raw.crop(box).convert("RGB")
        from PIL import ImageStat
        rgb = [v / 255 for v in ImageStat.Stat(patch).median]
        y = sum(v * w for v, w in zip(rgb, (.2126, .7152, .0722)))
        ref["neutral"] = [limit(v - y, 0.045) for v in rgb]
    rows = []
    for clip in clips:
        name, start, span = clip["file"], clip.get("ss", 0), clip["out"] - clip["in"]
        if Path(name).suffix.lower() not in media.STILL:
            span = min(span, max(0, probe(name)["duration"] - start))
        if Path(name).resolve() == Path(source).resolve():
            stats, time = ref, anchor_time
        else:
            stats, time = samples(name, start, span, framing=clip if clip.get("mode") else framing)
        balance = correction(ref, stats, strength)
        rows.append({"file": str(name), "at": time, "filter": ",".join(v for v in (normalization(name), balance) if v),
                     "balance": balance, "reference": ref, "sample": stats, "normalization": normalization(name),
                     "layout": clip.get("mode", framing.get("style", "fit")),
                     "reference_at": anchor_time, "measured": bool(ref and stats)})
    return rows


def background_clips(paths, seconds):
    return [{"file": str(path), "in": 0, "out": seconds / len(paths)} for path in paths]


def preview(directory, state, clips, backgrounds=()):
    from .founder_brand import atomic
    source = reference_source(state, backgrounds)
    rows = analyze(state, clips, backgrounds)
    if not source or not rows:
        raise ValueError("Choose footage and enable colour matching to preview it.")
    folder = directory / "review"
    folder.mkdir(exist_ok=True)
    family = Path(__file__).resolve().parents[1] / "assets/brand/founder-fonts/RethinkSans.ttf"
    font = ImageFont.truetype(str(family), 19)
    board = Image.new("RGB", (850, 77 + 164 * len(rows)), "#181a1d")
    draw = ImageDraw.Draw(board)
    for x, label in ((12, "Interview reference"), (293, "LUT only"), (574, "Matched + same LUT")):
        draw.text((x, 13), label, font=font, fill="white")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        temp = Path(temp)
        lut = looks.pinned_lut(directory, state)
        if lut:
            (temp / "look.cube").write_bytes(lut)
        def tile(path, time, match, framing):
            frame = presentation_crop(media.frame(str(path), time, 480, normalization(path)), framing)
            filters = [item for item in (match, "lut3d=file=look.cube:interp=tetrahedral" if lut else "", finish(state)) if item]
            if filters:
                frame.save(temp / "in.png")
                subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", "in.png", "-vf", ",".join(filters),
                                "-frames:v", "1", "out.png"], cwd=temp, capture_output=True, check=True)
                with Image.open(temp / "out.png") as rendered:
                    frame = rendered.convert("RGB")
            return ImageOps.contain(frame, (270, 132))
        anchor = tile(source, rows[0]["reference_at"], "", state.get("framing", {}))
        for i, row in enumerate(rows):
            y = 53 + i * 164
            for x, thumb in zip((12, 293, 574), (anchor, tile(row["file"], row["at"], "", clips[i]),
                                                   tile(row["file"], row["at"], row["balance"], clips[i]))):
                board.paste(thumb, (x + (270 - thumb.width) // 2, y + (132 - thumb.height) // 2))
            draw.text((293, y + 134), Path(row["file"]).stem[:42], font=font, fill="white")
        image_path = temp / "match.jpg"
        board.save(image_path, quality=94)
        atomic(folder / "colour-match.jpg", image_path.read_bytes())
    atomic(folder / "colour-match.json", json.dumps(rows, indent=2).encode())
    return folder / "colour-match.jpg"
