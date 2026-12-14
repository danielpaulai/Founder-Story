"""Founder-story scenes: the brand mark in the corner, two-level statement titles, archive polaroids dropping one per
word, a black-and-white grade on the loss line, stacked panels ("NO PLAN / NO NICHE / NO CLIENTS") and a fast proof
montage with labels. Every colour comes from the world (C.*) at build time."""
from pathlib import Path
from .common import C, esc, J, P, asset, _Rnd, has_logo
from .scenes_media import _probe

VIDEO = (".mp4", ".mov", ".webm", ".m4v")


def _media(s, src, t0, t1, style, frm=0, cls=""):
    rel = asset(s, src, sub="story")
    if Path(src).suffix.lower() in VIDEO:
        return (f'<video class="clip {cls}" src="{rel}" muted playsinline data-start="{t0:.3f}" data-duration="{max(.1, t1 - t0):.3f}" '
                f'data-media-start="{frm}" style="{style}"></video>')
    return f'<img class="{cls}" src="{rel}" style="{style}">'


def _over(s, t0, t1, inner, z=8):
    """a full-frame layer that cuts in and out (no blur-zoom entry, no push): for cards that own the frame"""
    i = s.id("st")
    s.body.append(f'<div class="scene over" id="{i}" style="z-index:{z}"><div class="full" id="{i}c">{inner}</div></div>')
    if s.w["light"]:
        s.T(f'tl.set("#{i}",{{opacity:1}},{P(t0):.3f});tl.to("#{i}",{{opacity:0,duration:.18}},{t1:.3f});')
    else:
        s.T(f'tl.set("#{i}",{{opacity:1}},{P(t0):.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});')
    return i


# ───────────────────────── brand mark (logo top-left, the whole reel) ─────────────────────────
def sc_brandmark(s, b):
    """The kit logo in the top-left corner for the whole reel, above every scene.
    keys: t0 (0), t1 (dur), logo ("logo:brand"), h (68), x (52), y (64), handle (true: the kit handle beside the mark),
    white [[t0, t1], ...] (spans where the mark turns white, e.g. over a red flash), hide [[t0, t1], ...]."""
    t0 = b.get("t0", 0); t1 = b.get("t1", s.spec["dur"]); h = b.get("h", 68); i = s.id("bm")
    src = asset(s, b.get("logo", "logo:brand"))
    if b.get("logo", "logo:brand") == "logo:brand" and not has_logo():
        src = None              # the logo is optional: no logo -> the handle alone, in the brand accent
    handle = s.profile.get("handle") if b.get("handle", True) else ""
    if not src and not handle: handle = s.profile.get("name") or ""
    hd = (f'<span style="font-family:\'IT\';font-weight:{800 if not src else 700};font-size:{round(h * (.6 if not src else .44))}px;letter-spacing:-.01em;color:{C.ACC if not src else "#fff"};'
          f'text-shadow:0 2px 10px rgba(0,0,0,.45);margin-left:{round(h * .26) if src else 0}px">{esc(handle)}</span>') if handle else ""
    white0 = "brightness(0) invert(1)" if s.wname == "brand-red" else "none"
    s.body.append(f'<div id="{i}" style="position:absolute;left:{b.get("x", 52)}px;top:{b.get("y", 64)}px;z-index:40;display:flex;'
                  f'align-items:center;opacity:0;filter:drop-shadow(0 4px 14px rgba(0,0,0,.35))">'
                  + (f'<img id="{i}m" src="{src}" style="height:{h}px;width:auto;filter:{white0}">' if src else f'<span id="{i}m"></span>') + f'{hd}</div>')
    s.T(f'tl.fromTo("#{i}",{{opacity:0,x:-14}},{{opacity:1,x:0,duration:.4,ease:"power3.out",immediateRender:false}},{P(t0):.3f});'
        f'tl.to("#{i}",{{opacity:0,duration:.2}},{P(t1 - .2):.3f});')
    for a, z in b.get("white", []):
        s.T(f'tl.set("#{i}m",{{filter:"brightness(0) invert(1)"}},{s.at(a):.3f});tl.set("#{i}m",{{filter:"{white0}"}},{s.at(z):.3f});')
    for a, z in b.get("hide", []):
        s.T(f'tl.set("#{i}",{{opacity:0}},{s.at(a):.3f});tl.set("#{i}",{{opacity:1}},{s.at(z):.3f});')


