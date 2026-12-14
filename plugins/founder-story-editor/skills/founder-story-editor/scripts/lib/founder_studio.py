"""One plugin entry point for five pinned upstream tools, kept in a user-owned studio."""

import base64
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen


SOURCES = {
    "openmontage": ("kilingzhang/openmontage", "169124d0fda1029ab95fe682c812751a4eb5a570", "0f16ba6338e970af026ee6f9c3005abdb17852c43c03bdb0182b7971e958f452"),
    "lemo-opuscar": ("lemomo-ai/lemo-opuscar", "439b98af08b04400f8fd8a8dd19cd773c0c96532", "0bd94d95d10eed5b1b124e326b4c130d634351334301a6c4bf4374d953ecd2ba"),
    "earshot": ("Leonxlnx/earshot", "7a7f7c5c70d4a763a1eca4b3666af7c77e313f97", "fcf04fb9689ecf72da906c80f102318bbf57d733e1aa76ea38ac5df7d4db71be"),
    "videolingo": ("Huanshere/VideoLingo", "d2d5a046d97526ae4950294cc5663ad520b22f52", "1160c4287b9fba48cd3d8e033c5a2606489ac7b5b20c6c9c4d6522efa3999287"),
}
REMOTION = "4.0.549"
TOOLS = (*SOURCES, "remotion")
ASSETS = Path(__file__).resolve().parents[1] / "assets" / "founder-studio"


def home():
    return Path(os.environ.get("FOUNDER_STUDIO_HOME", "~/.local/share/founder-story-editor/studio")).expanduser().resolve()


def location(tool):
    rev = REMOTION if tool == "remotion" else SOURCES[tool][1]
    return home() / (tool + "-" + rev)


def python():
    return home() / "python" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_digest(root):
    h = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        h.update(path.relative_to(root).as_posix().encode() + b"\0")
        h.update(bytes.fromhex(digest(path)))
    return h.hexdigest()


def source(tool, offline=False):
    repo, rev, checksum = SOURCES[tool]
    dest = location(tool)
    vendor = Path(__file__).resolve().parents[2] / "vendor"
    if (vendor / "versions.json").is_file():
        record = json.loads((vendor / "versions.json").read_text())["sources"][tool]
        if record["upstream_sha256"] != checksum:
            raise ValueError(f"Unexpected {tool} source revision.")
        marker = dest / ".source-sha256"
        if marker.is_file() and marker.read_text() in {checksum, record["tree_sha256"]}:
            return
        with tempfile.TemporaryDirectory(dir=home()) as work:
            tree = Path(work) / "source"
            shutil.copytree(vendor / tool, tree)
            if tree_digest(tree) != record["tree_sha256"]:
                raise ValueError(f"The bundled {tool} files failed verification.")
            (tree / ".source-sha256").write_text(record["tree_sha256"])
            if dest.exists():
                raise ValueError(f"Another revision exists at {dest}. Choose a fresh studio home.")
            tree.rename(dest)
        return
    embedded_dir = ASSETS / "offline/sources"
    index = embedded_dir / "runtime-sources.json"
    runtime_sum = None
    if index.is_file():
        record = json.loads(index.read_text())[tool]
        if record["upstream_sha256"] != checksum or not re.fullmatch(r"[a-f0-9]{64}", record["sha256"]):
            raise ValueError(f"Unrecognised bundled revision for {tool}.")
        runtime_sum = record["sha256"]
    if (dest / ".source-sha256").is_file() and (dest / ".source-sha256").read_text() in {checksum, runtime_sum}:
        return
    cache = home() / "downloads"
    cache.mkdir(parents=True, exist_ok=True)
    embedded = embedded_dir / (dest.name + ".zip")
    if runtime_sum:
        checksum = runtime_sum
    file = embedded if embedded.is_file() else cache / (dest.name + ".zip")
    with tempfile.TemporaryDirectory(dir=home()) as tmp:
        tmp = Path(tmp)
        if not file.exists() or digest(file) != checksum:
            if offline or file == embedded:
                raise ValueError(f"The bundled {tool} source is missing or has an invalid checksum.")
            url = f"https://codeload.github.com/{repo}/zip/{rev}"
            incoming = tmp / "source.zip"
            if shutil.which("curl"):
                subprocess.run(["curl", "-fsSL", "--retry", "2", "--max-time", "420", "-o", str(incoming), url], check=True)
            else:
                with urlopen(url, timeout=120) as reply, incoming.open("wb") as out:
                    shutil.copyfileobj(reply, out)
            if digest(incoming) != checksum:
                raise ValueError(f"{tool} source did not match its pinned checksum.")
            os.replace(incoming, file)
        tree = tmp / "source"
        tree.mkdir()
        with zipfile.ZipFile(file) as z:
            for info in z.infolist():
                parts = PurePosixPath(info.filename).parts
                if len(parts) < 2:
                    continue
                if PurePosixPath(info.filename).is_absolute() or ".." in parts or "\\" in info.filename or stat.S_ISLNK(info.external_attr >> 16):
                    raise ValueError("Unexpected path in studio source archive.")
                target = tree.joinpath(*parts[1:])
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(info) as inp, target.open("wb") as out:
                        shutil.copyfileobj(inp, out)
                    if info.external_attr >> 16 & 0o111:
                        target.chmod(0o755)
        (tree / ".source-sha256").write_text(checksum)
        tree.rename(dest)


