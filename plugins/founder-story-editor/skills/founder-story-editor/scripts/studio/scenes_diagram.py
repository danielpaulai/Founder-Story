"""The `diagram` beat: a NEW teaching drawing for this line (Stage Lab draw-new grammar, Purely Personal), drawn in motion.

Given as STRUCTURED DATA (not raw SVG): a list of elements from a shape library, each landing on its spoken word. It draws
itself: strokes write on behind a glowing pen tip, a soft light follows the pen and lifts the dot grid under it, fills bloom,
labels rise, the camera pushes / pans to the part being said (deterministic), the plane sits in a slight 3D tilt with parallax
layers, then ONE accent element blooms and a punch line lands while everything else dims.

Write it by hand, or let `diagram_plan.py` lay it out from a scenario (pick the metaphor + the speaker's words).

beat keys: t0, t1, elements [...], theme glass|chalk|neon|blueprint|paper (default glass), title, title_at, kicker,
  punch ("Lost *everything*": *word* = accent), punch_at, face_top (top of the face card / split under it, default 1180)
  or box [x,y,w,h], camera (true), tilt (true), grid (true), label_size (34, min 30), lift.
element keys: kind (see KINDS), id, at (spoken word, number, or omitted = drawn at t0 as the ground), label (<= 3 words,
  "\\n" = 2 lines), label_pos top|bottom|left|right|in|none, lx/ly (label override), accent (exactly ONE element),
  dim (quiet label), draw (seconds to draw), focus (false = camera ignores it), + the kind's own geometry keys.
Deterministic: one per-frame property-setter driver; no Math.random / Date.
"""
import json, math, re
from .common import C, esc, P, asset

LS = 34          # default label px (>= 30: phone readable)


def _rgbf(h): return [int(h.lstrip("#")[k:k + 2], 16) / 255 for k in (0, 2, 4)]
def f1(v): return f"{v:.1f}"


# ═════════════════════════ themes (built per reel from the palette) ═════════════════════════
def _themes():
  return {
 # premium default: light ink with glow, frosted glass fills, dot grid lit by the pen
 "glass": dict(ink=f"{C.N('#F5F2EC')}", sw=3, lab=f"{C.N('#F5F2EC')}", dim=C.WMUTE, halo=C.HALO, font="IT", fw=700, up=False,
   ft="rgba(255,255,255,.17)", fb="rgba(255,255,255,.035)", fd="rgba(255,255,255,.05)", fl="rgba(255,255,255,.13)",
   solid=f"{C.N('#F5F2EC')}", road=f"{C.N('#2A2420')}", rim="rgba(255,255,255,.16)", pin="#141110", hot=f"{C.T('#FFE6CC')}", glow=(3.2, .55),
   grid="dots", gridc="rgba(255,255,255,.09)", gridhi=f"{C.T('#FFD6AA', .55)}", panel=None, rough=False, hatch=False, onacc=f"{C.N('#1B0E06')}"),
 # ink-on-dark chalk: rough chalky strokes, hatched fills, serif hand labels
 "chalk": dict(ink=f"{C.N('#ECE6DA')}", sw=3.4, lab=f"{C.N('#F1ECE2')}", dim=C.WMUTE, halo=C.HALO, font="IS", fw=400, up=False, lsz=1.3,
   ft=f"{C.N('#ECE6DA', .10)}", fb=f"{C.N('#ECE6DA', .03)}", fd=f"{C.N('#ECE6DA', .04)}", fl=f"{C.N('#ECE6DA', .08)}",
   solid=f"{C.N('#ECE6DA')}", road=f"{C.N('#221E1B')}", rim=f"{C.N('#ECE6DA', .22)}", pin="#141110", hot="#FFFFFF", glow=(1.6, .30),
   grid="none", gridc="rgba(255,255,255,.0)", gridhi="rgba(255,255,255,.0)", panel=None, rough=True, hatch=True, onacc=f"{C.N('#1B0E06')}"),
 # neon line: thin hot lines, double bloom, no fills, glowing labels
 "neon": dict(ink=f"{C.T('#FFE9D6')}", sw=2.6, lab=f"{C.N('#FFF4EA')}", dim=C.WMUTE, halo=C.HALO, font="IT", fw=600, up=False,
   ft=f"{C.T('#FFBE8C', .07)}", fb=f"{C.T('#FFBE8C', .0)}", fd=f"{C.T('#FFBE8C', .03)}", fl=f"{C.T('#FFBE8C', .06)}",
   solid=f"{C.T('#FFE9D6')}", road=f"{C.N('#1A1311')}", rim=f"{C.T('#FFC8A0', .55)}", pin="#0B0A09", hot="#FFFFFF", glow=(7, 1.9), bloom=True,
   grid="lines", gridc=f"{C.T('#FFA064', .07)}", gridhi=f"{C.T('#FFAA6E', .45)}", panel=None, rough=False, hatch=False, onacc=f"{C.N('#1B0E06')}"),
 # blueprint: navy drafting sheet (soft edges), pale blue lines, mono uppercase labels, dimension ticks
 "blueprint": dict(ink="#D4E4FF", sw=2.4, lab="#E6F0FF", dim="#8FA6C8", halo="#0E1A2C", font="JB", fw=500, up=True, lsz=.88,
   ft="rgba(170,200,255,.16)", fb="rgba(170,200,255,.04)", fd="rgba(170,200,255,.05)", fl="rgba(170,200,255,.12)",
   solid="#D4E4FF", road="#14233A", rim="rgba(180,210,255,.35)", pin="#0E1A2C", hot="#FFFFFF", glow=(2.4, .45),
   grid="lines", gridc="rgba(150,190,255,.10)", gridhi="rgba(190,220,255,.55)", panel="blueprint", rough=False, hatch=False, onacc=f"{C.N('#1B0E06')}"),
 # paper card ABOVE the face (light cards above the speaker, never behind): ink on cream, Stage Lab palette
 "paper": dict(ink="#17171B", sw=2.6, lab="#17171B", dim="#6B6B74", halo="#F7F6F3", font="IT", fw=700, up=False,
   ft=f"{C.N('#E8E4DC')}", fb=f"{C.N('#E8E4DC')}", fd=f"{C.N('#D9D3C8')}", fl=f"{C.N('#F0EDE6')}", solid="#17171B", road=f"{C.N('#E2DCD1')}", rim="#17171B",
   pin="#F7F6F3", hot=f"{C.T('#F4863F')}", glow=(0, 0), grid="dots", gridc="rgba(23,23,27,.10)", gridhi=f"{C.T('#F4863F', .45)}",
   panel="paper", rough=False, hatch=False, onacc="#FFFFFF"),
  }


# ═════════════════════════ geometry helpers ═════════════════════════
def tw(text, size, font="IT"):
    """estimated label width (px) for the clutter / overlap check"""
    k = {"IT": .56, "IS": .44, "JB": .62}.get(font, .56)
    return max(len(l) for l in str(text).split("\n")) * size * k

def rr(x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    return (f"M{f1(x + r)},{f1(y)}H{f1(x + w - r)}A{r},{r} 0 0 1 {f1(x + w)},{f1(y + r)}V{f1(y + h - r)}A{r},{r} 0 0 1 {f1(x + w - r)},{f1(y + h)}"
            f"H{f1(x + r)}A{r},{r} 0 0 1 {f1(x)},{f1(y + h - r)}V{f1(y + r)}A{r},{r} 0 0 1 {f1(x + r)},{f1(y)}Z")

def circ(cx, cy, r): return f"M{f1(cx - r)},{f1(cy)}a{r},{r} 0 1 0 {f1(2 * r)},0a{r},{r} 0 1 0 {f1(-2 * r)},0"

def poly(pts, closed=False):
    return "M" + "L".join(f"{f1(x)},{f1(y)}" for x, y in pts) + ("Z" if closed else "")

def smooth(pts, closed=False, k=1.0):
    """Catmull-Rom through the points -> cubic Bezier path"""
    n = len(pts)
    if n < 3: return poly(pts, closed)
    def g(i): return pts[i % n] if closed else pts[max(0, min(n - 1, i))]
    d = f"M{f1(pts[0][0])},{f1(pts[0][1])}"
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = g(i - 1), g(i), g(i + 1), g(i + 2)
        c1 = (p1[0] + (p2[0] - p0[0]) * k / 6, p1[1] + (p2[1] - p0[1]) * k / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) * k / 6, p2[1] - (p3[1] - p1[1]) * k / 6)
        d += f"C{f1(c1[0])},{f1(c1[1])} {f1(c2[0])},{f1(c2[1])} {f1(p2[0])},{f1(p2[1])}"
    return d + ("Z" if closed else "")

def plen(pts): return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
def bbp(pts, pad=0):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)
def cen(bb): return ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)

def edge(bb, toward, gap=12):
    """point on bbox edge (plus gap) on the ray from its centre toward a point"""
    cx, cy = cen(bb); dx, dy = toward[0] - cx, toward[1] - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6: return (cx, cy)
    hw, hh = (bb[2] - bb[0]) / 2 + gap, (bb[3] - bb[1]) / 2 + gap
    s = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
    return (cx + dx * s, cy + dy * s)


