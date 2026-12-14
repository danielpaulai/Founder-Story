#!/usr/bin/env python3
"""Standalone founder editor entry point for Claude chat, Cowork and Claude Code."""

import importlib.util
import os
from pathlib import Path
import shutil
import sys


def main():
    # A GitHub install can prepare a user renderer without changing the shell Python.
    if sys.prefix == sys.base_prefix:
        target = Path(os.environ.get("FOUNDER_CLASSROOM_VENV", Path.home() / ".venvs/founder-story-editor"))
        python = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if python.is_file() and (sys.version_info < (3, 10) or not importlib.util.find_spec("PIL")
                                 or not (shutil.which("ffmpeg") or importlib.util.find_spec("imageio_ffmpeg"))
                                 or not (shutil.which("ffprobe") or importlib.util.find_spec("av"))):
            os.execv(str(python), [str(python), __file__, *sys.argv[1:]])
    if sys.argv[1:] == ["doctor"]:
        for name, module, package in (
            ("ffmpeg", "imageio_ffmpeg", "imageio-ffmpeg"),
            ("ffprobe", "av", "av"),
        ):
            fallback = (
                f"Python package {package}"
                if importlib.util.find_spec(module)
                else f"install {name} or the {package} Python package"
            )
            print(f"{name}: {shutil.which(name) or fallback}")
        for module, use in (
            ("PIL", "required for rendering, install Pillow >= 10.1"),
            ("numpy", "optional for automatic mic sync and subject effects"),
            ("onnxruntime", "optional for automatic subject masks and relighting"),
            ("faster_whisper", "optional when matching subtitles are supplied; studio cutcheck re-listens with it"),
            ("cv2", "needed by studio cutcheck to catch script glances: pip install opencv-python-headless"),
        ):
            print(f"{module}: {'available' if importlib.util.find_spec(module) else use}")
        print(
            f"Treg CLI: {shutil.which('treg') or 'optional; a connected Treg tool can also search public references'}"
        )
        from lib.founder_studio import TOOLS, ready
        print("Studio tools:", ", ".join(f"{n} ({'ready' if ready(n) else 'run studio setup'})" for n in TOOLS))
        try:
            from studio.engine import hyperframes
            lane = str(hyperframes())
        except SystemExit:
            lane = "needs Node 22+ and HyperFrames: run setup_renderer.py"
        missing = [m for m in ("numpy", "scipy", "soundfile") if not importlib.util.find_spec(m)]
        print("Studio reel lane:", lane + (f" (missing Python packages: {', '.join(missing)})" if missing else ""))
        return
    try:
        from lib import founder
    except ModuleNotFoundError as exc:
        if exc.name == "PIL":
            sys.exit("Install Pillow >= 10.1 in the execution environment, then rerun the editor.")
        raise
    if sys.argv[1:2] == ["brand-edition"]:
        from brand_edition import main as package_brands

        return package_brands(sys.argv[2:])
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("Additional standalone command: brand-edition OUTPUT --brand KIT [--brand KIT …]")
    founder.main(sys.argv[1:], standalone=True)


if __name__ == "__main__":
    main()
