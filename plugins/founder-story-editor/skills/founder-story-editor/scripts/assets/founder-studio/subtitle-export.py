"""Typeset VideoLingo subtitles and package the faces needed to burn them elsewhere."""

import os
import re
import shutil
import sys
import tempfile
from pathlib import Path


def used_fonts(scripts):
    families = set()
    for script in scripts:
        families.update(re.findall(r"^Style:\s*[^,]+,([^,]+),", script.text, re.MULTILINE))
        for tags in re.findall(r"\{(\\[^{}]+)\}", script.text):
            families.update(re.findall(r"\\fn([^}\\]+)", tags))
    return families


def position_for_social(text):
    # Let VideoLingo wrap at phone-safe width before placing it on the full delivery canvas.
    text = text.replace("PlayResX: 640", "PlayResX: 1080").replace("PlayResY: 1280", "PlayResY: 1920")
    def move(match):
        x, y = map(float, match.groups())
        return f"\\pos({x + 130:g},{y + 20:g})"
    return re.sub(r"\\pos\(([0-9.]+),([0-9.]+)\)", move, text)


def export(root, source, translation, output):
    sys.path.insert(0, str(root / "core" / "utils"))
    import typeset

    with tempfile.TemporaryDirectory(dir=output) as temp:
        staging = Path(temp)
        scripts, summary = typeset.typeset_files(source, translation, str(staging), 640, 1280)
        chain = typeset.filter_chain(scripts)
        source_fonts = root / "fonts"
        font_dir = staging / "fonts"
        font_dir.mkdir()
        for family in sorted(used_fonts(scripts)):
            filename = typeset.FONT_FILES[family]
            shutil.copyfile(source_fonts / filename, font_dir / filename)
        shutil.copytree(source_fonts / "licenses", font_dir / "licenses")
        # A retry may share this folder with the client's other assets.
        # Publish fonts before the layers that refer to them and the filter list last.
        for src in sorted(font_dir.rglob("*")):
            if src.is_file():
                dest = output / src.relative_to(staging)
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.replace(src, dest)
        for script in scripts:
            layer = staging / script.name
            layer.write_text(position_for_social(script.text), encoding="utf-8")
            os.replace(layer, output / script.name)
        filter_file = staging / "ffmpeg-filters.txt"
        filter_file.write_text(chain + "\n", encoding="utf-8")
        os.replace(filter_file, output / filter_file.name)
    print(summary)
    print(f"Use this filter from {output}")
    print(chain)


if __name__ == "__main__":
    root, source, translation, output = sys.argv[1:]
    export(Path(root), source, translation, Path(output))
