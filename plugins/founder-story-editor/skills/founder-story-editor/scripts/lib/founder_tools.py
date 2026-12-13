"""Media tools available either as system executables or Python wheels in a chat sandbox."""

import shutil
from functools import lru_cache

from . import common


@lru_cache(maxsize=1)
def ffmpeg():
    binary = shutil.which("ffmpeg")
    if binary:
        return binary
    try:
        from imageio_ffmpeg import get_ffmpeg_exe

        return get_ffmpeg_exe()
    except (ImportError, RuntimeError) as exc:
        raise ValueError("Rendering needs FFmpeg or the imageio-ffmpeg Python package.") from exc


def sh(args, **kw):
    if args[0] == "ffmpeg":
        args = [ffmpeg(), *args[1:]]
    return common.sh(args, **kw)


def probe(path):
    if shutil.which("ffprobe"):
        return common.probe(path)
    try:
        import av
    except ImportError as exc:
        raise ValueError("Reading video metadata needs ffprobe or the av Python package.") from exc
    with av.open(str(path)) as clip:
        if not clip.streams.video:
            raise ValueError("Expected a file containing a video track.")
        stream = clip.streams.video[0]
        width, height = stream.codec_context.width, stream.codec_context.height
        rotation = stream.metadata.get("rotate", 0)
        if abs(round(float(rotation))) % 180 == 90:
            width, height = height, width
        duration = (
            clip.duration / av.time_base
            if clip.duration is not None
            else (float(stream.duration * stream.time_base) if stream.duration is not None else 0)
        )
        if duration <= 0:
            raise ValueError("The recording's duration could not be determined.")
        return dict(
            width=width,
            height=height,
            fps=float(stream.average_rate or 30),
            duration=duration,
            audio_tracks=len(clip.streams.audio),
        )
