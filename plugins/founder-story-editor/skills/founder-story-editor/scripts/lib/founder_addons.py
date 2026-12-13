"""Find cutaways, stabilize footage and hand off editable captions."""

import importlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageStat

from . import founder_media as media
from . import founder_style as styles
from .founder_tools import ffmpeg, probe


def dependency(name):
    bundled = Path(__file__).resolve().parents[1] / "assets" / "founder-addons" / "python"
    sys.path.insert(0, str(bundled))
    try:
        return importlib.import_module(name)
    finally:
        sys.path.remove(str(bundled))


def scene_intervals(path, threshold, info):
    cmd = [ffmpeg(), "-hide_banner", "-nostats", "-loglevel", "info", "-i", path, "-map", "0:v:0", "-an",
           "-vf", f"setpts=PTS-STARTPTS,scale=256:-2,scdet=threshold={threshold:g}",
           "-progress", "pipe:1", "-f", "null", "-"]
    run = subprocess.run(cmd, capture_output=True, text=True)
    if run.returncode:
        raise ValueError(f"Could not scan {Path(path).name} with the FFmpeg scdet filter: {run.stderr[-450:]}")
    # The audio track can outlast the camera. Measure the video-only scan.
    times = re.findall(r"^out_time_us=(\d+)$", run.stdout, re.M)
    video_end = int(times[-1]) / 1_000_000 if times else info["duration"]
    duration = min(info["duration"], video_end) if video_end > 0 else info["duration"]
    cuts = {float(t) for t in re.findall(r"lavfi\.scd\.time:\s*([0-9.eE+-]+)", run.stderr)}
    bounds = [0.0, *sorted(t for t in cuts if 0 < t < duration), duration]
    return zip(bounds, bounds[1:])


def fingerprint(path, start, end, fps, dhash):
    samples = []
    for fraction in (0.25, 0.75):
        when = max(start, min(start + (end - start) * fraction, end - 1 / max(1., fps)))
        try:
            pic = media.frame(path, when, 160)
        except ValueError:
            pic = media.frame(path, start, 160)
        stats = ImageStat.Stat(pic)
        gray = pic.convert("L").resize((9, 9), Image.Resampling.LANCZOS)
        samples.append((dhash.dhash_int(list(gray.tobytes())), stats.mean, max(stats.stddev)))
    return samples


def same_shot(first, second):
    for (a, rgb_a, contrast_a), (b, rgb_b, contrast_b) in zip(first, second):
        if (min(contrast_a, contrast_b) < 9 or (a ^ b).bit_count() > 5
                or max(abs(x - y) for x, y in zip(rgb_a, rgb_b)) > 12):
            return False
    return True


def find_shots(paths, threshold):
    if not math.isfinite(threshold) or not 0 < threshold <= 100:
        raise ValueError("Choose a scene-change threshold above 0 and at most 100.")
    videos = [p for p in media.asset_files(paths) if Path(p).suffix.lower() in media.VIDEO]
    if not videos:
        raise ValueError("Supply at least one moving video or a folder of clips.")
    dhash = dependency("dhash")
    signatures = []
    shots = []
    for path in videos:
        info = probe(path)
        for start, end in scene_intervals(path, threshold, info):
            signature = fingerprint(path, start, end, info["fps"], dhash)
            match = next((i + 1 for i, other in enumerate(signatures) if same_shot(signature, other)), None)
            shots.append({"id": len(shots) + 1, "source": path, "in": round(start, 6), "out": round(end, 6),
                          "possible_repeat_of": match})
            signatures.append(signature)
    return shots


def target_file(source, output, extension):
    source, output = (Path(p).expanduser().resolve() for p in (source, output))
    if not source.is_file():
        raise ValueError("Choose an existing source file.")
    if source == output or output.suffix.lower() not in extension:
        raise ValueError("Choose a separate output with extension " + " or ".join(sorted(extension)) + ".")
    output.parent.mkdir(exist_ok=True, parents=True)
    return source, output


def stabilize(source, output, strength):
    source, output = target_file(source, output, {".mp4"})
    radius = {"gentle": 16, "strong": 32}[strength]
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        result = Path(temp) / "stabilized.mp4"
        cmd = [ffmpeg(), "-v", "error", "-i", str(source), "-map", "0:v:0", "-map", "0:a?",
               "-vf", f"deshake=rx={radius}:ry={radius}:edge=mirror:search=less",
               "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-fps_mode", "passthrough",
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(result)]
        run = subprocess.run(cmd, capture_output=True, text=True)
        if run.returncode:
            raise ValueError("FFmpeg could not stabilize this clip: " + run.stderr[-450:])
        os.replace(result, output)
    return output


def caption_file(source, output, font="Rethink Sans"):
    source, output = target_file(source, output, {".ass", ".vtt"})
    if source.suffix.lower() != ".srt" or not font.strip() or any(c in font for c in ",\n\r"):
        raise ValueError("Supply the edited SRT and a valid font family.")
    subs = dependency("pysubs2")
    track = subs.load(str(source), encoding="utf-8-sig", format_="srt")
    if not track.events or any(row.end <= row.start for row in track):
        raise ValueError("The SRT needs at least one caption with a positive duration.")
    if output.suffix.lower() == ".ass":
        track.info.update(PlayResX="1080", PlayResY="1920", WrapStyle="0", ScaledBorderAndShadow="yes")
        margin = (1080 - styles.CAPTION_WIDTH) // 2
        track.styles["Default"] = subs.SSAStyle(fontname=font.strip(), fontsize=52, bold=True, outline=3, shadow=0,
                                                alignment=subs.Alignment.BOTTOM_CENTER, marginl=margin, marginr=margin,
                                                marginv=1920 - styles.CAPTION_Y)
        data = track.to_string("ass")
    else:
        data = track.to_string("vtt")
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        temp.write_text(data, encoding="utf-8")
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    return output


def add_parser(sub):
    p = sub.add_parser("shot-finder", help="find shot boundaries and flag visually similar B-roll for review")
    p.add_argument("paths", nargs="+", help="video files or folders")
    p.add_argument("--threshold", type=float, default=10, help="FFmpeg scene-change percentage (default 10)")
    p = sub.add_parser("stabilize", help="write a gently stabilized MP4 with its audio")
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--strength", choices=("gentle", "strong"), default="gentle")
    p = sub.add_parser("caption-file", help="convert the edit's timed SRT to a styled ASS or WebVTT file")
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--font", default="Rethink Sans", help="brand font family for ASS")


def run(args):
    if args.action == "shot-finder":
        print(json.dumps(find_shots(args.paths, args.threshold), indent=2, ensure_ascii=False))
    elif args.action == "stabilize":
        print(stabilize(args.source, args.output, args.strength))
    else:
        print(caption_file(args.source, args.output, args.font))