def npm_dependencies(dst, offline):
    npm = shutil.which("npm")
    if not npm:
        raise ValueError("Node.js and npm are required for the studio renderers.")
    lock_path = dst / "package-lock.json"
    original = lock_path.read_bytes()
    vendor = Path(__file__).resolve().parents[2] / "vendor"
    index = vendor / "versions.json"
    records = json.loads(index.read_text()) if index.is_file() else {}
    if records.get("npm_mode") == "source":
        # npm installs platform dependencies normally and installs the included
        # first-party packages from their verified, readable source files.
        lock = json.loads(original)
        packed = {}
        with tempfile.TemporaryDirectory(dir=home()) as work:
            for package in lock["packages"].values():
                integrity = package.get("integrity")
                record = records["npm"].get(integrity)
                if not record:
                    continue
                if integrity not in packed:
                    src = vendor / "npm" / record["path"]
                    if tree_digest(src) != record["tree_sha256"]:
                        raise ValueError(f'The bundled package failed verification: {record["path"]}')
                    result = subprocess.run([npm, "pack", "--json", "--ignore-scripts", "--pack-destination", work, str(src)],
                                            check=True, capture_output=True, text=True, cwd=work)
                    item = json.loads(result.stdout)[0]
                    packed[integrity] = (Path(work) / item["filename"], item["integrity"])
                archive, local_integrity = packed[integrity]
                package.update(resolved=archive.as_uri(), integrity=local_integrity)
            try:
                lock_path.write_text(json.dumps(lock))
                subprocess.run([npm, "ci", "--no-audit", "--no-fund", *(["--offline"] if offline else [])], cwd=dst, check=True)
            finally:
                lock_path.write_bytes(original)
        return
    use_local = (ASSETS / "offline/npm").is_dir()
    if use_local:
        lock = json.loads(original)
        for package in lock["packages"].values():
            integrity = package.get("integrity")
            if integrity:
                _, encoded = integrity.split("-", 1)
                tarball = ASSETS / "offline/npm" / (base64.b64decode(encoded).hex() + ".tgz")
                if tarball.is_file():
                    package["resolved"] = tarball.as_uri()
        lock_path.write_text(json.dumps(lock))
    try:
        subprocess.run([npm, "ci", "--no-audit", "--no-fund", *(["--offline"] if offline else [])], cwd=dst, check=True)
    finally:
        if use_local:
            lock_path.write_bytes(original)


