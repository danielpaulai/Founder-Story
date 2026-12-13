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
    missing = [package for check, package in requirements
               if subprocess.run([python, "-c", check], capture_output=True).returncode]
    if missing:
        subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check", *missing], check=True)
    subprocess.run([python, Path(__file__).with_name("edit.py"), "--help"], check=True, stdout=subprocess.DEVNULL)
    print("Renderer ready using " + str(python))


if __name__ == "__main__":
    main()
