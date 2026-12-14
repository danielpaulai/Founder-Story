"""Code-drawn teaching diagrams and motion cutaways in the founder's brand kit.

Stage Lab-style drawings (ladder, timeline, journey, stack, cycle, compare, crossout) and motion scenes
(counter, statement, stats) are drawn frame by frame with Pillow and encoded with FFmpeg. No browser,
no generated imagery: every word on screen comes from the founder's own take. Each item can land on the
spoken word that introduces it, so a drawing builds itself in step with the voice.
"""
import json
import math
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from . import founder_brand as brands
from .common import FPS

KINDS = {
    "ladder": "rungs that climb, one step per stage (trainer -> speaker -> founder)",
    "timeline": "dated milestones down a line (2006 Finland -> 2020 LinkedIn -> 2026 stages)",
    "journey": "a path drawn from one place or state to another (home -> Finland)",
    "stack": "blocks that build on each other (skills, layers, offers)",
    "cycle": "a loop of stages that feed each other (post -> trust -> clients -> post)",
    "compare": "two columns, then and now (use 'left|right' per item and --left/--right titles)",
    "crossout": "a list that appears and is struck through (no plan, no niche, no clients)",
    "counter": "one big number counting up or down (--value 25 --start 0 --label employees)",
    "statement": "one sentence, word by word, the key word in the accent (*mark* it)",
    "stats": "two to four proof numbers that pop in ('1,000s|founders trained')",
    "growth": "a line that climbs through milestones, the last one in the accent ('Day 1|first sale' ... 'Day 5|sold out')",
}
SIZES = {"full": (1080, 1920), "split": (1080, 960), "square": (1080, 1080)}
SCALE = 2  # draw at twice the size and downsample for clean anti-aliased lines


def rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_back(t):
    t = clamp(t)
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