def setup(selected, offline=False):
    from .founder import project_lock

    root = home()
    root.mkdir(parents=True, exist_ok=True)
    with project_lock(root / ".setup.lock"):
        for tool in selected:
            dst = location(tool)
            if tool != "remotion":
                source(tool, offline)
            if ready(tool):
                continue
            if tool in ("earshot", "videolingo"):
                py = python()
                if not py.is_file():
                    subprocess.run([sys.executable, "-m", "venv", str(root / "python")], check=True)
                deps = [str(dst)] if tool == "earshot" else ["uharfbuzz>=0.39,<1", "PyYAML>=6,<7"]
                flags = []
                if offline:
                    flags = ["--no-index", "--find-links", str(ASSETS / "offline/wheels")]
                    if tool == "earshot":
                        deps = ["earshot==1.0.0"]
                subprocess.run([str(py), "-m", "pip", "install", "--disable-pip-version-check", *flags, *deps], check=True)
            elif tool in ("lemo-opuscar", "remotion"):
                dst.mkdir(parents=True, exist_ok=True)
                if tool == "remotion":
                    lock = json.loads((ASSETS / "remotion-lock.json").read_text())
                    (dst / "package.json").write_text(json.dumps({"private": True, "dependencies": lock["packages"][""]["dependencies"]}))
                    shutil.copyfile(ASSETS / "remotion-lock.json", dst / "package-lock.json")
                npm_dependencies(dst, offline)
            (dst / ".studio-ready").write_text(dst.name)
            print(f"{tool}  {dst}", flush=True)


def ready(tool):
    dst = location(tool)
    if not (dst / ".studio-ready").is_file():
        return False
    if tool == "remotion":
        return (dst / "node_modules/@remotion/cli/package.json").is_file()
    if tool == "lemo-opuscar":
        return (dst / "node_modules/playwright-core/package.json").is_file()
    if tool in ("earshot", "videolingo") and not python().is_file():
        return False
    return (dst / ".source-sha256").is_file()


def require(tool):
    if not ready(tool):
        raise ValueError(f"Run studio setup {tool} in this environment first.")
    return location(tool)


