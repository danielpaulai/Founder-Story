"""Generate a moving portrait matte from the camera picture and composite type behind it."""

import math
import os
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from . import founder_brand
from .common import FPS
from .founder_tools import ffmpeg

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "founder-effects"
SIZE = 192


def integral_mean(values, radius, np):
    n = 2 * radius + 1
    expanded = np.pad(values, ((radius, radius), (radius, radius)), mode="edge")
    integral = np.pad(expanded, ((1, 0), (1, 0))).cumsum(0, dtype=np.float64).cumsum(1)
    return ((integral[n:, n:] - integral[:-n, n:] - integral[n:, :-n] + integral[:-n, :-n]) / (n * n)).astype(
        np.float32
    )


def refine(alpha, rgb, previous, np):
    # Edge-aware upsampling estimates the local relation between image intensity and alpha.
    # Work in the boundary band; preserve confident foreground and background.
    y = (rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114).astype(np.float32) / 255
    mean_i = integral_mean(y, 3, np)
    mean_a = integral_mean(alpha, 3, np)
    variance = integral_mean(y * y, 3, np) - mean_i * mean_i
    covariance = integral_mean(y * alpha, 3, np) - mean_i * mean_a
    slope = covariance / (np.maximum(variance, 0) + 0.0007)
    guided = integral_mean(slope, 3, np) * y + integral_mean(mean_a - slope * mean_i, 3, np)
    alpha = np.clip(np.where((alpha > 0.01) & (alpha < 0.99), guided, alpha), 0, 1)
    if previous is not None:
        last_y, last_alpha = previous
        delta = np.abs(y - last_y)
        # Stabilize still boundaries. Hands in motion and cut points use the current frame.
        if float(np.mean(delta)) < 0.09:
            weight = (
                0.22 * np.clip(1 - delta / 0.035, 0, 1) * np.clip(1 - np.abs(alpha - last_alpha) / 0.24, 0, 1)
            )
            alpha += weight * (last_alpha - alpha)
    return alpha, (y, alpha)


def background_samples(values):
    """Each sampled color is restricted to a rectangle in the framed camera picture."""
    import re

    result = []
    for color, *bounds in values or ():
        if not isinstance(color, str) or not re.fullmatch(r"#?[0-9a-fA-F]{6}", color) or len(bounds) != 4:
            raise ValueError("Use a six-digit background color followed by left, top, right and bottom.")
        left, top, right, bottom = map(float, bounds)
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("Choose a background sample area inside the frame, from 0 to 1.")
        result.append([color.lstrip("#").lower(), left, top, right, bottom])
    return result


def exclude_background(alpha, rgb, samples, np):
    """Suppress matching upholstery or scenery in a marked area while a person crosses it."""
    height, width = alpha.shape
    for hex_color, left, top, right, bottom in samples:
        x1, x2 = int(left * width), math.ceil(right * width)
        y1, y2 = int(top * height), math.ceil(bottom * height)
        patch = rgb[y1:y2, x1:x2].astype(np.float32)
        reference = np.array(list(bytes.fromhex(hex_color)), dtype=np.float32)
        peak = patch.max(axis=2)
        ref_peak = float(reference.max())
        # For a saturated sample, chromaticity survives changes between light and shade.
        # Neutral samples need a close luminance match to protect similarly gray clothing.
        if ref_peak > 18 and float(np.ptp(reference)) / ref_peak > 0.26:
            chroma = patch / np.maximum(14, peak[:, :, None])
            distance = np.sqrt(np.sum((chroma - reference / ref_peak) ** 2, axis=2))
            strength = np.clip((0.32 - distance) / 0.13, 0, 1)
            # Separate close reddish colors by hue, e.g. warm skin crossing a burgundy chair.
            ref_angle = math.atan2(
                0.866 * (reference[1] - reference[2]), reference[0] - 0.5 * (reference[1] + reference[2])
            )
            u = patch[:, :, 0] - 0.5 * (patch[:, :, 1] + patch[:, :, 2])
            v = 0.866 * (patch[:, :, 1] - patch[:, :, 2])
            cosine = (u * math.cos(ref_angle) + v * math.sin(ref_angle)) / np.maximum(1, np.hypot(u, v))
            strength *= np.clip((cosine - math.cos(0.42)) / (math.cos(0.20) - math.cos(0.42)), 0, 1)
            strength *= np.clip((peak - ref_peak * 0.09) / max(4, ref_peak * 0.1), 0, 1)
        else:
            distance = np.sqrt(np.mean((patch - reference) ** 2, axis=2))
            strength = np.clip((22 - distance) / 14, 0, 1)
        xs = np.minimum(np.arange(x2 - x1) + 0.5, np.arange(x2 - x1, 0, -1) - 0.5)
        ys = np.minimum(np.arange(y2 - y1) + 0.5, np.arange(y2 - y1, 0, -1) - 0.5)
        feather = np.clip(np.minimum(ys[:, None], xs[None, :]) / max(1.0, min(height, width) * 0.012), 0, 1)
        alpha[y1:y2, x1:x2] *= 1 - strength * feather