class Canvas:
    """Brand colours, fonts and the safe content box for one layout."""

    def __init__(self, profile, assets, layout, theme):
        self.W, self.H = SIZES[layout]
        self.layout = layout
        accent, ink, paper = rgb(profile["accent"]), rgb(profile["ink"]), rgb(profile["paper"])
        self.light, self.ink, self.SEAM = theme != "dark", ink, 836
        if theme == "dark":
            self.bg, self.fg, self.soft = ink, paper, mix(ink, paper, 0.22)
        else:
            self.bg, self.fg, self.soft = paper, ink, mix(paper, ink, 0.14)
        self.accent, self.muted = accent, mix(self.fg, self.bg, 0.45)
        self.assets = dict(assets)
        house = brands.HOUSE / "founder-fonts" / "RethinkSans.ttf"
        for role in ("heading", "body"):
            if role + ".ttf" not in self.assets and house.is_file():
                self.assets[role + ".ttf"] = house.read_bytes()
        # keep content clear of the caption band (y 1040-1260 on a full frame, the seam on a split)
        if layout == "full":
            self.box = (96, 250, self.W - 96, 1000)
        elif layout == "split":
            self.box = (72, 64, self.W - 72, 810)
        else:
            self.box = (80, 80, self.W - 80, self.H - 120)
        self._fonts = {}

    def font(self, role, size, weight=None):
        key = (role, size, weight)
        if key not in self._fonts:
            self._fonts[key] = brands.font(self.assets, role, size * SCALE, weight)
        return self._fonts[key]

    def new(self):
        image = Image.new("RGB", (self.W * SCALE, self.H * SCALE), self.bg)
        draw = ImageDraw.Draw(image)
        step = 54 * SCALE
        dot = mix(self.bg, self.fg, 0.07)
        for y in range(step // 2, self.H * SCALE, step):
            for x in range(step // 2, self.W * SCALE, step):
                draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=dot)
        return image, draw

    def finish(self, image):
        if self.layout == "split" and self.light:
            # spoken captions sit on the seam (y about 850-990): give white caption text a dark band to stand on
            draw = ImageDraw.Draw(image)
            draw.rectangle((0, S(self.SEAM), S(self.W), S(self.H)), fill=self.ink)
            draw.rectangle((0, S(self.SEAM), S(self.W), S(self.SEAM + 4)), fill=self.accent)
        return image.resize((self.W, self.H), Image.LANCZOS)


def S(v):
    return round(v * SCALE)


def text_size(draw, text, font):
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    return right - left, bottom - top, top


def put(draw, xy, text, font, fill, anchor="mm", alpha=1.0, bg=None):
    if alpha <= 0:
        return
    colour = fill if alpha >= 1 or bg is None else mix(bg, fill, alpha)
    draw.text((S(xy[0]), S(xy[1])), text, font=font, fill=colour, anchor=anchor)


def fit(draw, text, canvas, role, size, width, weight=None):
    while size > 22:
        font = canvas.font(role, size, weight)
        if text_size(draw, text, font)[0] <= S(width):
            return font
        size -= 2
    return canvas.font(role, size, weight)


def title(draw, canvas, spec, t):
    if not spec.get("title"):
        return canvas.box[1]
    a = ease_out(t / 0.4)
    x0, y0, x1, _ = canvas.box
    font = fit(draw, spec["title"], canvas, "heading", 58, x1 - x0, 800)
    put(draw, ((x0 + x1) / 2, y0 + 34 - 14 * (1 - a)), spec["title"], font, canvas.fg, alpha=a, bg=canvas.bg)
    width = (x1 - x0) * 0.16 * a
    cy = y0 + 84
    draw.rounded_rectangle((S((x0 + x1) / 2 - width / 2), S(cy), S((x0 + x1) / 2 + width / 2), S(cy + 7)), S(4), fill=canvas.accent)
    return y0 + 124


def pill(draw, canvas, box, label, p, focus, size=44):
    if p <= 0:
        return
    s = ease_back(p)
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = (x1 - x0) * s, (y1 - y0) * s
    fill = canvas.accent if focus else canvas.soft
    text = (255, 255, 255) if focus else canvas.fg
    draw.rounded_rectangle((S(cx - w / 2), S(cy - h / 2), S(cx + w / 2), S(cy + h / 2)), S(h / 2 if h < 120 else 26), fill=fill)
    if p > 0.35:
        font = fit(draw, label, canvas, "heading", size, (x1 - x0) - 48, 750)
        put(draw, (cx, cy), label, font, text, alpha=clamp((p - 0.35) / 0.4), bg=fill)


def line(draw, points, colour, width, progress, dash=0):
    """Draw a polyline up to `progress` of its length, solid or dashed along the whole path."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    total = sum(lengths)
    stop = total * clamp(progress)
    if stop <= 0:
        return

    def at(d):
        for (a, b), seg in zip(zip(points, points[1:]), lengths):
            if d <= seg:
                f = 0 if seg == 0 else d / seg
                return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            d -= seg
        return points[-1]

    step = dash or max(4.0, total / 200)
    d = 0.0
    while d < stop:
        e = min(stop, d + step)
        if not dash or int(d // dash) % 2 == 0:
            a, b = at(d), at(e)
            draw.line((S(a[0]), S(a[1]), S(b[0]), S(b[1])), fill=colour, width=S(width))
        d = e


def dot(draw, centre, r, colour):
    x, y = centre
    draw.ellipse((S(x - r), S(y - r), S(x + r), S(y + r)), fill=colour)


def progress(t, at):
    return clamp((t - at) / 0.45)


# ---- drawings ---------------------------------------------------------------------------------------------


def draw_ladder(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    items = spec["items"]
    n = len(items)
    gap = (y1 - top - 20) / n
    h = min(110, gap * 0.72)
    width = (x1 - x0) * 0.62
    for i, label in enumerate(items):
        cy = y1 - gap * (i + 0.5)
        cx = x0 + width / 2 + (x1 - x0 - width) * (i / max(1, n - 1))
        if i:
            pcx = x0 + width / 2 + (x1 - x0 - width) * ((i - 1) / max(1, n - 1))
            pcy = y1 - gap * (i - 0.5)
            line(draw, [(pcx, pcy - h / 2), (cx, cy + h / 2)], c.muted, 5, progress(t, beats[i] - 0.25) * 1.3)
        pill(draw, c, (cx - width / 2, cy - h / 2, cx + width / 2, cy + h / 2), label, progress(t, beats[i]), i == n - 1)


def draw_timeline(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    items = [i.split("|", 1) if "|" in i else ["", i] for i in spec["items"]]
    n = len(items)
    rail = x0 + 120
    gap = (y1 - top - 30) / n
    end = top + 20 + gap * (n - 0.5)
    shown = max((i for i in range(n) if t >= beats[i]), default=-1)
    reach = top + 20 + gap * (shown + 0.5 + clamp((t - beats[max(shown, 0)]) / 0.45) * 0.0) if shown >= 0 else top
    line(draw, [(rail, top + 20), (rail, end)], c.soft, 8, 1)
    line(draw, [(rail, top + 20), (rail, max(top + 20, reach))], c.accent, 8, 1)
    for i, (when, what) in enumerate(items):
        p = progress(t, beats[i])
        if p <= 0:
            continue
        cy = top + 20 + gap * (i + 0.5)
        focus = i == n - 1
        dot(draw, (rail, cy), 20 * ease_back(p), c.accent if focus or i <= shown else c.muted)
        dot(draw, (rail, cy), 8 * ease_back(p), c.bg)
        a = ease_out(p)
        shift = 26 * (1 - a)
        if when:
            put(draw, (rail + 54 + shift, cy - 26), when, c.font("heading", 40, 800), c.accent, "lm", a, c.bg)
        font = fit(draw, what, c, "heading", 48, x1 - rail - 60, 700)
        put(draw, (rail + 54 + shift, cy + (18 if when else 0)), what, font, c.fg, "lm", a, c.bg)


def draw_journey(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    a_label, b_label = (spec["items"] + ["", ""])[:2]
    a = (x0 + 120, y1 - 140)
    b = (x1 - 120, top + 150)
    mid = ((a[0] + b[0]) / 2 - 160, (a[1] + b[1]) / 2 - 120)
    curve = [
        ((1 - u) ** 2 * a[0] + 2 * (1 - u) * u * mid[0] + u * u * b[0], (1 - u) ** 2 * a[1] + 2 * (1 - u) * u * mid[1] + u * u * b[1])
        for u in [k / 40 for k in range(41)]
    ]
    pa, pb = progress(t, beats[0]), progress(t, beats[-1])
    travel = clamp((t - beats[0] - 0.3) / max(0.6, beats[-1] - beats[0]))
    line(draw, curve, c.muted, 6, ease_out(travel), dash=22)
    for centre, label, p, focus in ((a, a_label, pa, False), (b, b_label, pb, True)):
        if p <= 0:
            continue
        r = 30 * ease_back(p)
        colour = c.accent if focus else c.fg
        dot(draw, centre, r, colour)
        dot(draw, centre, r * 0.4, c.bg)
        font = fit(draw, label, c, "heading", 54, 420, 800)
        put(draw, (centre[0], centre[1] + (64 if not focus else -64)), label, font, colour, "mm", ease_out(p), c.bg)
    if 0 < travel < 1:
        k = min(len(curve) - 1, round(ease_out(travel) * (len(curve) - 1)))
        dot(draw, curve[k], 16, c.accent)


def draw_stack(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    items = spec["items"]
    n = len(items)
    gap = min(130, (y1 - top - 20) / n)
    for i, label in enumerate(items):
        p = progress(t, beats[i])
        if p <= 0:
            continue
        drop = 160 * (1 - ease_out(p))
        width = (x1 - x0) * (0.92 - 0.1 * i / max(1, n - 1))
        cx, cy = (x0 + x1) / 2, y1 - gap * (i + 0.5) - drop
        pill(draw, c, (cx - width / 2, cy - gap * 0.4, cx + width / 2, cy + gap * 0.4), label, min(1, p * 1.2), i == n - 1)


def draw_cycle(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    items = spec["items"]
    n = len(items)
    cx, cy = (x0 + x1) / 2, (top + y1) / 2 + 10
    r = min(x1 - x0 - 240, y1 - top - 140) / 2
    w = min(320, 2 * r * math.sin(math.pi / n) - 30) if n > 2 else 320
    ring = clamp((t - beats[0]) / max(0.8, beats[-1] - beats[0] + 0.6))
    arc = [(cx + r * math.cos(-math.pi / 2 + 2 * math.pi * k / 90), cy + r * math.sin(-math.pi / 2 + 2 * math.pi * k / 90)) for k in range(91)]
    line(draw, arc, c.muted, 6, ease_out(ring))
    for i, label in enumerate(items):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
        pill(draw, c, (px - w / 2, py - 44, px + w / 2, py + 44), label, progress(t, beats[i]), i == n - 1, 40)


def draw_compare(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    mid = (x0 + x1) / 2
    rows = [i.split("|", 1) + [""] if "|" not in i else i.split("|", 1) for i in spec["items"]]
    heads = (spec.get("left") or "Before", spec.get("right") or "After")
    a = ease_out(t / 0.4)
    put(draw, ((x0 + mid) / 2, top + 30), heads[0], c.font("heading", 46, 800), c.muted, "mm", a, c.bg)
    put(draw, ((mid + x1) / 2, top + 30), heads[1], c.font("heading", 46, 800), c.accent, "mm", a, c.bg)
    line(draw, [(mid, top + 70), (mid, y1 - 10)], c.soft, 4, a)
    gap = min(130, (y1 - top - 90) / max(1, len(rows)))
    for i, (left, right) in enumerate(rows):
        cy = top + 110 + gap * (i + 0.5)
        p = progress(t, beats[i])
        w = mid - x0 - 36
        if left:
            pill(draw, c, (x0 + 8, cy - gap * 0.36, x0 + 8 + w, cy + gap * 0.36), left, p, False, 38)
        if right:
            pill(draw, c, (mid + 28, cy - gap * 0.36, mid + 28 + w, cy + gap * 0.36), right, clamp(p * 1.4 - 0.4), True, 38)


def draw_crossout(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    items = spec["items"]
    n = len(items)
    gap = min(150, (y1 - top - 20) / n)
    start = top + ((y1 - top) - gap * n) / 2
    for i, label in enumerate(items):
        p = progress(t, beats[i])
        if p <= 0:
            continue
        cy = start + gap * (i + 0.5)
        font = fit(draw, label, c, "heading", 76, x1 - x0 - 40, 800)
        a = ease_out(p)
        put(draw, ((x0 + x1) / 2, cy + 20 * (1 - a)), label, font, c.fg, "mm", a, c.bg)
        width = text_size(draw, label, font)[0] / SCALE
        strike = clamp((t - beats[i] - 0.35) / 0.3)
        if strike > 0:
            lx = (x0 + x1) / 2 - width / 2 - 14
            # one accent per frame: strikes in ink, only the last one in the brand colour
            line(draw, [(lx, cy + 4), (lx + (width + 28), cy - 6)], c.accent if i == n - 1 else c.fg, 10, ease_out(strike))


def draw_counter(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    start, value = float(spec.get("start", 0)), float(spec["value"])
    run = clamp((t - beats[0]) / float(spec.get("count_seconds", 1.2)))
    shown = start + (value - start) * ease_out(run)
    digits = f"{shown:,.0f}" if abs(value) >= 1 or value == 0 else f"{shown:.1f}"
    text = f"{spec.get('prefix', '')}{digits}{spec.get('suffix', '')}"
    cy = (top + y1) / 2 - 40
    p = progress(t, beats[0])
    font = fit(draw, text, c, "heading", 300, x1 - x0, 800)
    put(draw, ((x0 + x1) / 2, cy), text, font, c.accent, "mm", ease_out(p), c.bg)
    if spec.get("label"):
        lab = fit(draw, spec["label"], c, "heading", 64, x1 - x0, 700)
        put(draw, ((x0 + x1) / 2, cy + 190), spec["label"], lab, c.fg, "mm", ease_out(p), c.bg)


def draw_statement(draw, c, spec, t, beats):
    x0, y0, x1, y1 = c.box
    words = spec["items"]
    font_size = 92
    while True:
        font = c.font("heading", font_size, 800)
        lines, current = [], []
        for w in words:
            trial = " ".join(x.strip("*") for x in current + [w])
            if current and text_size(draw, trial, font)[0] > S(x1 - x0):
                lines.append(current)
                current = [w]
            else:
                current.append(w)
        lines.append(current)
        height = len(lines) * font_size * 1.22
        if height <= (y1 - y0) or font_size <= 40:
            break
        font_size -= 6
    y = (y0 + y1) / 2 - height / 2 + font_size * 0.6
    k = 0
    space = text_size(draw, " ", font)[0] / SCALE
    for row in lines:
        widths = [text_size(draw, w.strip("*"), font)[0] / SCALE for w in row]
        x = (x0 + x1) / 2 - (sum(widths) + space * (len(row) - 1)) / 2
        for w, width in zip(row, widths):
            p = progress(t, beats[k])
            if p > 0:
                lift = 30 * (1 - ease_back(p))
                key = w.startswith("*") and w.endswith("*")
                put(draw, (x, y + lift), w.strip("*"), font, c.accent if key else c.fg, "lm", ease_out(p), c.bg)
            x += width + space
            k += 1
        y += font_size * 1.22


def draw_stats(draw, c, spec, t, beats):
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    rows = [i.split("|", 1) if "|" in i else [i, ""] for i in spec["items"]]
    n = len(rows)
    gap = (y1 - top - 10) / n
    for i, (number, label) in enumerate(rows):
        p = progress(t, beats[i])
        if p <= 0:
            continue
        cy = top + gap * (i + 0.5)
        s = ease_back(p)
        h = gap * 0.8
        box = (x0, cy - h / 2 * s, x1, cy + h / 2 * s)
        draw.rounded_rectangle(tuple(S(v) for v in box), S(28), fill=c.soft)
        last = i == n - 1
        draw.rounded_rectangle((S(x0), S(box[1]), S(x0 + 14), S(box[3])), S(7), fill=c.accent if last else c.muted)
        if p > 0.3:
            a = clamp((p - 0.3) / 0.5)
            nfont = fit(draw, number, c, "heading", min(96, int(h * 0.55)), (x1 - x0) * 0.46, 800)
            put(draw, (x0 + 50, cy), number, nfont, c.accent if last else c.fg, "lm", a, c.soft)
            lfont = fit(draw, label, c, "heading", 42, (x1 - x0) * 0.46, 650)
            put(draw, (x0 + (x1 - x0) * 0.5, cy), label, lfont, c.fg, "lm", a, c.soft)


DRAW = {
    "ladder": draw_ladder, "timeline": draw_timeline, "journey": draw_journey, "stack": draw_stack,
    "cycle": draw_cycle, "compare": draw_compare, "crossout": draw_crossout, "counter": draw_counter,
    "statement": draw_statement, "stats": draw_stats,
}


# ---- timing ----------------------------------------------------------------------------------------------


def draw_growth(draw, c, spec, t, beats):
    """A rising line that reaches each milestone on its word; a soft fill under it, the last point in the accent."""
    top = title(draw, c, spec, t)
    x0, _, x1, y1 = c.box
    items = [i.split("|", 1) if "|" in i else ["", i] for i in spec["items"]]
    n = len(items)
    left, right, low, high = x0 + 70, x1 - 90, y1 - 110, top + 120
    curve = [(left + (right - left) * u, low - (low - high) * (u ** 2.2)) for u in [k / 60 for k in range(61)]]
    marks = [round(60 * (0.12 + 0.88 * (i / max(1, n - 1)))) if n > 1 else 60 for i in range(n)]
    reach = 0.0
    for i, b in enumerate(beats):
        p = clamp((t - b + 0.45) / 0.45)
        start = marks[i - 1] / 60 if i else 0
        reach = max(reach, start + (marks[i] / 60 - start) * ease_out(p))
    line(draw, [(left, low + 4), (right + 30, low + 4)], c.soft, 4, 1)
    if reach > 0:
        k = max(1, round(reach * 60))
        poly = [(S(x), S(y)) for x, y in curve[: k + 1]] + [(S(curve[k][0]), S(low)), (S(left), S(low))]
        draw.polygon(poly, fill=mix(c.bg, c.accent, 0.12))
        line(draw, curve, c.accent, 9, reach)
    for i, (when, what) in enumerate(items):
        p = progress(t, beats[i])
        if p <= 0:
            continue
        x, y = curve[marks[i]]
        focus = i == n - 1
        dot(draw, (x, y), 20 * ease_back(p), c.accent if focus else c.fg)
        dot(draw, (x, y), 8 * ease_back(p), c.bg)
        size = 50 if focus else 40
        font = fit(draw, what, c, "heading", size, 330, 800)
        ty = y - 62 if y - 62 > top + 40 else y + 62
        tx = min(max(x, x0 + 170), x1 - 170)
        put(draw, (tx, ty), what, font, c.accent if focus else c.fg, "mm", ease_out(p), c.bg)
        if when:
            put(draw, (tx, ty - 44 if ty < y else ty + 44), when, c.font("body", 34, 600), c.muted, "mm", ease_out(p), c.bg)


DRAW["growth"] = draw_growth


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace(",", ""))


def word_beats(items, words, anchor, seconds):
    """Reveal each item when its first distinctive word is spoken; fall back to an even build."""
    window = [w for w in words if anchor - 0.05 <= w["s"] <= anchor + seconds]
    beats, cursor = [], 0
    for item in items:
        label = item.split("|")[-1] if "|" in item else item
        wanted = [x for x in tokens(label.strip("*")) if len(x) > 2 or x.isdigit()] or tokens(label)
        hit = None
        for j in range(cursor, len(window)):
            spoken = tokens(window[j]["w"])
            if spoken and wanted and (spoken[0] == wanted[0] or spoken[0].rstrip("s") == wanted[0].rstrip("s")):
                hit = j
                break
        if hit is None:
            beats.append(None)
        else:
            beats.append(max(0.0, window[hit]["s"] - anchor - 0.08))
            cursor = hit + 1
    return even_fill(beats, seconds)


def even_fill(beats, seconds):
    n = len(beats)
    build = min(seconds * 0.7, 0.55 * n + 0.2)
    plan = [0.15 + build * i / max(1, n) for i in range(n)]
    out, last = [], -1.0
    for given, default in zip(beats, plan):
        value = given if given is not None else max(default, last + 0.3)
        value = max(value, last + 0.12)
        out.append(min(value, max(0.0, seconds - 0.6)))
        last = out[-1]
    return out


# ---- render ----------------------------------------------------------------------------------------------


def frames(spec, profile, assets):
    c = Canvas(profile, assets, spec.get("layout", "full"), spec.get("theme", "light"))
    kind = spec["kind"]
    if kind == "statement" and spec.get("text"):
        spec["items"] = spec["text"].split()
    if kind == "counter":
        spec["items"] = [str(spec["value"])]
    beats = spec.get("beats") or even_fill([None] * len(spec["items"]), spec["seconds"])
    for f in range(round(spec["seconds"] * FPS)):
        t = f / FPS
        image, draw = c.new()
        DRAW[kind](draw, c, spec, t, beats)
        yield c.finish(image)


def validate(spec):
    kind = spec.get("kind")
    if kind not in DRAW:
        raise ValueError(f"Choose a graphic kind: {', '.join(DRAW)}")
    if spec.get("layout", "full") not in SIZES:
        raise ValueError("Choose a full, split or square graphic layout.")
    if kind == "counter":
        float(spec.get("value", "x"))
    elif kind == "statement":
        if not (spec.get("text") or spec.get("items")):
            raise ValueError("A statement needs --text.")
    else:
        items = spec.get("items") or []
        low, high = (2, 2) if kind == "journey" else (1, 6)
        if not low <= len(items) <= high:
            raise ValueError(f"A {kind} takes {low} to {high} --item values." if low != high else "A journey takes exactly two --item values: from and to.")
    if not 1 <= float(spec.get("seconds", 0)) <= 12:
        raise ValueError("Choose a graphic length from 1 to 12 seconds.")


def render(spec, profile, assets, output):
    validate(spec)
    w, h = SIZES[spec.get("layout", "full")]
    output = Path(output).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
        "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for image in frames(dict(spec), profile, assets):
            proc.stdin.write(image.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    if proc.wait() != 0:
        raise RuntimeError(proc.stderr.read().decode(errors="replace")[-1500:])
    return output


def still(spec, profile, assets, output, at=None):
    """Write the drawing's finished state (or one moment) as a PNG for review."""
    validate(spec)
    spec = dict(spec)
    seconds = float(spec["seconds"])
    target = round((seconds - 0.05 if at is None else at) * FPS)
    for i, image in enumerate(frames(spec, profile, assets)):
        if i >= target:
            image.save(output)
            return Path(output)
    image.save(output)
    return Path(output)


def gallery(profile, assets, output, theme="light"):
    """One contact sheet with every kind drawn in this brand, for choosing and for the reference docs."""
    examples = [
        dict(kind="ladder", title="How it grew", items=["First post", "Trainer", "Speaker"]),
        dict(kind="timeline", title="Twenty years", items=["2006|Moved to Finland", "2020|Opened LinkedIn", "2026|Stages worldwide"]),
        dict(kind="journey", title="Starting over", items=["Home", "Finland"]),
        dict(kind="stack", title="What I built", items=["Skills", "Audience", "Offer"]),
        dict(kind="cycle", title="The flywheel", items=["Post", "Trust", "Clients"]),
        dict(kind="compare", title="Then and now", left="2020", right="2026", items=["No plan|Clear niche", "No clients|Thousands trained"]),
        dict(kind="crossout", items=["No plan", "No niche", "No clients"]),
        dict(kind="counter", value=25, start=0, label="employees"),
        dict(kind="statement", text="You don't have to figure it out *alone*"),
        dict(kind="stats", title="Six years later", items=["1,000s|founders trained", "10+|countries"]),
        dict(kind="growth", title="Sold out in 5 days", items=["Day 1|first sale", "Day 3|half full", "Day 5|sold out"]),
    ]
    tiles = []
    for spec in examples:
        spec.update(layout="split", seconds=3.0, theme=theme)
        validate(spec)
        last = None
        for last in frames(dict(spec), profile, assets):
            pass
        tile = last.resize((540, 480), Image.LANCZOS)
        ImageDraw.Draw(tile).text((14, 10), spec["kind"], fill=rgb(profile["accent"]))
        tiles.append(tile)
    cols = 6
    rows = -(-len(tiles) // cols)
    sheet = Image.new("RGB", (540 * cols + 12 * (cols + 1), 492 * rows + 12), (255, 255, 255))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, (12 + (i % cols) * 552, 12 + (i // cols) * 492))
    sheet.save(output)
    return Path(output)


def spec_from_args(args):
    spec = dict(kind=args.kind, layout=args.layout, theme=args.theme, seconds=args.seconds)
    if args.title:
        spec["title"] = args.title
    if args.item:
        spec["items"] = args.item
    if args.text:
        spec["text"] = args.text
    for key in ("value", "start", "prefix", "suffix", "label", "left", "right"):
        value = getattr(args, key, None)
        if value is not None:
            spec[key] = value
    return spec


def describe():
    return json.dumps(KINDS, indent=2)