# ═════════════════════════ shape library (KINDS) ═════════════════════════
# each k_<kind>(e, ref) -> dict(st=[(d, cls, width, opts)], fl=[(d, cls)], bbox, L, lab=(default label pos), an=[...], raw=[svg])
#   st cls: ink | hint (dashed) | road | rim | rline (dashed road centre) | pipeo | pipei | flow | strike
#   opts: pen (pen tip follows it), after (0..1 of the draw time to start), dash ("a b")
#   fl cls: glass | dark | lite | solid | shadow | light | screen
def k_node(e, ref):
    lab = str(e.get("label", "")); size = e.get("size", LS); lines = lab.count("\n") + 1
    w = e.get("w") or max(170, tw(lab, size) + 70 + (70 if e.get("logo") else 0)); h = e.get("h") or (96 + (lines - 1) * size * 1.1)
    x, y = e["x"] - w / 2, e["y"] - h / 2; d = rr(x, y, w, h, e.get("r", 26))
    return dict(st=[(d, "ink", 1, {"pen": 1})], fl=[(d, "glass")], bbox=(x, y, x + w, y + h), L=2 * (w + h), lab="in",
                shadow=(e["x"], y + h + 16, w * .46))

def k_pin(e, ref):
    r = e.get("r", 14); x, y = e["x"], e["y"]; d = circ(x, y, r)
    return dict(st=[(d, "ink", 1, {"pen": 1})], fl=[(d, "pinf"), (circ(x, y, r * .42), "solid")], bbox=(x - r, y - r, x + r, y + r), L=2 * math.pi * r, lab="top")

def k_text(e, ref):
    s = e.get("size", LS); w = tw(e.get("label", ""), s)
    return dict(st=[], fl=[], bbox=(e["x"] - w / 2, e["y"] - s, e["x"] + w / 2, e["y"] + 8), L=0, lab="in")

def _pt(v, ref, toward=None):
    if isinstance(v, str):
        bb = ref[v]["bbox"]
        return edge(bb, toward, 14) if toward is not None else cen(bb)
    return tuple(v)

def k_arrow(e, ref):
    a0 = _pt(e["from"], ref); b0 = _pt(e["to"], ref)
    a = _pt(e["from"], ref, b0); b = _pt(e["to"], ref, a0)
    dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1
    bend = e.get("bend", .16) * L; c = ((a[0] + b[0]) / 2 - dy / L * bend, (a[1] + b[1]) / 2 + dx / L * bend)
    d = f"M{f1(a[0])},{f1(a[1])}Q{f1(c[0])},{f1(c[1])} {f1(b[0])},{f1(b[1])}"
    ux, uy = b[0] - c[0], b[1] - c[1]; ul = math.hypot(ux, uy) or 1; ux, uy = ux / ul, uy / ul; hs = e.get("head", 20)
    h1 = (b[0] - hs * (ux * math.cos(.5) - uy * math.sin(.5)), b[1] - hs * (uy * math.cos(.5) + ux * math.sin(.5)))
    h2 = (b[0] - hs * (ux * math.cos(-.5) - uy * math.sin(-.5)), b[1] - hs * (uy * math.cos(-.5) + ux * math.sin(-.5)))
    cls = "hint" if e.get("dashed") else "ink"
    mid = (.25 * a[0] + .5 * c[0] + .25 * b[0], .25 * a[1] + .5 * c[1] + .25 * b[1])
    return dict(st=[(d, cls, e.get("w", 1), {"pen": 1}), (poly([h1, b, h2]), "ink" if cls == "ink" else "hint", e.get("w", 1), {"after": .82})],
                fl=[], bbox=bbp([a, b, mid], 10), L=L * 1.1, lab="top", mid=mid)

def k_path(e, ref):
    pts = e["pts"]; d = smooth(pts, e.get("closed", False)) if e.get("smooth", True) else poly(pts, e.get("closed", False))
    return dict(st=[(d, "hint" if e.get("dashed") else "ink", e.get("w", 1), {"pen": 1})], fl=[(d, "glass")] if e.get("closed") else [],
                bbox=bbp(pts, 6), L=plen(pts) * 1.1, lab="top")

def k_road(e, ref):
    pts = e["pts"]; d = smooth(pts); w = e.get("w", 56)
    return dict(st=[(d, "rim", w + 8, {}), (d, "road", w, {"pen": 1}), (d, "rline", 1, {"dash": "16 20", "after": .12})], fl=[],
                bbox=bbp(pts, w / 2 + 4), L=plen(pts) * 1.15, lab="top")

def k_pipe(e, ref):
    pts = e["pts"]; d = smooth(pts, k=e.get("k", 1.0)) if e.get("smooth", True) else poly(pts); w = e.get("w", 26)
    return dict(st=[(d, "pipeo", w + 8, {"pen": 1}), (d, "pipei", w, {})], fl=[], bbox=bbp(pts, w / 2 + 4), L=plen(pts),
                lab="top", an=[("flow", d, w)])

def k_bridge(e, ref):
    x0, x1, y = e["x0"], e["x1"], e["y"]; dep = e.get("depth", .3 * (x1 - x0)); xm = (x0 + x1) / 2
    arch = f"M{f1(x0)},{f1(y + dep)}Q{f1(xm)},{f1(y - dep * .55)} {f1(x1)},{f1(y + dep)}"
    hang = ""
    for k in range(1, 8):
        t = k / 8; ya = (1 - t) ** 2 * (y + dep) + 2 * t * (1 - t) * (y - dep * .55) + t * t * (y + dep)
        if ya - y > 10: hang += f"M{f1(x0 + (x1 - x0) * t)},{f1(y + 6)}V{f1(ya)}"
    deck = rr(x0 - 6, y - 7, x1 - x0 + 12, 14, 6)
    st = [(f"M{f1(x0)},{f1(y)}H{f1(x1)}", "ink", 1.3, {"pen": 1}), (arch, "ink", 1, {"after": .25}), (hang, "ink", .8, {"after": .55})]
    return dict(st=st, fl=[(deck, "lite")], bbox=(x0, y - 20, x1, y + dep), L=(x1 - x0) * 1.6, lab="top")

def k_cliff(e, ref):
    x, y, w, h = e["x"], e["y"], e.get("w", 150), e.get("h", 200); s = -1 if e.get("side", "left") == "left" else 1
    pts = [(x + s * w, y), (x, y), (x - s * 10, y + h * .3), (x + s * 14, y + h * .55), (x - s * 6, y + h * .8), (x + s * 18, y + h)]
    d = poly(pts); fill = poly(pts + [(x + s * w, y + h)], True)
    return dict(st=[(d, "ink", 1, {"pen": 1})], fl=[(fill, "dark")], bbox=bbp(pts), L=plen(pts), lab="top")

def k_ladder(e, ref):
    x, y0, y1, w, n = e["x"], e["y0"], e["y1"], e.get("w", 140), e.get("n", 5)
    rails = f"M{f1(x - w / 2)},{f1(y1)}V{f1(y0)}M{f1(x + w / 2)},{f1(y1)}V{f1(y0)}"
    rungs = "".join(f"M{f1(x - w / 2)},{f1(y1 - (y1 - y0) * (k + .5) / n)}H{f1(x + w / 2)}" for k in range(n))
    return dict(st=[(rails, "ink", 1.2, {"pen": 1}), (rungs, "ink", 1, {"after": .4})], fl=[], bbox=(x - w / 2, y0, x + w / 2, y1), L=2 * (y1 - y0), lab="right")

def _gear_pts(cx, cy, r, n):
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n; da = math.pi / n
        for ang, rad in ((a - da * .55, r * .8), (a - da * .3, r), (a + da * .3, r), (a + da * .55, r * .8)):
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    return pts

def k_gear(e, ref):
    cx, cy, r = e["x"], e["y"], e.get("r", 80); g = poly(_gear_pts(cx, cy, r, e.get("teeth", 10)), True); hole = circ(cx, cy, r * .3)
    return dict(st=[(g, "ink", 1, {"pen": 1}), (hole, "ink", 1, {"after": .6})], fl=[(g, "glass")], bbox=(cx - r, cy - r, cx + r, cy + r),
                L=2 * math.pi * r * 1.6, lab="bottom", an=[("rot", cx, cy, e.get("spin", 36 if not e.get("accent") else 70))])

def k_slab(e, ref):
    x, y, w = e["x"], e["y"], e.get("w", 420); h = e.get("h", w * .32); t = e.get("thick", 24)
    top = poly([(x - w / 2, y), (x, y - h / 2), (x + w / 2, y), (x, y + h / 2)], True)
    front = poly([(x - w / 2, y), (x, y + h / 2), (x + w / 2, y), (x + w / 2, y + t), (x, y + h / 2 + t), (x - w / 2, y + t)], True)
    return dict(st=[(top, "ink", 1, {"pen": 1}), (f"M{f1(x - w / 2)},{f1(y)}V{f1(y + t)}L{f1(x)},{f1(y + h / 2 + t)}L{f1(x + w / 2)},{f1(y + t)}V{f1(y)}M{f1(x)},{f1(y + h / 2)}V{f1(y + h / 2 + t)}", "ink", 1, {"after": .5})],
                fl=[(front, "dark"), (top, "glass")], bbox=(x - w / 2, y - h / 2, x + w / 2, y + h / 2 + t), L=2.4 * w, lab="right")