# ───────────────────────── statement: small italic kicker over one huge caps word ─────────────────────────
def sc_statement(s, b):
    """Two-level story title above the head: a small accent italic lead-in, then one or two huge caps words that land
    word by word. keys: t0, t1, kicker, kicker_at, words [{text, at, accent?}], y (200), size (auto), align center|left,
    band (true: a soft dark band behind for readability on a bright frame). Max ~14 characters per line."""
    t0, t1 = s.at(b["t0"]), s.at(b["t1"]); i = s.id("stm")
    words = b["words"]; chars = max(len(" ".join(w["text"] for w in words)), 4)
    size = b.get("size") or int(max(90, min(210, 940 / (.62 * chars))))   # one line across 960 px
    y = b.get("y", 200); al = b.get("align", "center")
    kfs = round(min(size * .36, 1650 / max(8, len(b.get("kicker") or "x"))))
    kick = (f'<div id="{i}k" style="font-family:\'IS\';font-style:italic;font-weight:600;font-size:{kfs}px;white-space:nowrap;'
            f'color:{C.ACC};letter-spacing:-.01em;margin-bottom:{round(size * .02)}px;opacity:0">{esc(b["kicker"])}</div>') if b.get("kicker") else ""
    ws = "".join(f'<span id="{i}w{n}" style="display:inline-block;margin:0 .09em;opacity:0;{"color:" + C.ACC if w.get("accent") else ""}">'
                 f'{esc(w["text"])}</span>' for n, w in enumerate(words))
    band = (f'<div style="position:absolute;left:-40px;right:-40px;top:{y - 120}px;height:{round(size * 1.9 + 200)}px;'
            f'background:radial-gradient(ellipse 60% 50% at 50% 50%,rgba(0,0,0,.42),transparent 72%);filter:blur(10px)"></div>') if b.get("band", True) and not s.w["light"] else ""
    inner = (band + f'<div style="position:absolute;left:60px;right:60px;top:{y}px;text-align:{al}">{kick}'
             f'<div style="white-space:nowrap;font-family:\'IT\';font-weight:900;font-size:{size}px;line-height:.9;letter-spacing:-.04em;text-transform:uppercase;'
             f'color:{C.WINK if s.w["light"] else "#FFFFFF"};text-shadow:{"none" if s.w["light"] else "0 8px 30px rgba(0,0,0,.45)"}">{ws}</div></div>')
    sid = _over(s, t0, t1, inner, z=9)
    if b.get("kicker"):
        ka = s.at(b.get("kicker_at", t0))
        s.T(f'tl.fromTo("#{i}k",{{opacity:0,y:16}},{{opacity:1,y:0,duration:.28,ease:"power3.out",immediateRender:false}},{P(ka):.3f});')
    for n, w in enumerate(words):
        ta = s.at(w["at"])
        # word pop: 0.6 -> 1.08 -> 1.0 with a short blur, the settle reads as weight
        s.T(f'tl.fromTo("#{i}w{n}",{{opacity:0,scale:.6,filter:"blur(8px)"}},{{opacity:1,scale:1.08,filter:"blur(0px)",duration:.14,ease:"power2.out",immediateRender:false}},{P(ta):.3f});'
            f'tl.to("#{i}w{n}",{{scale:1,duration:.12,ease:"power2.inOut"}},{ta + .14:.3f});')
        s.sfx(ta, "cardhit" if n == len(words) - 1 else "tick", -22 if n == len(words) - 1 else -26)
    s.T(f'tl.to("#{sid}c",{{opacity:0,y:-20,duration:.22,ease:"power2.in"}},{P(t1 - .22):.3f});tl.set("#{sid}c",{{opacity:1,y:0}},{t1 + .01:.3f});')
    s.txt(" ".join([b.get("kicker", "")] + [w["text"] for w in words]), t0, t1)


# ───────────────────────── hookbox: the opening title in a box (Dec 2026 creator study) ─────────────────────────
HOOKBOX = ("ink", "accent", "paper", "headline")


