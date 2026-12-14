#!/usr/bin/env python3
"""diagram_plan.py: lay out a `diagram` beat from a scenario (no model call), judge whether a line needs a diagram, check clutter.

You choose the metaphor + the speaker's words; this file places every shape, label and arrow so it fits above the face.

usage (through edit.py: `edit.py studio diagram ...`, or `python3 -m studio.diagram_plan ...` from scripts/):
  --fit "Slowly, step by step, I built something of my own, then COVID took it."   -> YES (type + metaphors) or NO (+ what to use)
  --fit-file script.md
  plan scenario.json [--words words.json] [-o beat.json]
        scenario: {"idea", "beats":[{"text","at","role"?,"logo"?}], "punch", "punch_at", "metaphor"? (else auto-picked),
                   "theme"?, "title"?, "title_at"?, "kicker"?, "t0"?, "t1"?, "face_top"? (1180), extra per metaphor (axes, heavy...)}
  --check spec_or_beat.json   (every diagram beat; face top from the spec's face_track)
  --list                      (types -> metaphors -> roles)
"""
import json, math, re, sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "studio"
from studio import scenes_diagram as D
from studio.brand_world import C, worlds

LS = D.LS
C.set(worlds({"accent": "#E90D41", "ink": "#0F0F10", "paper": "#FAF8F4"})["brand-ink"])   # geometry only; colours are set per reel

# ═════════════════════════ what kind of idea -> which drawings ═════════════════════════
TYPES = {
 "journey":      (["road", "mountain", "bridge", "ladder", "timeline"], "getting from A to B (and the long way vs the short way)"),
 "process":      (["pipeline", "stairs", "gears", "dominoes"], "steps in order"),
 "cycle":        (["loop", "gears"], "what feeds what, again and again"),
 "comparison":   (["versus", "split", "scale", "doors"], "this vs that"),
 "before_after": (["versus", "bridge", "split"], "how it was -> how it is now"),
 "hierarchy":    (["tree", "stack"], "what sits under what / parts of a whole"),
 "cause_effect": (["dominoes", "pipeline"], "this causes that"),
 "matrix":       (["matrix"], "two axes, four boxes"),
 "spectrum":     (["spectrum"], "a range from one end to the other"),
 "balance":      (["scale"], "trade-off / what weighs more"),
 "narrowing":    (["funnel"], "many become few"),
 "layers":       (["iceberg", "stack", "inside"], "what you see vs what is under / inside"),
 "network":      (["hub"], "one thing connects many"),
 "growth":       (["garden", "stairs", "mountain"], "it grows over time"),
 "choice":       (["doors", "split"], "pick one of a few options"),
}
CUES = {
 "journey": r"\b(years?|days?|weeks?|months?|long|journey|road|path|moved|reach\w*|from .* to|until|ago)\b",
 "process": r"\b(first|second|third|step|steps|then|next|after that|finally)\b",
 "cycle": r"\b(again|repeat|loop|cycle|every day|daily|over and over)\b",
 "comparison": r"\b(vs|versus|instead|compare|whereas|difference|but|while)\b",
 "before_after": r"\b(before|after|now|used to|back then|today|old|new)\b",
 "hierarchy": r"\b(under|top|team|parts|levels?|layers?)\b",
 "cause_effect": r"\b(because|so that|which meant|leads? to|that's why|caused?)\b",
 "matrix": r"\b(2x2|quadrant|high .* low|fast .* slow)\b",
 "spectrum": r"\b(beginner|expert|level|range|from zero)\b",
 "balance": r"\b(balance|trade.?off|worth|price|cost|cheap|expensive)\b",
 "narrowing": r"\b(only|filter|out of|one of)\b",
 "layers": r"\b(inside|under the hood|hidden|behind|underneath|nobody saw)\b",
 "network": r"\b(connect\w*|people|network|introduc\w*|hub)\b",
 "growth": r"\b(grow\w*|built|scale\w*|more and more|followers|growth|compound)\b",
 "choice": r"\b(choose|chose|option|options|door|decide\w*|either)\b",
}
ANALOGY = r"\b(like|imagine|think of|it's as if|how|works?|system|framework|formula)\b"
NO_RULES = [
 (r"\b(comment|dm me|link in|follow|save this)\b", "call to action: keep the face on screen with a caption"),
 (r"\b(name is|called|i'm \w+)\b", "a name: use `logo` or `pills`"),
 (r"\b(look at|here's the|this is the post|screenshot)\b", "showing something real: use `screen` / `story3`"),
 (r"\b\d[\d,.]*\s*(%|k|x|\$|million|thousand|employees|branches|years)?\b", "a number claim: use `countup` / `keynote` (2+ numbers: `chart`)"),
]


