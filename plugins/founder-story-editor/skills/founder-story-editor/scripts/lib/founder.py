"""Founder Story Editor. One editable story folder, from script intake to review and export."""

import argparse
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from contextlib import contextmanager

from . import founder_brand as brands
from . import founder_media as media
from . import founder_pack as pack
from .common import Anchors, norm
from .founder_tools import probe


STATE = "founder-story.json"
# Suggest concrete archive material when the founder actually mentions it.
# The editor adds story-specific requests after reviewing the script and pictures.
STARTERS = [
    (
        r"\b(?:washing machine|laundry room|(?:old,? dark|dark|old|my|our|the) (?:first )?garage)\b",
        "An original photo of that workspace, or a five-second vertical shot showing how you worked there.",
    ),
    (
        r"\b(?:first (?:LinkedIn |Instagram )?post|first landing page|first website)\b",
        "A screenshot or screen recording of the original post or page. Crop it so the important words are readable.",
    ),
    (
        r"\b(?:sold[- ]out (?:room|workshop|event)|(?:room|workshop|event) (?:we filled|sold out)|our own (?:room|workshop))\b",
        "A wide shot from that event with people in the room. A photo or short clip works.",
    ),
    (
        r"\b(?:my|our|the) first (?:sale|order|customer|client)\b",
        "A photo or redacted record from that first customer or order.",
    ),
    (
        r"\b(?:my|our|the) (?:first )?prototype\b",
        "A photo or short demonstration of that version of the product.",
    ),
    (
        r"\b(?:I cleaned|cleaning floors|washed dishes)\b",
        "A photo from that job, or a short clip of your hands demonstrating the work.",
    ),
]


def atomic_text(path, text):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as tmp:
        name = tmp.name
        try:
            tmp.write(text)
        except BaseException:
            os.unlink(name)
            raise
    os.replace(name, path)


@contextmanager
def project_lock(path):
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            if not lock.tell():
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        # Both operating systems release the lock when the handle closes.
        yield


def load_state(directory):
    path = directory / STATE
    if not path.is_file():
        raise ValueError(f"No founder story in {directory}. Start with founder-story init.")
    state = json.loads(path.read_text())
    if state.get("schema") != 1:
        raise ValueError("This founder project uses an unsupported format.")
    return state