def sc_hookbox(s, b):
    """The hook as a title in a box above the head, the way top creators open (references/caption-styles.md).
    variant: ink    = black box, bold white italic caps (stage keynote look)
             accent = boxes in the brand colour, bold text, one box per line (street interview look)
             paper  = white rounded boxes, black bold text, one per line (podcast / interview look)
             headline = no box: big italic caps in the brand colour with a small caps lead-in (explainer look)
    keys: t0, t1, lines ["line one", "line two"] (max ~22 characters each, the founder's own words), y (230),
    at (one time per line, optional: lines land on their words), lead (headline only: small line above)."""
    t0, t1 = s.at(b["t0"]), s.at(b["t1"]); i = s.id("hk")
    v = b.get("variant", "ink")
    if v not in HOOKBOX: raise SystemExit(f"hookbox variant must be one of {HOOKBOX}, got {v!r}")
    lines = b["lines"]; y = b.get("y", 230)
    longest = max(len(x) for x in lines)
    if v == "headline":
        size = int(max(64, min(132, 900 / (.6 * longest))))
        lead = (f'<div id="{i}l" style="font-weight:800;font-size:{round(size * .34)}px;letter-spacing:.02em;text-transform:uppercase;'
                f'color:#fff;text-shadow:0 3px 14px rgba(0,0,0,.6);opacity:0">{esc(b.get("lead", ""))}</div>') if b.get("lead") else ""
        rows = "".join(f'<div id="{i}r{n}" style="font-family:\'IS\';font-weight:800;font-size:{size}px;line-height:.95;text-transform:uppercase;'
                       f'color:{C.ACC};text-shadow:0 6px 26px rgba(0,0,0,.55);opacity:0">{esc(x)}</div>' for n, x in enumerate(lines))
        inner = f'<div style="position:absolute;left:60px;right:60px;top:{y}px;text-align:center">{lead}{rows}</div>'
    else:
        size = int(max(44, min(78, 860 / (.56 * longest))))
        bg, fg, rad, ital = {"ink": ("#0B0B0C", "#FFFFFF", 10, True), "accent": (C.ACC, C.ON_ACC, 12, False),
                             "paper": ("#FFFFFF", "#0B0B0C", 16, False)}[v]
        rows = "".join(f'<div id="{i}r{n}" style="display:inline-block;background:{bg};color:{fg};padding:8px 24px 12px;border-radius:{rad}px;'
                       f'margin:{0 if v == "ink" else 6}px 0;font-weight:900;font-size:{size}px;line-height:1.08;letter-spacing:-.02em;'
                       f'{"font-style:italic;text-transform:uppercase;" if ital else ""}box-shadow:0 14px 34px rgba(0,0,0,.35);opacity:0">{esc(x)}</div><br>'
                       for n, x in enumerate(lines))
        if v == "ink":   # one box holding every line
            rows = (f'<div id="{i}r0" style="display:inline-block;background:{bg};color:{fg};padding:14px 30px 18px;border-radius:{rad}px;font-weight:900;'
                    f'font-style:italic;text-transform:uppercase;font-size:{size}px;line-height:1.04;letter-spacing:-.02em;box-shadow:0 14px 34px rgba(0,0,0,.4);opacity:0">'
                    + "<br>".join(esc(x) for x in lines) + '</div>')
        inner = f'<div style="position:absolute;left:50px;right:50px;top:{y}px;text-align:center">{rows}</div>'
    sid = _over(s, t0, t1, inner, z=9)
    n_rows = 1 if v == "ink" else len(lines)
    ats = b.get("at") or []
    if v == "headline" and b.get("lead"):
        s.T(f'tl.fromTo("#{i}l",{{opacity:0,y:12}},{{opacity:1,y:0,duration:.22,ease:"power3.out",immediateRender:false}},{P(t0):.3f});')
    for n in range(n_rows):
        ta = s.at(ats[n]) if n < len(ats) else t0 + n * .18
        s.T(f'tl.fromTo("#{i}r{n}",{{opacity:0,scale:.86,y:10}},{{opacity:1,scale:1,y:0,duration:.16,ease:"back.out(2.2)",immediateRender:false}},{P(ta):.3f});')
        s.sfx(ta, "tick", -26)
    s.T(f'tl.to("#{sid}c",{{opacity:0,y:-16,duration:.2,ease:"power2.in"}},{P(t1 - .2):.3f});tl.set("#{sid}c",{{opacity:1,y:0}},{t1 + .01:.3f});')
    s.txt(" ".join([b.get("lead", "")] + list(lines)), t0, t1)