def fit(text):
    """does this line need a diagram? YES only for storytelling / explaining a process or idea / a framework / an analogy"""
    t = text.lower(); words = re.findall(r"\w+", t)
    scores = {k: len(re.findall(p, t)) for k, p in CUES.items()}
    analog = len(re.findall(ANALOGY, t))
    best = sorted(scores.items(), key=lambda kv: -kv[1])
    top, n = best[0]
    reasons = []
    if len(words) < 8:
        return dict(fit="NO", why="too short to explain anything (< 8 words): one idea fits a pill / logo / flash", use_instead="pills / flash / logo")
    for pat, alt in NO_RULES:
        if re.search(pat, t) and n + analog < 2:
            return dict(fit="NO", why="the line is not an explanation", use_instead=alt)
    if n == 0 and analog == 0:
        return dict(fit="NO", why="no structure in the words (no steps, contrast, time, inside/outside, cause, growth or analogy)",
                    use_instead="a scene that SHOWS the thing (screen, logo, pills); a diagram here would be decoration")
    if n + analog < 2:
        return dict(fit="NO", why=f"weak: only one cue ({top if n else 'analogy'}); a diagram needs >= 3 beats of real structure",
                    use_instead="pills / ticklist / splitstep")
    if analog: reasons.append("analogy / explanation words")
    reasons.append(f"{top} cues x{n}")
    alts = [k for k, v in best[1:3] if v]
    return dict(fit="YES", type=top, metaphors=TYPES[top][0][:3], also=alts, why=", ".join(reasons),
                note="build it only if the reel has no stronger REAL visual for this line (screen > logo > diagram)")


# ═════════════════════════ layouts (canvas units = px, W x H) ═════════════════════════
def E(kind, **kw): kw["kind"] = kind; return {k: v for k, v in kw.items() if v is not None}
def lab(b): return b.get("text")
def at(b): return b.get("at")
def acc_i(B, default):
    for k, b in enumerate(B):
        if b.get("role") == "accent": return k
    return default
def logo(b): return b.get("logo")


def L_road(B, W, H, S):
    start, end = B[0], B[-1]; sc = [b for b in B if b.get("role") == "shortcut"]
    mids = [b for b in B[1:-1] if b.get("role") != "shortcut"]
    rows = max(2, len(mids) + 1); ytop, ybot = 110, H - 110
    ys = [ybot - (ybot - ytop) * r / (rows - 1) for r in range(rows)]
    el = [E("node", id="start", x=110, y=ys[0], label=lab(start), at=at(start), logo=logo(start))]
    pts = [(205, ys[0])]; turns = []
    for r in range(rows - 1):
        my = (ys[r] + ys[r + 1]) / 2
        if r % 2 == 0: pts += [(W - 170, ys[r]), (W - 80, my), (W - 170, ys[r + 1])]; turns.append((W - 80, my, "left"))
        else: pts += [(170, ys[r]), (80, my), (170, ys[r + 1])]; turns.append((80, my, "right"))
    going_right = (rows - 1) % 2 == 0
    ew = max(170, D.tw(lab(end), LS) + 70)
    ex = (W - 20 - ew / 2) if going_right else (20 + ew / 2)
    pts.append((ex - ew / 2 - 12, ys[-1]) if going_right else (ex + ew / 2 + 12, ys[-1]))
    el.append(E("road", id="road", pts=pts, at=S.get("road_at") or at(mids[0] if mids else end), draw=S.get("road_draw", 1.5), focus=False, w=46))
    for k, (b, (tx, ty, side)) in enumerate(zip(mids, turns)):
        el.append(E("pin", id=f"m{k}", x=tx, y=ty, label=lab(b), at=at(b), label_pos=side, dim=b.get("dim")))
    el.append(E("node", id="end", x=ex, y=ys[-1], label=lab(end), at=at(end), accent=None if sc else True, logo=logo(end)))
    if sc:
        el.append(E("arrow", id="short", **{"from": "start", "to": "end"}, bend=-.08, label=lab(sc[0]), at=at(sc[0]), accent=True, w=2.2, draw=.6, size=40))
    return el

def L_mountain(B, W, H, S):
    base = H - 40; mw, mh = W - 200, H - 150; x = W / 2
    el = [E("mountain", id="mt", x=x, y=base, w=mw, h=mh, at=at(B[0]) if B[0].get("role") == "ground" else None, focus=False)]
    peak = (x, base - mh); foot = (x - mw / 2 + 30, base - 10)
    trail = [foot, (x - mw * .3, base - mh * .35), (x - mw * .1, base - mh * .45), (x - mw * .16, base - mh * .7), (x - 10, peak[1] + 20)]
    el.append(E("path", id="trail", pts=trail, dashed=True, at=at(B[1]) if len(B) > 2 else at(B[0]), focus=False, draw=1.4))
    el.append(E("text", id="t0", x=foot[0] + 40, y=base + 42 if base + 42 < H - 10 else base - 30, label=lab(B[0]), at=at(B[0])))
    mids = B[1:-1]
    for k, b in enumerate(mids):
        f = (k + 1) / (len(mids) + 1); px = foot[0] + (peak[0] - foot[0]) * f; py = foot[1] + (peak[1] - foot[1]) * f
        el.append(E("pin", id=f"p{k}", x=px, y=py, label=lab(b), at=at(b), label_pos="left" if k % 2 == 0 else "right", dim=b.get("dim")))
    el.append(E("flag", id="flag", x=peak[0], y=peak[1] + 4, label=lab(B[-1]), at=at(B[-1]), accent=True))
    return el

