"""Build the Claude Plugins upload ZIP from the exact source Claude Code installs."""
import argparse
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "founder-story-editor"
MARKET = ROOT / ".claude-plugin/marketplace.json"
SAFE_PATH = re.compile(r"[A-Za-z0-9_./() ,\-]+")


def build(output):
    catalog = json.loads(MARKET.read_text())
    entry, = [item for item in catalog["plugins"] if item["name"] == NAME]
    plugin = (ROOT / entry["source"]).resolve()
    plugin.relative_to(ROOT / "plugins")
    manifest = json.loads((plugin / ".claude-plugin/plugin.json").read_text())
    if manifest["name"] != NAME or not manifest["version"]:
        raise ValueError("Check the plugin name and version.")
    files = sorted(p for p in plugin.rglob("*")
                   if not ({"__pycache__", ".DS_Store"} & set(p.parts)) and p.suffix != ".pyc" and p.is_file())
    names = [p.relative_to(plugin).as_posix() for p in files]
    if [n for n in names if n.endswith("/plugin.json")] != [".claude-plugin/plugin.json"]:
        raise ValueError("The upload must contain one root plugin manifest.")
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        with zipfile.ZipFile(temp, "w") as archive:
            for name, file in zip(names, files):
                if file.is_symlink() or not SAFE_PATH.fullmatch(name) or name.endswith(".zip") or len(file.relative_to(plugin).parts) > 12:
                    raise ValueError(f"Unsupported plugin entry: {name}")
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = (0o100755 if name.endswith("/edit.py") else 0o100644) << 16
                archive.writestr(entry, file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None:
                raise ValueError("The plugin ZIP failed its CRC check.")
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    return manifest["version"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", nargs="?", type=Path, default=ROOT / "dist/founder-story-editor.zip")
    output = cli.parse_args().output
    print(f"{output} (v{build(output)})")
