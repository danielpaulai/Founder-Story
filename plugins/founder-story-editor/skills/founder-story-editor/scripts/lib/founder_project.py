"""Move one edit and only its selected media and brand between Claude workspaces."""

import copy
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from . import founder_brand as brands
from . import founder_media as media

MEDIA_NAME = re.compile(r"media/[0-9]+-[A-Za-z0-9_. -]+")
COVER_NAME = re.compile(r"cover-source\.(?:jpg|jpeg|png|webp)")


def map_paths(state, convert):
    selected = []

    def use(path):
        dest = convert(path)
        if dest not in selected:
            selected.append(dest)
        return dest

    if state.get("take"):
        state["take"]["file"] = use(state["take"]["file"])
    for cue in state["cues"]:
        if cue.get("file"):
            cue["file"] = use(cue["file"])
    for cue in state.get("music_cues", {}).values():
        if cue.get("file"):
            cue["file"] = convert(cue["file"])
    for treatment in state.get("treatments", {}).values():
        if treatment.get("backgrounds"):
            treatment["backgrounds"] = [use(f) for f in treatment["backgrounds"]]
        assets = treatment.get("score", {}).get("assets", {})
        for name in assets:
            assets[name] = convert(assets[name])
        if treatment.get("music"):
            treatment["music"] = convert(treatment["music"])
    state["assets"] = [p for p in selected if not state.get("take") or p != state["take"]["file"]]


def bundle(directory, original, output):
    state = copy.deepcopy(original)
    if (
        state.get("take")
        and state["take"].get("identity")
        and state["take"]["identity"] != media.file_identity(state["take"]["file"])
    ):
        raise ValueError("The take changed after transcription. Reattach it before bundling.")
    files = {}

    def local(value):
        path = Path(value).expanduser().resolve()
        if path not in files:
            clean = re.sub(r"[^A-Za-z0-9_. -]", "_", path.name)[:125] or "asset"
            files[path] = f"media/{len(files) + 1:03d}-{clean}"
        return files[path]

    map_paths(state, local)
    cover = state["story"].get("cover_source")
    if cover:
        if not COVER_NAME.fullmatch(cover):
            raise ValueError("Invalid project cover path.")
        files[directory / cover] = cover
    if state.get("brand"):
        brands.selected(directory, state)
        files[directory / state["brand"]["file"]] = "brand.zip"
        state["brand"]["file"] = "brand.zip"
    if state.get("look") == "custom":
        from .founder_looks import lut_path, pinned_lut

        pinned_lut(directory, state)
        files[lut_path(directory, state)] = "selected-look.cube"
    output = Path(output).expanduser().resolve()
    if output in files:
        raise ValueError("Choose a project ZIP filename distinct from its source files.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        name = tmp.name
    try:
        with zipfile.ZipFile(name, "w", allowZip64=True) as archive:
            for path, member in files.items():
                archive.write(path, member)
            archive.writestr(
                "founder-story.json",
                json.dumps(state, ensure_ascii=False),
                compress_type=zipfile.ZIP_DEFLATED,
            )
        os.replace(name, output)
    finally:
        Path(name).unlink(missing_ok=True)
    return output


def restore(archive_path, destination, save):
    root = Path(destination).expanduser().resolve()
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise ValueError("Restore into an empty or new project directory.")
    root.parent.mkdir(parents=True, exist_ok=True)
    with (
        zipfile.ZipFile(Path(archive_path).expanduser()) as archive,
        tempfile.TemporaryDirectory(dir=root.parent) as tmp,
    ):
        staged = Path(tmp) / "project"
        staged.mkdir()
        entries = archive.namelist()
        if len(set(entries)) != len(entries) or "founder-story.json" not in entries:
            raise ValueError("Invalid editable founder project archive.")
        if archive.getinfo("founder-story.json").file_size > 32 * 1024 * 1024:
            raise ValueError("The project manifest is too large.")
        state = json.loads(archive.read("founder-story.json"))
        if state.get("schema") != 1:
            raise ValueError("Unsupported editable project version.")

        def extract(name, pattern):
            if not isinstance(name, str) or not pattern.fullmatch(name) or name not in entries:
                raise ValueError("Invalid or missing media in the editable project.")
            out = staged / name
            if not out.exists():
                out.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as src, out.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
            return str(root / name)

        map_paths(state, lambda name: extract(name, MEDIA_NAME))
        if state.get("take"):
            filename = Path(state["take"]["file"]).relative_to(root)
            state["take"]["identity"] = media.file_identity(staged / filename)
        if state["story"].get("cover_source"):
            extract(state["story"]["cover_source"], COVER_NAME)
        if state.get("brand"):
            if (
                state["brand"].get("file") != "brand.zip"
                or archive.getinfo("brand.zip").file_size > 4 * brands.LIMIT
            ):
                raise ValueError("Invalid project brand snapshot.")
            brands.attach_data(staged, state, archive.read("brand.zip"))
        if state.get("look") == "custom":
            from .founder_looks import MAX_CUBE_BYTES, lut_path, pinned_lut

            name = "selected-look.cube"
            if name not in entries or archive.getinfo(name).file_size > MAX_CUBE_BYTES:
                raise ValueError("Invalid custom LUT in the editable project.")
            brands.atomic(lut_path(staged, state), archive.read(name))
            pinned_lut(staged, state)
        save(staged, state)
        os.replace(staged, root)
    return root / "review.md"