# ───────────────────────── polaroids: archive photos dropping one per word ─────────────────────────
def sc_polaroids(s, b):
    """Real archive photos in white polaroid frames drop onto a blurred, darkened copy of the first photo, one per word,
    slightly turned, with a shadow; the camera pushes in slowly. Owns the frame (put the face on "hide" or let it cover).
    keys: t0, t1, items [{src, at, x, y, w, rot, label?}] (x, y = centre in px), push (1.06), dim (.55), stamp
    {text, at} (an optional red date stamp)."""
    t0, t1 = s.at(b["t0"]), s.at(b["t1"]); i = s.id("pol"); rnd = _Rnd(len(b["items"]) * 7 + int(t0 * 10))
    items = b["items"]
    bg = _media(s, items[0]["src"], t0, t1, "position:absolute;inset:-80px;width:1240px;height:2080px;object-fit:cover;filter:blur(38px) saturate(.8)")
    cards = ""
    for n, it in enumerate(items):
        w = it.get("w", 620); rot = it.get("rot", round(rnd(-6, 6), 1)); x, y = it.get("x", 540), it.get("y", 900)
        pad = round(w * .045)
        lab = (f'<div style="font-family:\'IS\';font-size:{round(w * .075)}px;color:#222;text-align:center;margin-top:{round(pad * .5)}px">'
               f'{esc(it["label"])}</div>') if it.get("label") else ""
        media = _media(s, it["src"], t0, t1, f"display:block;width:{w - 2 * pad}px;height:auto;max-height:{round(w * 1.35)}px;object-fit:cover",
                       it.get("from", 0))
        cards += (f'<div id="{i}p{n}" style="position:absolute;left:{x}px;top:{y}px;transform:translate(-50%,-50%) rotate({rot}deg);'
                  f'background:#FBFAF7;padding:{pad}px {pad}px {round(pad * (2.4 if not lab else 1.2))}px;border-radius:6px;opacity:0;'
                  f'box-shadow:0 40px 80px rgba(0,0,0,.55),0 4px 10px rgba(0,0,0,.3)">{media}{lab}</div>')
    stamp = ""
    if b.get("stamp"):
        stamp = (f'<div id="{i}s" style="position:absolute;left:70px;top:230px;z-index:3;opacity:0;background:{C.ACC};color:{C.ON_ACC};'
                 f'font-family:\'IT\';font-weight:900;font-size:54px;letter-spacing:-.02em;padding:8px 24px 12px;border-radius:14px;transform:rotate(-3deg)">'
                 f'{esc(b["stamp"]["text"])}</div>')
    inner = (f'<div style="position:absolute;inset:0;overflow:hidden;background:{C.BG}">{bg}'
             f'<div style="position:absolute;inset:0;background:rgba(0,0,0,{b.get("dim", .55)})"></div></div>'
             f'<div id="{i}cam" style="position:absolute;inset:0;transform-origin:50% 48%">{cards}</div>{stamp}')
    _over(s, t0, t1, inner)
    s.T(f'tl.fromTo("#{i}cam",{{scale:1}},{{scale:{b.get("push", 1.06)},duration:{max(.1, t1 - t0):.3f},ease:"none"}},{t0:.3f});')
    for n, it in enumerate(items):
        ta = s.at(it["at"]); rot = None
        s.T(f'tl.fromTo("#{i}p{n}",{{opacity:0,scale:1.3,y:-70}},{{opacity:1,scale:1,y:0,duration:.34,ease:"back.out(1.6)",immediateRender:false}},{P(ta):.3f});')
        s.sfx(ta, "snick" if n else "swoosh", -22)
    if b.get("stamp"):
        ta = s.at(b["stamp"]["at"])
        s.T(f'tl.fromTo("#{i}s",{{opacity:0,scale:1.6}},{{opacity:1,scale:1,duration:.22,ease:"back.out(2.4)",immediateRender:false}},{P(ta):.3f});')
        s.sfx(ta, "cardhit", -22)
        s.txt(b["stamp"]["text"], ta, t1)