def installed_browser():
    """Resolve configured and system Chrome installations for studio renderers."""
    explicit = os.environ.get("FOUNDER_STUDIO_CHROME")
    if explicit:
        return os.path.expanduser(explicit)
    candidates = [os.environ.get(name) for name in ("CHROME_PATH", "PUPPETEER_EXECUTABLE_PATH", "PLAYWRIGHT_CHROME")]
    candidates.extend(["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"])
    if sys.platform == "darwin":
        candidates.extend(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           "~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           "/Applications/Chromium.app/Contents/MacOS/Chromium"])
    if os.name == "nt":
        for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            if os.environ.get(key):
                candidates.append(str(Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe"))
    for candidate in candidates:
        if candidate:
            found = shutil.which(os.path.expanduser(candidate))
            if found:
                return found
    return None


def add_parser(sub):
    p = sub.add_parser("studio", help="reel lane (prep/build/stills/render/mix/all/check) and the OpenMontage, Lemo-Opuscar, Remotion, Earshot, VideoLingo tools")
    actions = p.add_subparsers(dest="studio_action", required=True)
    actions.add_parser("status")
    setup_parser = actions.add_parser("setup", help="get and prepare pinned upstream tools in the studio cache")
    setup_parser.add_argument("tools", nargs="*", metavar="TOOL")
    setup_parser.add_argument("--offline", action="store_true", help="use the source archives and dependencies in a complete studio ZIP")
    plan = actions.add_parser("plan", help="read the original OpenMontage pipeline and its stage instructions")
    plan.add_argument("name", nargs="?", default="documentary-montage")
    plan.add_argument("--list", action="store_true", help="list all installed pipelines")
    cut = actions.add_parser("trim", help="extract moving footage with OpenMontage's video trimmer")
    cut.add_argument("source")
    cut.add_argument("output")
    cut.add_argument("--from", type=float, dest="start", required=True)
    cut.add_argument("--to", type=float, dest="end", required=True)
    style = actions.add_parser("styles", help="list or open a Lemo-Opuscar style brief")
    style.add_argument("name", nargs="?")
    film = actions.add_parser("film", help="render an authored Lemo-Opuscar film directory")
    film.add_argument("directory")
    film.add_argument("output")
    graphic = actions.add_parser("graphic", help="render a Remotion motion card from supplied copy")
    graphic.add_argument("output")
    graphic.add_argument("--text", required=True)
    graphic.add_argument("--project", help="use the project's pinned brand colours")
    effect = actions.add_parser("effect", help="synthesize an Earshot sound effect")
    effect.add_argument("description")
    effect.add_argument("output")
    measure = actions.add_parser("measure", help="check a sound for peaks, clicks, clipping and attack timing with Earshot")
    measure.add_argument("source")
    subs = actions.add_parser("subtitles", help="typeset supplied timed subtitles using VideoLingo")
    subs.add_argument("source")
    subs.add_argument("output")
    subs.add_argument("--translation", help="matching translated SRT for a bilingual export")
    actions.add_parser("language-server", help="run VideoLingo's upstream local translation and dubbing API")
    # the studio reel lane (scripts/studio, HyperFrames): one composition per reel on the brand kit
    for name, text in (("build", "write the reel composition from a studio spec (readcheck gate)"),
                       ("stills", "draft-render once and pull frames at the given times + a contact sheet"),
                       ("render", "render the last build to SPEC.video.mp4 (picture only)"),
                       ("mix", "voice + music + synthesised SFX onto the render, -14 LUFS final"),
                       ("all", "build, render and mix")):
        lane = actions.add_parser(name, help=text)
        lane.add_argument("spec")
        lane.add_argument("times", nargs="*", type=float)
    prep = actions.add_parser("prep", help="cut face video, 48 kHz voice, words, face box, brand and a starter spec for the reel lane")
    prep.add_argument("project")
    prep.add_argument("--out", help="folder for the studio files (default PROJECT/studio)")
    prep.add_argument("--from", type=float, dest="start", default=0.0, help="excerpt start (s)")
    prep.add_argument("--to", type=float, dest="end", help="excerpt end (s)")
    prep.add_argument("--world", choices=("brand-ink", "brand-paper", "brand-red"), help="override the style's world")
    prep.add_argument("--style", default="founder-film", help="editing style preset (edit.py studio edit-styles); default founder-film")
    prep.add_argument("--kit", help="a founder reference kit (e.g. danny): its photos and B-roll are linked into the studio folder")
    ws = actions.add_parser("workspace", help="the hidden work folder for one video (all cuts, projects and renders go here, never next to the founder's video)")
    ws.add_argument("video")
    cp = actions.add_parser("cutplan", help="hear the raw take with the large model, keep the last full take of every line, write --keep ranges + PLAN.md")
    cp.add_argument("video"); cp.add_argument("plan", help="PLAN.json to write (inside the work folder)")
    cv = actions.add_parser("coverage", help="HARD gate: every KEEP line of the plan is in the cut, whole")
    cv.add_argument("plan"); cv.add_argument("cut", help="the prepared take (CUT/take.mp4)")
    dv = actions.add_parser("deliver", help="final gates, then copy ONLY the finished reel into the founder's folder")
    dv.add_argument("spec"); dv.add_argument("film")
    dv.add_argument("--to", required=True, help="the founder's folder (where their raw video is)")
    dv.add_argument("--name", help="file name for the reel (default: '<video name> - Founder Film')")
    dv.add_argument("--clean", action="store_true", help="also delete the work folder (no later revisions from it)")
    es = actions.add_parser("edit-styles", help="list the editing styles (caption look, world, hook, pace, B-roll, music)")
    es.add_argument("name", nargs="?")
    kit = actions.add_parser("kit", help="founder reference kits: real photos, B-roll and a line-by-line shot map")
    kit.add_argument("name", nargs="?", help="kit id (omit to list kits)")
    kit.add_argument("--match", help="founder name to find a kit for (e.g. 'Danny Paul')")
    check = actions.add_parser("check", help="no-overlap and pace gates on a rendered reel")
    check.add_argument("spec")
    check.add_argument("film")
    cut = actions.add_parser("cutcheck", help="HARD gate on the cut: no repeated word/phrase/line and no uncovered script glance (re-listens + watches the head)")
    cut.add_argument("take", help="the prepared take (or the studio face.mp4)")
    cut.add_argument("spec", nargs="?", help="studio spec, after build: glances hidden under full-screen B-roll then pass")


def named_file(directory, name, suffix):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise ValueError("Choose a listed name.")
    file = directory / (name + suffix)
    if not file.is_file():
        raise ValueError(f"Unknown studio item: {name}")
    return file


LANE = ("build", "stills", "render", "mix", "all", "prep", "check", "cutcheck", "kit", "edit-styles",
        "workspace", "cutplan", "coverage", "deliver")
WORK = Path.home() / ".founder-story-editor" / "work"
KITS = Path(__file__).resolve().parents[2] / "kits"


def run_lane(args):
    import subprocess
    import sys
    scripts = str(Path(__file__).resolve().parents[1])
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    action = args.studio_action
    if action == "kit":
        run_kit(args)
        return
    if action == "edit-styles":
        from studio.styles import show
        show(args.name)
        return
    if action == "prep":
        import json as _json
        from studio.words import prep
        from studio.styles import STYLES
        if args.style not in STYLES:
            raise SystemExit(f"--style must be one of {', '.join(STYLES)}")
        st = STYLES[args.style]
        world = args.world or st["world"]
        prep(args.project, args.out, args.start, args.end, world)
        spf = (Path(args.out) if args.out else Path(args.project) / "studio") / "spec.json"
        sp = _json.loads(spf.read_text())
        sp["edit_style"] = args.style; sp["caption_style"] = st["caption_style"]
        sp["captions"] = [[0, sp["dur"], st["caption_style"]]]
        if st["auto_angles"]: sp.setdefault("auto_angles", True)
        spf.write_text(_json.dumps(sp, indent=1))
        print(f"style {args.style}: {st['caption_style']} captions, {world}, hook {st['hook']}; brief: edit.py studio edit-styles {args.style}")
        if args.kit and not (KITS / args.kit / "kit.json").is_file():   # a kit is optional: never stop prep for it
            print(f"WARN no kit {args.kit!r}: continuing with the founder's own photos and clips")
            args.kit = None
        if args.kit:
            src = kit_dir(args.kit)
            out = Path(args.out) if args.out else Path(args.project) / "studio"
            link = out / "kit"
            if not link.exists():
                link.symlink_to(src, target_is_directory=True)
            print(f"kit {args.kit}: {link} (photos/, broll/, KIT.md shot map); use paths like kit/photos/<name>.jpg in the spec")
        return
    if action == "workspace":
        import hashlib
        v = Path(args.video).expanduser().resolve()
        slug = re.sub(r"[^a-z0-9]+", "-", v.stem.lower()).strip("-")[:40] or "video"
        d = WORK / f"{slug}-{hashlib.sha1(str(v).encode()).hexdigest()[:6]}"
        d.mkdir(parents=True, exist_ok=True)
        print(d)
        return
    if action in ("cutplan", "coverage"):
        env = {**os.environ, "PYTHONPATH": scripts}
        argv = ["plan", args.video, args.plan] if action == "cutplan" else ["coverage", args.plan, args.cut]
        code = subprocess.run([sys.executable, "-m", "studio.cutplan", *argv], env=env).returncode
        if code:
            raise SystemExit(code)
        return
    if action == "deliver":
        import json as _json, shutil
        env = {**os.environ, "PYTHONPATH": scripts}
        film = Path(args.film).expanduser().resolve()
        if not film.is_file():
            raise SystemExit(f"no film at {film}: render it first (studio all)")
        _sp = _json.load(open(args.spec))
        _face = Path(_sp["face"]) if os.path.isabs(_sp["face"]) else Path(args.spec).resolve().parent / _sp["face"]
        gates = [subprocess.run([sys.executable, "-m", "studio.checks.cut_check", str(_face), args.spec], env=env).returncode,
                 subprocess.run([sys.executable, "-m", "studio.checks.overlap_check", args.spec, str(film)], env=env).returncode]
        if any(gates):
            raise SystemExit("deliver: a gate FAILED, nothing was copied to the founder's folder. Fix it and deliver again.")
        to = Path(args.to).expanduser().resolve(); to.mkdir(parents=True, exist_ok=True)
        name = (args.name or f"{film.stem} - Founder Film").removesuffix(".mp4")
        dest, n = to / f"{name}.mp4", 2
        while dest.exists():
            dest = to / f"{name} ({n}).mp4"; n += 1
        shutil.copy2(film, dest)
        work = Path(args.spec).resolve().parent
        while work.parent != WORK and work != work.parent:
            work = work.parent
        print(f"delivered: {dest}")
        if args.clean and work.parent == WORK:
            shutil.rmtree(work); print("work folder removed")
        elif work.parent == WORK:
            print(f"work files (hidden, kept for revisions): {work}")
        return
    if action == "cutcheck":
        env = {**os.environ, "PYTHONPATH": scripts}
        code = subprocess.run([sys.executable, "-m", "studio.checks.cut_check", args.take, *([args.spec] if args.spec else [])], env=env).returncode
        if code:
            raise SystemExit(code)
        return
    if action == "check":
        env = {**os.environ, "PYTHONPATH": scripts}
        import json as _json
        _sp = _json.load(open(args.spec))
        _face = Path(_sp["face"]) if os.path.isabs(_sp["face"]) else Path(args.spec).resolve().parent / _sp["face"]
        results = [subprocess.run([sys.executable, "-m", "studio.checks.cut_check", str(_face), args.spec], env=env).returncode,
                   subprocess.run([sys.executable, "-m", "studio.checks.overlap_check", args.spec, args.film], env=env).returncode,
                   subprocess.run([sys.executable, "-m", "studio.checks.pace_check", args.film], env=env).returncode]
        if any(results):
            raise SystemExit(1)
        return
    from studio.engine import main
    code = main([action, args.spec, *[str(t) for t in args.times]])
    if code:
        raise SystemExit(code)


def kit_dir(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name or ""):
        raise SystemExit("kit name: lowercase letters, digits and dashes")
    d = KITS / name
    if not (d / "kit.json").is_file():
        raise SystemExit(f"no kit {name!r}; kits: {', '.join(sorted(p.name for p in KITS.iterdir() if (p / 'kit.json').is_file()))}")
    return d


def run_kit(args):
    import json
    kits = sorted(p for p in KITS.iterdir() if (p / "kit.json").is_file()) if KITS.is_dir() else []
    if args.match:
        q = args.match.lower()
        hit = [p for p in kits if any(m in q or q in m for m in json.load(open(p / "kit.json")).get("match", []))]
        print(hit[0].name if hit else "no kit for this founder")
        return
    if not args.name:
        for p in kits:
            k = json.load(open(p / "kit.json"))
            print(f"{p.name:10} {k['name']}: {len(k.get('photos', {}))} photos, {len(k.get('broll', {}))} clips  ({p})")
        return
    d = kit_dir(args.name); k = json.load(open(d / "kit.json"))
    print(f"{k['name']}  ({d})")
    for group in ("photos", "broll"):
        for key, v in k.get(group, {}).items():
            print(f"  {group}/{Path(v['file']).name:22} {v['what']}  -> {', '.join(v.get('beats', []))}")
    for n in k.get("not_bundled", []):
        print(f"  not bundled: {n}")
    print(f"shot map and style notes: {d / 'KIT.md'}")


def run(args):
    action = args.studio_action
    if action in LANE:
        run_lane(args)
        return
    if action == "setup":
        selected = tuple(dict.fromkeys(args.tools or TOOLS))
        if set(selected) - set(TOOLS):
            raise ValueError("Choose from " + ", ".join(TOOLS))
        setup(selected, args.offline)
        return
    if action == "status":
        for name in TOOLS:
            print(f"{name}  {'ready' if ready(name) else 'setup required'}  {location(name)}")
        return
    tool = {"plan": "openmontage", "trim": "openmontage", "styles": "lemo-opuscar", "film": "lemo-opuscar", "graphic": "remotion",
            "effect": "earshot", "measure": "earshot", "subtitles": "videolingo", "language-server": "videolingo"}[action]
    root = require(tool)
    if action == "measure":
        source = Path(args.source).expanduser().resolve()
        if not source.is_file():
            raise ValueError("Choose an audio file to measure.")
        subprocess.run([str(python()), "-m", "earshot", "sfx", "check", str(source), "--json"], cwd=root, check=True)
        return
    if action == "plan":
        if args.list:
            print("\n".join(sorted(p.stem for p in (root / "pipeline_defs").glob("*.yaml"))))
            return
        print(named_file(root / "pipeline_defs", args.name, ".yaml").read_text())
        print("Stage instructions:", root / "skills/pipelines" / args.name)
        return
    if action == "styles":
        if args.name:
            print(named_file(root / "styles", args.name, "/STYLE.md").read_text())
        else:
            print("\n".join(sorted(f.parent.name for f in (root / "styles").glob("*/STYLE.md") if not f.parent.name.startswith("_"))))
        return
    if action == "language-server":
        if not shutil.which("uv"):
            raise ValueError("VideoLingo's language server needs uv and a configured model in the studio's config.yaml.")
        subprocess.run(["uv", "run", "start.py", "--api"], cwd=root, check=True)
        return
    out = Path(args.output).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if action == "trim":
        import math
        if not (math.isfinite(args.end) and 0 <= args.start < args.end):
            raise ValueError("Choose a finite, positive source interval.")
        src = Path(args.source).expanduser().resolve()
        if out == src:
            raise ValueError("Choose a distinct output file for the cut.")
        payload = {"operation": "cut", "input_path": str(src), "output_path": str(out),
                   "start_seconds": args.start, "end_seconds": args.end, "codec": "libx264"}
        script = ("import json,sys; from tools.video.video_trimmer import VideoTrimmer; "
                  "r=VideoTrimmer().execute(json.load(sys.stdin)); sys.exit(0 if r.success else r.error)")
        subprocess.run([sys.executable, "-c", script], input=json.dumps(payload), text=True, cwd=root, check=True)
        print(out)
        return
    environment = None
    if action == "subtitles":
        from .founder import project_lock
        out.mkdir(exist_ok=True)
        cmd = [str(python()), str(ASSETS / "subtitle-export.py"), str(root), str(Path(args.source).resolve()),
               str(Path(args.translation).resolve()) if args.translation else "", str(out)]
        with project_lock(out / ".studio-subtitles.lock"):
            subprocess.run(cmd, cwd=root, check=True)
        print(out)
        return
    elif action == "effect":
        cmd = [str(python()), "-m", "earshot", "make", args.description, "-o", str(out)]
    elif action == "film":
        browser = os.environ.get("PLAYWRIGHT_CHROME") or installed_browser()
        if browser:
            environment = {**os.environ, "PLAYWRIGHT_CHROME": browser}
        cmd = ["node", "core/render/video.mjs", str(Path(args.directory).resolve()), "--fps", "30",
               "--size", "1080x1920", "--out", str(out)]
    elif action == "graphic":
        from . import founder, founder_brand
        props = {"text": args.text}
        if args.project:
            project = Path(args.project).expanduser().resolve()
            profile, assets = founder_brand.selected(project, founder.load_state(project))
            props.update(ink=profile["ink"], accent=profile["accent"], paper=profile["paper"],
                         weight=profile.get("heading_weight", 700))
            if "heading.ttf" in assets:
                props["font"] = "data:font/ttf;base64," + base64.b64encode(assets["heading.ttf"]).decode()
        with tempfile.TemporaryDirectory(dir=root) as work:
            entry = Path(work) / "graphic.jsx"
            shutil.copyfile(ASSETS / "graphic.jsx", entry)
            props_file = Path(work) / "props.json"
            props_file.write_text(json.dumps(props))
            binary = root / "node_modules/.bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
            cmd = [str(binary), "render", str(entry), "FounderCard", str(out), "--props", str(props_file), "--concurrency", "2"]
            chrome = installed_browser()
            if chrome:
                cmd += ["--browser-executable", chrome]
            subprocess.run(cmd, check=True, cwd=root)
        print(out)
        return
    subprocess.run(cmd, cwd=root, check=True, env=environment)
    print(out)