def native_helper():
    import hashlib
    import platform
    import shutil
    import sys

    if sys.platform != "darwin" or not shutil.which("xcrun"):
        return None
    source = ASSETS / "portrait-matte.swift"
    tag = hashlib.sha256(source.read_bytes() + platform.platform().encode()).hexdigest()[:16]
    cache = Path.home() / "Library/Caches/FounderStoryEditor" / tag
    binary = cache / "portrait-matte"
    if binary.is_file():
        return binary
    try:
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            candidate = Path(tmp) / "portrait-matte"
            subprocess.run(
                ["xcrun", "swiftc", "-O", str(source), "-o", str(candidate)],
                capture_output=True,
                check=True,
                timeout=90,
            )
            os.replace(candidate, binary)
        return binary
    except (OSError, subprocess.SubprocessError):
        return None


def portable_model():
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise ValueError(
            "Install onnxruntime for portable person masks, or use Apple Vision on macOS."
        ) from exc
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    return ort.InferenceSession(
        str(ASSETS / "human-seg.onnx"), sess_options=opts, providers=["CPUExecutionProvider"]
    )


def predict(rgb, model, np):
    small = Image.fromarray(rgb).resize((SIZE, SIZE), Image.Resampling.BILINEAR)
    inp = (np.asarray(small, dtype=np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
    probabilities = model.run(None, {model.get_inputs()[0].name: inp})[0][0, 1]
    soft = np.clip((probabilities - 0.055) / 0.89, 0, 1)
    return Image.fromarray(np.rint(soft * 255).astype(np.uint8))


def portrait_detail(rgb, model, np):
    """Refine the upper silhouette at a second image scale to separate hair from a headrest."""
    height, width = rgb.shape[:2]
    base = (
        np.asarray(
            predict(rgb, model, np).resize((width, height), Image.Resampling.BILINEAR), dtype=np.float32
        )
        / 255
    )
    ys, xs = np.where(base > 0.65)
    if len(ys) < 0.018 * height * width:
        return Image.fromarray(np.rint(base * 255).astype(np.uint8))
    top = int(ys.min())
    body = int(ys.max()) - top + 1
    head_y, head_x = np.where(base[: int(top + 0.12 * body)] > 0.70)
    if len(head_y) < 12:
        return Image.fromarray(np.rint(base * 255).astype(np.uint8))
    # Keep the whole-frame result if the top band contains distinct people.
    columns = np.unique(head_x)
    if max(np.diff(columns), default=0) > max(10, width * 0.08):
        return Image.fromarray(np.rint(base * 255).astype(np.uint8))
    center = float(np.median(head_x))
    side = body * 0.47
    x1, x2 = max(0, int(center - side * 0.53)), min(width, int(center + side * 0.53))
    y1, y2 = max(0, int(top - body * 0.08)), min(height, int(top + side * 0.92))
    if min(x2 - x1, y2 - y1) >= 50:
        fine = predict(rgb[y1:y2, x1:x2], model, np).resize((x2 - x1, y2 - y1), Image.Resampling.BILINEAR)
        fx = np.linspace(0, 1, x2 - x1)
        fy = np.linspace(0, 1, y2 - y1)
        feather = (
            np.clip(np.minimum(fx, 1 - fx) / 0.09, 0, 1)[None, :]
            * np.clip(np.minimum(fy / 0.09, (1 - fy) / 0.24), 0, 1)[:, None]
        )
        region = base[y1:y2, x1:x2]
        region += feather * (np.asarray(fine, dtype=np.float32) / 255 - region)
    return Image.fromarray(np.rint(base * 255).astype(np.uint8))


def vision_prediction(helper, data):
    import struct

    helper.stdin.write(data)
    helper.stdin.flush()
    header = helper.stdout.read(8)
    if len(header) != 8:
        raise ValueError("Apple Vision did not return a subject mask.")
    w, h = struct.unpack("<II", header)
    if not (1 <= w <= 8192 and 1 <= h <= 8192):
        raise ValueError("Apple Vision returned invalid mask dimensions.")
    pix = helper.stdout.read(w * h)
    if len(pix) != w * h:
        raise ValueError("Apple Vision returned an incomplete mask.")
    return Image.frombytes("L", (w, h), pix)


def matte(source, output, framing_filter=None, seconds=None, backend="auto", exclude=()):
    """Build a motion-aware soft matte. Each mask uses the corresponding displayed frame."""
    from contextlib import ExitStack
    from .founder_tools import probe

    try:
        import numpy as np
    except ImportError as exc:
        raise ValueError("Install numpy for subject masking.") from exc
    source, output = Path(source).expanduser().resolve(), Path(output).expanduser().resolve()
    if output.exists():
        raise ValueError("Choose a new matte filename.")
    samples = background_samples(exclude)
    info = probe(str(source))
    duration = info["duration"] if seconds is None else seconds
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("The mask needs a positive duration.")
    binary = native_helper() if backend != "portable" else None
    if backend == "vision" and not binary:
        raise ValueError("Apple Vision requires macOS and the Swift compiler.")
    display_w, display_h = (1080, 1920) if framing_filter else (info["width"], info["height"])
    factor = min(1, 896 / max(display_w, display_h))
    w, h = [max(2, round(value * factor / 2) * 2) for value in (display_w, display_h)]
    filters = [f"fps={FPS}:start_time=0"]
    if framing_filter:
        filters.append(framing_filter)
    filters.append(f"scale={w}:{h}:flags=lanczos,setsar=1,format=rgb24")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp, ExitStack() as stack:
        result = Path(temp) / "matte.mkv"
        dec = [
            ffmpeg(),
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(source),
            "-t",
            str(duration),
            "-an",
            "-vf",
            ",".join(filters),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "pipe:1",
        ]
        enc = [
            ffmpeg(),
            "-nostdin",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-s",
            f"{w}x{h}",
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
            "-an",
        ]
        if not framing_filter:
            enc += ["-vf", f"scale={display_w}:{display_h}:flags=bicubic,setsar=1"]
        enc += ["-c:v", "ffv1", str(result)]
        reader = stack.enter_context(subprocess.Popen(dec, stdout=subprocess.PIPE))
        writer = stack.enter_context(subprocess.Popen(enc, stdin=subprocess.PIPE))
        helper = None
        if binary:
            helper = stack.enter_context(
                subprocess.Popen([str(binary), str(w), str(h)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            )
        model = None
        previous = None
        count = 0
        try:
            while data := reader.stdout.read(w * h * 3):
                if len(data) != w * h * 3:
                    raise ValueError("Incomplete source frame while building the matte.")
                rgb = np.frombuffer(data, np.uint8).reshape(h, w, 3)
                soft = None
                if helper:
                    try:
                        soft = vision_prediction(helper, data)
                    except (OSError, ValueError):
                        if backend == "vision":
                            raise
                        helper.stdin.close()
                        helper = None
                if soft is None:
                    if model is None:
                        model = portable_model()
                    soft = portrait_detail(rgb, model, np)
                alpha = np.asarray(soft.resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) / 255
                alpha, previous = refine(alpha, rgb, previous, np)
                if samples:
                    # Stabilize the segmentation independently of optional shot-specific corrections.
                    alpha = alpha.copy()
                    exclude_background(alpha, rgb, samples, np)
                writer.stdin.write(np.rint(alpha * 255).astype(np.uint8).tobytes())
                count += 1
        finally:
            reader.stdout.close()
            writer.stdin.close()
            if helper:
                helper.stdin.close()
                helper.stdout.close()
        if writer.wait() or reader.wait() or count == 0 or abs(count - round(duration * FPS)) > 2:
            raise ValueError("The matte did not cover the expected source duration.")
        os.replace(result, output)
    return output


def depth_title(output, text, profile, assets, y):
    """Fit one or two lines in the upper frame, with no opaque text backing."""
    from .founder_portable import W, H, wrapped

    canvas = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(canvas)
    for pt in range(168, 29, -4):
        face = founder_brand.font(assets, "heading", pt, profile.get("heading_weight"))
        lines = wrapped(draw, text, face, W - 100)
        if lines.count("\n") < 2:
            break
    draw.multiline_text(
        (W // 2, int(y * H)),
        lines,
        font=face,
        anchor="mm",
        align="center",
        spacing=0,
        fill=profile["paper"],
        stroke_width=2,
        stroke_fill=(12, 12, 14, 105),
    )
    canvas.save(output)
    return output
