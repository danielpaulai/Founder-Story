"""Generate portable Rec.709 creative LUTs and compare them on one actual source frame."""

import hashlib
import lzma
import math
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import founder_media as media
from .founder_tools import ffmpeg, probe

LIBRARY_LOOKS = {
    "stock-500t": "Stock 500T",
    "rich-slide": "Rich Slide",
    "mono-silver": "Mono Silver",
}

LOOKS = {
    "original": "Original",
    "clean-daylight": "Clean Daylight",
    "warm-film": "Warm Film",
    "cool-contrast": "Cool Contrast",
    **LIBRARY_LOOKS,
}


def clamp(value):
    return min(1.0, max(0.0, value))


def grade(rgb, name):
    red, green, blue = rgb
    y = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    mid = 4 * y * (1 - y)
    shade = (1 - y) ** 2
    # Reduce the cooler split tone over naturally warm skin.
    skin = clamp((red - blue) * 5) * clamp((red - green) * 9)
    if name == "clean-daylight":
        tone = 0.054 * mid
        saturation = 0.97
        cast = (-0.016 * mid, 0.004 * mid, 0.041 * mid)
    elif name == "warm-film":
        tone = 0.036 * shade + 0.033 * mid - 0.034 * y**3
        saturation = 0.91
        cast = (0.045 * mid + 0.015 * shade, 0.005 * mid, -0.035 * mid)
    elif name == "cool-contrast":
        tone = 0.30 * mid * (y - 0.46)
        saturation = 0.91
        intensity = shade * (1 - 0.8 * skin)
        cast = (-0.032 * intensity, 0.012 * intensity, 0.068 * intensity + 0.012 * mid)
    else:
        raise ValueError(f"Unknown look: {name}")
    return tuple(clamp(y + (c - y) * saturation + tone + shift) for c, shift in zip(rgb, cast))