def k_block(e, ref):
    x, y, w, h, dp = e["x"], e["y"], e.get("w", 200), e.get("h", 110), e.get("depth", 22)
    x0, y0, x1, y1 = x - w / 2, y - h / 2, x + w / 2, y + h / 2
    front = poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True)
    top = poly([(x0, y0), (x0 + dp, y0 - dp), (x1 + dp, y0 - dp), (x1, y0)], True)
    side = poly([(x1, y0), (x1 + dp, y0 - dp), (x1 + dp, y1 - dp), (x1, y1)], True)
    return dict(st=[(front, "ink", 1, {"pen": 1}), (f"M{f1(x0)},{f1(y0)}L{f1(x0 + dp)},{f1(y0 - dp)}H{f1(x1 + dp)}V{f1(y1 - dp)}L{f1(x1)},{f1(y1)}M{f1(x1)},{f1(y0)}L{f1(x1 + dp)},{f1(y0 - dp)}", "ink", 1, {"after": .55})],
                fl=[(side, "dark"), (top, "lite"), (front, "glass")], bbox=(x0, y0 - dp, x1 + dp, y1), L=2 * (w + h) * 1.3, lab="in",
                shadow=(x + dp / 2, y1 + 14, w * .5), rot=e.get("rot", 0), pivot=(x0 if e.get("rot", 0) > 0 else x1, y1))

def k_mountain(e, ref):
    x, b, w, h = e["x"], e["y"], e.get("w", 620), e.get("h", 380)
    pts = [(x - w / 2, b), (x - w * .24, b - h * .52), (x - w * .12, b - h * .42), (x, b - h), (x + w * .16, b - h * .62), (x + w * .27, b - h * .7), (x + w / 2, b)]
    snow = poly([(x - w * .075, b - h * .76), (x - w * .03, b - h * .7), (x + w * .01, b - h * .78), (x + w * .05, b - h * .71), (x + w * .09, b - h * .8)])
    return dict(st=[(poly(pts), "ink", 1.1, {"pen": 1}), (snow, "ink", .9, {"after": .7})], fl=[(poly(pts, True), "glass")],
                bbox=bbp(pts), L=plen(pts) * 1.2, lab="bottom", peak=(x, b - h))

def k_flag(e, ref):
    x, y, h = e["x"], e["y"], e.get("h", 90)
    pole = f"M{f1(x)},{f1(y)}V{f1(y - h)}"; fl = poly([(x, y - h), (x + 62, y - h + 20), (x, y - h + 40)], True)
    return dict(st=[(pole, "ink", 1.1, {"pen": 1}), (fl, "ink", 1, {"after": .5})], fl=[(fl, "glass")], bbox=(x - 6, y - h, x + 64, y), L=h + 140, lab="right")

def k_door(e, ref):
    x, y, w, h = e["x"], e["y"], e.get("w", 130), e.get("h", 210); x0 = x - w / 2
    frame = f"M{f1(x0)},{f1(y)}V{f1(y - h)}H{f1(x0 + w)}V{f1(y)}"
    panel = rr(x0 + 6, y - h + 6, w - 12, h - 6, 6)
    knob = circ(x0 + w - 26, y - h / 2, 5)
    light = poly([(x0 + 6, y), (x0 + w - 6, y), (x0 + w + 60, y + 70), (x0 - 60, y + 70)], True)
    return dict(st=[(frame, "ink", 1.1, {"pen": 1}), (f"M{f1(x0 - 40)},{f1(y)}H{f1(x0 + w + 40)}", "ink", 1, {"after": .6})],
                fl=[(panel, "lite"), (knob, "solid")], bbox=(x0, y - h, x0 + w, y), L=2 * h + w, lab="bottom",
                door=(panel, knob, light, x0 + 6), open_at=e.get("open_at"))

def k_loop(e, ref):
    cx, cy, r = e["x"], e["y"], e.get("r", 200)
    a0, a1 = math.radians(-70), math.radians(245)
    p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0)); p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1))
    arc = f"M{f1(p0[0])},{f1(p0[1])}A{r},{r} 0 1 1 {f1(p1[0])},{f1(p1[1])}"
    tx, ty = -math.sin(a1), math.cos(a1)   # tangent at the end (clockwise)
    hs = 22; h1 = (p1[0] - hs * (tx * .87 - ty * .5), p1[1] - hs * (ty * .87 + tx * .5)); h2 = (p1[0] - hs * (tx * .87 + ty * .5), p1[1] - hs * (ty * .87 - tx * .5))
    return dict(st=[(arc, "ink", 1.2, {"pen": 1}), (poly([h1, p1, h2]), "ink", 1.2, {"after": .85})], fl=[],
                bbox=(cx - r, cy - r, cx + r, cy + r), L=2 * math.pi * r * .9, lab="in")

def k_scale(e, ref):
    x, y, w, h = e["x"], e["y"], e.get("w", 560), e.get("h", 260)
    post = f"M{f1(x)},{f1(y)}V{f1(y + h)}M{f1(x - 90)},{f1(y + h)}H{f1(x + 90)}"
    beam = f"M{f1(x - w / 2)},{f1(y)}H{f1(x + w / 2)}"
    pans = ""
    for sx in (-1, 1):
        px = x + sx * w / 2
        pans += f"M{f1(px)},{f1(y)}L{f1(px - 70)},{f1(y + 120)}M{f1(px)},{f1(y)}L{f1(px + 70)},{f1(y + 120)}M{f1(px - 86)},{f1(y + 120)}Q{f1(px)},{f1(y + 175)} {f1(px + 86)},{f1(y + 120)}Z"
    return dict(st=[(post, "ink", 1.2, {"pen": 1}), (beam, "ink", 1.3, {"after": .3}), (pans, "ink", 1, {"after": .5})],
                fl=[(circ(x, y, 10), "solid")], bbox=(x - w / 2 - 90, y - 20, x + w / 2 + 90, y + h), L=w + h + 600, lab="none",
                beam=(x, y, e.get("tilt", 8), e.get("tilt_at")), pans=[(x - w / 2, y + 150), (x + w / 2, y + 150)],
                sides=[e.get("left"), e.get("right")])

def k_monitor(e, ref):
    x, y, w, h = e["x"], e["y"], e.get("w", 520), e.get("h", 320); x0, y0 = x - w / 2, y - h / 2
    scr = rr(x0, y0, w, h, 22); stand = f"M{f1(x - 40)},{f1(y0 + h)}L{f1(x - 56)},{f1(y0 + h + 60)}M{f1(x + 40)},{f1(y0 + h)}L{f1(x + 56)},{f1(y0 + h + 60)}M{f1(x - 120)},{f1(y0 + h + 60)}H{f1(x + 120)}"
    return dict(st=[(scr, "ink", 1.1, {"pen": 1}), (stand, "ink", 1, {"after": .6})], fl=[(scr, "screen")], bbox=(x0, y0, x0 + w, y0 + h + 60), L=2 * (w + h), lab="bottom")

def k_tag(e, ref):
    lab = str(e.get("label", "")); s = e.get("size", LS); w = e.get("w") or tw(lab, s) + 90; h = e.get("h", 84); x, y = e["x"] - w / 2, e["y"] - h / 2
    d = (f"M{f1(x)},{f1(y + h / 2)}L{f1(x + 34)},{f1(y)}H{f1(x + w - 16)}Q{f1(x + w)},{f1(y)} {f1(x + w)},{f1(y + 16)}V{f1(y + h - 16)}"
         f"Q{f1(x + w)},{f1(y + h)} {f1(x + w - 16)},{f1(y + h)}H{f1(x + 34)}Z")
    return dict(st=[(d, "ink", 1, {"pen": 1}), (circ(x + 30, y + h / 2, 7), "ink", 1, {"after": .7})], fl=[(d, "glass")],
                bbox=(x, y, x + w, y + h), L=2 * w + h, lab="in", lab_dx=14)

def k_cross(e, ref):
    x, y, w, h = e["x"], e["y"], e.get("w", 180), e.get("h", 60)
    d = f"M{f1(x - w / 2)},{f1(y - h / 2)}L{f1(x + w / 2)},{f1(y + h / 2)}M{f1(x - w / 2)},{f1(y + h / 2)}L{f1(x + w / 2)},{f1(y - h / 2)}"
    if e.get("strike"): d = f"M{f1(x - w / 2)},{f1(y + 4)}C{f1(x - w / 6)},{f1(y - 10)} {f1(x + w / 6)},{f1(y + 12)} {f1(x + w / 2)},{f1(y - 4)}"
    return dict(st=[(d, "strike", 1, {"pen": 1})], fl=[], bbox=(x - w / 2, y - h / 2, x + w / 2, y + h / 2), L=2 * w, lab="none")

