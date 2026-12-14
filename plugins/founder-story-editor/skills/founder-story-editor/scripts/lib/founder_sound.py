"""Prepare an editable spoken take on one picture, dialogue and subtitle clock."""

import json
import math
import os
import re
import statistics
import subprocess
import tempfile
from pathlib import Path

from . import founder_media as media
from .common import FPS
from .founder_tools import ffmpeg, probe, sh


def mic_offset(camera, mic, limit):
    """Return microphone time minus camera time from independent normalized correlation windows."""
    try:
        import numpy as np
    except ImportError as exc:
        raise ValueError("Install NumPy for waveform sync, or supply a measured --mic-offset.") from exc
    rate = 4000
    if not math.isfinite(limit) or not 0 < limit <= 120:
        raise ValueError("Use a sync search window between 0 and 120 seconds.")

    def signal(path):
        cmd = [
            ffmpeg(),
            "-v",
            "error",
            "-i",
            str(path),
            "-t",
            str(120 + limit),
            "-map",
            "0:a:0",
            "-vn",
            "-af",
            "highpass=f=140,lowpass=f=1700",
            "-ar",
            str(rate),
            "-ac",
            "1",
            "-f",
            "f32le",
            "-",
        ]
        raw = subprocess.run(cmd, check=True, capture_output=True).stdout
        return np.frombuffer(raw, dtype="<f4").astype(float)

    a, b = signal(camera), signal(mic)
    n = min(3 * rate, len(a) // 3, len(b) // 3)
    if n < rate // 2:
        raise ValueError("A longer shared voice or clap is needed for automatic sync.")
    candidates = []
    for start in range(0, len(a) - n + 1, n):
        block = a[start : start + n]
        candidates.append((float(np.mean(block**2)), start))
    matches = []
    for power, start in sorted(candidates, reverse=True)[:12]:
        if power < 1e-8:
            continue
        lo, hi = max(0, start - round(limit * rate)), min(len(b), start + n + round(limit * rate))
        x = b[lo:hi]
        if len(x) < n:
            continue
        template = a[start : start + n] - np.mean(a[start : start + n])
        size = 1 << (len(x) + n - 2).bit_length()
        corr = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(template[::-1], size), size)[n - 1 : len(x)]
        energy = np.concatenate(([0.0], np.cumsum(x * x)))
        scores = np.abs(corr) / np.sqrt(np.maximum((energy[n:] - energy[:-n]) * np.sum(template**2), 1e-16))
        index = int(np.argmax(scores))
        peak = float(scores[index])
        scores[max(0, index - rate // 12) : index + rate // 12 + 1] = 0
        if peak >= 0.24 and peak > float(np.max(scores)) * 1.22:
            matches.append(((lo + index - start) / rate, peak))
    if not matches:
        raise ValueError("Could not match the two recordings confidently. Use a shared clap or --mic-offset.")
    center = statistics.median(m[0] for m in matches)
    agreeing = [m for m in matches if abs(m[0] - center) <= 0.035]
    if len(agreeing) < max(1, math.ceil(len(matches) * 0.75)) or (
        len(agreeing) == 1 and agreeing[0][1] < 0.60
    ):
        raise ValueError(
            "The microphone offset varies or is ambiguous. Check for clock drift or supply an offset."
        )
    return round(statistics.median(m[0] for m in agreeing), 5), round(
        statistics.median(m[1] for m in agreeing), 3
    )


def silence(path, threshold, minimum, duration):
    cmd = [
        ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-i",
        str(path),
        "-map",
        "0:a:0",
        "-vn",
        "-af",
        f"silencedetect=noise={threshold}dB:d={minimum}",
        "-f",
        "null",
        "-",
    ]
    log = subprocess.run(cmd, text=True, capture_output=True, check=True).stderr
    result, start = [], None
    for kind, stamp in re.findall(r"silence_(start|end):\s*([-0-9.]+)", log):
        if kind == "start":
            start = max(0, float(stamp))
        elif start is not None:
            result.append((start, float(stamp)))
            start = None
    if start is not None:
        result.append((start, duration))
    return result


def subtract(spans, gaps):
    for left, right in gaps:
        retained = []
        for a, b in spans:
            if right <= a or left >= b:
                retained.append((a, b))
            else:
                if a < left:
                    retained.append((a, left))
                if right < b:
                    retained.append((right, b))
        spans = retained
    return spans


def prepare(args):
    source = Path(args.source).expanduser().resolve()
    root = Path(args.output).expanduser().resolve()
    if root.exists():
        raise ValueError("Choose a new output folder for the prepared take.")
    info = probe(str(source))
    total = info["duration"]
    mic = Path(args.mic).expanduser().resolve() if args.mic else None
    if not mic and not info["audio_tracks"]:
        raise ValueError("Choose a camera with dialogue or supply a separate microphone track.")
    if not mic and args.mic_offset is not None:
        raise ValueError("--mic-offset requires --mic.")
    offset, score = 0.0, None
    if mic:
        if args.mic_offset is None:
            offset, score = mic_offset(source, mic, args.sync_window)
        else:
            offset = args.mic_offset
        if not math.isfinite(offset):
            raise ValueError("Supply a finite microphone offset.")
    if not (math.isfinite(args.minimum_pause) and args.minimum_pause >= 0.4 and -90 <= args.threshold <= -12):
        raise ValueError("Choose a pause of at least 0.4 seconds and a threshold from -90 to -12 dB.")
    spans = args.keep or [(0.0, total)]
    for a, b in spans:
        if not (math.isfinite(a) and math.isfinite(b) and 0 <= a < b <= total + 0.04):
            raise ValueError("Choose source ranges inside the original take.")
    words = (
        media.recorded_take(source, None, args.transcript, external_audio=bool(mic))["words"]
        if args.transcript
        else []
    )
    selected_frames = sum(min(round(total * FPS), round(b * FPS)) - max(0, round(a * FPS)) for a, b in spans)
    if args.cut_pauses:
        silent = silence(mic or source, args.threshold, args.minimum_pause, total + offset)
        silent = [(a - offset, b - offset) for a, b in silent]
        safe = subtract(silent, [(w["s"] - 0.04, w["e"] + 0.04) for w in words])
        gaps = [(a + 0.16, b - 0.18) for a, b in safe if b - a >= args.minimum_pause]
        spans = subtract(spans, gaps)
    pieces = [(max(0, round(a * FPS)), min(round(total * FPS), round(b * FPS))) for a, b in spans]
    pieces = [(a, b) for a, b in pieces if b > a]
    if not pieces:
        raise ValueError("The selected take has no remaining picture.")
    if mic:
        # Audio-only files need a separate duration probe, since the video probe expects a picture.
        cmd = [
            ffmpeg(),
            "-v",
            "error",
            "-i",
            str(mic),
            "-map",
            "0:a:0",
            "-vn",
            "-ar",
            "1000",
            "-ac",
            "1",
            "-f",
            "u8",
            "-",
        ]
        mic_duration = len(subprocess.run(cmd, check=True, capture_output=True).stdout) / 1000
        if any(a / FPS + offset < -0.035 or b / FPS + offset > mic_duration + 0.07 for a, b in pieces):
            raise ValueError(
                "The microphone does not cover every chosen range. Trim the range or check its offset."
            )
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        temp = Path(temp)
        result = temp / "prepared"
        result.mkdir()
        entries, shifted, cursor = [], [], 0
        for i, (a, b) in enumerate(pieces):
            start, end = a / FPS, b / FPS
            d = end - start
            args_ff = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{start:.8f}", "-i", str(source)]
            if mic:
                args_ff += ["-ss", f"{max(0, start + offset):.8f}", "-i", str(mic)]
            tail = max(0, d - 0.008)
            args_ff += [
                "-map",
                "0:v:0",
                "-map",
                "1:a:0" if mic else "0:a:0",
                "-map_metadata",
                "-1",
                "-t",
                f"{d:.8f}",
                "-vf",
                # Input seeking to a position between camera frames can leave a late first PTS.
                # Give each piece exactly the pictures on its edit clock before concatenating.
                (f"fps={FPS}:start_time=0,tpad=stop_mode=clone:stop=-1,"
                 f"trim=end_frame={b - a},setpts=N/({FPS}*TB),setsar=1"),
                "-af",
                f"aresample=48000,apad,afade=in:d=0.006,afade=out:st={tail:.8f}:d=0.008",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "pcm_s16le",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(temp / f"part-{i}.mkv"),
            ]
            sh(args_ff)
            entries += [f"file 'part-{i}.mkv'", f"duration {d:.9f}"]
            for w in words:
                if w["e"] > start and w["s"] < end:
                    shifted.append(
                        dict(
                            w=w["w"],
                            s=round(cursor / FPS + max(w["s"], start) - start, 4),
                            e=round(cursor / FPS + min(w["e"], end) - start, 4),
                        )
                    )
            cursor += b - a
        (temp / "list.txt").write_text("\n".join(entries) + "\n")
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            str(temp / "list.txt"),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-c:v",
            "copy",
        ]
        if args.clean:
            cmd += [
                "-af",
                # At 48 kHz afftdn has 1,200 samples of lookahead. Pad the tail before filtering
                # and remove the startup delay so speech, picture and word anchors stay aligned.
                "apad=pad_dur=0.05,highpass=f=75,afftdn=nr=9:nf=-42:tn=1,"
                "acompressor=threshold=0.1:ratio=2:attack=12:release=140,loudnorm=I=-14:LRA=9:TP=-1.5,"
                "aresample=48000,atrim=start_sample=1200,asetpts=PTS-STARTPTS,apad",
            ]
        cmd += [
            "-t",
            f"{cursor / FPS:.8f}",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(result / "take.mp4"),
        ]
        sh(cmd)
        checked = probe(str(result / "take.mp4"))
        if not checked["audio_tracks"] or abs(checked["duration"] - cursor / FPS) > 0.10:
            raise ValueError("The prepared picture and dialogue failed the duration check.")
        plan = {
            "fps": FPS,
            "source": source.name,
            "microphone": mic.name if mic else None,
            "mic_offset_seconds": offset,
            "sync_correlation": score,
            "cleaned": args.clean,
            "shortened_pauses": bool(args.cut_pauses and cursor < selected_frames),
            "pause_seconds_removed": max(0, selected_frames - cursor) / FPS,
            "duration": cursor / FPS,
            "source_ranges": [[a / FPS, b / FPS] for a, b in pieces],
        }
        (result / "edit.json").write_text(json.dumps(plan, indent=2) + "\n")
        if words:
            (result / "words.json").write_text(json.dumps({"words": shifted}, ensure_ascii=False) + "\n")
        os.replace(result, root)
    return root / "take.mp4"