@lru_cache(maxsize=len(LOOKS) - 1)
def cube(name):
    if name not in LOOKS or name == "original":
        raise ValueError("Select a named creative LUT.")
    if name in LIBRARY_LOOKS:
        library = Path(__file__).resolve().parents[1] / "assets" / "founder-luts"
        return lzma.decompress((library / (name + ".cube.xz")).read_bytes())
    size = 33
    lines = [f'TITLE "{LOOKS[name]}"', f"LUT_3D_SIZE {size}", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
    grid = [i / (size - 1) for i in range(size)]
    for b in grid:
        for g in grid:
            for r in grid:
                lines.append("%.6f %.6f %.6f" % grade((r, g, b), name))
    return ("\n".join(lines) + "\n").encode("ascii")


MAX_CUBE_BYTES = 16 * 1024 * 1024


def read_lut(path):
    path = Path(path).expanduser().resolve()
    if path.suffix.lower() != ".cube" or not path.is_file() or path.stat().st_size > MAX_CUBE_BYTES:
        raise ValueError("Choose a 3D .cube file of up to 16 MB.")
    data = path.read_bytes()
    size = None
    samples = 0
    try:
        for raw in data.decode("utf-8-sig").splitlines():
            line = raw.partition("#")[0].strip()
            if not line:
                continue
            fields = line.split()
            tag = fields[0]
            if tag == "TITLE":
                continue
            if tag == "LUT_3D_SIZE" and len(fields) == 2 and size is None:
                size = int(fields[1])
                if not 2 <= size <= 65:
                    raise ValueError("Use a 3D LUT with 2 to 65 grid points per axis.")
            elif tag in {"DOMAIN_MIN", "DOMAIN_MAX", "LUT_3D_INPUT_RANGE"}:
                if len(fields) != (3 if tag == "LUT_3D_INPUT_RANGE" else 4) or not all(
                    math.isfinite(float(x)) for x in fields[1:]
                ):
                    raise ValueError("Invalid 3D LUT input domain.")
            elif len(fields) == 3 and size is not None and all(math.isfinite(float(x)) for x in fields):
                samples += 1
            else:
                raise ValueError("Unsupported or malformed 3D LUT.")
    except (UnicodeError, OverflowError) as exc:
        raise ValueError("Expected a text-format 3D .cube LUT.") from exc
    if not size or samples != size**3:
        raise ValueError("The .cube file has an incomplete 3D lattice.")
    return data


def lut_path(directory, state):
    import re

    digest = state.get("look_digest", "")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Invalid project LUT fingerprint.")
    return directory / "looks" / (digest + ".cube")


def pinned_lut(directory, state):
    name = state.get("look", "original")
    if name != "custom":
        return cube(name) if name != "original" else None
    data = read_lut(lut_path(directory, state))
    if hashlib.sha256(data).hexdigest() != state["look_digest"]:
        raise ValueError("The project LUT has changed. Select the intended .cube again.")
    return data


def choose(directory, state, spec):
    from .founder_brand import atomic

    if spec in LOOKS:
        state["look"] = spec
        state.pop("look_name", None)
        state.pop("look_digest", None)
        return
    data = read_lut(spec)
    selected = dict(look="custom", look_name=Path(spec).stem, look_digest=hashlib.sha256(data).hexdigest())
    atomic(lut_path(directory, selected), data)
    state.update(selected)


def graded_still(im, directory, name):
    """Use the same FFmpeg LUT and interpolation as the final video."""
    if name == "original":
        return im
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "in.png"
        out = Path(work) / "out.png"
        im.save(source)
        subprocess.run(
            [
                ffmpeg(),
                "-v",
                "error",
                "-i",
                str(source),
                "-vf",
                f"lut3d=file={name}.cube:interp=tetrahedral",
                "-frames:v",
                "1",
                str(out),
            ],
            cwd=directory,
            check=True,
            capture_output=True,
        )
        with Image.open(out) as rendered:
            return rendered.convert("RGB")


def comparison(source, output, at, zoom=1, custom=()):
    source, output = Path(source).expanduser().resolve(), Path(output).expanduser().resolve()
    still = source.suffix.lower() in media.STILL
    if not source.is_file() or not math.isfinite(at) or at < 0:
        raise ValueError("Choose an existing source and a nonnegative frame time.")
    if not still and at >= probe(str(source))["duration"]:
        raise ValueError("Choose a frame inside the source video.")
    if not math.isfinite(zoom) or not 1 <= zoom <= 4:
        raise ValueError("Choose a comparison zoom between 1 and 4.")
    output.mkdir(parents=True, exist_ok=True)
    options = list(LOOKS.items())
    if custom:
        if len(custom) > 3:
            raise ValueError("Compare up to three supplied LUTs per sheet.")
        options = [("original", "Original")]
        for n, spec in enumerate(custom, 1):
            key = f"import-{n}"
            (output / (key + ".cube")).write_bytes(read_lut(spec))
            options.append((key, Path(spec).stem))
    frame = media.frame(str(source), at, 1080)
    # Use a large identical crop on each tile so skin and shadows can be compared on a phone.
    tile = (596, 468)
    rows = (len(options) + 1) // 2
    board = Image.new("RGB", (1240, 12 + rows * 550), "#18191b")
    draw = ImageDraw.Draw(board)
    family = Path(__file__).resolve().parents[1] / "assets/brand/founder-fonts/RethinkSans.ttf"
    font = ImageFont.truetype(str(family), 33)
    for i, (name, title) in enumerate(options):
        if not custom and name != "original":
            (output / (name + ".cube")).write_bytes(cube(name))
        graded = graded_still(frame, output, name)
        x, y = 16 + (i % 2) * 612, 12 + (i // 2) * 550
        width = min(graded.width, graded.height * tile[0] / tile[1]) / zoom
        height = width * tile[1] / tile[0]
        left = (graded.width - width) / 2
        top = max(0, min(graded.height - height, graded.height * 0.46 - height / 2))
        crop = graded.resize(tile, Image.Resampling.LANCZOS, box=(left, top, left + width, top + height))
        board.paste(crop, (x, y))
        label = "As filmed" if i == 0 else f"{i}   {title}"
        label_font = font
        while label_font.size > 17 and draw.textlength(label, font=label_font) > tile[0] - 10:
            label_font = ImageFont.truetype(str(family), label_font.size - 1)
        while draw.textlength(label, font=label_font) > tile[0] - 10:
            label = label[:-2] + "…"
        draw.text((x + 5, y + tile[1] + 12), label, font=label_font, fill="#ffffff")
    path = output / "LUT comparison.jpg"
    board.save(path, quality=95, subsampling=0)
    return path
