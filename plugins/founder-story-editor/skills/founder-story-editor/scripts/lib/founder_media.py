"""Media inventory and a continuous founder edit using Video Studio's renderer."""

import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .common import FPS, VS_HOME, Project
from .founder_tools import ffmpeg, probe, sh

VIDEO = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi"}
STILL = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".tif", ".tiff", ".bmp"}


def asset_files(paths):
    found = []
    for arg in paths:
        path = Path(arg).expanduser().resolve()
        if path.is_dir():
            files = sorted(f for f in path.iterdir() if f.is_file() and f.suffix.lower() in VIDEO | STILL)
        elif path.is_file() and path.suffix.lower() in VIDEO | STILL:
            files = [path]
        else:
            raise ValueError(f"Expected a photo, video or media folder: {path}")
        found.extend(map(str, files))
    return list(dict.fromkeys(found))


def frame(path, second, width, input_filter=""):
    """ffmpeg applies phone rotation and can decode HEIC on supported installations."""
    from io import BytesIO

    is_still = Path(path).suffix.lower() in STILL
    if is_still:
        try:
            with Image.open(path) as src:
                img = ImageOps.exif_transpose(src).convert("RGB")
                height = max(1, round(width * img.height / img.width))
                return img.resize((width, height), Image.Resampling.LANCZOS)
        except OSError:
            pass
    cmd = [
        ffmpeg(),
        "-v",
        "error",
        "-ss",
        f"{math.floor(second * 1000000) / 1000000:.6f}",
        "-i",
        str(path),
        "-frames:v",
        "1",
        "-vf",
        ",".join(part for part in (input_filter, f"scale={width}:-2") if part),
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "pipe:1",
    ]
    if is_still:
        del cmd[3:5]
    data = subprocess.run(cmd, capture_output=True, check=True).stdout
    if not data and second > 0 and not is_still:
        # A container's reported end can extend past its final decodable picture.
        cmd[4] = f"{max(0, second - 2 / FPS):.6f}"
        data = subprocess.run(cmd, capture_output=True, check=True).stdout
    if not data:
        raise ValueError(f"No picture at {second:.2f} seconds in {Path(path).name}.")
    with Image.open(BytesIO(data)) as im:
        return im.convert("RGB")