def k_ring(e, ref):
    x, y, w, h = e["x"], e["y"], e.get("w", 260), e.get("h", 120)
    d = (f"M{f1(x - w * .4)},{f1(y - h * .45)}C{f1(x + w * .1)},{f1(y - h * .68)} {f1(x + w * .58)},{f1(y - h * .4)} {f1(x + w * .52)},{f1(y + h * .05)}"
         f"C{f1(x + w * .48)},{f1(y + h * .6)} {f1(x - w * .3)},{f1(y + h * .62)} {f1(x - w * .52)},{f1(y + h * .1)}C{f1(x - w * .6)},{f1(y - h * .25)} {f1(x - w * .2)},{f1(y - h * .55)} {f1(x + w * .1)},{f1(y - h * .52)}")
    return dict(st=[(d, "strike", 1, {"pen": 1})], fl=[], bbox=(x - w / 2, y - h / 2, x + w / 2, y + h / 2), L=2.6 * w, lab="none")

def k_burst(e, ref):
    x, y, r0, r1, n = e["x"], e["y"], e.get("r0", 70), e.get("r1", 110), e.get("n", 12)
    d = "".join(f"M{f1(x + r0 * math.cos(2 * math.pi * k / n))},{f1(y + r0 * math.sin(2 * math.pi * k / n))}L{f1(x + r1 * math.cos(2 * math.pi * k / n))},{f1(y + r1 * math.sin(2 * math.pi * k / n))}" for k in range(n))
    return dict(st=[(d, "ink", 1, {})], fl=[], bbox=(x - r1, y - r1, x + r1, y + r1), L=n * (r1 - r0), lab="none")

def k_funnel(e, ref):
    x, y, w, h, nw = e["x"], e["y"], e.get("w", 560), e.get("h", 360), e.get("neck", 90)
    pts = [(x - w / 2, y), (x - nw / 2, y + h * .72), (x - nw / 2, y + h), (x + nw / 2, y + h), (x + nw / 2, y + h * .72), (x + w / 2, y)]
    rim = f"M{f1(x - w / 2)},{f1(y)}A{f1(w / 2)},{f1(w * .07)} 0 1 0 {f1(x + w / 2)},{f1(y)}A{f1(w / 2)},{f1(w * .07)} 0 1 0 {f1(x - w / 2)},{f1(y)}"
    return dict(st=[(rim, "ink", 1, {"pen": 1}), (poly(pts), "ink", 1, {"after": .35})], fl=[(poly(pts, True), "glass")],
                bbox=(x - w / 2, y - w * .07, x + w / 2, y + h), L=2 * w + 2 * h, lab="right")

def k_water(e, ref):
    """iceberg-style waterline: a wavy line across, the deep part below it tinted"""
    x0, x1, y, amp = e.get("x0", 40), e["x1"], e["y"], e.get("amp", 9)
    pts = [(x0 + (x1 - x0) * k / 24, y + (amp if k % 2 else -amp)) for k in range(25)]
    deep = smooth(pts) + f"L{f1(x1)},{f1(y + e.get('depth', 320))}L{f1(x0)},{f1(y + e.get('depth', 320))}Z"
    return dict(st=[(smooth(pts), "ink", .9, {"pen": 1})], fl=[(deep, "deep")], bbox=(x0, y - amp, x1, y + e.get("depth", 320)), L=(x1 - x0) * 1.2, lab="right")

def k_berg(e, ref):
    x, y, w, top, bot = e["x"], e["y"], e.get("w", 300), e.get("top", 150), e.get("bot", 300)
    up = [(x - w * .30, y), (x - w * .2, y - top * .45), (x - w * .1, y - top * .5), (x - w * .02, y - top), (x + w * .1, y - top * .7),
          (x + w * .17, y - top * .76), (x + w * .3, y)]
    down = [(x + w * .52, y + bot * .22), (x + w * .66, y + bot * .5), (x + w * .5, y + bot * .62), (x + w * .42, y + bot * .9), (x + w * .1, y + bot),
            (x - w * .2, y + bot * .86), (x - w * .5, y + bot * .74), (x - w * .62, y + bot * .42), (x - w * .48, y + bot * .2)]
    pts = up + down
    return dict(st=[(poly(pts, True), "ink", 1, {"pen": 1})], fl=[(poly(pts, True), "glass")], bbox=bbp(pts), L=plen(pts + [pts[0]]), lab="none")

def k_plant(e, ref):
    """garden / growth: a stem rising from the soil with leaves; `leaves` [y fractions] (each leaf can be its own element)"""
    x, y, h = e["x"], e["y"], e.get("h", 360)
    stem = smooth([(x, y), (x - 14, y - h * .35), (x + 12, y - h * .7), (x, y - h)])
    soil = f"M{f1(x - 160)},{f1(y)}Q{f1(x)},{f1(y - 26)} {f1(x + 160)},{f1(y)}"
    return dict(st=[(soil, "ink", 1, {}), (stem, "ink", 1.2, {"pen": 1, "after": .15})], fl=[], bbox=(x - 160, y - h, x + 160, y), L=h + 320, lab="bottom")

def k_leaf(e, ref):
    x, y, s, side = e["x"], e["y"], e.get("s", 90), (1 if e.get("side", "right") == "right" else -1)
    d = f"M{f1(x)},{f1(y)}Q{f1(x + side * s * .5)},{f1(y - s * .55)} {f1(x + side * s)},{f1(y - s * .2)}Q{f1(x + side * s * .5)},{f1(y + s * .25)} {f1(x)},{f1(y)}Z"
    return dict(st=[(d, "ink", 1, {"pen": 1})], fl=[(d, "glass")], bbox=(min(x, x + side * s), y - s * .45, max(x, x + side * s), y + s * .15), L=s * 2.4,
                lab="right" if side > 0 else "left")

def k_grid2(e, ref):
    """2x2 matrix: two axes crossing + axis words; quadrant labels are their own `text` / `node` elements"""
    x, y, w, h = e["x"], e["y"], e.get("w", 760), e.get("h", 560)
    d = f"M{f1(x - w / 2)},{f1(y)}H{f1(x + w / 2)}M{f1(x)},{f1(y - h / 2)}V{f1(y + h / 2)}"
    return dict(st=[(d, "ink", 1, {"pen": 1})], fl=[], bbox=(x - w / 2, y - h / 2, x + w / 2, y + h / 2), L=w + h, lab="none")

def k_spectrum(e, ref):
    x0, x1, y = e["x0"], e["x1"], e["y"]; h = e.get("h", 26)
    bar = rr(x0, y - h / 2, x1 - x0, h, h / 2)
    ticks = "".join(f"M{f1(x0 + (x1 - x0) * k / 4)},{f1(y + h / 2 + 8)}V{f1(y + h / 2 + 22)}" for k in range(5))
    return dict(st=[(bar, "ink", 1, {"pen": 1}), (ticks, "ink", .8, {"after": .6})], fl=[(bar, "spec")], bbox=(x0, y - h / 2, x1, y + h / 2 + 22), L=2 * (x1 - x0), lab="none")

def k_marker(e, ref):
    """a knob sitting on a spectrum / line (slides to `to_x` on `move_at`)"""
    x, y, r = e["x"], e["y"], e.get("r", 26); d = circ(x, y, r)
    return dict(st=[(d, "ink", 1.1, {"pen": 1})], fl=[(d, "pinf"), (circ(x, y, r * .35), "solid")], bbox=(x - r, y - r, x + r, y + r), L=2 * math.pi * r, lab="top",
                move=(e.get("to_x"), e.get("move_at")))

def k_split(e, ref):
    a = _pt(e["from"], ref); outs = []
    for k, to in enumerate(e["to"]):
        b = tuple(to); c = (a[0] + (b[0] - a[0]) * .55, a[1] + (b[1] - a[1]) * .05)
        outs.append(f"M{f1(a[0])},{f1(a[1])}Q{f1(c[0])},{f1(c[1])} {f1(b[0])},{f1(b[1])}")
    pts = [a] + [tuple(t) for t in e["to"]]
    return dict(st=[(outs[0], "ink", 1.1, {"pen": 1})] + [(o, "ink", 1.1, {"after": .2}) for o in outs[1:]], fl=[], bbox=bbp(pts, 4), L=plen(pts), lab="none")

def k_timeline(e, ref):
    x0, x1, y, n = e["x0"], e["x1"], e["y"], e.get("n", 4)
    ticks = "".join(f"M{f1(x0 + (x1 - x0) * (k + .5) / n)},{f1(y - 14)}V{f1(y + 14)}" for k in range(n))
    return dict(st=[(f"M{f1(x0)},{f1(y)}H{f1(x1)}", "ink", 1.1, {"pen": 1}), (ticks, "ink", 1, {"after": .5}),
                    (poly([(x1 - 18, y - 12), (x1, y), (x1 - 18, y + 12)]), "ink", 1.1, {"after": .85})], fl=[], bbox=(x0, y - 16, x1, y + 16), L=x1 - x0, lab="none")

def k_logo(e, ref):
    s = e.get("s", 96); x, y = e["x"], e["y"]
    d = rr(x - s / 2 - 14, y - s / 2 - 14, s + 28, s + 28, 24)
    return dict(st=[(d, "ink", 1, {"pen": 1})], fl=[(d, "glass")], bbox=(x - s / 2 - 14, y - s / 2 - 14, x + s / 2 + 14, y + s / 2 + 14), L=4 * s, lab="bottom",
                img=(e["src"], x - s / 2, y - s / 2, s))