# ───────────────────────── grade: black and white on the loss line, warm flash on return ─────────────────────────
def sc_grade(s, b):
    """Grades the FACE video for a span: look "mono" (black and white, a little contrast), "desat" (55 % less colour: the loss-beat look) or "dim" (darker, desaturated).
    On the way back the colour returns under a short warm light flash. keys: t0, t1, look, flash (true), ease_in (.25)."""
    t0, t1 = s.at(b["t0"]), s.at(b["t1"]); i = s.id("gr")
    f = {"mono": "grayscale(1) contrast(1.18) brightness(.9)", "desat": "saturate(.45) contrast(1.08) brightness(.94)",
         "dim": "saturate(.35) brightness(.72) contrast(1.05)"}[b.get("look", "mono")]
    s.T(f'tl.fromTo("#fv",{{filter:"{(s.spec.get("film_look") or {}).get("grade") or "none"}"}},{{filter:"{f}",duration:{b.get("ease_in", .25)},ease:"power2.out",immediateRender:false}},{P(t0):.3f});'
        f'tl.set("#fv",{{filter:"{(s.spec.get("film_look") or {}).get("grade") or "none"}"}},{t1:.3f});')   # back to the style grade
    if b.get("flash", True):
        warm1 = "rgba(255,196,140,.85)"; warm2 = C.A(.45)
        s.body.append(f'<div id="{i}" style="position:absolute;inset:0;z-index:14;opacity:0;pointer-events:none;mix-blend-mode:screen;'
                      f'background:radial-gradient(ellipse 90% 70% at 20% 30%,{warm1},{warm2} 55%,transparent 80%)"></div>')
        s.T(f'tl.fromTo("#{i}",{{opacity:0}},{{opacity:.9,duration:.08,immediateRender:false}},{P(t1 - .04):.3f});'
            f'tl.to("#{i}",{{opacity:0,duration:.32,ease:"power2.out"}},{t1 + .06:.3f});')
        s.sfx(t1, "swoosh", -26)


# ───────────────────────── panels: N stacked clips, a big caps line per panel ─────────────────────────
def sc_panels(s, b):
    """Stacked panels that own the frame ("NO PLAN, / NO NICHE, / NO CLIENTS."): each panel is a real clip or photo
    in a rounded window that slides in on its word with its line in big caps. keys: t0, t1, items [{src, from, at, text,
    crop_y (0-1 focus)}], margin (24), gap (16), r (28), size (112)."""
    t0, t1 = s.at(b["t0"]), s.at(b["t1"]); i = s.id("pan"); items = b["items"]; n = len(items)
    mg, gap, r = b.get("margin", 24), b.get("gap", 16), b.get("r", 28)
    top0, bot = b.get("top", 170), b.get("bottom", 1740)    # keep the top for the corner logo, the bottom for captions
    h = (bot - top0 - gap * (n - 1)) / n; size = b.get("size", 112)
    panes = ""
    for k, it in enumerate(items):
        y = top0 + k * (h + gap)
        try:
            from .scenes_media import _probe, _copy
            pw, ph = _probe(_copy(s, it["src"])[1])
            vis = min(1, h / ((1080 - 2 * mg) / pw * ph))   # panel height vs the picture's height at panel width
            if vis < .6: s.layout.append((str(it["src"]), f"panel shows only {vis:.0%} of its height: use fewer panels or a montage"))
        except Exception:
            pass
        media = _media(s, it["src"], t0, t1, f"position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% {round(it.get('crop_y', .4) * 100)}%",
                       it.get("from", 0))
        panes += (f'<div id="{i}p{k}" style="position:absolute;left:{mg}px;top:{y:.0f}px;width:{1080 - 2 * mg}px;height:{h:.0f}px;'
                  f'border-radius:{r}px;overflow:hidden;opacity:0;box-shadow:0 30px 70px rgba(0,0,0,.5)">{media}'
                  f'<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.12),rgba(0,0,0,.55))"></div>'
                  f'<div id="{i}t{k}" style="position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);text-align:center;'
                  f'font-family:\'IT\';font-weight:900;font-size:{size}px;letter-spacing:-.04em;text-transform:uppercase;color:#fff;'
                  f'text-shadow:0 6px 26px rgba(0,0,0,.6)">{esc(it["text"])}</div></div>')
    _over(s, t0, t1, f'<div style="position:absolute;inset:0;background:{C.BG}"></div>{panes}')
    for k, it in enumerate(items):
        ta = s.at(it["at"]); dx = 1 if k % 2 == 0 else -1
        s.T(f'tl.fromTo("#{i}p{k}",{{opacity:0,x:{dx * 140},scale:.96}},{{opacity:1,x:0,scale:1,duration:.32,ease:"power3.out",immediateRender:false}},{P(ta - .06):.3f});'
            f'tl.fromTo("#{i}t{k}",{{opacity:0,scale:.7}},{{opacity:1,scale:1,duration:.22,ease:"back.out(2)",immediateRender:false}},{P(ta):.3f});')
        s.sfx(ta, "cardhit" if k == n - 1 else "swoosh", -22)
    for k, it in enumerate(items):
        s.txt(it["text"], s.at(it["at"]), t1)


