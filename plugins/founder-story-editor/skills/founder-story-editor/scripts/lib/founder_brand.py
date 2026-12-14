"""Portable per-client brand kits. Each story pins an exact copy of its selected kit."""

import hashlib
import io
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageFont

HOUSE = Path(__file__).resolve().parents[1] / "assets" / "brand"
HOUSE_ID = "purely-personal"
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
ASSETS = {"logo.png", "heading.ttf", "heading-italic.ttf", "body.ttf", "heading-license.txt", "body-license.txt"}
LIMIT = 16 * 1024 * 1024


def library():
    return Path(os.environ.get("FOUNDER_BRAND_LIBRARY", "~/.founder-story-editor/brands")).expanduser()


def included():
    return HOUSE.parent / "clients"


def user_default():
    return library().parent / "default-brand.json"


def default_id():
    """The founder's own choice from setup wins; a packaged edition's default comes next."""
    for config in (user_default(), included() / "default.json"):
        if config.is_file():
            return json.loads(config.read_text())
    return HOUSE_ID


def set_default(spec):
    if str(spec) != HOUSE_ID:
        unpack(resolve(spec))
    target = user_default()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(str(spec)) + "\n")
    return target


def catalog():
    kits = {p.name: p for base in (included(), library()) for p in base.glob("*.brand.zip")}
    return [kits[k] for k in sorted(kits)]


def atomic(path, data):
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = tmp.name
    try:
        Path(name).write_bytes(data)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
    return path


def validate(profile, assets):
    if (
        not isinstance(profile, dict)
        or profile.get("schema") != 1
        or not ID.fullmatch(str(profile.get("id", "")))
    ):
        raise ValueError("Invalid founder brand kit ID or version.")
    for key in ("name", "handle"):
        value = profile.get(key)
        if not isinstance(value, str) or len(value) > 100 or any(c in value for c in "\r\n"):
            raise ValueError(f"Invalid brand {key}.")
    if not profile["name"].strip():
        raise ValueError("Give the brand a name.")
    for key in ("accent", "ink", "paper"):
        if not re.fullmatch(r"#[a-fA-F0-9]{6}", str(profile.get(key, ""))):
            raise ValueError(f"Use a six-digit hex color for {key}.")
    for role in ("heading", "body"):
        weight = profile.get(role + "_weight", 400)
        if type(weight) is not int or not 1 <= weight <= 1000:
            raise ValueError("Font weights must be integers between 1 and 1000.")
    if not isinstance(profile.get("voice", ""), str) or len(profile.get("voice", "")) > 2000:
        raise ValueError("Keep the caption voice notes under 2000 characters.")
    if set(assets) - ASSETS:
        raise ValueError("Unexpected brand asset.")
    for name in ("heading.ttf", "heading-italic.ttf", "body.ttf"):
        if name in assets:
            ImageFont.truetype(io.BytesIO(assets[name]), 24)
    if "logo.png" in assets:
        with Image.open(io.BytesIO(assets["logo.png"])) as im:
            if im.format != "PNG" or max(im.size) > 4096:
                raise ValueError("Expected a logo PNG up to 4096 pixels per side.")
            im.verify()