def save(directory, state):
    atomic_text(directory / STATE, json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    atomic_text(directory / "review.md", report(state))


def cue_time(cue, take):
    if not take:
        return None
    if cue.get("at") is not None:
        return cue["at"]
    try:
        return Anchors(take["words"])({"phrase": cue["line"], "nth": cue.get("nth", 1)})
    except KeyError:
        return None


def new_cue(state, line, ask, duration=3, at=None, nth=1):
    number = max((x["id"] for x in state["cues"]), default=0) + 1
    cue = dict(id=number, line=line, ask=ask, duration=duration, at=at, nth=nth, status="requested")
    state["cues"].append(cue)
    return cue


def suggest(state, text):
    for pattern, request in STARTERS:
        match = re.search(pattern, text, re.I)
        if match and not any(re.search(pattern, c["line"], re.I) for c in state["cues"]):
            new_cue(state, match[0], request)


def take_text(take):
    return " ".join(w["w"] for w in take["words"])


def add_take(state, take):
    previous = state.get("take")
    if previous and (previous.get("words") != take.get("words") or
                     (previous["file"], previous.get("identity")) != (take["file"], take.get("identity"))):
        treatment = state.get("treatments", {}).get("spoken", {})
        if treatment.pop("score", None):
            treatment.pop("music", None)
    if state.get("take") and (state["take"]["file"], state["take"].get("identity")) != (
        take["file"],
        take.get("identity"),
    ):
        # A manual time belongs to that recording, even when the replacement has the same file name.
        for cue in state["cues"]:
            cue["at"] = None
        state.pop("motion", None)
        state.pop("subject", None)
        for key in ("at", "neutral"):
            state.get("color_match", {}).pop(key, None)
    state["take"] = take
    text = take_text(take)
    if state["origin"] == "recording":
        state["story"]["spoken"] = text
    suggest(state, text)


def candidates(cue, assets):
    words = {norm(t) for t in (cue["line"] + " " + cue["ask"]).split()}
    words -= {
        "that",
        "from",
        "your",
        "with",
        "there",
        "the",
        "first",
        "original",
        "shot",
        "photo",
        "video",
        "screenshot",
        "recording",
        "short",
        "file",
    }
    ranked = []
    for path in assets:
        tokens = set(re.findall(r"[^\W_]+", Path(path).stem.lower()))
        score = len({t for t in tokens & words if len(t) > 2})
        if score:
            ranked.append((Path(path).suffix.lower() in media.VIDEO, score, path))
    return [p for _, _, p in sorted(ranked, key=lambda item: (-item[0], -item[1]))[:3]]


def report(state):
    story, take = state["story"], state.get("take")
    workshop = story.get("workshop")
    title = "## Say it · lines to keep" if workshop is not None else "## Spoken script"
    lines = [f"# {story['title']}", ""]
    if state.get("brand"):
        lines += [f"Brand · {state['brand']['name']}", ""]
        if state["brand"].get("voice"):
            lines += ["Caption voice", "", state["brand"]["voice"], ""]
    if state.get("look"):
        from .founder_looks import LOOKS
        lines += [f"Color · {LOOKS.get(state['look'], state.get('look_name', 'Imported LUT'))}", ""]
    if state.get("color_match", {}).get("strength"):
        lines += [f"Shot matching · {state['color_match']['strength']:.0%}", ""]
    if state.get("framing"):
        lines += [f"Framing · {state['framing']['style']}", ""]
    if state.get("opening_hook"):
        hook = state["opening_hook"]
        lines += [f"Foreground opening · {hook['text']} (0–{hook['seconds']:g}s)", ""]
    if state.get("subject"):
        fx = state["subject"]
        lines += [f"Subject light · {fx['light']}", ""]
        if fx["title"]:
            lines += [f"Behind the subject · {fx['title']} ({fx['start']:.2f}–{fx['end']:.2f}s)", ""]
    if take and take.get("timing") == "subtitle":
        lines += [
            "Timing follows the supplied subtitles. Word positions within each subtitle are estimated.",
            "",
        ]
    lines += ["## Recorded take" if take else title, ""]
    if take:
        lines.append(take["file"])
        for i in range(0, len(take["words"]), 14):
            group = take["words"][i : i + 14]
            lines.append(f"- {group[0]['s']:.2f}s  {' '.join(w['w'] for w in group)}")
        if state["origin"] != "recording":
            lines += ["", title if workshop is not None else "## Planned script", "", story["spoken"]]
    else:
        lines.append(story["spoken"])
    if workshop is not None:
        for key, heading in (
            ("hooks", "Choose one opening"),
            ("points", "Talking points"),
            ("setup", "How to film it"),
            ("opening", "First second on screen"),
            ("spoken_music", "Sound for Say it"),
            ("photos", "Photos for Show it"),
            ("silent_music", "Sound for Show it"),
            ("ending", "Chosen ending"),
            ("pick", "Recommended version"),
        ):
            if workshop.get(key):
                lines += ["", f"## {heading}", "", workshop[key]]
        if take:
            if take["probe"]["duration"] > 45:
                lines += [
                    "",
                    f"The recorded take runs {take['probe']['duration']:.1f} seconds. The workshop Say it target is 45 seconds.",
                ]
            for line in (workshop.get("keep"), story.get("cta")):
                if line and cue_time({"line": line}, take) is None:
                    lines += ["", f"Check this line against the recording for a possible pickup: “{line}”"]
    lines += ["", "## B-roll requests", ""]
    if not state["cues"]:
        lines.append(
            "Review the story and footage. Add a request at a concrete object, place or result if a cutaway helps."
        )
    for cue in state["cues"]:
        start = cue_time(cue, take)
        when = (
            f"{start:.2f}s"
            if start is not None
            else ("check the wording in the take" if take else "script line")
        )
        lines += [f"- {cue['id']}  [{cue['status']}]  {when}  “{cue['line']}”", f"  {cue['ask']}"]
        if cue.get("file"):
            lines.append("  Selected: " + cue["file"])
        elif cue["status"] == "requested":
            for path in candidates(cue, state["assets"]):
                lines.append("  Filename match to check in the pictures: " + path)
    if story.get("directions"):
        lines += ["", "## Shooting and editing notes", "", story["directions"]]
    if story.get("silent_cards"):
        lines += [
            "",
            "## Show it" if workshop is not None else "## Silent version",
            "",
            *story["silent_cards"],
            "",
            story.get("silent_caption", ""),
        ]
    if story.get("cta"):
        lines += ["", "## Closing invitation", "", story["cta"]]
    if workshop is not None and story.get("post"):
        lines += ["", "## Companion LinkedIn post", "", story["post"]]
    return "\n".join(lines) + "\n"


def choose_story(args):
    if args.script:
        items = pack.stories(args.script)
    elif args.text:
        items = pack.text_stories(args.text, args.title or "Founder story")
    else:
        return {"number": 1, "title": args.title or Path(args.video).stem, "spoken": "", "silent_cards": []}
    match = next((s for s in items if s["number"] == args.story), None)
    if match is None:
        raise ValueError(
            f"Unknown story {args.story}. Available: " + ", ".join(str(s["number"]) for s in items)
        )
    if args.title:
        match["title"] = args.title
    return match


def initialize(directory, args):
    if not (args.script or args.text or args.video):
        raise ValueError("Supply --script, --text or --video.")
    if args.transcript and not args.video:
        raise ValueError("--transcript needs the matching --video.")
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise ValueError(
            f"Directory already contains files: {directory}. Resume this project or choose an empty folder."
        )
    directory.parent.mkdir(parents=True, exist_ok=True)
    story = choose_story(args)
    with tempfile.TemporaryDirectory(dir=directory.parent, prefix=".founder-") as tmp:
        staged = Path(tmp) / "story"
        staged.mkdir()
        pack.unpack_cover(story, staged)
        state = {
            "schema": 1,
            "origin": "script" if args.script or args.text else "recording",
            "story": story,
            "take": None,
            "assets": media.asset_files(args.media),
            "cues": [],
            "broll_policy": "video-first",
            "treatments": {},
        }
        if args.brand:
            brands.attach(staged, state, args.brand)
            state["color_match"] = {"strength": 0.85}
            state["framing"] = {"style": "fill", "x": 0.5}
        suggest(state, "\n".join([story["spoken"], story.get("workshop", {}).get("points", "")]))
        if args.video:
            add_take(state, media.recorded_take(args.video, args.model, args.transcript))
        save(staged, state)
        os.replace(staged, directory)
    return directory / "review.md"


def scenes_for(state):
    take = state["take"]
    if not take:
        raise ValueError("Add a spoken take before rendering.")
    total = take["probe"]["duration"]
    scenes = []
    for cue in state["cues"]:
        if cue["status"] != "used":
            continue
        at = cue_time(cue, take)
        if at is None or not 0 <= at < total:
            raise ValueError(f"Cue {cue['id']} needs a phrase or time from the current take.")
        path = cue["file"]
        if not Path(path).is_file():
            raise ValueError(f"Missing B-roll for cue {cue['id']}: {path}. Replace it or skip the cue.")
        duration = cue["duration"]
        available = {}
        if Path(path).suffix.lower() not in media.STILL:
            available["source_seconds"] = probe(path)["duration"] - cue.get("clip_in", 0)
            duration = min(duration, available["source_seconds"])
        if duration <= 0:
            raise ValueError(f"Cue {cue['id']} starts beyond the end of its B-roll clip.")
        scenes.append(
            {
                **available,
                "type": "broll",
                "in": at,
                "out": min(total, at + duration),
                "file": path,
                "ss": cue.get("clip_in", 0),
                "mode": cue.get("layout", "inset"),
                "focus_x": cue.get("focus_x", 0.5),
                "focus_y": cue.get("focus_y", 0.5),
                "zoom": cue.get("zoom", 1.0),
                "dissolve_in": cue.get("dissolve_in", 0),
                "dissolve_out": cue.get("dissolve_out", 0),
                "graphic": bool(cue.get("graphic")),
                "versions": ["clean"],
            }
        )
    scenes.sort(key=lambda s: s["in"])
    for current, nxt in zip(scenes, scenes[1:]):
        if current["in"] == nxt["in"]:
            raise ValueError("Two selected cutaways start together. Change a time or skip one.")
        current["out"] = min(current["out"], nxt["in"])
    return scenes


def finite(value, positive=False):
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError("Supply a finite positive duration or a nonnegative time.")
    return value


def update_cue(state, args):
    if not args.line.strip() or not args.ask.strip():
        raise ValueError("A cue needs a script line and a specific media request.")
    finite(args.duration, True)
    if args.nth < 1:
        raise ValueError("--nth starts at 1.")
    if args.at is not None:
        finite(args.at)
        if not state["take"] or args.at >= state["take"]["probe"]["duration"]:
            raise ValueError("--at needs a time inside the current recording. Use --line before filming.")
    if args.id is None:
        existing = next(
            (
                c
                for c in state["cues"]
                if c["line"].casefold() == args.line.casefold() and c.get("nth", 1) == args.nth
            ),
            None,
        )
        if existing:
            args.id = existing["id"]
    if args.id is None:
        return new_cue(state, args.line, args.ask, args.duration, args.at, args.nth)
    cue = find_cue(state, args.id)
    cue.update(line=args.line, ask=args.ask, duration=args.duration, at=args.at, nth=args.nth)
    return cue


def find_cue(state, number):
    for cue in state["cues"]:
        if cue["id"] == number:
            return cue
    raise ValueError(f"No cue numbered {number}.")


def choose(state, args):
    cue = find_cue(state, args.id)
    if args.file:
        path = media.asset_files([args.file])
        if len(path) != 1 or not Path(args.file).expanduser().is_file():
            raise ValueError("Choose a single photo or video.")
        finite(args.clip_in)
        if Path(path[0]).suffix.lower() in media.STILL and args.clip_in:
            raise ValueError("A still image has no clip offset.")
        still = Path(path[0]).suffix.lower() in media.STILL
        if args.layout == "photo" and not still:
            raise ValueError("A picture frame needs a supplied image. Choose a full or split layout for video.")
        if not (0 <= args.focus_x <= 1 and 0 <= args.focus_y <= 1):
            raise ValueError("Choose horizontal and vertical focal points from 0 to 1.")
        if not 1 <= args.zoom <= 2.5 or ((args.layout or ("photo" if still else "full")) not in {"full", "window", "split"} and args.zoom != 1):
            raise ValueError("A full, window or split shot supports crop zoom from 1 to 2.5.")
        if not (0 <= args.dissolve_in <= 1.5 and 0 <= args.dissolve_out <= 1.5):
            raise ValueError("Choose transition durations from 0 to 1.5 seconds.")
        cue.update(
            status="used",
            file=path[0],
            clip_in=args.clip_in,
            layout=args.layout or ("photo" if still else "full"),
            focus_x=args.focus_x,
            focus_y=args.focus_y,
            zoom=args.zoom,
            dissolve_in=args.dissolve_in,
            dissolve_out=args.dissolve_out,
        )
        state["broll_policy"] = "video-first"
        if path[0] not in state["assets"]:
            state["assets"].append(path[0])
    else:
        for key in ("file", "clip_in", "layout", "focus_x", "focus_y", "zoom", "dissolve_in", "dissolve_out"):
            cue.pop(key, None)
        cue["status"] = "skipped" if args.skip else "requested"


def edit(directory, state, args):
    story = state["story"]
    settings = state["treatments"].get(args.mode, {}).copy()
    if args.mode == "silent":
        if args.card and any(not c.strip() for c in args.card):
            raise ValueError("An on-screen card must contain text.")
        if args.background:
            settings["backgrounds"] = media.asset_files(args.background)
        if args.card:
            settings["cards"] = args.card
        if args.seconds is not None:
            settings["seconds"] = finite(args.seconds, True)
    elif args.background or args.card or args.seconds is not None:
        raise ValueError("--background, --card and --seconds apply to silent edits.")
    if args.music is not None or args.no_music:
        settings.pop("score", None)
    if args.music is not None:
        settings["music"] = str(Path(args.music).expanduser().resolve()) if args.music else None
    if args.no_music:
        settings["music"] = None
    cards = settings.get("cards", story.get("silent_cards", []))
    backgrounds = settings.get("backgrounds", [])
    workshop = story.get("workshop")
    if args.mode == "silent" and not backgrounds:
        if workshop and workshop.get("photos"):
            raise ValueError(f"Add the requested visual with --background. {workshop['photos']}")
        if state["take"]:
            backgrounds = [state["take"]["file"]]
    scenes = scenes_for(state) if args.mode == "spoken" else []
    if args.mode == "spoken" and workshop and workshop.get("opening"):
        scenes.append(
            {
                "type": "founder-card",
                "text": workshop["opening"],
                "placement": "top",
                "in": 0,
                "out": min(1, state["take"]["probe"]["duration"]),
                "versions": ["clean"],
            }
        )
    rendering = state
    if getattr(args, "native_opening", False) and not getattr(args, "native_text", None):
        raise ValueError("--native-opening requires --native-text instagram or tiktok.")
    if getattr(args, "native_text", None):
        if args.mode != "spoken":
            raise ValueError("Native in-app captions require a spoken edit.")
        if not state.get("brand"):
            brands.attach(directory, state, brands.default_id())
        rendering = dict(state, native_text=args.native_text, native_opening=getattr(args, "native_opening", False))
    music_file = settings.get("music")
    score = settings.get("score") if args.mode == "spoken" else None
    dialogue_only = getattr(args, "dialogue_only", False)
    if dialogue_only and (args.mode != "spoken" or args.music or args.no_music):
        raise ValueError("Use --dialogue-only on a spoken export without a music override.")
    platform = getattr(args, "platform_music", None)
    if platform:
        cue = state.get("music_cues", {}).get(platform)
        if not cue:
            raise ValueError(f"Run music-select for {platform} before this export.")
        if not state.get("brand"):
            brands.attach(directory, state, brands.default_id())
        cue = dict(cue)
        if cue.get("file") and not dialogue_only:
            music_file, score = cue["file"], None
        elif args.mode == "spoken" and music_file and not dialogue_only:
            cue["project_score"] = score["title"] if score else "the project soundtrack"
        else:
            music_file = None
        if dialogue_only:
            cue.pop("file", None)
        rendering = dict(rendering, brand=state["brand"], music_delivery=cue)
    if dialogue_only:
        music_file, score = None, None
    if music_file and score:
        if not state.get("brand"):
            brands.attach(directory, state, brands.default_id())
        rendering = dict(rendering, brand=state["brand"], active_score=score)
    output = media.render(
        directory,
        rendering,
        args.mode,
        args.action == "preview",
        scenes,
        backgrounds,
        cards,
        settings.get("seconds", 15 if workshop is not None else max(3, len(cards) * 3)),
        music_file,
    )
    state["treatments"][args.mode] = settings
    return output


def place_graphic(directory, state, args):
    """Draw a brand graphic, time each beat to its spoken word and use it as the cutaway for that line."""
    from . import founder_graphics as graphics

    take = state["take"]
    if not take:
        raise ValueError("Add a spoken take before placing a graphic.")
    if not state.get("brand"):
        brands.attach(directory, state, brands.default_id())
    profile, assets = brands.selected(directory, state)
    spec = graphics.spec_from_args(args)
    if args.at is None and not args.line:
        raise ValueError("Give the spoken --line the graphic starts on, or --at SECONDS.")
    probe_cue = dict(line=args.line or "", at=args.at, nth=args.nth)
    anchor = cue_time(probe_cue, take)
    if anchor is None:
        raise ValueError(f"Could not find the phrase in the take: {args.line}")
    graphics.validate(dict(spec))
    labels = spec.get("items") or (spec["text"].split() if spec.get("text") else [str(spec.get("value"))])
    spec["beats"] = graphics.word_beats(labels, take["words"], anchor, args.seconds)
    folder = directory / "graphics"
    folder.mkdir(exist_ok=True)
    number = max((x["id"] for x in state["cues"]), default=0) + 1
    if args.still:
        return graphics.still(spec, profile, assets, folder / f"{number:02d}-{args.kind}.png")
    path = graphics.render(spec, profile, assets, folder / f"{number:02d}-{args.kind}.mp4")
    line, nth = args.line, args.nth
    if not line:
        # store the words spoken at that moment too, so the cue survives a re-cut or reattached take
        spoken = [w for w in take["words"] if w["s"] >= anchor - 0.05][:4]
        line = " ".join(w["w"] for w in spoken)
        nth = next((k for k in range(1, 9)
                    if (t := cue_time(dict(line=line, at=None, nth=k), take)) is not None and abs(t - anchor) < 0.3), 1)
    cue = new_cue(state, line or f"at {anchor:.2f}s", f"code-drawn {args.kind} graphic", args.seconds, args.at, nth)
    cue.update(status="used", file=str(path), clip_in=0, layout=args.layout, focus_x=0.5, focus_y=0.5, zoom=1.0,
               dissolve_in=args.dissolve, dissolve_out=args.dissolve, graphic=spec)
    state["broll_policy"] = "video-first"
    if str(path) not in state["assets"]:
        state["assets"].append(str(path))
    save(directory, state)
    beats = ", ".join(f"{label.split('|')[-1]} +{beat:.2f}s" for label, beat in zip(labels, spec["beats"]))
    return f"cue {cue['id']} at {anchor:.2f}s, {args.layout}: {path}\nbeats: {beats}"


def parser():
    ap = argparse.ArgumentParser(prog="vs.py founder-story", description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("session-guides", help="write the pre-session brief and live editing workbook").add_argument("output")
    sub.add_parser("list", help="list the stories in a Build Room pack").add_argument("source")
    p = sub.add_parser("init", help="start a project from a script, a recording, or both")
    p.add_argument("project")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--script", help="Build Room URL, saved HTML, completed member cards, or plain script")
    src.add_argument("--text")
    p.add_argument("--story", type=int, default=1)
    p.add_argument("--brand", help="Saved brand ID or .brand.zip to pin to this story")
    p.add_argument("--title")
    p.add_argument("--video")
    p.add_argument("--media", nargs="*", default=[])
    take = sub.add_parser("take", help="attach or replace the spoken take")
    take.add_argument("project")
    take.add_argument("video")
    for item in (p, take):
        item.add_argument("--model", default="deepdml/faster-whisper-large-v3-turbo-ct2", help="local faster-whisper model name or path (default: large-v3-turbo, far fewer misheard words than small)")
        item.add_argument("--transcript", help="Matching word-timed JSON, VTT or SRT for this take")
    p = sub.add_parser("media", help="add images and clips")
    p.add_argument("project")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("review", help="show the transcript, requests and current decisions")
    p.add_argument("project")
    p.add_argument("--frames", action="store_true")
    p.add_argument(
        "--at", action="append", type=float, default=[], help="include this frame of the spoken take"
    )
    p = sub.add_parser("cue", help="add a request or revise its spoken anchor")
    p.add_argument("project")
    p.add_argument("--id", type=int)
    p.add_argument("--line", required=True)
    p.add_argument("--ask", required=True)
    p.add_argument("--nth", type=int, default=1)
    p.add_argument("--at", type=float)
    p.add_argument("--duration", type=float, default=3)
    p = sub.add_parser("choose", help="use a file, skip a cutaway or reopen a request")
    p.add_argument("project")
    p.add_argument("id", type=int)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--file")
    group.add_argument("--skip", action="store_true")
    group.add_argument("--reopen", action="store_true")
    p.add_argument("--focus-x", type=float, default=0.5, help="horizontal subject center for a full-frame cutaway")
    p.add_argument("--focus-y", type=float, default=0.5, help="vertical center within the B-roll source")
    p.add_argument("--zoom", type=float, default=1, help="magnification of the cropped B-roll picture")
    p.add_argument("--dissolve-in", type=float, default=0, help="seconds to blend in over the outgoing shot")
    p.add_argument("--dissolve-out", type=float, default=0, help="seconds to blend into the next picture")
    p.add_argument("--clip-in", type=float, default=0)
    p.add_argument("--layout", choices=["inset", "full", "split", "photo", "window"], help="defaults to full for video and photo for an attached image")
    for action in ("preview", "export"):
        p = sub.add_parser(action)
        p.add_argument("project")
        p.add_argument("--mode", choices=["spoken", "silent", "say-it", "show-it"], default="spoken")
        p.add_argument("--background", action="append")
        p.add_argument("--native-text", choices=["instagram","tiktok"], help="deliver clean video and timing for text added in the platform")
        p.add_argument("--native-opening", action="store_true", help="leave the selected headline editable in the app with --native-text")
        p.add_argument("--card", action="append")
        p.add_argument("--seconds", type=float)
        p.add_argument("--dialogue-only", action="store_true", help="export voice only and preserve the saved soundtrack")
        group = p.add_mutually_exclusive_group()
        group.add_argument("--platform-music", choices=["instagram", "tiktok"], help="render with this platform's selected music or native cue")
        group.add_argument("--music")
        group.add_argument("--no-music", action="store_true")
    from .founder_looks import LOOKS
    from .founder_studio import add_parser as studio_parser
    studio_parser(sub)
    from .founder_music import add_parser as music_parser
    music_parser(sub)
    from .founder_addons import add_parser as add_tools_parser
    add_tools_parser(sub)
    from .founder_score import add_parser as score_parser
    score_parser(sub)
    from .founder_opening import add_parser as opening_parser
    opening_parser(sub)
    p = sub.add_parser("match-color", help="balance each shot against the interview before its LUT")
    p.add_argument("project")
    p.add_argument("--finish", choices=["natural", "cinematic", "cinema-print"], help="shared finish after the selected LUT")
    p.add_argument("--strength", type=float, help="0 disables matching, 1 uses the full correction")
    p.add_argument("--at", type=float, help="choose the interview reference frame in seconds")
    p.add_argument("--neutral", nargs=4, type=float, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"), help="optional neutral patch in the original reference frame, using fractions")
    p.add_argument("--preview", action="store_true", help="compare LUT-only and matched frames")
    p = sub.add_parser("motion-check", help="check selected source footage for a sustained held frame")
    p.add_argument("project")

    p = sub.add_parser("looks", help="compare six creative LUTs on the same clear frame and export .cube files")
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--at", type=float, default=0)
    p.add_argument("--zoom", type=float, default=1, help="magnification of the comparison frame")
    p.add_argument("--cube", action="append", default=[], help="compare a supplied 3D .cube, up to three times")
    p = sub.add_parser("look", help="select the original picture or a previewed LUT")
    p.add_argument("project")
    p.add_argument("name", help=f"A local .cube filename or one of {', '.join(LOOKS)}")
    p = sub.add_parser("frame", help="choose a portrait crop or keep the entire wide shot")
    p.add_argument("project")
    p.add_argument("style", choices=["fill", "fit", "backdrop"])
    p.add_argument("--focus-x", type=float, default=0.5, help="horizontal subject center, from 0 to 1")
    p.add_argument("--focus-y", type=float, default=0.5, help="vertical center within the camera source")
    p.add_argument("--zoom", type=float, default=1, help="fill-frame magnification from 1 to 2.5")
    p = sub.add_parser("style", help="choose the logo and caption treatment for this project")
    p.add_argument("project")
    p.add_argument("--variation", choices=["classic", "story-collage", "headline-cut"], help="select an editable visual treatment")
    p.add_argument("--logo",choices=["on","off"])
    p.add_argument("--text",choices=["instagram","tiktok","custom"], help="caption look in the rendered MP4")
    p = sub.add_parser("motion", help="add an eased camera push or pull to the framed A-roll")
    p.add_argument("project")
    interval=p.add_mutually_exclusive_group(required=True)
    interval.add_argument("--at",type=float,nargs=2,metavar=("START","END"))
    interval.add_argument("--clear",action="store_true")
    p.add_argument("--zoom",type=float,nargs=2,metavar=("FROM","TO"))
    p.add_argument("--focus",type=float,nargs=2,default=(.5,.4),metavar=("X","Y"))
    p = sub.add_parser("mood", help="drain the colour (mono) or darken (dim) the speaker for the hard part of the story")
    p.add_argument("project")
    m = p.add_mutually_exclusive_group(required=True)
    m.add_argument("--at", type=float, nargs=2, metavar=("START", "END"))
    m.add_argument("--clear", action="store_true")
    p.add_argument("--look", choices=("mono", "dim"), default="mono")
    p = sub.add_parser("subject", help="relight the person or place a title behind their moving silhouette")
    p.add_argument("project")
    p.add_argument("--title", default="")
    p.add_argument("--from", dest="start", type=float, default=0)
    p.add_argument("--to", dest="end", type=float, default=2.5)
    p.add_argument("--height", type=float, default=0.32, help="vertical center of the title as a fraction")
    p.add_argument("--light", choices=["off", "soft", "bright"], default="off")
    p.add_argument("--fade", type=float, default=0, help="seconds to fade the depth title in and out")
    p.add_argument("--exclude-color", nargs=5, action="append", metavar=("RGB", "LEFT", "TOP", "RIGHT", "BOTTOM"), help="sample a background color to remove inside a normalized frame rectangle")
    p = sub.add_parser("matte", help="export the moving person mask as a lossless grayscale MKV")
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--backend", choices=["auto", "vision", "portable"], default="auto")
    p.add_argument("--exclude-color", nargs=5, action="append", metavar=("RGB", "LEFT", "TOP", "RIGHT", "BOTTOM"), help="sample a background color to remove inside a normalized frame rectangle")
    p = sub.add_parser("prepare", help="align a mic, clean dialogue, trim takes and shorten quiet gaps")
    p.add_argument("source")
    p.add_argument("output", help="new directory for take.mp4, edit.json and retimed subtitles")
    p.add_argument("--keep", type=float, nargs=2, action="append", metavar=("FROM","TO"))
    p.add_argument("--mic")
    p.add_argument("--mic-offset", type=float, help="microphone time minus camera time, in seconds")
    p.add_argument("--sync-window", type=float, default=15)
    p.add_argument("--clean", action="store_true")
    p.add_argument("--cut-pauses", action="store_true")
    p.add_argument("--minimum-pause", type=float, default=0.9)
    p.add_argument("--threshold", type=float, default=-38)
    p.add_argument("--transcript", help="optional original word JSON, VTT or SRT; protects speech and retimes captions")
    from .founder_graphics import KINDS as GRAPHIC_KINDS
    p = sub.add_parser("graphic", help="draw a Stage Lab diagram or motion scene in the brand and place it on a spoken line")
    p.add_argument("project")
    p.add_argument("kind", choices=sorted(GRAPHIC_KINDS))
    p.add_argument("--line", help="the spoken phrase the graphic starts on")
    p.add_argument("--nth", type=int, default=1)
    p.add_argument("--at", type=float, help="start time in seconds instead of a phrase")
    p.add_argument("--item", action="append", help="one label per beat, in spoken order; 'left|right' or 'when|what' where the kind uses two parts")
    p.add_argument("--title")
    p.add_argument("--text", help="statement text; wrap the key word in *asterisks*")
    p.add_argument("--value", type=float)
    p.add_argument("--start", type=float)
    p.add_argument("--prefix")
    p.add_argument("--suffix")
    p.add_argument("--label")
    p.add_argument("--left")
    p.add_argument("--right")
    p.add_argument("--seconds", type=float, default=3.5)
    p.add_argument("--layout", choices=["full", "split"], default="split", help="split keeps the founder on screen below the drawing")
    p.add_argument("--theme", choices=["light", "dark"], default="light")
    p.add_argument("--dissolve", type=float, default=0.18)
    p.add_argument("--still", action="store_true", help="write only a PNG of the finished drawing for review")
    p = sub.add_parser("graphics-gallery", help="draw every graphic kind in one brand on a contact sheet")
    p.add_argument("output")
    p.add_argument("--brand", default=None)
    p.add_argument("--theme", choices=["light", "dark"], default="light")
    p = sub.add_parser("check", help="delivery check: frame, loudness, length, graphic reading time and cutaway balance")
    p.add_argument("project")
    p.add_argument("--film", help="the MP4 to check; defaults to the newest export")
    p.add_argument("--platform", choices=["reels", "tiktok", "shorts"], default="reels")
    p = sub.add_parser("brand-default", help="make a saved brand the default for every new edit on this computer")
    p.add_argument("brand")
    sub.add_parser("brands", help="list saved brand profiles")
    p = sub.add_parser("brand-save", help="save a reusable client kit with its own artwork and typography")
    p.add_argument("id")
    p.add_argument("--name", required=True)
    p.add_argument("--accent", required=True)
    p.add_argument("--ink", default="#151515", help="backing color for text")
    p.add_argument("--paper", default="#FFFFFF", help="text color")
    p.add_argument("--handle", default="")
    p.add_argument("--logo")
    p.add_argument("--heading-font")
    p.add_argument("--body-font")
    p.add_argument("--heading-weight", type=int, default=700)
    p.add_argument("--body-weight", type=int, default=400)
    p.add_argument("--voice", default="", help="client voice notes for companion copy")
    p.add_argument("--output", help="also save a copy here for use in another workspace")
    p = sub.add_parser("brand-export", help="write a portable brand kit")
    p.add_argument("brand")
    p.add_argument("output")
    p = sub.add_parser("brand-use", help="select the brand for future cuts of this project")
    p.add_argument("project")
    p.add_argument("brand")
    p = sub.add_parser("bundle", help="pack an editable story, selected media and its pinned brand")
    p.add_argument("project")
    p.add_argument("output")
    p = sub.add_parser("restore", help="open a portable edit in a new project directory")
    p.add_argument("archive")
    p.add_argument("project")
    p = sub.add_parser("references", help="find recent public Reels and TikToks with Treg")
    p.add_argument("project")
    p.add_argument("--query", required=True)
    p.add_argument("--platform", choices=["both", "instagram", "tiktok"], default="both")
    p.add_argument("--exclude", action="append", default=[], help="exclude this creator handle")
    p.add_argument("--limit", type=int, choices=range(1, 21), default=5, metavar="1..20")
    p.add_argument(
        "--compare",
        type=int,
        choices=range(4),
        default=0,
        metavar="0..3",
        help="benchmark top posts per platform",
    )
    p.add_argument(
        "--inspect",
        type=int,
        choices=range(4),
        default=0,
        metavar="0..3",
        help="watch top public posts per platform via Treg",
    )
    return ap


def main(argv, standalone=False):
    ap = parser()
    args = ap.parse_args(argv)
    try:
        if args.action in {"shot-finder", "stabilize", "caption-file"}:
            from . import founder_addons
            founder_addons.run(args)
            return
        if args.action in {"sfx-search", "sfx-fetch"}:
            from . import founder_openverse
            if args.action == "sfx-search":
                print(json.dumps(founder_openverse.search(args.query, args.limit), ensure_ascii=False, indent=2))
            else:
                print(founder_openverse.fetch(args.id, args.folder))
            return
        if args.action == "sfx-catalog":
            from .founder_foley import catalog
            print(json.dumps(list(catalog(args.folder)), ensure_ascii=False, indent=2))
            return
        if args.action == "session-guides":
            from .founder_guides import write_guides
            for path in write_guides(args.output):
                print(path)
            return
        if args.action == "studio":
            from .founder_studio import run
            run(args)
            return
        if args.action == "looks":
            from .founder_looks import comparison
            print(comparison(args.source, args.output, args.at, args.zoom, args.cube))
            return
        if args.action == "prepare":
            from .founder_sound import prepare
            print(prepare(args))
            return
        if args.action == "matte":
            from .founder_subject import matte
            if Path(args.output).suffix.lower() != ".mkv":
                raise ValueError("Use an .mkv filename for lossless mask export.")
            print(matte(args.source, args.output, backend=args.backend, exclude=args.exclude_color))
            return
        if args.action == "brand-default":
            print(brands.set_default(args.brand))
            return
        if args.action == "graphics-gallery":
            from . import founder_graphics as graphics
            profile, assets = brands.unpack(brands.resolve(args.brand or brands.default_id()))
            print(graphics.gallery(profile, assets, args.output, args.theme))
            return
        if args.action == "brands":
            print(f"{brands.HOUSE_ID}  Purely Personal")
            for path in brands.catalog():
                profile, _ = brands.unpack(path.read_bytes())
                print(f"{profile['id']}  {profile['name']}")
            return
        if args.action == "brand-save":
            print(brands.make(args))
            return
        if args.action == "brand-export":
            print(brands.atomic(args.output, brands.resolve(args.brand)))
            return
        if args.action == "restore":
            from .founder_project import restore

            print(restore(args.archive, args.project, save))
            return
        if args.action == "list":
            for s in pack.stories(args.source):
                print(f"{s['number']}  {s['title']}")
            return
        directory = Path(args.project).expanduser().resolve()
        if args.action == "init":
            if standalone and not args.brand:
                args.brand = brands.default_id()
            print(initialize(directory, args))
            return
        if not (directory / STATE).is_file():
            raise ValueError(f"Missing {directory / STATE}. Start with founder-story init.")
        with project_lock(directory / ".edit.lock"):
            state = load_state(directory)
            if standalone and not state.get("brand") and args.action in {"export", "preview", "bundle"}:
                brands.attach(directory, state, brands.default_id())
            if args.action == "check":
                from . import founder_check
                text, worst = founder_check.run(directory, state, args.film, args.platform)
                print(text)
                if worst == "FAIL":
                    raise SystemExit(2)
                return
            if args.action == "graphic":
                print(place_graphic(directory, state, args))
                return
            if args.action == "bundle":
                from .founder_project import bundle

                print(bundle(directory, state, args.output))
                return
            if args.action == "music-score":
                from . import founder_score
                brief = json.loads(args.brief.read_text()) if args.brief else None
                plan = founder_score.plan(state, brief, args.track, args.source, not args.no_sfx, args.in_point)
                from . import founder_foley
                samples = founder_foley.bind(plan["beats"], args.sfx_library, brief, not args.no_sfx)
                if args.apply:
                    audition = founder_score.build(directory, state, plan, samples)
                    save(directory, state)
                    print(audition)
                output = directory / "music-plan.json"
                atomic_text(output, json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
                atomic_text(directory / "sound-cues.csv", founder_foley.cue_sheet(plan))
                print(output)
                return
            if args.action in {"music-options", "music-select"}:
                from . import founder_music as music
                evidence = directory / music.REPORT
                if args.action == "music-options":
                    result = music.discover(args.topic, args.market)
                    atomic_text(evidence, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
                    print(evidence)
                    print(f"{len(result['instagram'])} Instagram and {len(result['tiktok'])} TikTok recordings.")
                    for warning in result["warnings"]:
                        print(warning)
                else:
                    if not evidence.is_file():
                        raise ValueError("Run music-options for the edit first.")
                    cue = music.select(json.loads(evidence.read_text()), args.platform, args.audio_id,
                                       args.in_point, args.cleared_audio)
                    state.setdefault("music_cues", {})[args.platform] = cue
                    save(directory, state)
                    print(music.cue_text(cue))
                return
            if args.action == "references":
                from .founder_refs import references

                result = references(
                    args.query,
                    ["instagram", "tiktok"] if args.platform == "both" else [args.platform],
                    {handle.lower().lstrip("@") for handle in args.exclude},
                    args.limit,
                    args.compare,
                    args.inspect,
                )
                from hashlib import sha256

                key = sha256(
                    json.dumps(
                        [
                            args.query,
                            args.platform,
                            sorted(args.exclude),
                            args.limit,
                            args.compare,
                            args.inspect,
                        ]
                    ).encode()
                ).hexdigest()[:12]
                folder = directory / "references"
                folder.mkdir(exist_ok=True)
                output = folder / f"{result['through']}-{key}.json"
                atomic_text(output, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
                print(output)
                return
            if args.action == "review":
                print(report(state))
                if args.at and not args.frames:
                    raise ValueError("--at requires --frames.")
                if args.frames:
                    times = [
                        cue_time(c, state.get("take")) for c in state["cues"] if c["status"] != "skipped"
                    ]
                    print(
                        "\n".join(
                            media.contact_sheets(
                                directory, state, [t for t in times if t is not None] + args.at
                            )
                        )
                    )
                return
            if args.action in {"look", "match-color", "frame", "subject", "style", "motion", "opening", "opening-options"} and not state.get("brand"):
                brands.attach(directory, state, brands.default_id())
            if args.action == "motion-check":
                from .founder_motion import inspect
                print(json.dumps(inspect(scenes_for(state)), indent=2))
                return
            if args.action == "match-color":
                from . import founder_color as color
                config = state.setdefault("color_match", {"strength": 0.85})
                if args.finish:
                    config["finish"] = args.finish
                if args.strength is not None:
                    if not math.isfinite(args.strength) or not 0 <= args.strength <= 1:
                        raise ValueError("Choose a colour-match strength between 0 and 1.")
                    config["strength"] = args.strength
                backgrounds = state.get("treatments", {}).get("silent", {}).get("backgrounds", [])
                if args.at is not None:
                    src = color.reference_source(state, backgrounds)
                    if not src or not math.isfinite(args.at) or args.at < 0:
                        raise ValueError("Choose a frame within the reference source.")
                    is_still = Path(src).suffix.lower() in media.STILL
                    if (args.at != 0 if is_still else args.at >= probe(src)["duration"]):
                        raise ValueError("Choose a frame within the reference source.")
                    config["at"] = args.at
                if args.neutral:
                    l, t, r, b = args.neutral
                    if not (0 <= l < r <= 1 and 0 <= t < b <= 1):
                        raise ValueError("Choose a neutral patch inside the source.")
                    config["neutral"] = args.neutral
                if args.preview:
                    cuts = scenes_for(state) if state.get("take") else []
                    if not cuts:
                        seconds = state.get("treatments", {}).get("silent", {}).get("seconds", 15)
                        cuts = color.background_clips(backgrounds, seconds)
                    print(color.preview(directory, state, cuts, backgrounds))
            elif args.action == "look":
                state.setdefault("color_match", {"strength": 0.85})
                from .founder_looks import choose as choose_look
                choose_look(directory, state, args.name)
            elif args.action == "style":
                style=state.setdefault("presentation",{})
                if not args.logo and not args.text and not args.variation:
                    raise ValueError("Choose a logo setting or a text treatment.")
                if args.variation:
                    style["variation"] = args.variation
                if args.logo:
                    style["logo"]=args.logo=="on"
                if args.text:
                    style["text"]=args.text
            elif args.action == "mood":
                if args.clear:
                    state.pop("moods", None)
                else:
                    start, end = args.at
                    if not 0 <= start < end - 0.5:
                        raise ValueError("A mood needs a start and an end at least half a second apart.")
                    state.setdefault("moods", []).append(dict(start=start, end=end, look=args.look))
                    state["moods"].sort(key=lambda m: m["start"])
            elif args.action == "motion":
                from .founder_style import add_move
                if args.clear:
                    state.pop("motion",None)
                elif args.zoom is None:
                    raise ValueError("Specify the starting and ending zoom.")
                else:
                    add_move(state,*args.at,args.zoom,args.focus)
            elif args.action == "frame":
                if not (0 <= args.focus_x <= 1 and 0 <= args.focus_y <= 1):
                    raise ValueError("Choose horizontal and vertical focal points from 0 to 1.")
                if not 1 <= args.zoom <= 2.5 or (args.style != "fill" and args.zoom != 1):
                    raise ValueError("Use zoom between 1 and 2.5 with a fill frame.")
                state["framing"] = {"style": args.style, "x": args.focus_x, "y": args.focus_y, "zoom": args.zoom}
            elif args.action == "subject":
                from .founder_subject import background_samples

                if args.title or args.light != "off":
                    if not state.get("take"):
                        raise ValueError("Attach the recorded take before applying subject effects.")
                    if args.title and not 0 <= args.start < args.end <= state["take"]["probe"]["duration"] + 0.001:
                        raise ValueError("Choose a title interval inside the take.")
                    if not 0.05 <= args.height <= 0.93 or len(args.title) > 85:
                        raise ValueError("Use a short title, with its vertical center between 0.05 and 0.93.")
                    if not 0 <= args.fade <= 1.5:
                        raise ValueError("Choose a title fade between 0 and 1.5 seconds.")
                    if args.title:
                        state.pop("opening_hook", None)
                    state["subject"] = {
                        "title": args.title,
                        "fade": args.fade,
                        "start": args.start,
                        "end": args.end,
                        "y": args.height,
                        "light": args.light,
                        "exclude": background_samples(args.exclude_color),
                    }
                else:
                    state.pop("subject", None)
            elif args.action == "opening-options":
                from .founder_opening import compare
                print(compare(directory, state, args.option, args.frame, args.at, args.top))
            elif args.action == "opening":
                from .founder_opening import set_opening
                set_opening(state, args)
            elif args.action == "brand-use":
                brands.attach(directory, state, args.brand)
                print(state["brand"]["name"])
            elif args.action == "take":
                add_take(state, media.recorded_take(args.video, args.model, args.transcript))
            elif args.action == "media":
                state["assets"] = list(dict.fromkeys(state["assets"] + media.asset_files(args.paths)))
            elif args.action == "cue":
                print("Cue", update_cue(state, args)["id"])
            elif args.action == "choose":
                choose(state, args)
                advanced_layout = (
                    args.layout in {"photo", "window"}
                    or args.dissolve_in or args.dissolve_out or args.zoom != 1 or args.focus_y != 0.5
                )
                if args.file and advanced_layout and not state.get("brand"):
                    brands.attach(directory, state, brands.default_id())
            elif args.action in {"export", "preview"}:
                args.mode = {"say-it": "spoken", "show-it": "silent"}.get(args.mode, args.mode)
                print(edit(directory, state, args))
            save(directory, state)
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        ap.exit(1, f"founder-story: {exc}\n")
