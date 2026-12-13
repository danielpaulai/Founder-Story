"""Read a founder's own Build Room export or standalone script as data."""

import base64
import binascii
import json
import re
import ssl
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import urlopen


class PackMarkup(HTMLParser):
    """The silent treatment and music note live in the video cards, outside the copy buttons."""

    void = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
    blocks = {"article", "section", "div", "p", "li", "tr", "h1", "h2", "h3", "h4", "br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.details = {}
        self.scripts = []
        self.visible = []

    def handle_starttag(self, tag, attrs):
        parent = self.stack[-1] if self.stack else {}
        hidden = parent.get("hidden") or tag in {"head", "script", "style", "template", "noscript", "svg"}
        if not hidden and tag in self.blocks:
            self.visible.append("\n")
        if tag in self.void:
            return
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        number = attrs.get("data-n") if "videos-item" in classes else parent.get("number")
        card = {} if "card" in classes else parent.get("card")
        screens = "screens" in classes or parent.get("screens", False)
        key = None
        if tag == "script":
            key = "script"
        elif number:
            if tag == "h2":
                key = "title"
            elif tag == "p" and "eyebrow" in classes:
                key = "eyebrow"
            elif tag == "h4" and card is not None:
                key = "heading"
            elif tag == "span" and screens:
                key = "silent_cards"
            elif tag == "p" and card:
                key = {"Music": "music_note", "No-talking version": "silent_caption"}.get(card.get("heading"))
        self.stack.append(
            dict(tag=tag, number=number, card=card, screens=screens, key=key, text=[], hidden=hidden)
        )

    def handle_data(self, data):
        if not self.stack or not self.stack[-1]["hidden"]:
            self.visible.append(data)
        for el in reversed(self.stack):
            if el["key"]:
                el["text"].append(data)
                break

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1]["tag"] != tag:
            return
        el = self.stack.pop()
        if not el["hidden"] and tag in self.blocks:
            self.visible.append("\n")
        key, value = el["key"], "".join(el["text"]).strip()
        if not key or not value:
            return
        if key == "script":
            self.scripts.append(value)
            return
        item = self.details.setdefault(el["number"], {})
        if key == "heading":
            el["card"]["heading"] = value
        elif key == "silent_cards":
            item.setdefault(key, []).append(value)
        elif key == "eyebrow":
            if re.match(r"Story\s+\d+\s*·", value, re.I):
                item["purpose"] = value.split("·", 1)[1].strip()
        else:
            item[key] = value


def literal(scripts, name, default):
    for script in scripts:
        match = re.search(r"(?m)(?:^|;)\s*const\s+" + name + r"\s*=\s*", script)
        if match:
            return json.JSONDecoder().raw_decode(script[match.end() :])[0]
    return default


def read_source(source):
    if source.startswith(("https://", "http://")):
        context = ssl.create_default_context()
        try:
            import certifi
        except ImportError:
            pass
        else:
            context.load_verify_locations(certifi.where())
        with urlopen(source, timeout=25, context=context) as response:
            data = response.read(16 * 1024 * 1024 + 1)
        if len(data) > 16 * 1024 * 1024:
            raise ValueError("Build Room page exceeds 16 MB. Open a saved export or paste one script.")
        return data.decode("utf-8-sig")
    return Path(source).expanduser().read_text(encoding="utf-8-sig")


def parse_text(text, title="Founder story"):
    """Keep labelled production directions and alternate hooks out of the spoken script."""
    speech, notes, caption, cta = [], [], "", ""
    in_notes = False
    production_script = text.lstrip().startswith("STORY ")
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("# ") and not speech:
            title = line[2:].strip()
            continue
        if line.startswith("STORY ") and " · " in line and not speech:
            title = line.split(" · ")[1]
            continue
        label, sep, body = line.partition(":")
        label = label.strip().casefold()
        if sep and label in {"cta", "close", "hook", "hook (say this)"}:
            in_notes = False
        if sep and label in {"caption", "post caption"}:
            caption = body.strip()
            in_notes = False
        elif sep and label in {"filming", "filming notes", "b-roll", "notes"}:
            in_notes = True
            notes.append(line)
        elif (
            in_notes
            or line.startswith("#")
            or re.fullmatch(r"(?:\[[^\]]+\]\s*)+", line)
            or (production_script and line.isupper())
            or label in {"other hooks", "on screen", "how"}
        ):
            notes.append(line)
        else:
            if sep and label in {"cta", "close", "hook", "hook (say this)"}:
                line = body.strip()
                if label == "cta":
                    cta = line
            directions = re.findall(r"\[[^\]]+\]", line)
            notes.extend(directions)
            line = re.sub(r"\[[^\]]+\]", "", line).strip()
            if line:
                speech.append(line)
    if not speech:
        raise ValueError("The script does not contain any spoken lines.")
    return {
        "number": 1,
        "title": title,
        "spoken": "\n\n".join(speech),
        "directions": "\n".join(notes),
        "caption": caption,
        "cta": cta,
        "silent_cards": [],
        "silent_caption": "",
        "post": "",
    }


MEMBER_FIELDS = {
    "story card": "card",
    "ending": "ending",
    "linkedin version": "post",
    "linkedin post": "post",
    "instagram and tiktok version": "",
    "say it": "",
    "show it": "",
    "say this first": "hooks",
    "then talk about": "points",
    "keep this line": "keep",
    "land it": "cta",
    "how to film it": "setup",
    "on-screen text": "opening",
    "photos": "photos",
    "words on screen": "screens",
    "music": "music",
    "caption": "caption",
    "caption for say it": "caption",
    "caption for show it": "silent_caption",
    "which one to use": "pick",
    "our pick": "pick",
}
MEMBER_LABEL = re.compile(
    r"^(?:[ABC]\d?[.)]\s*)?("
    + "|".join(sorted(MEMBER_FIELDS, key=len, reverse=True))
    + r")(?:\s*\([^)]*\))?\s*(?:[:—–]\s*(.*)|$)",
    re.I,
)
MEMBER_STORY = re.compile(r"^Story\s+(\d+)(?:\s*[,.:—–|·-]\s*(.*)|\s*)$", re.I)