def L_bridge(B, W, H, S):
    y = H * .42; ai = acc_i(B, len(B) - 2 if len(B) >= 3 else 1)
    el = [E("cliff", id="L", x=250, y=y, side="left", w=210, h=H - y - 30, label=lab(B[0]), at=at(B[0]), label_pos="top"),
          E("cliff", id="R", x=W - 250, y=y, side="right", w=210, h=H - y - 30, label=lab(B[-1]), at=at(B[-1]), label_pos="top")]
    gap = [b for k, b in enumerate(B[1:-1], 1) if k != ai]
    for k, b in enumerate(gap):
        el.append(E("text", id=f"g{k}", x=W / 2, y=y + 150 + k * 56, label=lab(b), at=at(b), dim=True))
    el.append(E("bridge", id="br", x0=250, x1=W - 250, y=y, depth=min(170, H - y - 60), label=lab(B[ai]), at=at(B[ai]), accent=True, label_pos="top"))
    return el

def L_ladder(B, W, H, S):
    x, y0, y1 = W * .36, 50, H - 30; n = len(B)
    el = [E("ladder", id="lad", x=x, y0=y0, y1=y1, w=150, n=n, at=at(B[0]), focus=False)]
    ai = acc_i(B, n - 1)
    for k, b in enumerate(B):
        ry = y1 - (y1 - y0) * (k + .5) / n
        el.append(E("pin", id=f"r{k}", x=x + 75, y=ry, r=11, label=lab(b), at=at(b), label_pos="right", accent=True if k == ai else None))
    return el

def L_pipeline(B, W, H, S):
    n = len(B); ai = acc_i(B, n - 1); el = []
    if n <= 3:
        pos = [(W * (k + .5) / n, H / 2) for k in range(n)]; cw = (W - 80) / n - 50
    else:
        rows = math.ceil(n / 2); ys = [90 + (H - 180) * r / max(1, rows - 1) for r in range(rows)]
        pos = []
        for k in range(n):
            r, c = divmod(k, 2); c = c if r % 2 == 0 else 1 - c
            pos.append((W * (.27 if c == 0 else .73), ys[r]))
        cw = W * .4
    nodes = []
    for k, (b, (x, y)) in enumerate(zip(B, pos)):
        w = min(cw, max(170, D.tw(lab(b), LS) + 70 + (70 if logo(b) else 0)))
        e = E("node", id=f"n{k}", x=x, y=y, w=w, label=lab(b), at=at(b), accent=True if k == ai else None, logo=logo(b), dim=b.get("dim")); nodes.append(e)
        if b.get("role") == "machine":
            gx = x + w / 2 - 22 if x > W / 2 else x - w / 2 + 22
            el.append(E("gear", id=f"gm{k}", x=gx, y=y - 52, r=34, teeth=9, at=at(b), focus=False))
    for k in range(n - 1):
        (x0, y0), (x1, y1) = pos[k], pos[k + 1]; a, bb = nodes[k], nodes[k + 1]
        if abs(y0 - y1) < 1:
            s = 1 if x1 > x0 else -1; p = [(x0 + s * a["w"] / 2 + 6, y0), (x1 - s * bb["w"] / 2 - 6, y1)]
        else:
            p = [(x0, y0 + 50), (x1, y1 - 50)]
        el.append(E("pipe", id=f"p{k}", pts=p, smooth=False, w=18, at=at(B[k + 1]), draw=.45, focus=False))
    return el + nodes

def L_stairs(B, W, H, S):
    n = len(B); ai = acc_i(B, n - 1); gap = 18; bw = (W - 200 - gap * (n - 1)) / n; base = H - 30; el = []
    for k, b in enumerate(B):
        h = 80 + (H - 260) * k / max(1, n - 1); x = 100 + bw / 2 + k * (bw + gap)
        el.append(E("block", id=f"s{k}", x=x, y=base - h / 2, w=bw - 22, h=h, depth=20, label=lab(b), at=at(b), label_pos="top",
                    accent=True if k == ai else None, logo=None))
    return el

def L_gears(B, W, H, S):
    n = len(B); r = min(120, (W - 140) / (n * 1.72) / 1.0); ai = acc_i(B, n - 1); el = []
    x0 = W / 2 - (n - 1) * r * 1.72 / 2
    for k, b in enumerate(B):
        y = H / 2 + (r * .55 if k % 2 else -r * .55)
        el.append(E("gear", id=f"g{k}", x=x0 + k * r * 1.72, y=y, r=r * (1.0 if k != ai else 1.08), teeth=10, spin=(40 if k % 2 == 0 else -40),
                    label=lab(b), at=at(b), label_pos="bottom" if k % 2 else "top", accent=True if k == ai else None))
    return el