KINDS = {k[2:]: v for k, v in globals().items() if k.startswith("k_") and callable(v)}


def shapes(elements):
    """geometry for every element (shared with diagram_plan.py --check)"""
    ref, out = {}, []
    for k, e in enumerate(elements):
        if e["kind"] not in KINDS: raise SystemExit(f"diagram: unknown kind {e['kind']!r} (kinds: {', '.join(sorted(KINDS))})")
        g = KINDS[e["kind"]](e, ref); g.setdefault("an", []); g["e"] = e; g["k"] = k
        ref[e.get("id", f"_{k}")] = g; out.append(g)
    return out


def label_box(g, size, font):
    """(anchor x, baseline y, text-anchor, bbox) of the element's label"""
    e = g["e"]; lab = str(e.get("label", ""))
    if not lab or e.get("label_pos", g["lab"]) == "none": return None
    pos = e.get("label_pos", g["lab"]); x0, y0, x1, y1 = g["bbox"]; cx, cy = cen(g["bbox"]); n = lab.count("\n") + 1; lh = size * 1.08
    if "mid" in g and pos == "top": cx, cy = g["mid"]; y0 = cy - 6
    if e["kind"] == "text" and pos == "in": x, y, a = e["x"], e["y"], "middle"
    elif pos == "in": x, y, a = cx + g.get("lab_dx", 0) + (34 if e.get("logo") else 0), cy + size * .36 - (n - 1) * lh / 2, "middle"
    elif pos == "top": x, y, a = cx, y0 - 18 - (n - 1) * lh, "middle"
    elif pos == "bottom": x, y, a = cx, y1 + size + 10, "middle"
    elif pos == "left": x, y, a = x0 - 18, cy + size * .36 - (n - 1) * lh / 2, "end"
    else: x, y, a = x1 + 18, cy + size * .36 - (n - 1) * lh / 2, "start"
    if "lx" in e: x = e["lx"]
    if "ly" in e: y = e["ly"]
    if "la" in e: a = e["la"]
    w = tw(lab, size, font); bx0 = x - w / 2 if a == "middle" else (x - w if a == "end" else x)
    return x, y, a, (bx0, y - size * .8, bx0 + w, y + (n - 1) * lh + size * .25)


def areas(b):
    """screen layout of a diagram beat: title band, drawing canvas, punch band (all above the face)"""
    if b.get("box"): x, y, w, h = b["box"]
    else:
        y = b.get("y", 150); ft = b.get("face_top", 1180); x, w = 60, 960; h = ft - 70 - y
    th = (150 if b.get("title") else 0) + (46 if b.get("kicker") else 0)
    ph = 140 if b.get("punch") else 0
    return dict(box=(x, y, w, h), title_y=y, canvas=(x, y + th, w, h - th - ph), punch_y=y + h - ph + 16)


# ═════════════════════════ the beat ═════════════════════════
def _img(s, src, dark=True):
    return asset(s, src, dark, "dg")


def _hl(text, col=None):
    col = col or C.ACC
    return re.sub(r"\*([^*]+)\*", lambda m: f'<span style="color:{col}">{m.group(1)}</span>', esc(text).replace("&#x27;", "'"))