# ───────────────────────── montage: fast proof cuts with a label each ─────────────────────────
def sc_montage(s, b):
    """A fast run of real clips / photos that own the frame, a hard cut on each word, each with a short label in accent
    caps (country, event, name). keys: t0, t1, items [{src, from, at, label?, crop_y?}], window (false: full bleed;
    true: rounded window with margin), label_y (300), push (1.08 per shot)."""
    t0, t1 = s.at(b["t0"]), s.at(b["t1"]); i = s.id("mon"); items = b["items"]
    win = b.get("window", False); ly = b.get("label_y", 300)
    shots = ""
    for k, it in enumerate(items):
        ta = s.at(it["at"]); te = s.at(items[k + 1]["at"]) if k + 1 < len(items) else t1
        fit = it.get("fit", b.get("fit", "contain"))
        if fit == "contain":   # sharp: the clip at its own shape in a rounded window over a blurred copy of itself
            bgm = _media(s, it["src"], ta, te, "position:absolute;inset:-60px;width:1200px;height:2040px;object-fit:cover;filter:blur(40px) brightness(.55) saturate(.9)", it.get("from", 0))
            sw, sh = _probe(Path(s.rel(it["src"])))
            mg = min(1032 / sw, 1380 / sh, b.get("max_mag", 1.5)); fw, fh = sw * mg, sh * mg; fx, fy = (1080 - fw) / 2, max(380, 900 - fh / 2)
            fy = min(fy, 1760 - fh)
            fg = _media(s, it["src"], ta, te, "position:absolute;inset:0;width:100%;height:100%;object-fit:cover", it.get("from", 0))
            body = bgm + (f'<div style="position:absolute;left:{fx:.0f}px;top:{fy:.0f}px;width:{fw:.0f}px;height:{fh:.0f}px;border-radius:32px;overflow:hidden;'
                          f'box-shadow:0 40px 90px rgba(0,0,0,.6),0 0 0 1.5px rgba(255,255,255,.14)">{fg}</div>')
            if mg > 1.5: print(f"montage WARN {it['src']}: magnified {mg:.2f}x")
        else:
            body = _media(s, it["src"], ta, te, f"position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% {round(it.get('crop_y', .4) * 100)}%", it.get("from", 0))
        box = "inset:0"
        lab = (f'<div id="{i}l{k}" style="position:absolute;left:0;right:0;top:{ly}px;text-align:center;opacity:0">'
               f'<span style="display:inline-block;background:{C.ACC};color:{C.ON_ACC};font-family:\'IT\';font-weight:900;font-size:76px;'
               f'letter-spacing:-.03em;text-transform:uppercase;padding:6px 28px 12px;border-radius:18px;transform:rotate(-2deg)">{esc(it["label"])}</span></div>') if it.get("label") else ""
        shots += (f'<div id="{i}s{k}" style="position:absolute;{box};overflow:hidden;opacity:0"><div id="{i}z{k}" style="position:absolute;inset:0">'
                  f'{body}</div>'
                  f'<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.35),transparent 35%,transparent 60%,rgba(0,0,0,.45))"></div>{lab}</div>')
        s.T(f'tl.set("#{i}s{k}",{{opacity:1}},{P(ta):.3f});tl.set("#{i}s{k}",{{opacity:0}},{te:.3f});'
            f'tl.fromTo("#{i}z{k}",{{scale:1}},{{scale:{b.get("push", 1.08)},duration:{max(.1, te - ta):.3f},ease:"none"}},{P(ta):.3f});')
        if it.get("label"):
            s.T(f'tl.fromTo("#{i}l{k}",{{opacity:0,scale:1.4}},{{opacity:1,scale:1,duration:.16,ease:"back.out(2.6)",immediateRender:false}},{P(ta + .04):.3f});')
            s.txt(it["label"], ta, te)
        s.sfx(ta, "cardhit" if it.get("label") else "swoosh", -24)
    _over(s, t0, t1, f'<div style="position:absolute;inset:0;background:{C.BG}"></div>{shots}')