def member_line(line):
    return re.sub(r"^\s*#{1,6}\s+", "", line.strip()).replace("**", "").strip()


def member_label(line):
    return MEMBER_LABEL.match(re.sub(r"^[-*•]\s+", "", line))


def member_items(value):
    return [re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", line).strip() for line in value.splitlines() if line.strip()]


def member_stories(text, title):
    """Import the labelled, completed Say it / Show it handoff without turning cue cards into speech."""
    lines = [member_line(line) for line in text.splitlines()]
    labels = {m[1].casefold() for line in lines if (m := member_label(line))}
    recognizable = (
        {"say it", "show it"} <= labels
        or (
            "say it" in labels
            and labels.intersection({"say this first", "then talk about", "keep this line", "land it"})
        )
        or ("show it" in labels and "words on screen" in labels)
    )
    if not recognizable:
        return []
    starts = [
        (i, int(m[1]), m[2] or f"Story {m[1]}")
        for i, line in enumerate(lines)
        if (m := MEMBER_STORY.match(line))
    ]
    if not starts:
        first_title = next((line for line in lines if line), title)
        starts = [(0, 1, title if member_label(first_title) else first_title)]
    if len({number for _, number, _ in starts}) != len(starts):
        raise ValueError("The member handoff contains duplicate story numbers.")
    stories = []
    for (start, number, name), end in zip(starts, [s[0] for s in starts[1:]] + [len(lines)]):
        fields = {}
        field, mode = "", "spoken"
        for line in lines[start:end]:
            match = member_label(line)
            if match and not (field == "pick" and line.casefold() in {"say it", "show it"}):
                label, line = match[1].casefold(), match[2] or ""
                if label in {"say it", "show it"}:
                    mode = "spoken" if label == "say it" else "silent"
                field = MEMBER_FIELDS[label]
                if field == "music":
                    field = mode + "_music"
                if label == "caption" and mode == "silent":
                    field = "silent_caption"
            if field:
                fields.setdefault(field, []).append(line)
        values = {key: "\n".join(rows).strip() for key, rows in fields.items()}
        cards = member_items(values.pop("screens", ""))
        caption, silent_caption = values.pop("caption", ""), values.pop("silent_caption", "")
        post, cta = values.pop("post", ""), values.pop("cta", "")
        if not any((cards, values.get("keep"), values.get("points"), values.get("hooks"), cta)):
            raise ValueError(
                f"Story {number} needs a completed video card. Include the labelled talking points or words on screen."
            )
        stories.append(
            {
                "number": number,
                "title": name,
                "workshop": values,
                "post": post,
                "cta": cta,
                "spoken": "\n\n".join(filter(None, (values.get("keep"), cta))),
                "caption": caption,
                "silent_caption": silent_caption,
                "silent_cards": cards,
            }
        )
    return stories


def text_stories(text, title):
    if "{{s1_place}}" in text and "{{s2_what}}" in text:
        raise ValueError(
            "This is the workshop worksheet. Supply a member’s completed video cards or a recorded take."
        )
    return member_stories(text, title) or [parse_text(text, title)]


def stories(source):
    text = read_source(source)
    if not text.lstrip().startswith("<"):
        return text_stories(text, Path(source).stem)
    markup = PackMarkup()
    markup.feed(text)
    copies = literal(markup.scripts, "TXT", {})
    if not copies:
        if re.search(r"<title[^>]*>\s*Founder Content Build Room\s*:\s*session plan\s*</title>", text, re.I):
            raise ValueError(
                "This is the workshop session plan. Supply a member’s completed video cards or a recorded take."
            )
        member = member_stories("".join(markup.visible), Path(source).stem)
        if member:
            return member
    thumbs = literal(markup.scripts, "THUMBS", {})
    accent = literal(markup.scripts, "ACCENT", "#233B50")
    if not isinstance(accent, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", accent):
        accent = "#233B50"
    out = []
    for n in sorted(int(k[1:]) for k in copies if re.fullmatch(r"s\d+", k)):
        key = str(n)
        if not copies["s" + key].strip():
            continue
        directions = copies.get("v" + key, "")
        item = parse_text(directions or copies["s" + key], f"Story {n}")
        item.update(markup.details.get(key, {}))
        thumb = thumbs.get(key, {})
        item.update(
            number=n,
            spoken=copies["s" + key],
            directions=directions,
            caption=copies.get("c" + key, ""),
            post=copies.get("p" + key, ""),
            cover_title=thumb.get("title", item["title"]),
            cover_data=thumb.get("src", ""),
            accent=accent,
        )
        out.append(item)
    if not out:
        raise ValueError(
            "No Build Room video scripts found in this page. Supply its exported HTML or a plain script."
        )
    return out


def unpack_cover(story, directory):
    uri = story.pop("cover_data", "")
    match = re.fullmatch(r"data:image/(jpeg|png|webp);base64,(.+)", uri, re.S)
    if not match:
        return
    path = directory / ("cover-source." + {"jpeg": "jpg", "png": "png", "webp": "webp"}[match[1]])
    try:
        path.write_bytes(base64.b64decode(match[2], validate=True))
    except binascii.Error as exc:
        raise ValueError("Invalid embedded cover in the Build Room page") from exc
    story["cover_source"] = path.name
