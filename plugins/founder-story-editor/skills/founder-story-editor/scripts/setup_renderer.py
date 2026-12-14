"""Prepare the local Python renderer used by the GitHub and classroom installations."""
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path


def main():
    if sys.version_info < (3, 10):
        sys.exit("Run this setup with Python 3.10 or later.")
    target = Path(os.environ.get("FOUNDER_CLASSROOM_VENV", Path.home() / ".venvs/founder-story-editor"))
    python = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        venv.EnvBuilder(with_pip=True).create(target)
    requirements = [("from PIL import __version__; assert tuple(map(int, __version__.split('.')[:2])) >= (10, 1)", "Pillow>=10.1")]
    if not shutil.which("ffmpeg"):
        requirements.append(("from imageio_ffmpeg import get_ffmpeg_exe; get_ffmpeg_exe()", "imageio-ffmpeg"))
    if not shutil.which("ffprobe"):
        requirements.append(("import av", "av"))
    requirements += [("import numpy", "numpy"), ("import scipy", "scipy"), ("import soundfile", "soundfile")]   # studio lane: SFX + mix
    requirements += [("import cv2", "opencv-python-headless"), ("import faster_whisper", "faster-whisper"),   # transcription + cut check
                     ("import onnxruntime", "onnxruntime")]   # subject masks and relighting
    missing = [package for check, package in requirements
               if subprocess.run([python, "-c", check], capture_output=True).returncode]
    if missing:
        subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check", *missing], check=True)
    import platform
    if sys.platform == "darwin" and platform.machine() == "arm64" and subprocess.run([python, "-c", "import mlx_whisper"], capture_output=True).returncode:
        # Apple chip: the speech model runs on the GPU, several times faster. Optional: CPU transcription still works without it.
        if subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check", "mlx-whisper"]).returncode:
            print("note: fast Apple-chip transcription not installed; using the CPU model (slower, same words)")
    subprocess.run([python, Path(__file__).with_name("edit.py"), "--help"], check=True, stdout=subprocess.DEVNULL)
    print("Renderer ready using " + str(python))
    studio_engine()


HYPERFRAMES = "0.8.185"


def studio_engine():
    """the studio reel lane renders with HyperFrames (Node 22+): install it once into ~/.founder-story-editor/engine"""
    home = Path(os.environ.get("FOUNDER_STUDIO_HOME", Path.home() / ".founder-story-editor")).expanduser() / "engine"
    binary = home / "node_modules" / ".bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    if binary.is_file():
        print("Studio lane ready: HyperFrames at " + str(binary))
        return
    node, npm = shutil.which("node"), shutil.which("npm")
    major = 0
    if node:
        out = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")
        major = int(out.split(".")[0]) if out.split(".")[0].isdigit() else 0
    if not node or not npm or major < 22:
        print("Studio lane NOT ready: it needs Node.js 22 or later (found " + (("v" + str(major)) if node else "no Node") + "). "
              "Install Node 22+ from nodejs.org, then run this setup again. Everything else works without it.")
        return
    home.mkdir(parents=True, exist_ok=True)
    if not (home / "package.json").exists():
        (home / "package.json").write_text('{"name": "founder-studio-engine", "private": true}\n')
    env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}
    subprocess.run([npm, "install", "--no-audit", "--no-fund", "hyperframes@" + HYPERFRAMES], cwd=home, env=env, check=True)
    print("Studio lane ready: HyperFrames " + HYPERFRAMES + " at " + str(binary))


if __name__ == "__main__":
    main()