def contact_sheets(directory, state, moments=()):
    """Expose real, time-labelled pixels to the agent; file names alone cannot confirm a match."""
    root = directory / "review"
    root.mkdir(exist_ok=True)
    records = []
    if state.get("take"):
        records.append((state["take"]["file"], "take"))
    records.extend((path, f"asset {i}") for i, path in enumerate(state["assets"], 1))
    outputs = []
    for page in range(0, len(records), 6):
        group = records[page : page + 6]
        sheet = Image.new("RGB", (880, 172 * len(group)), "#19252e")
        draw = ImageDraw.Draw(sheet)
        for row, (path, label) in enumerate(group):
            y = row * 172
            draw.text((8, y + 2), f"{label}  {Path(path).name}", fill="white")
            still = Path(path).suffix.lower() in STILL
            duration = 0 if still else probe(path)["duration"]
            for i, frac in enumerate([0] if still else [0.04, 0.32, 0.62, 0.9]):
                at = duration * frac
                tile = frame(path, at, 220)
                tile.thumbnail((212, 128))
                sheet.paste(tile, (220 * i + (220 - tile.width) // 2, y + 21 + (128 - tile.height) // 2))
                draw.text((220 * i + 8, y + 152), "Photo" if still else f"{at:.1f}s", fill="white")
        output = root / f"media-{page // 6 + 1:02d}.jpg"
        sheet.save(output, quality=86)
        outputs.append(str(output))
    if moments:
        take = state.get("take")
        if not take or any(not math.isfinite(t) or not 0 <= t < take["probe"]["duration"] for t in moments):
            raise ValueError("Review times must be inside the spoken take.")
        times = sorted(set(round(t, 3) for t in moments))
        for page in range(0, len(times), 12):
            group = times[page : page + 12]
            sheet = Image.new("RGB", (880, 172 * ((len(group) + 3) // 4)), "#19252e")
            draw = ImageDraw.Draw(sheet)
            for i, t in enumerate(group):
                x, y = 220 * (i % 4), 172 * (i // 4)
                im = frame(take["file"], t, 220)
                im.thumbnail((212, 144))
                sheet.paste(im, (x + (220 - im.width) // 2, y))
                draw.text((x + 8, y + 149), f"Take at {t:.2f}s", fill="white")
            output = root / f"cues-{page // 12 + 1:02d}.jpg"
            sheet.save(output, quality=86)
            outputs.append(str(output))
    return outputs


def subtitle_segments(path):
    """Interpolate words inside actual VTT/SRT cues for phrase anchoring."""
    import html

    result = []

    def seconds(stamp):
        values = stamp.replace(",", ".").split(":")
        return sum(float(v) * 60**i for i, v in enumerate(reversed(values)))

    timing = re.compile(r"((?:\d+:)?\d+:\d+[.,]\d+)\s*-->\s*((?:\d+:)?\d+:\d+[.,]\d+)")
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        for i, line in enumerate(lines):
            match = timing.search(line)
            if not match:
                continue
            start, end = map(seconds, match.groups())
            tokens = html.unescape(re.sub(r"<[^>]*>", "", " ".join(lines[i + 1 :]))).split()
            if tokens and end > start:
                step = (end - start) / len(tokens)
                result.append(
                    {
                        "words": [
                            {"w": word, "s": start + j * step, "e": start + (j + 1) * step}
                            for j, word in enumerate(tokens)
                        ]
                    }
                )
            break
    return result


def portable_transcript(path, model):
    try:
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise ValueError(
            "Supply the take’s SRT, VTT or timed JSON with --transcript, or install faster-whisper for local transcription."
        ) from exc
    try:
        transcriber = WhisperModel(model, device="cpu", compute_type="int8")
        pcm = subprocess.run(
            [
                ffmpeg(),
                "-v",
                "error",
                "-i",
                str(path),
                "-map",
                "0:a:0",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-f",
                "s16le",
                "pipe:1",
            ],
            check=True,
            capture_output=True,
        ).stdout
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        segments, _ = transcriber.transcribe(samples, word_timestamps=True, condition_on_previous_text=False)
        return [
            {"words": [{"w": w.word, "s": w.start, "e": w.end} for w in (s.words or [])]} for s in segments
        ]
    except (OSError, RuntimeError) as exc:
        raise ValueError(
            "The transcription model is unavailable. Supply the take’s SRT, VTT or timed JSON, or a local model directory."
        ) from exc


def recorded_take(path, model, transcript=None, *, external_audio=False):
    """Transcribe the recorded audio locally. Imported transcripts use the engine's word timings."""
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Recording not found: {path}")
    info = probe(str(path))
    if not info["audio_tracks"] and not (external_audio and transcript):
        raise ValueError(
            "This recording has no audio track. Use it as a silent background or add a spoken take."
        )
    precision = "word"
    if transcript and Path(transcript).suffix.lower() in {".vtt", ".srt"}:
        segments = subtitle_segments(Path(transcript).expanduser())
        precision = "subtitle"
    elif transcript:
        data = json.loads(Path(transcript).expanduser().read_text())
        segments = data if isinstance(data, list) else [data]
        if segments and isinstance(segments[0], dict) and "w" in segments[0]:
            segments = [{"words": segments}]
        if any(
            not isinstance(segment, dict) or not isinstance(segment.get("words"), list)
            for segment in segments
        ):
            raise ValueError("Expected Video Studio transcript segments or a list of {w, s, e} words.")
    elif not (Path(__file__).parent / "audio.py").exists():
        segments = portable_transcript(path, model)
    else:
        from .audio import transcribe_array, voice_pan
        from .common import load_wav

        with tempfile.TemporaryDirectory() as tmp:
            wav = str(Path(tmp) / "take.wav")
            pan, _ = voice_pan(str(path), 0, "auto")
            sh(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    str(path),
                    "-map",
                    "0:a:0",
                    "-vn",
                    *(["-af", pan] if pan else []),
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    wav,
                ]
            )
            samples, _ = load_wav(wav)
            segments = transcribe_array(samples, model, condition=False)
    words = []
    for segment in segments:
        for w in segment["words"]:
            start, end = float(w["s"]), float(w["e"])
            if not (
                math.isfinite(start)
                and math.isfinite(end)
                and -0.25 <= start <= end <= info["duration"] + 0.25
            ):
                raise ValueError(f"Word time outside the recording: {w}")
            start, end = max(0, start), max(0, end)
            if words and start < words[-1]["s"]:
                raise ValueError("Transcript word times must be in ascending order.")
            if w["w"].strip() and start < info["duration"]:
                words.append({"w": w["w"].strip(), "s": start, "e": min(end, info["duration"])})
    if not words:
        raise ValueError("No spoken words found. Check the audio track or use the silent treatment.")
    return {
        "file": str(path),
        "probe": info,
        "words": words,
        "identity": file_identity(path),
        "timing": precision,
    }


def file_identity(path):
    stat = Path(path).stat()
    return [stat.st_size, stat.st_mtime_ns]


def silent_base(paths, duration, directory, matte="black", frame_filter=None, source_filters=None):
    """Build the silent visual track in sequence. Repeat a short clip to fill its allotted time."""
    paths = [Path(p).expanduser().resolve() for p in paths]
    total_frames = round(duration * FPS)
    if total_frames < len(paths):
        raise ValueError("The silent duration is too short for the number of visuals.")
    clips = []
    for i, path in enumerate(paths):
        n = round((i + 1) * total_frames / len(paths)) - round(i * total_frames / len(paths))
        args = (
            ["-loop", "1", "-framerate", str(FPS)] if path.suffix.lower() in STILL else ["-stream_loop", "-1"]
        )
        correction = source_filters[i] + "," if source_filters and source_filters[i] else ""
        out = directory / f"visual-{i}.mp4"
        sh(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                *args,
                "-i",
                str(path),
                "-map",
                "0:v:0",
                "-an",
                "-frames:v",
                str(n),
                "-vf",
                f"fps={FPS}," + correction + (frame_filter or f"scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color={matte},setsar=1"),
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "17",
                str(out),
            ]
        )
        clips.append(out)
    listing = directory / "visuals.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in clips))
    out = directory / "visual-track.mp4"
    sh(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            str(listing),
            "-c",
            "copy",
            str(out),
        ]
    )
    return str(out)


def write_cover(path, directory, story, source):
    from .render import find_font

    supplied = story.get("cover_source")
    if supplied:
        with Image.open(directory / supplied) as img:
            image = ImageOps.fit(img.convert("RGB"), (1080, 1920))
    else:
        image = ImageOps.fit(frame(source, 0, 1080), (1080, 1920))
    draw = ImageDraw.Draw(image, "RGBA")
    font_file = find_font("DMSans") or find_font() or "DejaVuSans-Bold.ttf"
    try:
        font = ImageFont.truetype(font_file, 86)
    except OSError:
        font = ImageFont.load_default(size=82)
    title = story.get("cover_title") or story["title"]
    lines, line = [], ""
    for word in title.split():
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=font) > 870:
            lines.append(line)
            line = ""
        line = f"{line} {word}".strip()
    if line:
        lines.append(line)
    y = 1630 - 110 * (len(lines) - 1)
    for line in lines:
        width = draw.textlength(line, font=font)
        draw.rectangle((82, y - 10, 125 + width, y + 90), fill=story.get("accent") or "#233B50")
        draw.text((103, y), line, font=font, fill="white", anchor="lt")
        y += 110
    image.save(path, quality=92)


def render(directory, state, mode, draft, scenes, backgrounds, cards, seconds, music):
    """Stage outputs together, then promote a complete bundle. The founder project remains editable."""
    if state.get("brand"):
        from . import founder_portable

        return founder_portable.render(
            directory, state, mode, draft, scenes, backgrounds, cards, seconds, music
        )

    from .combo import render_segment

    # Some Video Studio setups keep the Playwright browser with the engine.
    browsers = Path(VS_HOME) / "pw-browsers"
    if browsers.is_dir() and "PLAYWRIGHT_BROWSERS_PATH" not in os.environ:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            installed = Path(pw.chromium.executable_path)
        revision = next(
            (p.name.split("-", 1)[1] for p in installed.parents if p.name.startswith("chromium-")), None
        )
        if (
            revision
            and not installed.exists()
            and (browsers / f"chromium_headless_shell-{revision}").is_dir()
        ):
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers)
    story = state["story"]
    with tempfile.TemporaryDirectory(prefix=".edit-", dir=directory) as tmp:
        tmp = Path(tmp)
        if mode == "spoken":
            take = state["take"]
            if not take:
                raise ValueError("Add a spoken take before rendering the spoken edit.")
            source, info, words = take["file"], take["probe"], take["words"]
            if take.get("identity") and take["identity"] != file_identity(source):
                raise ValueError(
                    "The recording changed after transcription. Reattach it with founder-story take."
                )
            caption = story.get("caption") or " ".join(w["w"] for w in words)
        else:
            if not cards or not backgrounds:
                raise ValueError("A silent edit needs a photo or video and at least one on-screen line.")
            if not math.isfinite(seconds) or seconds <= 0:
                raise ValueError("Silent edit duration must be positive.")
            if round(seconds * FPS) < len(cards):
                raise ValueError("Allow at least one frame per card.")
            source = silent_base(backgrounds, seconds, tmp)
            info, words = probe(source), []
            scenes = [
                {
                    "type": "founder-card",
                    "text": text,
                    "in": i * info["duration"] / len(cards),
                    "out": (i + 1) * info["duration"] / len(cards),
                    "versions": ["clean"],
                }
                for i, text in enumerate(cards)
            ]
            caption = story.get("silent_caption") or story.get("caption") or "\n".join(cards)
        cfg = {
            "title": story["title"],
            "source": source,
            "probe": info,
            "orientation": "vertical",
            "tail": 0,
            "base_zoom": 1,
            "auto_framing": False,
            "progress_bar": False,
            "grade": "none",
            "caption_style": "minimal",
            "caption_y": 1490,
            "scenes": scenes,
            "versions": ["clean"],
        }
        if story.get("accent"):
            cfg["brand"] = {"red": story["accent"]}
        (tmp / "project.json").write_text(json.dumps(cfg, ensure_ascii=False))
        project = Project(str(tmp))
        frames = max(1, round(info["duration"] * FPS))
        duration = frames / FPS
        edl = {
            "total": duration,
            "pieces": [{"a": 0, "b": duration, "out": 0, "frames": frames, "gap_before": 0}],
        }
        Path(project.p("edl.json")).write_text(json.dumps(edl))
        Path(project.p("words.json")).write_text(json.dumps(words, ensure_ascii=False))
        video, _ = render_segment(str(tmp), "clean", "draft" if draft else "final")
        bundle = tmp / "bundle"
        bundle.mkdir()
        args = ["ffmpeg", "-v", "error", "-y", "-i", video]
        music = str(Path(music).expanduser().resolve()) if music else None
        if mode == "spoken":
            args += ["-i", source]
        if music:
            args += ["-stream_loop", "-1", "-i", music]
        args += ["-map", "0:v:0", "-c:v", "copy"]
        if mode == "spoken" and music:
            args += [
                "-filter_complex",
                "[2:a]volume=0.10[bed];[1:a:0][bed]amix=inputs=2:duration=first:normalize=0[a]",
                "-map",
                "[a]",
            ]
        elif mode == "spoken" or music:
            args += ["-map", "1:a:0"]
        if mode == "spoken" or music:
            args += ["-c:a", "aac", "-b:a", "192k"]
        args += ["-t", f"{duration:.6f}", "-movflags", "+faststart", str(bundle / "video.mp4")]
        sh(args)
        result = probe(str(bundle / "video.mp4"))
        if (
            (result["width"], result["height"]) != (1080, 1920)
            or abs(result["duration"] - duration) > 0.12
            or (mode == "spoken" and not result["audio_tracks"])
        ):
            raise ValueError("Rendered video failed the duration, dimensions or audio check.")
        write_cover(bundle / "cover.jpg", directory, story, source)
        (bundle / "caption.txt").write_text(caption.rstrip() + "\n")
        # Each successful render has its own generation. A failed retry leaves the previous preview available.
        root = directory / ("previews" if draft else "exports") / mode
        root.mkdir(parents=True, exist_ok=True)
        number = max((int(p.name) for p in root.iterdir() if p.is_dir() and p.name.isdigit()), default=0) + 1
        output = root / f"{number:03d}"
        os.replace(bundle, output)
        return str(output / "video.mp4")