def pack(profile, assets):
    validate(profile, assets)
    members = {"brand.json": json.dumps(profile, sort_keys=True, ensure_ascii=False).encode(), **assets}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, data in sorted(members.items()):
            if len(data) > LIMIT:
                raise ValueError(f"Brand asset exceeds 16 MB: {name}")
            info = zipfile.ZipInfo(name)
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def unpack(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if (
                "brand.json" not in names
                or len(set(names)) != len(names)
                or set(names) - ASSETS - {"brand.json"}
            ):
                raise ValueError("Expected a founder brand kit containing brand.json and its assets.")
            if any(i.file_size > LIMIT for i in archive.infolist()):
                raise ValueError("The brand kit contains an oversized file.")
            profile = json.loads(archive.read("brand.json"))
            assets = {k: archive.read(k) for k in names if k != "brand.json"}
    except zipfile.BadZipFile as exc:
        raise ValueError("Expected a founder brand kit ZIP.") from exc
    validate(profile, assets)
    return profile, assets


def builtin():
    house = json.loads((HOUSE / "brand.json").read_text())
    fonts = HOUSE / "founder-fonts"
    profile = dict(
        schema=1,
        id=HOUSE_ID,
        name="Purely Personal",
        handle=house["handle"],
        accent=house["red"],
        ink=house["black"],
        paper=house["cream"],
        heading_font=house["heading_font"],
        heading_weight=house["heading_weight"],
        body_font=house["body_font"],
        body_weight=400,
    )
    assets = {"logo.png": (HOUSE / "logo-mark.png").read_bytes()}
    upright = (fonts / "RethinkSans.ttf").read_bytes()
    licence = (fonts / "RethinkSans-OFL.txt").read_bytes()
    for role in ("heading", "body"):
        assets[role + ".ttf"] = upright
        assets[role + "-license.txt"] = licence
    assets["heading-italic.ttf"] = (fonts / "RethinkSans-Italic.ttf").read_bytes()
    return pack(profile, assets)


def resolve(spec):
    if str(spec) == HOUSE_ID:
        return builtin()
    path = Path(spec).expanduser()
    if not path.is_file() and ID.fullmatch(str(spec)):
        path = library() / (str(spec) + ".brand.zip")
        if not path.is_file():
            path = included() / (str(spec) + ".brand.zip")
    if not path.is_file() or path.stat().st_size > 4 * LIMIT:
        raise ValueError(f"Supply a saved brand ID or a founder brand kit ZIP: {spec}")
    data = path.read_bytes()
    unpack(data)
    return data


def attach(directory, state, spec):
    data = resolve(spec)
    return attach_data(directory, state, data)


def attach_data(directory, state, data):
    profile, _ = unpack(data)
    filename = "brands/" + hashlib.sha256(data).hexdigest() + ".brand.zip"
    path = directory / filename
    if not path.exists():
        atomic(path, data)
    state["brand"] = {"id": profile["id"], "name": profile["name"], "file": filename}
    if profile.get("voice"):
        state["brand"]["voice"] = profile["voice"]


def selected(directory, state):
    ref = state["brand"]
    if not re.fullmatch(r"brands/[a-f0-9]{64}\.brand\.zip", ref["file"]):
        raise ValueError("Invalid brand snapshot in project.")
    data = (directory / ref["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != Path(ref["file"]).name.split(".")[0]:
        raise ValueError("The project's saved brand kit changed. Select the kit again with brand-use.")
    return unpack(data)


def make(args):
    if not ID.fullmatch(args.id) or args.id == HOUSE_ID:
        raise ValueError("Choose a lowercase client ID using letters, numbers and hyphens.")
    profile = dict(
        schema=1,
        id=args.id,
        name=args.name,
        handle=args.handle,
        accent=args.accent,
        ink=args.ink,
        paper=args.paper,
        heading_weight=args.heading_weight,
        body_weight=args.body_weight,
        voice=args.voice,
    )
    assets = {}
    if args.logo:
        with Image.open(Path(args.logo).expanduser()) as img:
            img = img.convert("RGBA")
            img.thumbnail((1536, 1536))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            assets["logo.png"] = buf.getvalue()
    for role in ("heading", "body"):
        source = getattr(args, role + "_font")
        if source:
            assets[role + ".ttf"] = Path(source).expanduser().read_bytes()
            profile[role + "_font"] = ImageFont.truetype(io.BytesIO(assets[role + ".ttf"]), 24).getname()[0]
    data = pack(profile, assets)
    dest = library() / (args.id + ".brand.zip")
    if args.output:
        out = atomic(Path(args.output), data)
        try:
            atomic(dest, data)
        except PermissionError:
            pass
        return out
    return atomic(dest, data)


def font(assets, role, size, weight=None):
    source = assets.get(role + ".ttf")
    if source:
        face = ImageFont.truetype(io.BytesIO(source), size)
        try:
            axes = face.get_variation_axes()
            face.set_variation_by_axes(
                [
                    min(a["maximum"], max(a["minimum"], weight or (800 if role == "heading" else 400)))
                    if a["name"] == b"Weight"
                    else a["default"]
                    for a in axes
                ]
            )
        except (OSError, AttributeError):
            pass
        return face
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if role == "heading" else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)
