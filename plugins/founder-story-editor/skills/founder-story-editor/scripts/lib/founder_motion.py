"""Find sustained held pictures in the selected source ranges, before captions or camera animation."""

import re
import subprocess
from pathlib import Path

from . import founder_media as media
from .founder_tools import ffmpeg


def inspect(scenes):
    rows = []
    for scene in scenes:
        path = scene["file"]
        if Path(path).suffix.lower() in media.STILL:
            rows.append({"source": path, "kind": "supplied image", "at": scene["in"]})
            continue
        length = scene["out"] - scene["in"]
        # Short cutaways have less than 1.2 seconds between their first and last samples.
        # Look for a hold across almost the entire shot, preserving short dramatic pauses.
        rate = 24 if length < 1.5 else 8
        threshold = min(1.2, max(2 / rate, length - 2 / rate))
        cmd = [ffmpeg(), "-hide_banner", "-nostats", "-ss", str(scene.get("ss", 0)), "-i", path,
               "-t", str(length), "-map", "0:v:0", "-an", "-vf",
               f"trim=duration={length},setpts=PTS-STARTPTS,scale=160:-2,fps={rate},freezedetect=n=-50dB:d={threshold:.4f}",
               "-f", "null", "-"]
        log = subprocess.run(cmd, check=True, capture_output=True, text=True).stderr
        holds = []
        for field, stamp in re.findall(r"lavfi\.freezedetect\.freeze_(start|end):\s*([\d.]+)", log):
            if field == "start":
                holds.append([float(stamp), length])
            elif holds:
                holds[-1][1] = min(length, float(stamp))
        rows.append({"source": path, "kind": "video", "at": scene["in"], "held_ranges": holds})
    return rows


def moving_scenes(scenes):
    """Reveal the moving interview under held frames, preserving the original dialogue clock."""
    selected, flagged = [], []
    for scene, report in zip(scenes, inspect(scenes)):
        holds = report.get("held_ranges", ())
        if not holds:
            selected.append(scene)
            continue
        flagged.append(report)
        length = scene["out"] - scene["in"]
        left = 0
        for start, end in [*holds, [length, length]]:
            if start - left >= 0.25:
                part = dict(scene, ss=scene.get("ss", 0) + left,
                            **{"in": scene["in"] + left, "out": scene["in"] + start})
                if left:
                    part["dissolve_in"] = min(0.13, (start - left) / 3)
                if start < length:
                    part["dissolve_out"] = min(0.13, (start - left) / 3)
                if "source_seconds" in part:
                    part["source_seconds"] -= left
                selected.append(part)
            left = end
    return selected, flagged
