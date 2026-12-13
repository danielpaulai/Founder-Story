"""Repackage selected client kits in a private Claude chat skill that survives new conversations."""

import argparse
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


NAME = "founder-story-editor"
MODULES = (
    "__init__",
    "common",
    "founder",
    "founder_media",
    "founder_pack",
    "founder_refs",
    "founder_music",
    "founder_score",
    "founder_foley",
    "founder_openverse",
    "founder_collage",
    "founder_headline",
    "founder_addons",
    "founder_synthesis",
    "founder_world_charts",
    "founder_opening",
    "founder_brand",
    "founder_portable",
    "founder_project",
    "founder_tools",
    "founder_guides",
    "founder_looks",
    "founder_color",
    "founder_motion",
    "founder_studio",
    "founder_subject",
    "founder_sound",
    "founder_style",
)
STUDIO_FILES = ("graphic.jsx", "remotion-lock.json", "subtitle-export.py")
EFFECT_FILES = ("human-seg.onnx", "LICENSE", "SOURCE.txt", "portrait-matte.swift")
HOUSE_FILES = (
    "brand.json",
    "logo-mark.png",
    "founder-fonts/RethinkSans.ttf",
    "founder-fonts/Inter.ttf",
    "founder-fonts/Manrope.ttf",
    "founder-fonts/Manrope-OFL.txt",
    "founder-fonts/RethinkSans-OFL.txt",
    "founder-fonts/Inter-OFL.txt",
)


EXTRA_ASSETS = ("founder-addons", "founder-luts")


def extra_files(assets):
    return [p.relative_to(assets).as_posix()
            for group in EXTRA_ASSETS for p in sorted((assets / group).rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith(".")]


def main(argv):
    from lib import founder_brand as brands
    from lib.founder_guides import NAMES as guides

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output")
    ap.add_argument(
        "--brand",
        action="append",
        required=True,
        help="include this kit or saved ID; repeat for another client",
    )
    ap.add_argument(
        "--default-brand", default=brands.HOUSE_ID, help="brand ID used for a new unlabelled project"
    )
    args = ap.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    files = ["SKILL.md", "scripts/edit.py", "scripts/brand_edition.py", "scripts/setup_renderer.py", "references/headline-cut.md"]
    files += [f"guides/{name}" for name in guides]
    files += [f"scripts/lib/{m}.py" for m in MODULES]
    files += [f"scripts/assets/brand/{f}" for f in HOUSE_FILES]
    files += [f"scripts/assets/founder-effects/{f}" for f in EFFECT_FILES]
    files += [f"scripts/assets/founder-studio/{f}" for f in STUDIO_FILES]
    files += ["scripts/assets/" + f for f in extra_files(root / "scripts" / "assets")]
    members = {n: (root / n).read_bytes() for n in files}
    selected = {brands.HOUSE_ID}
    for spec in args.brand:
        data = brands.resolve(spec)
        p, _ = brands.unpack(data)
        key = p["id"]
        if key == brands.HOUSE_ID:
            continue
        if key in selected:
            ap.error(f"Choose one kit for {key}.")
        selected.add(key)
        members[f"scripts/assets/clients/{key}.brand.zip"] = data
    if args.default_brand not in selected:
        ap.error("Include the default brand's kit as well.")
    members["scripts/assets/clients/default.json"] = json.dumps(args.default_brand).encode()
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for path, data in sorted(members.items()):
            entry = ZipInfo(NAME + "/" + path)
            entry.external_attr = (0o100755 if path.endswith("/edit.py") else 0o100644) << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    print(brands.atomic(args.output, buffer.getvalue()))