def L_loop(B, W, H, S):
    n = len(B); r = min(W, H) / 2 - 95; cx, cy = W / 2, H / 2; ai = acc_i(B, n - 1)
    el = [E("loop", id="ring", x=cx, y=cy, r=r, at=S.get("ring_at") or at(B[0]), focus=False, draw=1.2)]
    for k, b in enumerate(B):
        a = -math.pi / 2 + 2 * math.pi * k / n
        el.append(E("node", id=f"n{k}", x=cx + r * math.cos(a), y=cy + r * math.sin(a), label=lab(b), at=at(b), accent=True if k == ai else None, logo=logo(b)))
    return el

def L_versus(B, W, H, S):
    left = [b for b in B if b.get("side") == "left"] or B[:len(B) // 2]
    right = [b for b in B if b.get("side") == "right"] or B[len(B) // 2:]
    el = [E("path", id="div", pts=[(W / 2, 40), (W / 2, H - 30)], dashed=True, smooth=False, focus=False)]
    for col, items, x in (("L", left, W * .25), ("R", right, W * .75)):
        el.append(E("text", id=f"{col}h", x=x, y=70, label=lab(items[0]), at=at(items[0]), size=40, dim=col == "L"))
        rest = items[1:]
        for k, b in enumerate(rest):
            y = 170 + (H - 240) * (k + .5) / max(1, len(rest))
            el.append(E("node", id=f"{col}{k}", x=x, y=y, w=W * .4, label=lab(b), at=at(b), dim=col == "L",
                        accent=True if (col == "R" and k == len(rest) - 1) else None, logo=logo(b)))
        if col == "L" and rest:
            for k, b in enumerate(rest):
                pass
    if S.get("strike_left") and len(left) > 1:
        el.append(E("cross", id="x", x=W * .25, y=170 + (H - 240) / 2, w=W * .36, h=60, strike=True, at=S["strike_left"]))
    return el

def L_split(B, W, H, S):
    o, a, g = B[0], B[1], B[2]
    el = [E("node", id="o", x=150, y=H / 2, label=lab(o), at=at(o), logo=logo(o))]
    el.append(E("path", id="pa", pts=[(250, H / 2 - 10), (420, 110), (560, H / 2 - 60), (680, 80), (W - 200, 90)], dashed=True, at=at(a), draw=1.2))
    el.append(E("node", id="a", x=W - 130, y=90, label=lab(a), at=at(a), dim=True))
    el.append(E("node", id="g", x=W - 150, y=H - 110, label=lab(g), at=at(g), accent=True, logo=logo(g)))
    el.append(E("arrow", id="pg", **{"from": "o", "to": "g"}, bend=-.05, at=at(g), accent=None, draw=.5))
    return el

def L_tree(B, W, H, S):
    root, kids = B[0], B[1:]; n = len(kids); ai = acc_i(B, None)
    el = [E("node", id="root", x=W / 2, y=110, label=lab(root), at=at(root), logo=logo(root), accent=True if ai == 0 else None)]
    for k, b in enumerate(kids):
        x = W * (k + .5) / n; y = H - 120
        el.append(E("node", id=f"c{k}", x=x, y=y, w=min(W / n - 24, max(150, D.tw(lab(b), LS) + 60)), label=lab(b), at=at(b), logo=logo(b),
                    accent=True if ai == k + 1 else None, dim=b.get("dim")))
        el.append(E("arrow", id=f"a{k}", **{"from": "root", "to": f"c{k}"}, bend=0, at=at(b), draw=.45, focus=False))
    return el

def L_dominoes(B, W, H, S):
    n = len(B); bw = min(170, (W - 120) / n - 30); el = []
    for k, b in enumerate(B):
        x = 70 + bw / 2 + k * ((W - 140 - bw) / max(1, n - 1)); h = 150 + 40 * k; y = H - 40 - h / 2
        last = k == n - 1
        el.append(E("block", id=f"d{k}", x=x, y=y, w=bw, h=h, depth=18, rot=0 if last else -10, label=lab(b), at=at(b),
                    label_pos="top", accent=True if last else None))
        if k: el.append(E("arrow", id=f"a{k}", **{"from": f"d{k - 1}", "to": f"d{k}"}, bend=.35, at=at(b), draw=.4, focus=False, head=16))
    return el

def L_matrix(B, W, H, S):
    cx, cy = W / 2, H / 2 + 10; gw, gh = W - 150, H - 120; ai = acc_i(B, 1)
    ax = S.get("axes", {})
    el = [E("grid2", id="g", x=cx, y=cy, w=gw, h=gh, at=S.get("grid_at") or at(B[0]), focus=False)]
    if ax.get("x"): el += [E("text", id="xl", x=cx - gw / 2 + 80, y=cy + gh / 2 + 4, label=ax["x"][0], dim=True, size=30, at=S.get("grid_at") or at(B[0])),
                           E("text", id="xr", x=cx + gw / 2 - 80, y=cy + gh / 2 + 4, label=ax["x"][1], dim=True, size=30, at=S.get("grid_at") or at(B[0]))]
    if ax.get("y"): el += [E("text", id="yb", x=cx + 90, y=cy + gh / 2 - 20, label=ax["y"][0], dim=True, size=30, at=S.get("grid_at") or at(B[0])),
                           E("text", id="yt", x=cx + 90, y=cy - gh / 2 + 34, label=ax["y"][1], dim=True, size=30, at=S.get("grid_at") or at(B[0]))]
    q = [(cx - gw / 4, cy - gh / 4), (cx + gw / 4, cy - gh / 4), (cx - gw / 4, cy + gh / 4), (cx + gw / 4, cy + gh / 4)]
    for k, b in enumerate(B[:4]):
        el.append(E("node", id=f"q{k}", x=q[k][0], y=q[k][1], w=gw / 2 - 60, label=lab(b), at=at(b), accent=True if k == ai else None, dim=b.get("dim")))
    return el

def L_spectrum(B, W, H, S):
    y = H * .55; x0, x1 = 90, W - 90
    el = [E("spectrum", id="sp", x0=x0, x1=x1, y=y, at=at(B[0]), focus=False),
          E("text", id="lo", x=x0 + 60, y=y + 80, label=lab(B[0]), at=at(B[0]), dim=True),
          E("text", id="hi", x=x1 - 60, y=y + 80, label=lab(B[-1]), at=at(B[-1]))]
    mk = next((b for b in B if b.get("role") == "marker"), None)
    mx0 = x0 + (x1 - x0) * S.get("from", .15); mx1 = x0 + (x1 - x0) * S.get("to", .88)
    if mk:
        el.append(E("marker", id="mk", x=mx0, y=y, to_x=mx1, move_at=S.get("move_at") or at(B[-1]), label=lab(mk), at=at(mk), accent=True, label_pos="top"))
    for k, b in enumerate([b for b in B[1:-1] if b.get("role") != "marker"]):
        el.append(E("text", id=f"m{k}", x=x0 + (x1 - x0) * (k + 1) / 3, y=y - 90, label=lab(b), at=at(b), dim=True))
    return el

def L_scale(B, W, H, S):
    x, y, w = W / 2, 110, min(600, W - 320); heavy = 1 if S.get("heavy", "right") == "right" else -1
    el = [E("scale", id="sc", x=x, y=y, w=w, h=H - 300, left=lab(B[0]), right=lab(B[1]), at=at(B[0]), tilt=9 * heavy, tilt_at=at(B[2]) if len(B) > 2 else at(B[1]))]
    if len(B) > 2:
        el.append(E("tag", id="v", x=x, y=H - 80, label=lab(B[2]), at=at(B[2]), accent=True))
    return el

def L_funnel(B, W, H, S):
    x = W / 2; fy = 140; fh = H - 330; ins = B[:-1]
    el = [E("funnel", id="f", x=x, y=fy, w=min(620, W - 220), h=fh, at=at(B[0]), focus=False, label_pos="none")]
    for k, b in enumerate(ins):
        tx = x + (k - (len(ins) - 1) / 2) * min(250, (W - 120) / max(1, len(ins)))
        el.append(E("text", id=f"i{k}", x=tx, y=56 + (k % 2) * 0, label=lab(b), at=at(b), dim=True))
    el.append(E("node", id="out", x=x, y=fy + fh + 90, label=lab(B[-1]), at=at(B[-1]), accent=True, logo=logo(B[-1])))
    return el

def L_iceberg(B, W, H, S):
    wy = H * .34; x = W * .36
    vis = [b for b in B if b.get("role") == "visible"] or B[:1]; hid = [b for b in B if b not in vis]
    el = [E("water", id="wl", x0=30, x1=W - 30, y=wy, depth=H - wy, at=at(B[0]), focus=False),
          E("berg", id="bg", x=x, y=wy, w=430, top=min(wy - 60, 170), bot=H - wy - 70, at=at(B[0]), focus=False)]
    sz = S.get("_lsz", LS); vx = W * .74
    for k, b in enumerate(vis):
        el.append(E("text", id=f"v{k}", x=vx, y=wy - 50 - k * sz * 1.7, label=lab(b), at=at(b)))
    ai = acc_i(hid, len(hid) - 1)
    lw = max([D.tw(lab(b), sz, S.get("_font", "IT")) for b in hid] or [100])
    for k, b in enumerate(hid):
        y = wy + 90 + (H - wy - 200) * k / max(1, len(hid) - 1) if len(hid) > 1 else wy + 160
        el.append(E("pin", id=f"h{k}", x=min(W * .66, W - 50 - lw - 30), y=y, r=10, label=lab(b), at=at(b), label_pos="right", accent=True if k == ai else None))
    return el

def L_stack(B, W, H, S):
    n = len(B); ai = acc_i(B, n - 1); x = W * .36; el = []
    step = (H - 120) / n
    for k, b in enumerate(B):
        y = H - 70 - k * step
        el.append(E("slab", id=f"l{k}", x=x, y=y, w=420, h=min(130, step * 1.2), thick=22, label=lab(b), at=at(b), label_pos="right",
                    accent=True if k == ai else None))
    return el

def L_hub(B, W, H, S):
    ci = next((k for k, b in enumerate(B) if b.get("role") in ("core", "accent")), 0); core = B[ci]; rest = [b for k, b in enumerate(B) if k != ci]
    cx, cy = W / 2, H / 2; rx, ry = W / 2 - 170, H / 2 - 80
    el = [E("node", id="core", x=cx, y=cy, label=lab(core), at=at(core), accent=True, logo=logo(core))]
    for k, b in enumerate(rest):
        a = -math.pi / 2 + 2 * math.pi * k / len(rest)
        el.append(E("node", id=f"s{k}", x=cx + rx * math.cos(a), y=cy + ry * math.sin(a), label=lab(b), at=at(b), logo=logo(b)))
        el.append(E("arrow", id=f"sp{k}", **{"from": "core", "to": f"s{k}"}, bend=0, dashed=True, at=at(b), focus=False, draw=.4))
    return el

def L_garden(B, W, H, S):
    x, y, h = W * .42, H - 50, H - 150
    el = [E("plant", id="pl", x=x, y=y, h=h, label=lab(B[0]), at=at(B[0]), label_pos="bottom" if y + 50 < H else "none", focus=False, draw=1.0)]
    if y + 50 >= H: el.append(E("text", id="seed", x=x - 260, y=y - 10, label=lab(B[0]), at=at(B[0]), dim=True))
    mids = B[1:-1]
    for k, b in enumerate(mids):
        f = (k + 1) / (len(mids) + 1); ly = y - h * f * .9; side = "right" if k % 2 == 0 else "left"
        el.append(E("leaf", id=f"lf{k}", x=x + (6 if side == "right" else -6), y=ly, s=110, side=side, label=lab(b), at=at(b)))
    el.append(E("pin", id="top", x=x, y=y - h - 4, r=22, label=lab(B[-1]), at=at(B[-1]), accent=True, label_pos="right"))
    el.append(E("burst", id="bu", x=x, y=y - h - 4, r0=36, r1=62, n=10, at=at(B[-1]), focus=False, draw=.4))
    return el

def L_doors(B, W, H, S):
    n = len(B); ai = acc_i(B, n - 1); el = []
    for k, b in enumerate(B):
        x = W * (k + .5) / n
        el.append(E("door", id=f"d{k}", x=x, y=H - 90, w=min(150, W / n - 70), h=H - 200, label=lab(b), at=at(b),
                    accent=True if k == ai else None, open_at=(S.get("open_at") or at(b)) if k == ai else None, dim=None if k == ai else True))
    return el

def L_inside(B, W, H, S):
    cont = next((b for b in B if b.get("role") == "container"), B[0]); core = next((b for b in B if b.get("role") == "core"), B[1])
    others = [b for b in B if b is not cont and b is not core]
    inside = [b for b in others if b.get("role") != "outside"]; outside = [b for b in others if b.get("role") == "outside"]
    mw, mh = W - 260, H - 240; mx, my = W / 2, 40 + mh / 2
    el = [E("monitor", id="mon", x=mx, y=my, w=mw, h=mh, label=lab(cont), at=at(cont), focus=False)]
    el.append(E("gear", id="core", x=mx - mw * .22, y=my - 10, r=min(110, mh * .32), teeth=11, label=lab(core), at=at(core), accent=True, label_pos="bottom"))
    for k, b in enumerate(inside):
        el.append(E("node", id=f"i{k}", x=mx + mw * .2, y=my - mh * .18 + k * 110, w=mw * .4, label=lab(b), at=at(b), logo=logo(b)))
    for k, b in enumerate(outside):
        el.append(E("tag", id=f"o{k}", x=W - 150, y=50 + k * 100, label=lab(b), at=at(b)))
    return el

def L_timeline(B, W, H, S):
    n = len(B); y = H * .52; x0, x1 = 60, W - 40; ai = acc_i(B, n - 1)
    el = [E("timeline", id="tl", x0=x0, x1=x1, y=y, n=n, at=at(B[0]), focus=False)]
    for k, b in enumerate(B):
        x = x0 + (x1 - x0) * (k + .5) / n
        el.append(E("pin", id=f"t{k}", x=x, y=y, r=13, label=lab(b), at=at(b), label_pos="top" if k % 2 == 0 else "bottom", accent=True if k == ai else None))
    return el


LAYOUTS = {k[2:]: v for k, v in globals().items() if k.startswith("L_")}
ROLES = {"road": "start=first, end=last, role shortcut (accent arrow)", "split": "3 beats: origin, long way (dim), better way (accent)",
         "versus": "side left|right (first of each side = header)", "scale": "left, right, verdict (tilts toward `heavy`)",
         "spectrum": "first = low end, last = high end, role marker slides (`from`,`to` 0..1, `move_at`)",
         "iceberg": "role visible (above water), rest hidden below", "hub": "role core", "inside": "role container, core, outside",
         "pipeline": "role machine (adds a gear)", "matrix": "4 quadrant beats TL TR BL BR, `axes` {x:[lo,hi], y:[lo,hi]}",
         "doors": "role accent opens (`open_at`)", "bridge": "first + last = cliffs, role accent (else 2nd last) = the bridge, rest = the gap"}


def pick(S):
    if S.get("metaphor"): return S["metaphor"], "chosen by Claude"
    text = " ".join([S.get("idea", "")] + [b.get("text", "") for b in S["beats"]])
    f = fit(text)
    if f["fit"] == "YES":
        n = len(S["beats"]); opts = f["metaphors"]
        for m in opts:
            if m == "split" and n != 3: continue
            if m == "matrix" and n != 4: continue
            if m == "scale" and n not in (2, 3): continue
            return m, f"auto: {f['type']} ({f['why']}); other options: {', '.join(x for x in opts if x != m)}"
    return ("pipeline" if len(S["beats"]) >= 3 else "split"), "auto fallback: no clear structure cue (prefer naming a metaphor)"


def plan(S, words=None):
    m, why = pick(S)
    if m not in LAYOUTS: raise SystemExit(f"unknown metaphor {m}; have: {', '.join(sorted(LAYOUTS))}")
    b = {"type": "diagram", "theme": S.get("theme", "glass"), "face_top": S.get("face_top", 1180)}
    for k in ("t0", "t1", "title", "title_at", "kicker", "punch", "punch_at", "box", "y", "label_size", "fig"):
        if k in S: b[k] = S[k]
    A = D.areas(b); _, _, W, H = A["canvas"]
    th = D._themes()[b["theme"]]; S = dict(S, _lsz=b.get("label_size", round(LS * th.get("lsz", 1))), _font=th["font"])
    b["elements"] = LAYOUTS[m](S["beats"], W, H, S)
    b["_plan"] = {"metaphor": m, "why": why, "canvas": [W, H]}
    if words and ("t0" not in b or "t1" not in b):
        ts = [word_time(words, e["at"]) for e in b["elements"] if e.get("at") is not None]
        if "t0" not in b: b["t0"] = round(max(0, min(ts) - .35), 2)
        if "t1" not in b:
            tp = word_time(words, b["punch_at"]) if b.get("punch") else max(ts)
            b["t1"] = round(tp + .6 + .22 * len(b.get("punch", "x").split()) + .25, 2)
    return b


def word_time(words, w):
    if isinstance(w, (int, float)): return float(w)
    m = re.match(r"^(.+?)(?:#(\d+))?([+-][0-9.]+)?$", w); key, k, o = m.group(1), int(m.group(2) or 1), float(m.group(3) or 0)
    n = 0
    for x in words:
        if re.sub(r"[^\w.]", "", x["word"].lower()).strip(".") == re.sub(r"[^\w.]", "", key.lower()).strip("."):
            n += 1
            if n == k: return x["start"] + o
    raise SystemExit(f"word not found: {w}")


# ═════════════════════════ check ═════════════════════════
def face_top_at(spec, t0, t1):
    """highest face top on screen during [t0, t1] (None = hidden the whole time, 0 = full-frame face)"""
    ft = sorted(spec.get("face_track", []), key=lambda f: f["t"]); tops = []
    cur = None
    for f in ft:
        if f["mode"] == "wash": continue
        top = {"card": lambda: f["box"][1], "split": lambda: f.get("top", 960), "hide": lambda: None, }.get(f["mode"], lambda: 0)()
        if f["t"] <= t0 + .05: cur = top
        elif f["t"] < t1: tops.append(top)
    tops.append(cur)
    tops = [x for x in tops if x is not None]
    return min(tops) if tops else None


def check(b, spec=None, words=None):
    bad, warn = [], []
    th = D._themes()[b.get("theme", "glass")]; size = b.get("label_size", round(LS * th.get("lsz", 1)))
    A = D.areas(b); bx, by, bw, bh = A["box"]; _, cy, W, H = A["canvas"]
    G = D.shapes(b["elements"]); labs = []
    for g in G:
        e = g["e"]; lb = D.label_box(g, e.get("size", size), th["font"])
        if lb:
            labs.append((e.get("id", e["kind"]), str(e["label"]), lb[3], e.get("size", size)))
            nw = len(str(e["label"]).split())
            if nw > 3: warn.append(f"label '{e['label']}' has {nw} words (<= 3: short labels in his words)")
            if e.get("size", size) < 30: bad.append(f"label '{e['label']}' is {e.get('size', size)} px (min 30 for phones)")
        x0, y0, x1, y1 = g["bbox"]
        if x0 < -10 or y0 < -10 or x1 > W + 10 or y1 > H + 10:
            warn.append(f"{e.get('id', e['kind'])} ({e['kind']}) reaches outside the canvas {W:.0f}x{H:.0f}: bbox {x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}")
    if len(labs) > 7: bad.append(f"clutter: {len(labs)} labels (max 7: one idea per drawing)")
    if len(G) > 14: warn.append(f"{len(G)} elements: busy; can it say the same with fewer?")
    for i in range(len(labs)):
        a = labs[i][2]
        if a[0] < 14 or a[2] > W - 14 or a[1] < 6 or a[3] > H + 4:
            bad.append(f"label '{labs[i][1]}' leaves the canvas (box {a[0]:.0f},{a[1]:.0f},{a[2]:.0f},{a[3]:.0f}; canvas {W:.0f}x{H:.0f})")
        for j in range(i + 1, len(labs)):
            c = labs[j][2]
            if a[0] < c[2] + 8 and c[0] < a[2] + 8 and a[1] < c[3] + 4 and c[1] < a[3] + 4:
                bad.append(f"labels overlap: '{labs[i][1]}' x '{labs[j][1]}'")
    acc = sum(1 for e in b["elements"] if e.get("accent"))
    if acc > 1: bad.append(f"{acc} accent elements (exactly ONE accent element)")
    if acc == 0: warn.append("no accent element: mark the destination / flaw with accent: true")
    if b.get("punch") and len(b["punch"].replace("*", "").split()) > 6: warn.append("punch > 6 words")
    if b.get("punch") and not b.get("punch_at"): bad.append("punch without punch_at")
    bottom = by + bh
    if spec is not None and "t0" in b:
        ft = face_top_at(spec, b["t0"], b["t1"])
        if ft == 0: bad.append("the face is FULL-FRAME during the diagram: use a card or split below it")
        elif ft is not None and bottom > ft - 60: bad.append(f"diagram box bottom {bottom:.0f} is within 60 px of the face top {ft:.0f} (set face_top={ft:.0f})")
        elif ft is not None and ft - bottom > 260: warn.append(f"{ft - bottom:.0f} px empty between the diagram and the face: raise face_top to {ft:.0f}")
    if by < 120: bad.append(f"box top {by} < 120 (Instagram top UI)")
    if words is not None:
        ts = sorted(word_time(words, e["at"]) for e in b["elements"] if e.get("at") is not None)
        gaps = [round(b2 - a2, 2) for a2, b2 in zip(ts, ts[1:]) if 0 < b2 - a2 < .3]
        if gaps: warn.append(f"landings closer than 0.3 s ({gaps}): merge them or move one to a later word")
        if ts and "t0" in b and ts[-1] > b["t1"]: bad.append("an element lands after t1")
        for e in b["elements"]:
            if e.get("label") and e.get("at") is not None and "t1" in b:
                on = b["t1"] - word_time(words, e["at"]) - .1; need = .6 + .22 * len(str(e["label"]).split())
                if on < need: bad.append(f"readcheck: '{e['label']}' on {on:.2f}s, needs {need:.2f}s (move t1 later or land it earlier)")
        if b.get("punch") and b.get("punch_at") and "t1" in b:
            on = b["t1"] - word_time(words, b["punch_at"]); need = .6 + .22 * len(b["punch"].split())
            if on < need: bad.append(f"readcheck: punch on {on:.2f}s, needs {need:.2f}s")
    return bad, warn


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): print(__doc__); return
    if a[0] == "--list":
        for t, (ms, d) in TYPES.items(): print(f"{t:13s} {d}\n{'':13s} -> {', '.join(ms)}")
        print("\nroles:"); [print(f"  {k:9s} {v}") for k, v in ROLES.items()]
        print("\nthemes:", ", ".join(D._themes()), "\nkinds:", ", ".join(sorted(D.KINDS))); return
    if a[0] in ("--fit", "fit", "--fit-file"):
        text = Path(a[1]).read_text() if a[0] == "--fit-file" else " ".join(a[1:])
        lines = [x for x in re.split(r"(?<=[.!?])\s+|\n+", text) if x.strip()] if a[0] == "--fit-file" else [text]
        for ln in lines:
            r = fit(ln); print(json.dumps({"line": ln.strip()[:90], **r}, ensure_ascii=False))
        return
    words = None
    if "--words" in a:
        k = a.index("--words"); words = json.load(open(a[k + 1]))["words"]; del a[k:k + 2]
    if a[0] in ("--check", "check"):
        spec = json.load(open(a[1])); beats = [spec] if spec.get("type") == "diagram" else [x for x in spec.get("beats", []) if x["type"] == "diagram"]
        if words is None and spec.get("words"):
            wp = Path(spec["words"]); wp = wp if wp.is_absolute() else Path(a[1]).parent / wp
            if wp.exists(): words = json.load(open(wp))["words"]
        fails = 0
        for b in beats:
            bad, warn = check(b, spec if "face_track" in spec else None, words)
            tag = b.get("title") or b.get("_plan", {}).get("metaphor") or f"t0={b.get('t0')}"
            print(f"[{'FAIL' if bad else 'PASS'}] diagram '{tag}' ({b.get('theme', 'glass')}, {len(b['elements'])} elements)")
            for x in bad: print("   FAIL", x)
            for x in warn: print("   warn", x)
            fails += bool(bad)
        sys.exit(1 if fails else 0)
    if a[0] == "plan":
        S = json.load(open(a[1])); b = plan(S, words)
        out = a[a.index("-o") + 1] if "-o" in a else None
        bad, warn = check(b, None, words)
        js = json.dumps(b, indent=1, ensure_ascii=False)
        if out: Path(out).write_text(js); print("wrote", out)
        else: print(js)
        print(f"metaphor: {b['_plan']['metaphor']} ({b['_plan']['why']})", file=sys.stderr)
        for x in bad: print("FAIL", x, file=sys.stderr)
        for x in warn: print("warn", x, file=sys.stderr)
        return
    print(__doc__)


if __name__ == "__main__":
    main()