def sc_diagram(s, b):
    """A self-drawing teaching diagram above the face (keys: see the module docstring; lay it out with diagram_plan.py)."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("dg"); th = dict(_themes()[b.get("theme", "glass")]); tn = b.get("theme", "glass")
    A = areas(b); bx, by, bw, bh = A["box"]; cx_, cy_, W, H = A["canvas"]
    font = th["font"]; size = b.get("label_size", round(LS * th.get("lsz", 1)))
    els = b["elements"]; G = shapes(els)
    acc_n = sum(1 for e in els if e.get("accent"))
    if acc_n > 1: raise SystemExit(f"diagram: {acc_n} accent elements; the grammar allows ONE accent element")

    # ── timing per element ──
    def ta_of(e, k):
        if e.get("at") in (None, 0, "0") and not isinstance(e.get("at"), float): return t0 + .25 + .12 * k
        return s.at(e["at"])
    sched = []
    for k, g in enumerate(G):
        e = g["e"]; ta = ta_of(e, k) if e.get("at") is not None else t0 + .25 + .1 * k
        dd = e.get("draw") or max(.4, min(1.15, .32 + g["L"] / 1500))
        sched.append((ta, dd))

    # ── svg ──
    sw = th["sw"]; I = i
    defs = (f'<linearGradient id="{I}gG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{th["ft"]}"/><stop offset="1" stop-color="{th["fb"]}"/></linearGradient>'
            f'<linearGradient id="{I}gA" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{C.T("#FFB27A")}"/><stop offset=".55" stop-color="{C.ACC}"/><stop offset="1" stop-color="{C.T("#D45A22")}"/></linearGradient>'
            f'<linearGradient id="{I}gS" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{th["fd"]}"/><stop offset="1" stop-color="{C.T("#F4863F", .55)}"/></linearGradient>'
            f'<linearGradient id="{I}gD" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(120,150,190,.16)"/><stop offset="1" stop-color="rgba(40,60,90,.0)"/></linearGradient>'
            f'<radialGradient id="{I}gL"><stop offset="0" stop-color="{C.ACC}" stop-opacity=".34"/><stop offset=".45" stop-color="{C.ACC}" stop-opacity=".10"/><stop offset="1" stop-color="{C.ACC}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="{I}gW"><stop offset="0" stop-color="#fff" stop-opacity="1"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="{I}gH"><stop offset="0" stop-color="#000" stop-opacity=".55"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>'
            f'<filter id="{I}fg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="{th["glow"][0]}" result="b"/>'
            f'<feComponentTransfer in="b" result="c"><feFuncA type="linear" slope="{th["glow"][1]}"/></feComponentTransfer>'
            + (f'<feGaussianBlur in="SourceGraphic" stdDeviation="18" result="b2"/><feColorMatrix in="b2" type="matrix" values="0 0 0 0 {_rgbf(C.ACC)[0]:.2f}  0 0 0 0 {_rgbf(C.ACC)[1]:.2f}  0 0 0 0 {_rgbf(C.ACC)[2]:.2f}  0 0 0 .9 0" result="c2"/><feMerge><feMergeNode in="c2"/><feMergeNode in="c"/><feMergeNode in="SourceGraphic"/></feMerge></filter>' if th.get("bloom") else '<feMerge><feMergeNode in="c"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
            +
            f'<filter id="{I}fa" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="16" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
            f'<filter id="{I}fh" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/></filter>')
    if th["rough"]:
        defs += (f'<filter id="{I}fr" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7" result="n"/>'
                 f'<feDisplacementMap in="SourceGraphic" in2="n" scale="3.2" xChannelSelector="R" yChannelSelector="G" result="d"/>'
                 f'<feTurbulence type="fractalNoise" baseFrequency="2.2" numOctaves="1" seed="3" result="g"/><feColorMatrix in="g" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 -1.6 1.25" result="m"/>'
                 f'<feComposite in="d" in2="m" operator="in"/></filter>')
    if th["hatch"]:
        defs += (f'<pattern id="{I}ph" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">'
                 f'<line x1="0" y1="0" x2="0" y2="14" stroke="{th["ink"]}" stroke-opacity=".22" stroke-width="2"/></pattern>')
    pad = 400
    if th["grid"] == "dots":
        defs += (f'<pattern id="{I}pd" width="36" height="36" patternUnits="userSpaceOnUse"><circle cx="18" cy="18" r="1.7" fill="{th["gridc"]}"/></pattern>'
                 f'<pattern id="{I}pD" width="36" height="36" patternUnits="userSpaceOnUse"><circle cx="18" cy="18" r="2.3" fill="{th["gridhi"]}"/></pattern>')
    elif th["grid"] == "lines":
        defs += (f'<pattern id="{I}pd" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M48 0H0V48" fill="none" stroke="{th["gridc"]}" stroke-width="1.2"/></pattern>'
                 f'<pattern id="{I}pD" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M48 0H0V48" fill="none" stroke="{th["gridhi"]}" stroke-width="1.6"/></pattern>')
    defs += f'<mask id="{I}mp" maskUnits="userSpaceOnUse" x="{-pad}" y="{-pad}" width="{W + 2 * pad}" height="{H + 2 * pad}"><circle id="{I}mc" cx="-999" cy="-999" r="230" fill="url(#{I}gW)"/></mask>'
    fillmap = {"glass": f"url(#{I}gG)", "dark": th["fd"], "lite": th["fl"], "solid": th["solid"], "pinf": th["pin"], "screen": "rgba(0,0,0,.28)" if tn != "paper" else f"{C.N('#EFEBE3')}",
               "deep": f"url(#{I}gD)", "spec": f"url(#{I}gS)"}
    if th["hatch"]: fillmap.update(glass=f"url(#{I}ph)", lite=f"url(#{I}ph)")
    strokemap = {"ink": (th["ink"], sw, ""), "hint": (th["ink"], sw * .8, ""), "road": (th["road"], 1, ""), "rim": (th["rim"], 1, ""),
                 "rline": (th["ink"], 3, ""), "pipeo": (th["ink"], 1, ""), "pipei": ("#141110" if tn != "paper" else "#F7F6F3", 1, ""),
                 "strike": (C.ACC if False else th["ink"], 5.5, ""), "flow": (th["ink"], 1, "")}
    css = (f'#{I}s text{{font-family:{font};font-weight:{th["fw"]};font-size:{size}px;fill:{th["lab"]};paint-order:stroke;stroke:{th["halo"]};'
           f'stroke-width:{8 if tn != "paper" else 7}px;stroke-linejoin:round;{"text-transform:uppercase;letter-spacing:.04em;" if th["up"] else "letter-spacing:-.01em;"}}}'
           f'#{I}s text.dim{{fill:{th["dim"]}}} #{I}s text.oa{{fill:{th["onacc"]};stroke:none}} #{I}s text.ac{{fill:{C.ACC}}}'
           f'#{I}s .fl{{transform-box:fill-box;transform-origin:center}} #{I}s .lb{{transform-box:fill-box}}')

    body, labs, ST, FL, LB, EL, AN, PL = [], [], [], [], [], [], [], []
    for k, g in enumerate(G):
        e = g["e"]; ta, dd = sched[k]; acc = bool(e.get("accent")); bid, lid = f"{I}b{k}", f"{I}l{k}"
        parts = []
        if g.get("shadow"):
            sx, sy, sr = g["shadow"]
            parts.append(f'<ellipse class="fl" id="{I}h{k}" cx="{f1(sx)}" cy="{f1(sy)}" rx="{f1(sr)}" ry="{f1(sr * .12)}" fill="url(#{I}gH)" opacity="0"/>')
            FL.append([f"{I}h{k}", ta + dd * .4, .5])
        if g.get("door"):
            panel, knob, light, hx = g["door"]
            parts.append(f'<path id="{I}dl{k}" d="{light}" fill="{C.ACC if acc else th["ink"]}" opacity="0" filter="url(#{I}fh)"/>')
        for j, (d, cls) in enumerate(g["fl"]):
            fill = f"url(#{I}gA)" if (acc and cls in ("glass", "lite", "screen", "pinf")) else fillmap[cls]
            fid = f"{I}f{k}_{j}"
            if g.get("door") and j == 0:
                parts.append(f'<g id="{I}dp{k}" style="transform-box:fill-box;transform-origin:0% 50%"><path class="fl" id="{fid}" d="{d}" fill="{fill}" stroke="{th["ink"]}" stroke-width="{sw * .8}" opacity="0"/>'
                             f'<path class="fl" id="{fid}k" d="{knob}" fill="{th["solid"]}" opacity="0"/></g>')
                FL.append([fid + "k", ta + dd * .5, .45])
            elif g.get("door") and j == 1: continue
            else:
                parts.append(f'<path class="fl" id="{fid}" d="{d}" fill="{fill}" opacity="0"/>')
            FL.append([fid, ta + dd * .45 + j * .06, .5])
        for j, (d, cls, wmul, op) in enumerate(g["st"]):
            col, base, _ = strokemap[cls]
            if acc and cls in ("ink", "hint", "strike", "road", "rim", "pipeo"):
                col = C.ACC if cls not in ("road",) else f"{C.T('#5A2E14')}"
            wpx = (base if cls not in ("road", "rim", "pipeo", "pipei", "flow") else 1) * wmul
            if cls in ("road", "rim", "pipeo", "pipei"): wpx = wmul
            sid = f"{I}s{k}_{j}"; st0 = ta - .04 + dd * op.get("after", 0); sdur = max(.18, dd * (1 - op.get("after", 0)))
            dash = op.get("dash") or ("10 12" if cls == "hint" else None)
            common = f'fill="none" stroke-linecap="round" stroke-linejoin="round"'
            if dash:   # dashed: draw a solid MASK copy on, the dashed stroke shows through it
                parts.append(f'<mask id="{sid}m" maskUnits="userSpaceOnUse" x="{-pad}" y="{-pad}" width="{W + 2 * pad}" height="{H + 2 * pad}">'
                             f'<path id="{sid}" d="{d}" stroke="#fff" stroke-width="{wpx + 10:.1f}" {common} opacity="0"/></mask>'
                             f'<path d="{d}" stroke="{col}" stroke-width="{wpx:.1f}" stroke-dasharray="{dash}" {common} mask="url(#{sid}m)" opacity="{.6 if cls == "hint" else .7}"/>')
            else:
                parts.append(f'<path id="{sid}" d="{d}" stroke="{col}" stroke-width="{wpx:.1f}" {common} opacity="0"/>')
            hot = None
            if op.get("pen") and cls not in ("rim",):
                hot = sid + "h"
                labs.append(f'<path id="{hot}" d="{d}" stroke="{th["hot"] if not acc else C.T("#FFD2B0")}" stroke-width="{max(4, min(wpx, 14)) + 3:.1f}" {common} opacity="0" filter="url(#{I}fh)"/>')
            ST.append([sid, round(st0, 3), round(sdur, 3), 1 if op.get("pen") else 0, hot])
        if g.get("img"):
            src, ix, iy, isz = g["img"]
            parts.append(f'<image class="fl" id="{I}i{k}" href="{_img(s, src, tn != "paper")}" x="{f1(ix)}" y="{f1(iy)}" width="{isz}" height="{isz}" opacity="0"/>')
            FL.append([f"{I}i{k}", ta + dd * .5, .45])
        if e.get("logo") and e["kind"] == "node":
            x0, y0, x1, y1 = g["bbox"]; isz = min(56, (y1 - y0) - 34)
            parts.append(f'<image class="fl" id="{I}i{k}" href="{_img(s, e["logo"], tn != "paper")}" x="{f1(x0 + 30)}" y="{f1((y0 + y1) / 2 - isz / 2)}" width="{isz}" height="{isz}" opacity="0"/>')
            FL.append([f"{I}i{k}", ta + dd * .5, .45])
        if g.get("beam"):   # scale: beam + pans + side words tilt together
            bxp, byp, deg, tat = g["beam"]
            inner_beam = "".join(parts[2:])
            sides = ""
            for (px, py), txt_ in zip(g["pans"], g["sides"]):
                if txt_:
                    sides += f'<text class="lb" id="{I}sd{k}_{len(sides)}" x="{f1(px)}" y="{f1(py + 72)}" text-anchor="middle" opacity="0">{esc(txt_)}</text>'
            parts = parts[:2] + [f'<g id="{I}bm{k}">{inner_beam}{sides}</g>']
            for m in re.findall(r'id="(' + I + r'sd\d+_\d+)"', sides): LB.append([m, ta + dd * .5, .4])
            for tx_ in g["sides"]:
                if tx_: s.txt(tx_, ta + dd * .5, t1)
            if tat: AN.append(["tilt", f"{I}bm{k}", bxp, byp, round(s.at(tat), 3), deg])
        flt = f' filter="url(#{I}fa)"' if acc else ""
        rot = ""
        if g.get("rot"):
            px_, py_ = g["pivot"]; rot = f' transform="rotate({g["rot"]} {f1(px_)} {f1(py_)})"'
        body.append(f'<g id="{bid}"{rot}><g id="{bid}x"{flt}>{"".join(parts)}</g></g>')
        for a in g["an"]:
            if a[0] == "rot": AN.append(["rot", f"{bid}x", a[1], a[2], round(ta + dd, 3), a[3]])
            if a[0] == "flow":
                fid = f"{I}w{k}"
                body[-1] = body[-1].replace("</g></g>", f'<path id="{fid}" d="{a[1]}" fill="none" stroke="{C.ACC if acc else th["ink"]}" stroke-width="{max(4, a[2] * .28):.1f}" stroke-linecap="round" stroke-dasharray="2 34" opacity="0"/></g></g>')
                AN.append(["flow", fid, round(ta + dd, 3)])
        if g.get("door"):
            oat = s.at(g["open_at"]) if g.get("open_at") else ta + dd + .3
            AN.append(["open", f"{I}dp{k}", round(oat, 3), f"{I}dl{k}"])
        if g.get("move") and g["move"][0] is not None:
            AN.append(["move", bid, round(s.at(g["move"][1]) if g["move"][1] else ta + dd + .4, 3), g["move"][0] - e["x"]])
        lb = label_box(g, e.get("size", size), font)
        if lb:
            x, y, a, _ = lb; cls = "oa" if (acc and g["lab"] == "in" and e.get("label_pos", "in") == "in") else ("dim" if e.get("dim") else ("ac" if acc else ""))
            lines = str(e["label"]).split("\n"); lh = e.get("size", size) * 1.08
            tsp = "".join(f'<tspan x="{f1(x)}" dy="{0 if n == 0 else f1(lh)}">{esc(l)}</tspan>' for n, l in enumerate(lines))
            fs = f' style="font-size:{e["size"]}px"' if e.get("size") else ""
            labs.append(f'<g id="{lid}"><text class="lb {cls}" id="{lid}t" x="{f1(x)}" y="{f1(y)}" text-anchor="{a}"{fs} opacity="0">{tsp}</text></g>')
            tl_ = ta + min(.1, dd * .3) if e["kind"] != "text" else ta
            LB.append([f"{lid}t", round(tl_, 3), .42]); s.txt(str(e["label"]).replace("\n", " "), tl_, t1)
        else:
            labs.append(f'<g id="{lid}"></g>')
        EL.append([bid, lid, 1 if acc else 0, round(ta, 3)])

    # ── camera keyframes: push toward what is being said, full view for the punch ──
    cam_on = b.get("camera", True)
    groups = {}
    def cbox(g):   # element + its label, so the camera never crops a label
        lb = label_box(g, g["e"].get("size", size), font); bb = g["bbox"]
        return (min(bb[0], lb[3][0]), min(bb[1], lb[3][1]), max(bb[2], lb[3][2]), max(bb[3], lb[3][3])) if lb else bb
    ctime = [t0 if g["e"].get("at") is None else sched[k][0] for k, g in enumerate(G)]   # the ground frames as one group
    for k, g in enumerate(G):
        if g["e"].get("focus", True) is False and g["e"].get("at") is not None: continue
        groups.setdefault(round(ctime[k], 2), []).append(cbox(g))
    CK = []
    first = sorted(groups)[0] if groups else t0
    for tk in sorted(groups):
        bbs = groups[tk]; x0 = min(q[0] for q in bbs); y0 = min(q[1] for q in bbs); x1 = max(q[2] for q in bbs); y1 = max(q[3] for q in bbs)
        fx, fy = (x0 + x1) / 2, (y0 + y1) / 2
        zmax = 1.08 if th["panel"] else 1.16
        z = max(1.0, min(zmax, min(W / (x1 - x0 + 420), H / (y1 - y0 + 330)))) if cam_on else 1.0
        landed = [cbox(G[q]) for q in range(len(G)) if ctime[q] <= tk + .02]
        ux0 = min(q[0] for q in landed); uy0 = min(q[1] for q in landed); ux1 = max(q[2] for q in landed); uy1 = max(q[3] for q in landed)
        z = max(1.0, min(z, W / (ux1 - ux0 + 120), H / (uy1 - uy0 + 120)))
        cx = W / 2 + (fx - W / 2) * .5; cy = H / 2 + (fy - H / 2) * .5
        hw, hh = W / (2 * z), H / (2 * z)
        cx = min(max(cx, hw), W - hw); cy = min(max(cy, hh), H - hh)            # never show beyond the canvas
        lo, hi = ux1 + 50 - hw, ux0 - 50 + hw; cx = min(max(cx, lo), hi) if lo <= hi else (ux0 + ux1) / 2   # all drawn labels stay in frame
        lo, hi = uy1 + 50 - hh, uy0 - 50 + hh; cy = min(max(cy, lo), hi) if lo <= hi else (uy0 + uy1) / 2
        if not cam_on: cx, cy = W / 2, H / 2
        CK.append([round(max(t0, tk - .12), 3), round(cx, 1), round(cy, 1), round(z, 3)])
    tp = s.at(b["punch_at"]) if b.get("punch") else None
    CK.append([round((tp - .1) if tp else t1 - .9, 3), W / 2, H / 2 + 6, 1.0])
    CK.sort(key=lambda q: q[0])
    if CK and CK[0][0] > t0: CK.insert(0, [t0] + CK[0][1:])

    # ── seeded specks (parallax foreground) ──
    import random
    rnd = random.Random(hash((W, H, len(els))) & 0xFFFF)
    specks = "".join(f'<circle cx="{rnd.uniform(0, W):.0f}" cy="{rnd.uniform(0, H):.0f}" r="{rnd.uniform(1.2, 3):.1f}" fill="{C.ACC if k % 3 == 0 else th["ink"]}" opacity="{rnd.uniform(.12, .35):.2f}"/>'
                     for k in range(18)) if tn != "paper" else ""

    grid = ""
    if th["grid"] != "none" and b.get("grid", True):
        grid = (f'<rect x="{-pad}" y="{-pad}" width="{W + 2 * pad}" height="{H + 2 * pad}" fill="url(#{I}pd)"/>'
                f'<rect x="{-pad}" y="{-pad}" width="{W + 2 * pad}" height="{H + 2 * pad}" fill="url(#{I}pD)" mask="url(#{I}mp)"/>')
    light = f'<circle id="{I}lt" cx="-999" cy="-999" r="300" fill="url(#{I}gL)" opacity="0"/>'
    pen = (f'<g id="{I}pn" opacity="0"><circle id="{I}pg" r="26" fill="{C.ACC}" opacity=".35" filter="url(#{I}fh)"/>'
           f'<circle id="{I}pc" r="7" fill="{C.N("#FFF7EE") if tn != "paper" else C.ACC}"/></g>')
    accglow = ""
    ak = [k for k, e in enumerate(els) if e.get("accent")]
    if ak:
        ac = cen(G[ak[0]]["bbox"]); ar = max(G[ak[0]]["bbox"][2] - G[ak[0]]["bbox"][0], G[ak[0]]["bbox"][3] - G[ak[0]]["bbox"][1]) * .75 + 90
        accglow = f'<circle id="{I}ag" cx="{f1(ac[0])}" cy="{f1(ac[1])}" r="{f1(ar)}" fill="url(#{I}gL)" opacity="0"/>'
    rough = f' filter="url(#{I}fr)"' if th["rough"] else ""
    svg = (f'<svg id="{I}s" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="overflow:visible;position:absolute;left:0;top:0">'
           f'<defs>{defs}</defs><style>{css}</style>'
           f'<g id="{I}bg">{grid}</g>'
           f'<g id="{I}cam">{light}{accglow}<g{rough}><g filter="url(#{I}fg)">{"".join(body)}</g></g>{"".join(labs)}{pen}</g>'
           f'<g id="{I}fx">{specks}</g></svg>')

    # ── panel (themes that need a surface) + soft-edged stage ──
    if th["panel"] == "paper":
        stage_css = ("background:#F7F6F3;border-radius:38px;box-shadow:0 50px 110px rgba(0,0,0,.6),0 0 0 1.5px rgba(255,255,255,.5) inset;overflow:hidden")
        mask = ""
    elif th["panel"] == "blueprint":
        stage_css = ("background:radial-gradient(120% 90% at 50% 40%,rgba(22,44,78,.82),rgba(12,24,44,.78));border-radius:34px;"
                     "box-shadow:0 50px 110px rgba(0,0,0,.55),inset 0 0 0 1.5px rgba(160,200,255,.22);overflow:hidden")
        mask = ""
    else:
        stage_css = ""
        mask = ("-webkit-mask-image:linear-gradient(to bottom,transparent 0,#000 46px,#000 calc(100% - 46px),transparent 100%),"
                "linear-gradient(to right,transparent 0,#000 40px,#000 calc(100% - 40px),transparent 100%);-webkit-mask-composite:source-in;mask-composite:intersect;")
    ruler = ""
    if th["panel"] == "blueprint":
        ruler = (f'<div class="mono" style="position:absolute;left:24px;top:16px;font-size:18px;letter-spacing:.22em;color:rgba(190,215,255,.55)">FIG. {esc(b.get("fig", "01"))}</div>'
                 f'<div class="mono" style="position:absolute;right:24px;bottom:14px;font-size:18px;letter-spacing:.22em;color:rgba(190,215,255,.45)">SCALE 1:1</div>')
    title = ""
    if b.get("kicker"):
        title += f'<div class="kick" id="{I}k" style="position:absolute;left:0;right:0;top:0;text-align:center">{esc(b["kicker"])}</div>'
    if b.get("title"):
        title += (f'<div id="{I}t" style="position:absolute;left:0;right:0;top:{46 if b.get("kicker") else 0}px;text-align:center;font-family:IS;'
                  f'font-size:{b.get("tsize", 92)}px;line-height:1;letter-spacing:-.02em;color:{C.N("#F5F2EC")}">{_hl(b["title"])}</div>')
    punch = ""
    if b.get("punch"):
        spans, on = [], False
        for w in b["punch"].split():
            st_ = w.startswith("*"); en_ = w.endswith("*"); on_w = on or st_
            spans.append(f'<span class="{I}pw" style="display:inline-block{";color:" + C.ACC if on_w else ""}">{esc(w.strip("*"))}</span>')
            on = (on or st_) and not en_
        spans = " ".join(spans)
        punch = (f'<div id="{I}p" style="position:absolute;left:0;right:0;top:{A["punch_y"] - by}px;text-align:center;font-family:IS;'
                 f'font-size:{b.get("psize", 84)}px;line-height:1;letter-spacing:-.02em;color:{C.N("#F5F2EC")};text-shadow:0 6px 30px rgba(0,0,0,.6)">{spans}</div>')
    inner = (f'<div class="abs" id="{I}" style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px">{title}'
             f'<div id="{I}w" style="position:absolute;left:{cx_ - bx}px;top:{cy_ - by}px;width:{W}px;height:{H}px;transform-origin:50% 60%;{mask}{stage_css}">'
             f'{svg}{ruler}</div>{punch}</div>')
    s.scene(t0, t1, inner, enter=None)

    if b.get("title"):
        tt = s.at(b["title_at"]) if b.get("title_at") else t0 + .05
        s.enter(f"#{I}t", tt, "rise", .5); s.txt(b["title"].replace("*", ""), tt, t1)
    if b.get("kicker"): s.enter(f"#{I}k", t0 + .05, "rise", .4)
    if tp is not None:
        s.T(f'tl.fromTo(".{I}pw",{{opacity:0,y:34,filter:"blur(12px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:.42,stagger:.07,ease:"power3.out",immediateRender:true}},{P(tp - .04):.3f});')
        s.txt(b["punch"].replace("*", ""), tp, t1)

    # ── sfx: pen ticks on labelled landings (sparse), lock on the accent, a soft slam on the punch ──
    last = -9
    s.sfx(t0 + .02, "swoosh", -25)
    for k, g in enumerate(G):
        ta = sched[k][0]
        if g["e"].get("accent"): s.sfx(ta + .05, "lock", -22); last = ta; continue
        if g["e"].get("label") and ta - last > .45 and ta > t0 + .3: s.sfx(ta, "tick", -27); last = ta
    if tp is not None: s.sfx(tp, "snick", -21)

    # ── one deterministic per-frame driver ──
    data = dict(ST=ST, FL=FL, LB=LB, EL=EL, AN=AN, CK=CK, TP=tp, T0=t0, T1=t1, W=W, H=H, AK=(sched[ak[0]][0] if ak else None),
                tilt=bool(b.get("tilt", True)), paper=tn == "paper")
    setup = ("const D=" + json.dumps(data) + ";const $=x=>document.getElementById(x);"
             "const C=x=>x<0?0:x>1?1:x;const E=x=>{x=C(x);return 1-Math.pow(1-x,3)};const IO=x=>{x=C(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};"
             "const SS=x=>{x=C(x);return x*x*(3-2*x)};"
             "const SX=D.ST.map(q=>{const el=$(q[0]);const L=el?el.getTotalLength():0;if(el){el.style.strokeDasharray=L+' '+(L+20);}"
             "const h=q[4]?$(q[4]):null;return {el,L,t0:q[1],d:q[2],pen:q[3],hot:h}});"
             "const FX=D.FL.map(q=>[$(q[0]),q[1],q[2]]);const LX=D.LB.map(q=>[$(q[0]),q[1],q[2]]);"
             "const EX=D.EL.map(q=>[$(q[0]),$(q[1]),q[2],q[3]]);"
             f"const cam=$('{I}cam'),bg=$('{I}bg'),fx=$('{I}fx'),wr=$('{I}w'),pn=$('{I}pn'),pc=$('{I}pc'),pg=$('{I}pg'),lt=$('{I}lt'),mc=$('{I}mc'),ag=$('{I}ag');")
    body_js = (
        # strokes write on; hot tail glows behind the pen
        "let pen=null;"
        "for(const q of SX){if(!q.el)continue;const p=(t-q.t0)/q.d;const e=IO(p);q.el.style.strokeDashoffset=q.L*(1-e);q.el.style.opacity=p>0?1:0;"
        "if(q.hot){const seg=Math.min(170,q.L*e);q.hot.style.strokeDasharray=seg+' '+(q.L+600);q.hot.style.strokeDashoffset=-(q.L*e-seg);"
        "q.hot.style.opacity=p<=0?0:(p<1?.95:Math.max(0,.95-(t-q.t0-q.d)/.35));}"
        "if(q.pen&&p>0&&t<q.t0+q.d+.3&&(!pen||q.t0>=pen.t0))pen=q;}"
        "if(pen){const e=IO((t-pen.t0)/pen.d);const pt=pen.el.getPointAtLength(pen.L*e);const a=t<pen.t0+pen.d?1:Math.max(0,1-(t-pen.t0-pen.d)/.3);"
        "pc.setAttribute('cx',pt.x);pc.setAttribute('cy',pt.y);pg.setAttribute('cx',pt.x);pg.setAttribute('cy',pt.y);pn.setAttribute('opacity',a);"
        "if(lt){lt.setAttribute('cx',pt.x);lt.setAttribute('cy',pt.y);}if(mc){mc.setAttribute('cx',pt.x);mc.setAttribute('cy',pt.y);}}else pn.setAttribute('opacity',0);"
        # the pen light lingers a little and fades
        "let la=0;for(const q of SX){if(q.pen){const d=t-q.t0;if(d>0)la=Math.max(la,d<q.d?1:Math.max(0,1-(d-q.d)/.7));}}"
        "if(lt)lt.setAttribute('opacity',(D.paper?.6:1)*la);if(mc)mc.setAttribute('r',120+140*la);"
        # fills bloom, labels rise
        "for(const f of FX){if(!f[0])continue;const o=E((t-f[1])/f[2]);f[0].style.opacity=o;f[0].style.transform='scale('+(.9+.1*o)+')';}"
        "for(const l of LX){if(!l[0])continue;const o=E((t-l[1])/l[2]);l[0].style.opacity=o;l[0].style.transform='translate(0px,'+((1-o)*18)+'px)';}"
        # camera chain: each keyframe eases from wherever the camera is
        "let cx=D.CK.length?D.CK[0][1]:D.W/2,cy=D.CK.length?D.CK[0][2]:D.H/2,z=D.CK.length?D.CK[0][3]:1;"
        "for(let k=1;k<D.CK.length;k++){const q=D.CK[k];const a=SS((t-q[0])/1.0);if(a<=0)break;cx+=(q[1]-cx)*a;cy+=(q[2]-cy)*a;z+=(q[3]-z)*a;}"
        "cx+=7*Math.sin((t-D.T0)*.7);cy+=5*Math.sin((t-D.T0)*.53+1.3);"
        "cam.setAttribute('transform','translate('+(D.W/2)+' '+(D.H/2)+') scale('+z+') translate('+(-cx)+' '+(-cy)+')');"
        "bg.setAttribute('transform','translate('+((D.W/2-cx)*.35)+' '+((D.H/2-cy)*.35)+')');"
        "fx.setAttribute('transform','translate('+((D.W/2-cx)*1.5)+' '+((D.H/2-cy)*1.5-(t-D.T0)*9)+')');"
        # 3D: the drawing plane settles from a steep tilt to a gentle one, yaw follows the camera; fade in / out
        "const u=t-D.T0;const rx=D.tilt?(5+16*(1-E(u/.9))+2*(1-C(u/(D.T1-D.T0)))):0;const ry=D.tilt?(-(cx-D.W/2)/D.W*9):0;"
        "wr.style.transform='perspective(1800px) rotateX('+rx+'deg) rotateY('+ry+'deg) scale('+(.94+.06*E(u/.7))+')';"
        "wr.style.opacity=Math.min(E(u/.35),C((D.T1-t)/.22));"
        # alive: gears spin, pipes flow, doors open, beams tilt, knobs slide
        "for(const a of D.AN){const el=$(a[1]);if(!el)continue;"
        "if(a[0]=='rot'){const d=Math.max(0,t-a[4]);el.setAttribute('transform','rotate('+(a[5]*d*(1-Math.exp(-d*2)))+' '+a[2]+' '+a[3]+')');}"
        "else if(a[0]=='flow'){const d=t-a[2];el.style.opacity=C(d/.3)*.85;el.style.strokeDashoffset=-Math.max(0,d)*110;}"
        "else if(a[0]=='open'){const o=E((t-a[2])/.55);el.style.transform='perspective(600px) rotateY('+(-68*o)+'deg)';const lg=$(a[3]);if(lg)lg.setAttribute('opacity',.55*o);}"
        "else if(a[0]=='tilt'){const o=IO((t-a[4])/.6);el.setAttribute('transform','rotate('+(a[5]*o)+' '+a[2]+' '+a[3]+')');}"
        "else if(a[0]=='move'){const o=IO((t-a[2])/.7);el.setAttribute('transform','translate('+(a[3]*o)+' 0)');}}"
        # accent bloom on its word, then the punch: everything else steps back, the accent breathes
        "if(ag&&D.AK!==null){const d=t-D.AK;let o=d<0?0:(d<.35?d/.35:Math.max(.42,1-(d-.35)/.9));"
        "if(D.TP!==null&&t>D.TP){const q=t-D.TP;o=Math.max(o,.55+.45*Math.exp(-q*1.6))+.1*Math.sin(q*3.2);}ag.setAttribute('opacity',o);}"
        "const dm=D.TP===null?0:SS((t-D.TP)/.5);"
        "for(const x of EX){if(!x[0])continue;const o=x[2]?1:1-.58*dm;x[0].style.opacity=o;if(x[1])x[1].style.opacity=x[2]?1:1-.5*dm;"
        "if(x[2]&&D.TP!==null){const q=t-D.TP;const k=q>0?1+.045*Math.sin(Math.min(1,q/.5)*Math.PI):1;x[0].style.transformBox='fill-box';x[0].style.transformOrigin='center';x[0].style.transform='scale('+k+')';}}")
    # same property-setter driver as common._drive (deterministic under any seek order)
    d = max(.05, t1 - t0)
    s.T("(function(){" + setup + "const F=function(t){" + body_js + "};let _v=0;const o={};"
        "Object.defineProperty(o,'v',{get(){return _v},set(x){_v=x;F(x)}});"
        f"tl.fromTo(o,{{v:{t0:.3f}}},{{v:{t0 + d:.3f},duration:{d:.3f},ease:'none',immediateRender:false}},{t0:.3f});F({t0:.3f});}})();")
