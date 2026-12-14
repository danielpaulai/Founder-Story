"""Archive + proof scenes: light table of real photos, evidence board, headline card, physical money stacks,
pictogram of people."""
import json, math, re
from pathlib import Path
from .common import C, esc, J, P, proj, asset, sync, logo_path, LOGOS, ASSETS, _drive, _handles, _font_px, _Rnd






def _asset(s, src, dark_bg=True):
    """logo:<name> (white variant on dark tiles when the mark is near-black), assets/... as is, any other path copied in;
    animated webp / gif become an mp4 in common.asset"""
    return asset(s, src, dark_bg, "ar")


def _fonts(s):
    """handwriting fonts: Caveat (labels, OFL) + Permanent Marker (banners, Apache-2.0), one @font-face per reel"""
    if getattr(s, "_l3f", False): return
    s.body.append('<style>@font-face{font-family:"HW";src:url("assets/fonts/Caveat-latin.woff2") format("woff2");font-weight:400 700}'
                  '@font-face{font-family:"PM";src:url("assets/fonts/PermanentMarker-latin.woff2") format("woff2")}</style>')
    s._l3f = True


def _hbox(x, y, w, h, seed, amp=3.0, r=18):
    """hand-drawn rounded box: one wobbly closed path + a short overshoot (fineliner look)"""
    R = _Rnd(seed); j = lambda: R(-amp, amp)
    pts = [(x + r, y + j()), (x + w - r, y + j()), (x + w + j(), y + r), (x + w + j(), y + h - r), (x + w - r, y + h + j()),
           (x + r, y + h + j()), (x + j(), y + h - r), (x + j(), y + r)]
    c = [(x + w + j() * .5, y + j() * .5), (x + w + j() * .5, y + h + j() * .5), (x + j() * .5, y + h + j() * .5), (x + j() * .5, y + j() * .5)]
    d = (f"M{pts[0][0]:.1f},{pts[0][1]:.1f} L{pts[1][0]:.1f},{pts[1][1]:.1f} Q{c[0][0]:.1f},{c[0][1]:.1f} {pts[2][0]:.1f},{pts[2][1]:.1f} "
         f"L{pts[3][0]:.1f},{pts[3][1]:.1f} Q{c[1][0]:.1f},{c[1][1]:.1f} {pts[4][0]:.1f},{pts[4][1]:.1f} L{pts[5][0]:.1f},{pts[5][1]:.1f} "
         f"Q{c[2][0]:.1f},{c[2][1]:.1f} {pts[6][0]:.1f},{pts[6][1]:.1f} L{pts[7][0]:.1f},{pts[7][1]:.1f} Q{c[3][0]:.1f},{c[3][1]:.1f} "
         f"{pts[0][0] + 14:.1f},{pts[0][1] + j() * .6:.1f}")
    return d


def _hloop(cx, cy, rx, ry, seed, turns=1.12, amp=.05):
    """hand-drawn loop (marker circle that overshoots its start)"""
    R = _Rnd(seed); n = 40; pts = []
    a0 = -2.3 + R(-.2, .2)
    for k in range(n + 1):
        a = a0 + 2 * math.pi * turns * k / n; f = 1 + amp * math.sin(k * .9 + R(-.3, .3)) + .03 * k / n
        pts.append((cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)))
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _draw_on(sel, t, d=.45, ease="power2.out"):
    """stroke draw-on for paths that carry pathLength="1" (any scale, no getTotalLength needed)"""
    return f'tl.fromTo("{sel}",{{strokeDashoffset:1}},{{strokeDashoffset:0,duration:{d},ease:"{ease}",immediateRender:true}},{t:.3f});'


def _region(b, dflt_top=1100):
    y0 = b.get("y", 150); top = b.get("top", dflt_top); return y0, top - 60


# ═════════════════════════ 1. headline (caption-news) ═════════════════════════
_MK = re.compile(r"(\*[^*]+\*|_[^_]+_|~[^~]+~)")


def sc_headline(s, b):
    """Breaking-style AI-news card. keys:
    t0, t1, lines [{text, at}] (1-3 lines, each slams on its word; markup: *word* = accent block (one per card),
    _word_ = hand-drawn underline, ~word~ = strike-through + dim), marks [word per _/~ span, in order] (default: line at + .5),
    source (REQUIRED, e.g. "Anthropic blog"), date (REQUIRED, e.g. "10 Dec 2026"), source_at (default last line at + .35),
    logo ("logo:claude", shown in the source tag), kicker ("AI NEWS"), label ("BREAKING"), ticker [str] (optional, mono strip),
    doc {src, at, hl: [x, y, w, h] fractions of the image to highlight} (optional screenshot of the source, highlighted on its word),
    size (headline px, auto), top (face top, 1100), y (150), lift.
    Limits: ~16 characters per line at full size (auto-shrinks to 60 px), 3 lines, ticker items <= 40 chars."""
    if not b.get("source") or not b.get("date"):
        raise SystemExit("headline: 'source' and 'date' are required (from the news item, never invented)")
    t0, t1 = b["t0"], b["t1"]; i = s.id("hn"); y0, ybot = _region(b)
    lines = b["lines"][:3]; L = max(len(re.sub(r"[*_~]", "", ln["text"])) for ln in lines)
    size = b.get("size", int(max(60, min(104, 1500 / max(8, L)))))
    doc = b.get("doc"); tick = b.get("ticker")
    head_h = 92; src_h = 84; tick_h = 76 if tick else 0
    lines_h = len(lines) * size * 1.08 + 26
    avail = ybot - y0
    doc_h = max(0, min(380, avail - (head_h + lines_h + src_h + tick_h + 70))) if doc else 0
    if doc and doc_h < 180: doc_h = 0; print("headline: no room for the doc screenshot (raise the face or drop a line)")
    ph = head_h + lines_h + src_h + (doc_h + 26 if doc_h else 0) + tick_h + 40
    if ph > avail + 1: print(f"headline: WARNING card {ph:.0f}px > room {avail}px; lower size or lines")
    # ── header: accent BREAKING block with a live dot, kicker, date
    hdr = (f'<div style="position:absolute;left:34px;top:28px;display:flex;align-items:center;gap:18px">'
           f'<div id="{i}lb" style="display:flex;align-items:center;gap:12px;background:{C.ACC};color:{C.N("#140C06")};font:900 26px IT;letter-spacing:.14em;'
           f'padding:9px 18px 9px 14px;border-radius:8px"><i id="{i}dot" style="width:14px;height:14px;border-radius:50%;background:{C.N("#140C06")};display:block"></i>'
           f'{esc(b.get("label", "BREAKING"))}</div>'
           f'<div class="mono" id="{i}kk" style="font-size:24px;letter-spacing:.26em;color:{C.MUTE};text-transform:uppercase">{esc(b.get("kicker", "AI NEWS"))}</div></div>'
           f'<div class="mono" id="{i}dt" style="position:absolute;right:34px;top:38px;font-size:24px;letter-spacing:.12em;color:{C.INK};opacity:.82">{esc(b["date"])}</div>'
           f'<div style="position:absolute;left:34px;right:34px;top:{head_h}px;height:1.5px;background:rgba(255,255,255,.12)"></div>')
    # ── headline lines with markup spans
    marks, mk_n, blk = [], 0, 0
    lh = ""
    for k, ln in enumerate(lines):
        parts = _MK.split(ln["text"]); h = ""
        for p in parts:
            if not p: continue
            if p.startswith("*"):
                h += (f'<span style="position:relative;display:inline-block;padding:0 .16em;margin:0 .04em"><span id="{i}bk{blk}" style="position:absolute;inset:.06em 0 .02em;'
                      f'background:{C.ACC};border-radius:10px;transform-origin:0 50%;transform:rotate(-1.2deg)"></span>'
                      f'<span style="position:relative;color:{C.N("#140C06")}">{esc(p[1:-1])}</span></span>')
                blk += 1
            elif p[0] in "_~":
                kind = "u" if p[0] == "_" else "x"
                dpath = "M1,15 C25,12 60,19 99,14" if kind == "u" else "M0,11 C30,8 70,12 100,9"
                h += (f'<span id="{i}m{mk_n}" style="position:relative;display:inline-block">{esc(p[1:-1])}'
                      f'<svg id="{i}mp{mk_n}" viewBox="0 0 100 20" preserveAspectRatio="none" style="position:absolute;left:-3%;width:106%;clip-path:inset(0% 100% 0% 0%);'
                      f'{"top:72%;height:.32em" if kind == "u" else "top:36%;height:.3em"};overflow:visible">'
                      f'<path d="{dpath}" fill="none" stroke="{C.ACC}" stroke-width="{8 if kind == "u" else 9}" '
                      f'stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg></span>')
                marks.append((mk_n, kind, k)); mk_n += 1
            else:
                h += esc(p)
        lh += (f'<div id="{i}l{k}" style="font:900 {size}px/1.04 IT;letter-spacing:-.035em;color:{C.INK};white-space:nowrap;'
               f'text-shadow:0 6px 30px rgba(0,0,0,.4)">{h}</div>')
    lines_html = f'<div style="position:absolute;left:34px;right:34px;top:{head_h + 26}px">{lh}</div>'
    # ── source tag (slides in), optional logo
    sy = head_h + lines_h
    lg = (f'<img src="{_asset(s, b["logo"])}" style="width:40px;height:40px;object-fit:contain;border-radius:8px">') if b.get("logo") else ""
    src = (f'<div id="{i}sr" style="position:absolute;left:34px;top:{sy:.0f}px;display:flex;align-items:center;gap:14px;'
           f'background:rgba(255,255,255,.06);border:1.5px solid rgba(255,255,255,.14);border-radius:14px;padding:10px 20px 10px 14px">'
           f'<div style="width:5px;height:40px;border-radius:3px;background:{C.ACC}"></div>{lg}'
           f'<div class="mono" style="font-size:20px;letter-spacing:.22em;color:{C.MUTE}">SOURCE</div>'
           f'<div style="font:700 30px IT;color:{C.INK};white-space:nowrap">{esc(b["source"])}</div></div>')
    # ── optional source screenshot with highlight sweep
    dh = ""
    if doc_h:
        dy = sy + src_h + 6
        hl = doc.get("hl", [.1, .4, .8, .12])
        dh = (f'<div id="{i}dc" style="position:absolute;left:34px;right:34px;top:{dy:.0f}px;height:{doc_h:.0f}px;border-radius:18px;overflow:hidden;'
              f'border:1.5px solid rgba(255,255,255,.14);background:#000">'
              f'<img id="{i}di" src="{_asset(s, doc["src"])}" style="position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;object-position:{doc.get("pos", "50% 0%")};opacity:.88">'
              f'<div id="{i}dhl" style="position:absolute;left:{hl[0] * 100:.1f}%;top:{hl[1] * 100:.1f}%;width:{hl[2] * 100:.1f}%;height:{hl[3] * 100:.1f}%;'
              f'background:{C.T("#F4863F", .38)};mix-blend-mode:screen;border:3px solid {C.ACC};border-radius:8px;transform-origin:0 50%;transform:scaleX(0)"></div></div>')
    # ── ticker strip
    th = ""
    if tick:
        ty = ph - tick_h - 14
        item = "".join(f'<span style="margin-right:46px">{esc(x)}</span><span style="color:{C.ACC};margin-right:46px">&#9670;</span>' for x in tick)
        reps = max(3, int((1000 + 90 * (t1 - t0)) / max(200, sum(len(x) + 6 for x in tick) * 15.6)) + 2)
        th = (f'<div style="position:absolute;left:0;right:0;top:{ty:.0f}px;height:{tick_h}px;border-top:1.5px solid rgba(255,255,255,.12);'
              f'background:rgba(0,0,0,.35);overflow:hidden;border-radius:0 0 30px 30px">'
              f'<div style="position:absolute;left:0;top:0;bottom:0;width:190px;background:{C.ACC};color:{C.N("#140C06")};font:900 24px IT;letter-spacing:.14em;'
              f'display:flex;align-items:center;justify-content:center;z-index:2">LATEST</div>'
              f'<div id="{i}tk" class="mono" style="position:absolute;left:220px;top:0;height:{tick_h}px;line-height:{tick_h}px;font-size:27px;color:{C.INK};'
              f'white-space:nowrap;opacity:.9">{item * reps}</div></div>')
    card = (f'<div id="{i}p" style="position:absolute;left:50px;top:{y0}px;width:980px;height:{ph:.0f}px;border-radius:32px;overflow:hidden;'
            f'background:linear-gradient(180deg,{C.N("#1A1714", .96)},rgba(15,13,12,.96));border:1.5px solid rgba(255,255,255,.13);'
            f'box-shadow:0 50px 110px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.08)">{hdr}{lines_html}{src}{dh}{th}</div>')
    s.scene(t0, t1, card, enter=b.get("enter", "tilt"))
    # header in, dot pulse (repeat tween is deterministic)
    s.enter(f"#{i}lb", t0 + .1, "pop", .3); s.txt(b.get("label", "BREAKING") + " " + b.get("kicker", "AI NEWS"), t0, t1)
    s.T(f'tl.fromTo("#{i}dot",{{opacity:1}},{{opacity:.25,duration:.45,yoyo:true,repeat:{max(0, int((t1 - t0) / .45))},ease:"sine.inOut"}},{t0 + .2:.3f});')
    s.T(f'tl.fromTo("#{i}dt",{{opacity:0,x:30}},{{opacity:.82,x:0,duration:.35,ease:"power3.out"}},{t0 + .2:.3f});')
    s.txt(b["date"], t0 + .2, t1)
    # chunk slams on the words
    blk_k = 0
    for k, ln in enumerate(lines):
        ta = s.at(ln["at"])
        s.T(f'tl.fromTo("#{i}l{k}",{{opacity:0,scale:1.22,x:-14,filter:"blur(14px)"}},{{opacity:1,scale:1,x:0,filter:"blur(0px)",duration:.2,ease:"power4.out",immediateRender:true}},{P(ta - .04):.3f});')
        s.T(f'tl.set("#{i}l{k}",{{transformOrigin:"0% 50%"}},0);')
        nb = ln["text"].count("*") // 2
        for _ in range(nb):
            s.T(f'tl.fromTo("#{i}bk{blk_k}",{{scaleX:0}},{{scaleX:1,duration:.22,ease:"power3.out",immediateRender:true}},{ta + .02:.3f});'); blk_k += 1
        s.sfx(ta - .02, "slam" if nb else "press", -21 if nb else -24)
        s.txt(re.sub(r"[*_~]", "", ln["text"]), ta, t1)
    # marks: underline draws / strike draws + the struck words dim
    mat = b.get("marks", [])
    for q, (mn, kind, k) in enumerate(marks):
        tm = s.at(mat[q]) if q < len(mat) else s.at(lines[k]["at"]) + .5
        s.T(f'tl.fromTo("#{i}mp{mn}",{{clipPath:"inset(0% 100% 0% 0%)"}},{{clipPath:"inset(0% 0% 0% 0%)",duration:.3,ease:"power2.out",immediateRender:true}},{tm:.3f});')
        if kind == "x": s.T(f'tl.to("#{i}m{mn}",{{color:"{C.N("#F5F2EC", .42)}",duration:.3}},{tm + .05:.3f});')
        s.sfx(tm, "swoosh", -26)
    # source tag slides in (source + date are the trust line)
    tsrc = s.at(b["source_at"]) if b.get("source_at") else s.at(lines[-1]["at"]) + .35
    s.T(f'tl.fromTo("#{i}sr",{{opacity:0,x:-60,clipPath:"inset(0% 100% 0% 0%)"}},{{opacity:1,x:0,clipPath:"inset(0% 0% 0% 0%)",duration:.4,ease:"power3.out",immediateRender:true}},{tsrc:.3f});')
    s.txt("SOURCE " + b["source"], tsrc, t1)
    if doc_h:
        tdc = s.at(doc["at"]) if doc.get("at") else tsrc + .4
        s.T(f'tl.fromTo("#{i}dc",{{opacity:0,y:30}},{{opacity:1,y:0,duration:.4,ease:"power3.out",immediateRender:true}},{P(tdc - .45):.3f});'
            f'tl.fromTo("#{i}di",{{scale:1.0}},{{scale:1.12,duration:{max(.5, t1 - tdc):.2f},ease:"sine.inOut",immediateRender:false}},{tdc:.3f});'
            f'tl.fromTo("#{i}dhl",{{scaleX:0}},{{scaleX:1,duration:.35,ease:"power2.out",immediateRender:true}},{tdc:.3f});')
    if tick:
        dist = 90 * (t1 - t0)
        s.T(f'tl.fromTo("#{i}tk",{{x:0}},{{x:{-dist:.0f},duration:{t1 - t0:.3f},ease:"none",immediateRender:true}},{t0:.3f});')
        s.txt(" ".join(tick), t0, t1)


# ═════════════════════════ 2. evidence (visual-investigation) ═════════════════════════
def sc_evidence(s, b):
    """Investigation board. keys:
    t0, t1, title (small mono heading on the board, optional), items [{src ("logo:github", "assets/..", file) | text,
    label (handwritten caption under it), tag (tiny mono stamp, e.g. a date FROM THE SPEC), x, y (centre, board coords:
    board = 960 wide x (top-60-y) high), w (photo width, 300), rot (deg), at (word it pins on), kind "photo"|"note"|"logo"}],
    strings [{a, b, at}] (item indexes; accent string draws a->b on the word), marks [{item, at, kind "circle"|"box"|"arrow",
    label?}], zoom {item, at, z (1.7)} (camera pushes onto the key piece, the rest dims), top (1100), y (150), lift.
    Limits: 3-6 items, <= 5 strings, 1 zoom; labels <= 4 words. Real screenshots / logos, never invented ones."""
    _fonts(s)
    t0, t1 = b["t0"], b["t1"]; i = s.id("ev"); y0, ybot = _region(b); BW, BH = 960, ybot - y0
    items = b["items"][:6]
    geo = []; ih = ""
    for k, it in enumerate(items):
        kind = it.get("kind", "note" if it.get("text") else ("logo" if str(it.get("src", "")).startswith("logo:") else "photo"))
        w = it.get("w", {"photo": 320, "note": 260, "logo": 190}[kind]); rot = it.get("rot", [-3, 2.5, -1.5, 3.5, -2.5, 1.5][k % 6])
        cx, cy = it["x"], it["y"]
        if kind == "photo":
            ar = it.get("ar", .66); h = w * ar + 64
            inner = (f'<div style="position:absolute;left:12px;top:12px;right:12px;height:{w * ar - 4:.0f}px;overflow:hidden;background:#111">'
                     f'<img src="{_asset(s, it["src"], False)}" style="width:100%;height:100%;object-fit:cover;object-position:{it.get("pos", "50% 30%")}"></div>'
                     f'<div style="position:absolute;left:14px;right:14px;bottom:8px;font:700 34px/1 HW;color:#1E1C1A;text-align:center;white-space:nowrap">{esc(it.get("label", ""))}</div>')
            st = f"background:{C.N('#EFEAE0')};box-shadow:0 22px 40px rgba(0,0,0,.55),0 2px 0 rgba(0,0,0,.2)"
        elif kind == "logo":
            h = w + (46 if it.get("label") else 0)
            inner = (f'<div style="position:absolute;left:0;top:0;width:{w}px;height:{w}px;display:flex;align-items:center;justify-content:center">'
                     f'<img src="{_asset(s, it["src"])}" style="width:{w * .56:.0f}px;height:{w * .56:.0f}px;object-fit:contain"></div>'
                     + (f'<div style="position:absolute;left:0;right:0;bottom:12px;font:700 32px/1 HW;color:{C.INK};text-align:center;white-space:nowrap">{esc(it["label"])}</div>' if it.get("label") else ""))
            st = f"background:linear-gradient(180deg,{C.N('#24201C')},{C.N('#171412')});border:1.5px solid rgba(255,255,255,.14);border-radius:22px;box-shadow:0 22px 40px rgba(0,0,0,.55)"
        else:
            h = it.get("h", 170)
            inner = (f'<div style="position:absolute;left:0;right:0;top:16px;height:2px;background:{C.T("#D65C3C", .35)}"></div>'
                     f'<div style="position:absolute;inset:30px 20px 14px;display:flex;align-items:center;justify-content:center;text-align:center;'
                     f'font:700 {it.get("size", 46)}px/1.02 HW;color:#1E1C1A">{esc(it["text"])}</div>')
            st = (f"background:{C.N('#F3EDDF')};background-image:repeating-linear-gradient(180deg,transparent 0 38px,rgba(60,90,140,.13) 38px 40px);"
                  "box-shadow:0 22px 40px rgba(0,0,0,.55)")
        tag = (f'<div class="mono" style="position:absolute;right:-10px;top:-16px;background:#141210;color:{C.INK};font-size:17px;letter-spacing:.14em;'
               f'padding:5px 10px;border-radius:6px;border:1px solid rgba(255,255,255,.18);transform:rotate({-rot + 2:.1f}deg)">{esc(it["tag"])}</div>') if it.get("tag") else ""
        pin = (f'<div style="position:absolute;left:50%;top:-9px;width:22px;height:22px;margin-left:-11px;border-radius:50%;z-index:3;'
               f'background:radial-gradient(circle at 35% 30%,{C.T("#FFD2B0")},{C.ACC} 45%,{C.T("#9E4A1A")});box-shadow:0 5px 8px rgba(0,0,0,.55)"></div>')
        ih += (f'<div id="{i}i{k}" style="position:absolute;left:{cx - w / 2:.0f}px;top:{cy - h / 2:.0f}px;width:{w}px;height:{h:.0f}px;{st};'
               f'transform:rotate({rot}deg);opacity:0">{inner}{tag}{pin}</div>')
        geo.append((cx, cy, w, h, rot))
    # strings: sagging curve pin -> pin, drawn on the word
    sv = ""
    for q, st_ in enumerate(b.get("strings", [])[:5]):
        a, c = geo[st_["a"]], geo[st_["b"]]
        ax, ay = a[0], a[1] - a[3] / 2 + 2; bx, by = c[0], c[1] - c[3] / 2 + 2
        mx, my = (ax + bx) / 2, (ay + by) / 2 + 40 + abs(bx - ax) * .1
        sv += (f'<path id="{i}s{q}" d="M{ax:.0f},{ay:.0f} Q{mx:.0f},{my:.0f} {bx:.0f},{by:.0f}" pathLength="1" fill="none" stroke="{C.ACC}" stroke-width="4.5" '
               f'stroke-linecap="round" style="stroke-dasharray:1;stroke-dashoffset:1;filter:drop-shadow(0 5px 4px rgba(0,0,0,.55))"/>')
    # marks: circle / box / arrow + handwritten label
    mh, ml = "", ""
    for q, m in enumerate(b.get("marks", [])[:4]):
        cx, cy, w, h, _ = geo[m["item"]]; kind = m.get("kind", "circle")
        if kind == "circle": d = _hloop(cx, cy, w * .66, h * .66, 70 + q)
        elif kind == "box": d = _hbox(cx - w / 2 - 22, cy - h / 2 - 22, w + 44, h + 44, 80 + q, 5, 12)
        else:
            sx, sy_ = (cx - w / 2 - 170, cy + h / 2 + 90) if cx > BW / 2 else (cx + w / 2 + 170, cy + h / 2 + 90)
            ex, ey = (cx - w / 2 - 12, cy + h * .2) if cx > BW / 2 else (cx + w / 2 + 12, cy + h * .2)
            d = (f"M{sx:.0f},{sy_:.0f} Q{(sx + ex) / 2:.0f},{sy_ - 10:.0f} {ex:.0f},{ey:.0f} "
                 f"M{ex + (-30 if ex < sx else 30):.0f},{ey + 6:.0f} L{ex:.0f},{ey:.0f} L{ex + (-8 if ex < sx else 8):.0f},{ey + 30:.0f}")
        mh += (f'<path id="{i}k{q}" d="{d}" pathLength="1" fill="none" stroke="{C.ACC}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" '
               f'style="stroke-dasharray:1;stroke-dashoffset:1;filter:drop-shadow(0 4px 6px rgba(0,0,0,.5))"/>')
        if m.get("label"):
            lx = cx + (w * .5 + 30 if cx < BW * .55 else -w * .5 - 30); ly = cy + h * .5 + 40
            al = "left" if cx < BW * .55 else "right"
            ml += (f'<div id="{i}kl{q}" style="position:absolute;{"left" if al == "left" else "right"}:{(lx if al == "left" else BW - lx):.0f}px;top:{ly:.0f}px;'
                   f'font:700 48px/1 HW;color:{C.ACC};white-space:nowrap;transform:rotate(-3deg);opacity:0;text-shadow:0 3px 10px rgba(0,0,0,.6)">{esc(m["label"])}</div>')
    title = (f'<div class="mono" id="{i}ttl" style="position:absolute;left:28px;top:22px;font-size:20px;letter-spacing:.28em;color:{C.MUTE};z-index:7">'
             f'<span style="color:{C.ACC}">&#9679;</span>&nbsp; {esc(b["title"])}</div>') if b.get("title") else ""
    board = (f'<div id="{i}b" style="position:absolute;left:60px;top:{y0}px;width:{BW}px;height:{BH}px;border-radius:30px;overflow:hidden;'
             f'background:radial-gradient(120% 90% at 30% 20%,{C.N("#221D19")} 0%,{C.N("#151210")} 60%,#0E0C0B 100%);border:1.5px solid rgba(255,255,255,.12);'
             f'box-shadow:0 50px 110px rgba(0,0,0,.6),inset 0 0 120px rgba(0,0,0,.55)">'
             f'<div style="position:absolute;inset:0;opacity:.5;background-image:radial-gradient(rgba(255,255,255,.07) 1.2px,transparent 1.4px);background-size:26px 26px"></div>'
             f'{title}<div id="{i}w" style="position:absolute;left:0;top:0;width:{BW}px;height:{BH}px;transform-origin:0 0">{ih}'
             f'<svg width="{BW}" height="{BH}" style="position:absolute;left:0;top:0;overflow:visible;z-index:5">{sv}{mh}</svg>{ml}</div>'
             f'<div id="{i}dim" style="position:absolute;inset:0;pointer-events:none;opacity:0;background:radial-gradient(40% 32% at 50% 50%,transparent 0%,rgba(8,7,6,.0) 55%,rgba(8,7,6,.72) 100%);z-index:6"></div></div>')
    s.scene(t0, t1, board, enter=b.get("enter", "rise"))
    if b.get("title"): s.txt(b["title"], t0, t1)
    np_ = 0
    for k, it in enumerate(items):
        ta = s.at(it["at"]) if it.get("at") is not None else t0 + .2 + .12 * k; rot = geo[k][4]
        s.T(f'tl.fromTo("#{i}i{k}",{{opacity:0,scale:1.18,y:-40,rotation:{rot - 7}}},{{opacity:1,scale:1,y:0,rotation:{rot},duration:.32,ease:"back.out(1.8)",immediateRender:true}},{P(ta - .06):.3f});')
        if it.get("at") is not None and np_ < 3: s.sfx(ta - .04, "paper", -24); np_ += 1
        s.txt(it.get("label") or it.get("text") or "", ta, t1)
        if it.get("tag"): s.txt(it["tag"], ta, t1)
    for q, st_ in enumerate(b.get("strings", [])[:5]):
        ta = s.at(st_["at"]); s.T(_draw_on(f"#{i}s{q}", ta, .5, "power2.inOut")); s.sfx(ta, "snick", -24)
    for q, m in enumerate(b.get("marks", [])[:4]):
        ta = s.at(m["at"]); s.T(_draw_on(f"#{i}k{q}", ta, .45)); s.sfx(ta, "swoosh", -25)
        if m.get("label"):
            s.T(f'tl.fromTo("#{i}kl{q}",{{opacity:0,clipPath:"inset(0% 100% 0% 0%)"}},{{opacity:1,clipPath:"inset(0% 0% 0% 0%)",duration:.4,ease:"power1.out",immediateRender:true}},{ta + .25:.3f});')
            s.txt(m["label"], ta + .25, t1)
    z = b.get("zoom")
    if z:
        ta = s.at(z["at"]); zz = z.get("z", 1.7); cx, cy = geo[z["item"]][0], geo[z["item"]][1]
        tx, ty = BW / 2 - cx * zz, BH / 2 - cy * zz
        s.T(f'tl.fromTo("#{i}w",{{x:0,y:0,scale:1}},{{x:{tx:.0f},y:{ty:.0f},scale:{zz},duration:.65,ease:"power3.inOut",immediateRender:false}},{P(ta - .1):.3f});'
            f'tl.to("#{i}dim",{{opacity:1,duration:.5}},{ta:.3f});' + (f'tl.to("#{i}ttl",{{opacity:0,duration:.25}},{P(ta - .1):.3f});' if b.get("title") else ""))
        s.sfx(ta - .1, "whoosh", -26)


# ═════════════════════════ 3. physical (data-physical) ═════════════════════════
def _mat():   # top, left face, right face, edge (built per reel from the palette)
    return {
        "block": (f"{C.N('#8A8178')}", f"{C.N('#5E5750')}", f"{C.N('#3F3A35')}", "rgba(255,255,255,.18)"),
        "acc":   (f"{C.T('#FFB27A')}", f"{C.T('#E7722E')}", f"{C.T('#B4521B')}", f"{C.T('#FFE6D2', .55)}"),
        "coin":  (f"{C.T('#E7C88B')}", f"{C.T('#B8914E')}", f"{C.T('#8A6A33')}", f"{C.T('#FFF0C8', .6)}"),
    }


def _slab(w, dh, th, mat, coin=False):
    """one isometric piece as SVG: top rhombus (or ellipse for coins) + two side faces; w width, dh rhombus half-height, th thickness"""
    top, lf, rf, ed = _mat()[mat]
    if coin:
        return (f'<svg width="{w}" height="{2 * dh + th}" viewBox="0 0 {w} {2 * dh + th}" style="position:absolute;left:0;top:0;overflow:visible">'
                f'<path d="M0,{dh} L0,{dh + th} A{w / 2},{dh} 0 0 0 {w},{dh + th} L{w},{dh} Z" fill="{lf}"/>'
                f'<path d="M{w / 2},{2 * dh} L{w / 2},{2 * dh + th} A{w / 2},{dh} 0 0 0 {w},{dh + th} L{w},{dh} A{w / 2},{dh} 0 0 1 {w / 2},{2 * dh} Z" fill="{rf}" opacity=".85"/>'
                f'<ellipse cx="{w / 2}" cy="{dh}" rx="{w / 2}" ry="{dh}" fill="{top}" stroke="{ed}" stroke-width="1.5"/>'
                f'<ellipse cx="{w / 2}" cy="{dh}" rx="{w * .36}" ry="{dh * .72}" fill="none" stroke="{lf}" stroke-width="2" opacity=".6"/></svg>')
    return (f'<svg width="{w}" height="{2 * dh + th}" viewBox="0 0 {w} {2 * dh + th}" style="position:absolute;left:0;top:0;overflow:visible">'
            f'<path d="M0,{dh} L{w / 2},{2 * dh} L{w / 2},{2 * dh + th} L0,{dh + th} Z" fill="{lf}"/>'
            f'<path d="M{w / 2},{2 * dh} L{w},{dh} L{w},{dh + th} L{w / 2},{2 * dh + th} Z" fill="{rf}"/>'
            f'<path d="M0,{dh} L{w / 2},0 L{w},{dh} L{w / 2},{2 * dh} Z" fill="{top}" stroke="{ed}" stroke-width="1.5" stroke-linejoin="round"/></svg>')


def sc_physical(s, b):
    """A number made physical. keys:
    t0, t1, title (serif line), kicker, stacks [{label, value, at, display ("4 days", what the counter lands on; default the
    value), prefix, suffix, accent (true on the ONE stack that matters)}] 1-3 stacks, material "block" | "coin",
    unit (value of one piece; default: a round number so the tallest stack has <= 18 pieces; all stacks share it, so heights
    are honest), legend ("1 block = 1 day", shown next to the first piece), verdict {text, at} (chip after the build, e.g. "3x"
    ONLY if the spec says so), source (small mono line, optional), build (.9 s: pieces fall in this window, the last one LANDS
    on the word + .15), top (1100), y (150), lift.
    Limits: values from the spec only; <= 22 pieces per stack (fractions show as a thin last piece); 3 stacks max."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("ph"); y0, ybot = _region(b)
    st = b["stacks"][:3]; n = len(st); mxv = max(float(x["value"]) for x in st)
    unit = b.get("unit")
    if not unit:
        raw = mxv / 18; e = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
        unit = next(m * e for m in (1, 2, 2.5, 5, 10) if m * e >= raw)
    coin = b.get("material", "block") == "coin"
    pw = {1: 300, 2: 260, 3: 220}[n]; dh = pw * (.26 if coin else .29)
    maxp = max(float(x["value"]) / unit for x in st)
    title_h = 190 if b.get("title") else 70
    base_h = 120; lab_h = 110
    room = ybot - y0 - title_h - base_h - lab_h - 2 * dh - 90
    th = max(10, min(64 if not coin else 30, room / max(1, maxp)))
    gap = {1: 0, 2: 120, 3: 70}[n]; tw = n * pw + (n - 1) * gap; x0 = (1080 - tw) / 2
    base_top = ybot - lab_h - base_h + 10
    html = ""
    if b.get("kicker"): html += f'<div class="kick" style="position:absolute;left:0;right:0;top:{y0}px;text-align:center">{esc(b["kicker"])}</div>'
    if b.get("title"): html += f'<div class="ttl" id="{i}t" style="top:{y0 + (44 if b.get("kicker") else 0)}px;font-size:{b.get("tsize", 92)}px;color:{C.INK}">{esc(b["title"])}</div>'
    # warm studio key light + floor shadow
    html += (f'<div style="position:absolute;left:90px;right:90px;top:{base_top - 520:.0f}px;height:700px;border-radius:50%;'
             f'background:radial-gradient(closest-side,{C.T("#F4863F", .16)},{C.T("#F4863F", 0)});filter:blur(10px)"></div>')
    # walnut base (one long iso slab)
    bw = tw + 120; bx = (1080 - bw) / 2; bdh = 46
    html += (f'<svg style="position:absolute;left:{bx:.0f}px;top:{base_top:.0f}px;overflow:visible" width="{bw:.0f}" height="{2 * bdh + 40}">'
             f'<defs><linearGradient id="{i}wd" x1="0" x2="1"><stop offset="0" stop-color="{C.N("#3B2A1E")}"/><stop offset=".5" stop-color="{C.N("#4A3424")}"/><stop offset="1" stop-color="{C.N("#2E2118")}"/></linearGradient></defs>'
             f'<ellipse cx="{bw / 2:.0f}" cy="{2 * bdh + 50}" rx="{bw * .55:.0f}" ry="40" fill="rgba(0,0,0,.55)" style="filter:blur(18px)"/>'
             f'<path d="M0,{bdh} L30,{2 * bdh} L{bw - 30:.0f},{2 * bdh} L{bw:.0f},{bdh} L{bw:.0f},{bdh + 34} L{bw - 30:.0f},{2 * bdh + 34} L30,{2 * bdh + 34} L0,{bdh + 34} Z" fill="{C.N("#20170F")}"/>'
             f'<path d="M0,{bdh} L40,0 L{bw - 40:.0f},0 L{bw:.0f},{bdh} L{bw - 30:.0f},{2 * bdh} L30,{2 * bdh} Z" fill="url(#{i}wd)" stroke="{C.T("#FFDCBE", .14)}" stroke-width="1.5"/>'
             f'<path d="M50,{bdh} L{bw - 50:.0f},{bdh}" stroke="{C.T("#FFDCBE", .10)}" stroke-width="1" stroke-dasharray="3 9"/></svg>')
    land_cy = base_top + bdh      # where the bottom piece's rhombus centre sits
    plan = []
    for k, x in enumerate(st):
        v = float(x["value"]); cnt = v / unit; full = int(math.floor(cnt + 1e-9)); frac = cnt - full
        pieces = [1.0] * full + ([frac] if frac > .04 else [])
        if len(pieces) > 22: raise SystemExit(f"physical: {len(pieces)} pieces in stack {k}; raise 'unit'")
        mat = "acc" if x.get("accent") else ("coin" if coin else "block")
        sx = x0 + k * (pw + gap); ph_ = ""; hcur = 0
        for q, f in enumerate(pieces):
            t_ = th * f; top_y = land_cy - dh - hcur - t_
            ph_ += (f'<div class="{i}pc{k}" id="{i}p{k}_{q}" style="position:absolute;left:{sx:.0f}px;top:{top_y:.1f}px;width:{pw}px;height:{2 * dh + t_:.0f}px;opacity:0;'
                    f'filter:drop-shadow(0 10px 12px rgba(0,0,0,.35))">{_slab(pw, dh, max(3, t_), mat, coin)}</div>')
            hcur += t_
        top_of_stack = land_cy - dh - hcur
        # ghost scaffold of the final stack (dashed), so the base is never an empty shelf before the build
        gh = hcur; gx_ = sx
        ph_ = (f'<svg class="{i}gh" style="position:absolute;left:{gx_:.0f}px;top:{top_of_stack:.1f}px;overflow:visible;opacity:0" width="{pw}" height="{2 * dh + gh:.0f}">'
               f'<path d="M0,{dh} L{pw / 2},0 L{pw},{dh} L{pw},{dh + gh:.1f} L{pw / 2},{2 * dh + gh:.1f} L0,{dh + gh:.1f} Z M0,{dh} L{pw / 2},{2 * dh} L{pw},{dh} M{pw / 2},{2 * dh} L{pw / 2},{2 * dh + gh:.1f}" '
               f'fill="rgba(255,255,255,.025)" stroke="{C.ACC if x.get("accent") else C.N("#F5F2EC", .35)}" stroke-width="2" stroke-dasharray="7 8" stroke-linejoin="round"/></svg>') + ph_
        disp = x.get("display") or f'{x.get("prefix", "")}{v:,.{0 if v == int(v) else 1}f}{x.get("suffix", "")}'
        col = C.ACC if x.get("accent") else C.INK
        num = (f'<div id="{i}n{k}" style="position:absolute;left:{sx - 60:.0f}px;width:{pw + 120}px;top:{top_of_stack - 120:.0f}px;text-align:center;'
               f'font:900 italic {78 if n < 3 else 64}px/1 IT;letter-spacing:-.04em;color:{col};opacity:0;white-space:nowrap;'
               f'{"text-shadow:0 0 50px " + C.A(.45) if x.get("accent") else "text-shadow:0 6px 20px rgba(0,0,0,.5)"}">{esc(disp)}</div>')
        lab = (f'<div id="{i}lb{k}" style="position:absolute;left:{sx - 40:.0f}px;width:{pw + 80}px;top:{base_top + 2 * bdh + 52:.0f}px;text-align:center;'
               f'font:700 {38 if n < 3 else 32}px/1.05 IT;color:{col if x.get("accent") else C.MUTE}">{esc(x["label"])}</div>')
        html += ph_ + num + lab
        plan.append((k, len(pieces), sx, top_of_stack, disp, x))
    if b.get("legend"):
        # legend chip centred under the title with a mini piece icon (never collides with a stack)
        ly = y0 + title_h - 14
        html += (f'<div id="{i}lg" style="position:absolute;left:0;right:0;top:{ly:.0f}px;display:flex;justify-content:center;opacity:0">'
                 f'<div class="mono" style="display:flex;align-items:center;gap:12px;font-size:22px;letter-spacing:.06em;color:{C.INK};white-space:nowrap;'
                 f'background:rgba(0,0,0,.4);border:1px solid rgba(255,255,255,.12);padding:6px 16px;border-radius:8px">'
                 f'<span style="position:relative;display:inline-block;width:44px;height:26px">{_slab(44, 10, 6, "block", coin)}</span>{esc(b["legend"])}</div></div>')
    if b.get("source"):
        html += f'<div class="mono" style="position:absolute;right:60px;top:{ybot - 30}px;font-size:18px;letter-spacing:.14em;color:{C.MUTE}">{esc(b["source"])}</div>'
    vd = b.get("verdict")
    if vd:
        acc_k = next((p[0] for p in plan if p[5].get("accent")), plan[-1][0]); p = plan[acc_k]
        html += (f'<div id="{i}vd" style="position:absolute;left:{p[2] + pw / 2:.0f}px;top:{p[3] - 210:.0f}px;transform:translateX(-50%);opacity:0;'
                 f'background:{C.ACC};color:{C.N("#140C06")};font:900 40px IT;letter-spacing:-.01em;padding:10px 24px;border-radius:14px;white-space:nowrap;'
                 f'box-shadow:0 16px 40px rgba(0,0,0,.5)">{esc(vd["text"])}</div>')
    s.scene(t0, t1, html, enter=b.get("enter", "rise"))
    if b.get("title"): s.txt(b["title"], t0, t1)
    build = b.get("build", .9); cnt_body = ""
    s.T(f'tl.fromTo(".{i}gh",{{opacity:0}},{{opacity:1,duration:.4,stagger:.15,immediateRender:true}},{t0 + .35:.3f});')
    for k, npcs, sx, tos, disp, x in plan:
        ta = s.at(x["at"]); tend = ta + .15; tbeg = max(t0 + .2, tend - build); step = (tend - tbeg - .22) / max(1, npcs - 1) if npcs > 1 else 0
        for q in range(npcs):
            tq = tbeg + q * step
            s.T(f'tl.fromTo("#{i}p{k}_{q}",{{opacity:0,y:-260}},{{opacity:1,y:0,duration:.22,ease:"power2.in",immediateRender:true}},{tq:.3f});'
                f'tl.to("#{i}p{k}_{q}",{{y:-6,duration:.06,yoyo:true,repeat:1,ease:"sine.out"}},{tq + .22:.3f});')
        # counter rides the landings, then lands on the display text (pure function of t)
        lands = [tbeg + q * step + .22 for q in range(npcs)]; v = float(x["value"])
        dec = 0 if v == int(v) and unit == int(unit) else 1
        cnt_body += (f"{{const el=document.getElementById('{i}n{k}');if(el){{const L={J(lands)};let c=0;for(const a of L)if(t>=a)c++;"
                     f"el.style.opacity=t>={lands[0] - .1:.3f}?1:0;el.style.top=({tos:.1f}-120+({th:.2f})*({npcs}-c))+'px';"
                     f"el.textContent=c>={npcs}?{J(disp)}:{J(x.get('prefix', ''))}+Math.min({v},c*{unit}).toFixed({dec})+{J(x.get('suffix', ''))};}}}}")
        s.T(f'tl.fromTo("#{i}lb{k}",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.35,immediateRender:true}},{P(tbeg - .1):.3f});')
        s.sfx(tbeg, "countup", -26); s.sfx(tend, "cardhit3" if x.get("accent") else "tick", -22)
        s.txt(x["label"], tbeg, t1); s.txt(disp, tend, t1)
    _drive(s, t0, t1, cnt_body)
    if b.get("legend"):
        ta = s.at(plan[0][5]["at"]) + .15 - build + .25
        s.T(f'tl.fromTo("#{i}lg",{{opacity:0,y:-10}},{{opacity:1,y:0,duration:.3,immediateRender:true}},{P(ta):.3f});'); s.txt(b["legend"], ta, t1)
    if vd:
        tv = s.at(vd["at"]); s.T(f'tl.fromTo("#{i}vd",{{opacity:0,scale:.5,y:20}},{{opacity:1,scale:1,y:0,duration:.35,ease:"back.out(2.4)",immediateRender:true}},{tv:.3f});')
        s.sfx(tv, "pop", -20); s.txt(vd["text"], tv, t1)


# ═════════════════════════ 4. pictogram (pictogram-motion) ═════════════════════════
# five tones of one accent hue: C.TONES (brand_world.Palette)


def _person(col):
    """Aicher-style geometric figure: disc head + capsule body + two capsule arms (viewBox 60 x 100)"""
    return (f'<svg viewBox="0 0 60 100" width="100%" height="100%" style="overflow:visible"><g fill="{col}">'
            f'<circle cx="30" cy="14" r="12"/><rect x="17" y="31" width="26" height="40" rx="13"/>'
            f'<rect x="19" y="62" width="10" height="36" rx="5"/><rect x="31" y="62" width="10" height="36" rx="5"/>'
            f'<rect x="4" y="33" width="10" height="34" rx="5" transform="rotate(14 9 35)"/><rect x="46" y="33" width="10" height="34" rx="5" transform="rotate(-14 51 35)"/></g></svg>')


def sc_pictogram(s, b):
    """People / users as pictograms. keys:
    t0, t1, n (figures, 10 default, <= 100), cols (auto), highlight (how many lit in the accent) + at (word), OR steps
    [{count, at, stat?}] (progressive: more figures light on each word; stat swaps the big line), stat ("1 in 10", from the
    spec), stat_at (default the first highlight word), label (serif line under the stat), meta ("USERS · 2026", corner mono),
    figure "person" | "dot", top (1100), y (150), lift.
    Limits: numbers from the spec only; n <= 100 (10 x 10); stat <= 10 characters at full size."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("pg"); y0, ybot = _region(b); PW, PH = 960, ybot - y0
    n = min(100, b.get("n", 10)); cols = b.get("cols") or (n if n <= 6 else 5 if n <= 10 else 10 if n > 40 else math.ceil(math.sqrt(n * 1.6)))
    rows = math.ceil(n / cols)
    steps = b.get("steps") or [{"count": b.get("highlight", 1), "at": b["at"]}]
    stat_h = 250 if b.get("stat") else 40
    gy0 = stat_h + 40; gh = PH - gy0 - 60; gw = PW - 120
    cell = min(gw / cols, gh / (rows * 1.45)); fw, fh = cell * .78, cell * 1.3
    ox = (PW - cols * cell) / 2; oy = gy0 + (gh - rows * cell * 1.45) / 2
    # disc-pattern ground: rows of discs / half-discs in five warm tones of the accent, rows slide (the style's signature)
    R = _Rnd(7); pr = ""; ps = 120; nrow = int(PH / ps) + 1
    for r in range(nrow):
        cells = ""
        for c in range(-2, int(PW / ps) + 4):
            tone = C.TONES[int(R(0, 4.99))]; kind = int(R(0, 3.99)); x = c * ps; y = 0
            if kind == 0: cells += f'<circle cx="{x + ps / 2}" cy="{ps / 2}" r="{ps / 2 - 4}" fill="{tone}"/>'
            elif kind == 1: cells += f'<path d="M{x + 4},{ps / 2} A{ps / 2 - 4},{ps / 2 - 4} 0 0 1 {x + ps - 4},{ps / 2} Z" fill="{tone}"/>'
            elif kind == 2: cells += f'<rect x="{x + 4}" y="4" width="{ps - 8}" height="{ps - 8}" rx="{ps * .2}" fill="{tone}"/><circle cx="{x + ps / 2}" cy="{ps / 2}" r="12" fill="{C.TONES[4]}"/>'
            else: cells += f'<path d="M{x + 4},{ps - 4} A{ps - 8},{ps - 8} 0 0 1 {x + ps - 4},4 L{x + ps - 4},{ps - 4} Z" fill="{tone}"/>'
        pr += f'<svg id="{i}r{r}" width="{PW + 6 * ps}" height="{ps}" style="position:absolute;left:{-2 * ps}px;top:{r * ps}px">{cells}</svg>'
    pattern = f'<div id="{i}pat" style="position:absolute;inset:0;opacity:.55">{pr}</div>'
    figs = ""
    for k in range(n):
        r, c = divmod(k, cols); x = ox + c * cell + (cell - fw) / 2; y = oy + r * cell * 1.45
        body = _person(C.INK) if b.get("figure", "person") == "person" else f'<div style="width:100%;height:{fw}px;border-radius:50%;background:{C.INK}"></div>'
        figs += (f'<div id="{i}f{k}" class="{i}f" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{fw:.1f}px;height:{fh:.1f}px;opacity:0">'
                 f'<div id="{i}g{k}" style="position:absolute;inset:0;opacity:.38">{body}</div>'
                 f'<div id="{i}h{k}" style="position:absolute;inset:0;opacity:0;filter:drop-shadow(0 0 14px {C.T("#F4863F", .6)})">'
                 f'{_person(C.ACC) if b.get("figure", "person") == "person" else f"<div style=width:100%;height:{fw:.0f}px;border-radius:50%;background:{C.ACC}></div>"}</div></div>')
    st_html = ""
    if b.get("stat"):
        sz = b.get("ssize", int(min(170, 1200 / max(4, len(b["stat"])))))
        st_html = (f'<div id="{i}st" style="position:absolute;left:60px;top:46px;font:900 italic {sz}px/1 IT;letter-spacing:-.05em;color:{C.ACC};'
                   f'text-shadow:0 0 60px {C.T("#F4863F", .35)};white-space:nowrap">{esc(b["stat"])}</div>')
        for q, stp in enumerate(steps):
            if stp.get("stat"):
                st_html += (f'<div id="{i}st{q}" style="position:absolute;left:60px;top:46px;font:900 italic {sz}px/1 IT;letter-spacing:-.05em;color:{C.ACC};'
                            f'white-space:nowrap;opacity:0">{esc(stp["stat"])}</div>')
        if b.get("label"):
            st_html += (f'<div id="{i}lb" style="position:absolute;left:64px;right:60px;top:{46 + sz * 1.02:.0f}px;font:400 52px/1 IS;color:{C.N("#D8D1C6")};white-space:nowrap">{esc(b["label"])}</div>')
    meta = (f'<div class="mono" style="position:absolute;right:34px;top:30px;font-size:19px;letter-spacing:.22em;color:{C.MUTE};text-align:right;line-height:1.5">'
            f'{esc(b["meta"])}<br><span id="{i}ct" style="color:{C.ACC}">0 / {n}</span></div>') if b.get("meta") else ""
    panel = (f'<div id="{i}p" style="position:absolute;left:60px;top:{y0}px;width:{PW}px;height:{PH}px;border-radius:32px;overflow:hidden;'
             f'background:{C.N("#120F0D")};border:1.5px solid rgba(255,255,255,.12);box-shadow:0 50px 110px rgba(0,0,0,.6)">{pattern}'
             f'<div style="position:absolute;inset:0;background:linear-gradient(180deg,{C.N("#120F0D", .82)} 0%,{C.N("#120F0D", .35)} 45%,{C.N("#120F0D", .6)} 100%)"></div>'
             f'{st_html}{meta}{figs}</div>')
    s.scene(t0, t1, panel, enter=b.get("enter", "rise"))
    for r in range(nrow):   # rows cut and slide in from alternating sides, then drift (deterministic tweens)
        d = 1 if r % 2 else -1
        s.T(f'tl.fromTo("#{i}r{r}",{{x:{d * 520}}},{{x:0,duration:.55,ease:"power3.out",immediateRender:true}},{t0 + .05 + .04 * r:.3f});'
            f'tl.to("#{i}r{r}",{{x:{-d * 60},duration:{max(.5, t1 - t0 - .7):.2f},ease:"none"}},{t0 + .62 + .04 * r:.3f});')
    s.T(f'tl.fromTo(".{i}f",{{opacity:0,y:30,scale:.6}},{{opacity:1,y:0,scale:1,duration:.32,ease:"back.out(2)",stagger:{min(.05, 1.0 / n):.3f},immediateRender:true}},{t0 + .25:.3f});')
    tst = s.at(b["stat_at"]) if b.get("stat_at") else s.at(steps[0]["at"])
    if b.get("stat"):
        s.T(f'tl.fromTo("#{i}st",{{opacity:0,y:40,filter:"blur(12px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:.4,ease:"power3.out",immediateRender:true}},{P(tst - .05):.3f});')
        s.txt(b["stat"], tst, t1)
        if b.get("label"):
            s.T(f'tl.fromTo("#{i}lb",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.4,immediateRender:true}},{tst + .15:.3f});'); s.txt(b["label"], tst + .15, t1)
    prev = 0; ct = []
    for q, stp in enumerate(steps):
        ta = s.at(stp["at"]); c = min(n, int(stp["count"]))
        for k in range(prev, c):
            tk = ta + (k - prev) * min(.06, .5 / max(1, c - prev))
            s.T(f'tl.to("#{i}h{k}",{{opacity:1,duration:.18}},{tk:.3f});tl.to("#{i}g{k}",{{opacity:0,duration:.18}},{tk:.3f});'
                f'tl.fromTo("#{i}f{k}",{{scale:1}},{{scale:1.22,duration:.14,yoyo:true,repeat:1,ease:"sine.out",immediateRender:false}},{tk:.3f});')
        ct.append((ta, prev, c))
        s.sfx(ta, "pop", -21)
        if stp.get("stat") and b.get("stat"):
            s.T(f'tl.to("#{i}st,#{i}st{q - 1 if q else 0}",{{opacity:0,y:-30,duration:.2}},{P(ta - .05):.3f});' if q else f'tl.to("#{i}st",{{opacity:0,y:-30,duration:.2}},{P(ta - .05):.3f});')
            s.T(f'tl.fromTo("#{i}st{q}",{{opacity:0,y:40}},{{opacity:1,y:0,duration:.3,ease:"power3.out",immediateRender:true}},{ta:.3f});'); s.txt(stp["stat"], ta, t1)
        prev = c
    if b.get("meta"):
        _drive(s, t0, t1, f"const C={J(ct)};let v=0;for(const q of C){{if(t>=q[0])v=q[1]+Math.min(q[2]-q[1],Math.floor((t-q[0])/.06)+1);}}"
                          f"const e=document.getElementById('{i}ct');if(e)e.textContent=v+' / {n}';")
        s.txt(b["meta"], t0, t1)






def _src(s, src, dark_bg=False):
    """image source for any beat here: still images and logos only on the table / screens (mp4 only where a key says so)"""
    if str(src).lower().endswith((".mp4", ".mov", ".webm")):
        raise SystemExit(f"lighttable: {src} is a video; give a still here (use the 'video' key for the clip that plays)")
    return _asset(s, src, dark_bg)


# ═════════════════════════ 3. lighttable (archive-lighttable) ═════════════════════════
def sc_lighttable(s, b):
    """Screenshots on a glowing light table, a loupe, the piece comes alive. keys:
    t0, t1, items [{src (REAL screenshot / still / logo:..), kind "print" | "slide" | "note" (text), text (note only),
    x, y (centre on the table, table = 900 wide x (top-60-y-40) high), w (300), ar (h/w, .62), rot (deg),
    tag (mono identifier from the spec, e.g. "claude.com"), label (short reading, <= 4 words), label_at,
    strike_at (old way: accent strike + dims), alive_at (word it lifts off the table and enlarges), video (mp4 that plays
    once it is alive; the still is still needed for the table)}] 2-5 items,
    loupe [{item, at}] (the loupe drops onto item on its word, glides to the next; lifts before an item comes alive),
    mag (2.3), title (mono corner line, e.g. "RECEIPTS"), top (1100), y (150), lift.
    Limits: real screenshots only (never a generated stand-in); <= 1 alive item; tags / labels from the spec; stills or mp4
    (animated webp / gif are refused)."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("lt"); y0, ybot = _region(b)
    VW, VH = 980, ybot - y0
    FR = 40; TW, TH = VW - 2 * FR, VH - 2 * FR
    items = b["items"][:5]; mg = b.get("mag", 2.3)
    geo = []

    def _item_html(k, it, colour, pre):
        kind = it.get("kind", "note" if it.get("text") else "print")
        w = it.get("w", 300); ar = it.get("ar", .62); rot = it.get("rot", [-4, 3, -2, 4.5, -3][k % 5])
        filt = "none" if colour else "grayscale(.9) contrast(.95) brightness(1.04)"
        if kind == "slide":
            m = 26; h = w * ar + 2 * m
            inner = (f'<div style="position:absolute;left:{m}px;top:{m}px;right:{m}px;bottom:{m}px;overflow:hidden;border-radius:4px;background:#000">'
                     f'<img src="{_src(s, it["src"])}" style="width:100%;height:100%;object-fit:cover;filter:{filt}"></div>'
                     + (f'<div class="mono" style="position:absolute;left:{m}px;bottom:3px;font-size:13px;letter-spacing:.14em;color:{C.N("#55504A")}">{esc(it["tag"])}</div>' if it.get("tag") else ""))
            st = f"background:linear-gradient(180deg,{C.N('#F7F5F0')},{C.N('#E4E0D8')});border-radius:14px;box-shadow:0 2px 0 rgba(0,0,0,.08),0 10px 18px rgba(60,60,70,.18)"
        elif kind == "note":
            h = it.get("h", w * .62)
            inner = (f'<div style="position:absolute;inset:18px 20px;display:flex;align-items:center;justify-content:center;text-align:center;'
                     f'font:700 {it.get("size", 34)}px/1.12 IT;color:{C.N("#2A2622")}">{esc(it["text"])}</div>')
            st = (f"background:{C.N('#FBF7EF')};box-shadow:inset 0 0 26px {C.T('#FFBE78', .45)},0 8px 16px rgba(60,60,70,.16);border-radius:4px")
        else:
            h = w * ar + 20
            inner = (f'<div style="position:absolute;left:10px;top:10px;right:10px;bottom:10px;overflow:hidden;background:#111">'
                     f'<img src="{_src(s, it["src"])}" style="width:100%;height:100%;object-fit:cover;object-position:{it.get("pos", "50% 0%")};filter:{filt}"></div>')
            st = "background:#FAFAF7;box-shadow:0 2px 0 rgba(0,0,0,.06),0 10px 18px rgba(60,60,70,.18)"
        cx, cy = it["x"], it["y"]
        sid = f' id="{pre}{k}"' if pre else ""
        return (f'<div{sid} style="position:absolute;left:{cx - w / 2:.0f}px;top:{cy - h / 2:.0f}px;width:{w}px;height:{h:.0f}px;{st};transform:rotate({rot}deg)">{inner}'
                f'<svg style="position:absolute;left:0;top:0;overflow:visible" width="{w}" height="{h:.0f}">'
                f'<path class="{i}x{k}" d="M-10,{h * .55:.0f} L{w + 10},{h * .42:.0f}" pathLength="1" fill="none" stroke="{C.ACC}" stroke-width="7" stroke-linecap="round" '
                f'style="stroke-dasharray:1;stroke-dashoffset:1"/></svg></div>'), (cx, cy, w, h, rot, kind)

    lay_g, lay_c = "", ""
    for k, it in enumerate(items):
        hg, gk = _item_html(k, it, False, f"{i}i"); hc, _ = _item_html(k, it, True, "")
        lay_g += hg; lay_c += hc; geo.append(gk)
    # reading cards: anchor dot + ring, vertical leader, dark caption plate (label over mono tag)
    cards = ""
    for k, it in enumerate(items):
        if not (it.get("label") or it.get("tag")) or it.get("alive_at"): continue
        cx, cy, w, h, rot, _ = geo[k]
        up = cy > TH * .5
        ay = cy - h / 2 + 18 if up else cy + h / 2 - 18
        ly = ay - 70 if up else ay + 70
        left = min(max(cx - 20, 20), TW - 300)
        cards += (f'<div id="{i}c{k}" style="position:absolute;left:0;top:0;width:{TW}px;height:{TH}px;opacity:0;z-index:4">'
                  f'<svg style="position:absolute;left:0;top:0;overflow:visible" width="{TW}" height="{TH}">'
                  f'<circle cx="{cx:.0f}" cy="{ay:.0f}" r="7" fill="{C.ACC}"/><circle cx="{cx:.0f}" cy="{ay:.0f}" r="15" fill="none" stroke="{C.ACC}" stroke-width="2.5"/>'
                  f'<path class="{i}cl{k}" d="M{cx:.0f},{ay + (-15 if up else 15):.0f} L{cx:.0f},{ly:.0f}" pathLength="1" fill="none" stroke="{C.ACC}" stroke-width="2.5" '
                  f'style="stroke-dasharray:1;stroke-dashoffset:1"/></svg>'
                  f'<div class="{i}cp{k}" style="position:absolute;left:{left:.0f}px;{"bottom" if up else "top"}:{(TH - ly) if up else ly:.0f}px;'
                  f'background:rgba(14,13,12,.86);border-radius:12px;padding:12px 18px 12px;border-left:4px solid {C.ACC};white-space:nowrap;clip-path:inset(0% 100% 0% 0%)">'
                  + (f'<div style="font:800 32px/1.05 IT;color:{C.INK}">{esc(it["label"])}</div>' if it.get("label") else "")
                  + (f'<div class="mono" style="font-size:19px;letter-spacing:.12em;color:{C.MUTE};margin-top:6px">{esc(it["tag"])}</div>' if it.get("tag") else "")
                  + '</div></div>')
    # the loupe: black ring with a bevel, acrylic skirt glowing at its foot, colour + magnified table inside
    R = b.get("loupe_r", 118)
    loupe = (f'<div id="{i}L" style="position:absolute;left:0;top:0;width:{2 * R}px;height:{2 * R}px;opacity:0;z-index:5;transform-origin:{R}px {R}px">'
             f'<div style="position:absolute;inset:-34px;border-radius:50%;background:radial-gradient(closest-side,rgba(255,255,255,0) 72%,rgba(255,255,255,.55) 88%,rgba(220,230,240,.0) 100%);'
             f'box-shadow:0 26px 40px rgba(20,24,30,.35)"></div>'
             f'<div style="position:absolute;inset:0;border-radius:50%;overflow:hidden;background:#F4F5F2">'
             f'<div id="{i}Li" style="position:absolute;left:0;top:0;width:{TW}px;height:{TH}px;transform-origin:0 0">{lay_c}</div>'
             f'<div style="position:absolute;inset:0;border-radius:50%;box-shadow:inset 0 0 22px rgba(0,0,0,.35),inset 0 0 3px rgba(80,140,255,.5)"></div></div>'
             f'<div style="position:absolute;inset:-14px;border-radius:50%;border:16px solid #141414;box-shadow:inset 0 2px 0 rgba(255,255,255,.35),0 4px 0 rgba(0,0,0,.4)"></div>'
             f'<div style="position:absolute;inset:-14px;border-radius:50%;background:conic-gradient(from 210deg,rgba(255,255,255,.0),rgba(255,255,255,.28) 12%,rgba(255,255,255,0) 26%);'
             f'-webkit-mask:radial-gradient(closest-side,transparent calc(100% - 16px),#000 calc(100% - 15px));mask:radial-gradient(closest-side,transparent calc(100% - 16px),#000 calc(100% - 15px))"></div></div>')
    # alive card (the piece lifted off the table, colour, optional mp4 playing)
    alive = next(((k, it) for k, it in enumerate(items) if it.get("alive_at")), None)
    ah = ""
    if alive:
        k, it = alive; cx, cy, w, h, rot, kind = geo[k]
        AW = min(TW - 60, (TH - 60) / (h / w)); AH = AW * h / w
        if it.get("video"):
            ta_ = s.at(it["alive_at"]); vsrc = _asset(s, it["video"], False)
            media = (f'<video class="clip" src="{vsrc}" muted playsinline data-start="{P(ta_ - .1):.3f}" data-duration="{max(.5, t1 - ta_ + .1):.3f}" '
                     f'style="position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover"></video>')
        else:
            media = f'<img src="{_src(s, it["src"])}" style="position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;object-position:{it.get("pos", "50% 0%")}">'
        ah = (f'<div id="{i}A" style="position:absolute;left:{(TW - AW) / 2:.0f}px;top:{(TH - AH) / 2:.0f}px;width:{AW:.0f}px;height:{AH:.0f}px;opacity:0;z-index:7;'
              f'transform-origin:50% 50%;background:#FAFAF7;padding:12px;box-sizing:border-box;border-radius:10px;box-shadow:0 40px 80px rgba(0,0,0,.55)">'
              f'<div style="position:relative;width:100%;height:100%;overflow:hidden;border-radius:4px;background:#000">{media}</div>'
              + (f'<div id="{i}Ac" style="position:absolute;left:28px;bottom:28px;background:rgba(14,13,12,.86);border-radius:12px;padding:12px 18px;'
                 f'border-left:4px solid {C.ACC};white-space:nowrap;opacity:0">'
                 + (f'<div style="font:800 34px/1.05 IT;color:{C.INK}">{esc(it["label"])}</div>' if it.get("label") else "")
                 + (f'<div class="mono" style="font-size:19px;letter-spacing:.12em;color:{C.MUTE};margin-top:6px">{esc(it["tag"])}</div>' if it.get("tag") else "")
                 + '</div>' if (it.get("label") or it.get("tag")) else "") + '</div>')
        alive = (k, it, cx, cy, w, h, rot, AW, AH)
    title = (f'<div class="mono" style="position:absolute;left:{FR + 6}px;top:10px;font-size:18px;letter-spacing:.28em;color:{C.MUTE};z-index:8">'
             f'<span style="color:{C.ACC}">&#9679;</span>&nbsp; {esc(b["title"])}</div>') if b.get("title") else ""
    table = (f'<div style="position:absolute;left:{FR}px;top:{FR}px;width:{TW}px;height:{TH}px;border-radius:14px;overflow:hidden;'
             f'background:radial-gradient(120% 95% at 50% 45%,#FBFCFB 0%,#F1F3F1 55%,#D9DCDA 100%);'
             f'box-shadow:0 0 0 6px #8E9196,0 0 0 8px #5E6166,0 0 60px 14px rgba(235,242,250,.22)">'
             f'<div style="position:absolute;inset:0;opacity:.5;background-image:radial-gradient(rgba(120,130,140,.10) 1px,transparent 1.2px);background-size:9px 11px"></div>'
             f'<div id="{i}tw" style="position:absolute;left:0;top:0;width:{TW}px;height:{TH}px">{lay_g}{cards}{loupe}</div>'
             f'<div id="{i}dim" style="position:absolute;inset:0;background:rgba(10,9,8,.72);opacity:0;z-index:6"></div>{ah}</div>')
    win = (f'<div style="position:absolute;left:50px;top:{y0}px;width:{VW}px;height:{VH}px;border-radius:30px;overflow:hidden;'
           f'background:linear-gradient(180deg,{C.N("#1A1613")},#0F0D0B);border:1.5px solid rgba(255,255,255,.12);box-shadow:0 50px 110px rgba(0,0,0,.6)">{title}{table}</div>')
    s.scene(t0, t1, win, enter=b.get("enter", "rise"))
    if b.get("title"): s.txt(b["title"], t0, t1)
    # table switches on (starter flicker, deterministic), pieces settle onto the glass
    for k, it in enumerate(items):
        tk = t0 + .2 + .1 * k
        s.T(f'tl.fromTo("#{i}i{k}",{{opacity:0,y:-24,scale:1.06}},{{opacity:1,y:0,scale:1,duration:.35,ease:"power3.out",immediateRender:true}},{tk:.3f});')
        if it.get("text"): s.txt(it["text"], tk, t1)
    s.sfx(t0 + .15, "hum", -28)
    # strikes (old way)
    for k, it in enumerate(items):
        if it.get("strike_at"):
            ts = s.at(it["strike_at"])
            s.T(_draw_on(f".{i}x{k}", ts, .3) + f'tl.to("#{i}i{k}",{{opacity:.45,duration:.35}},{ts + .1:.3f});')
            s.sfx(ts, "swoosh", -25)
    # loupe path: lands (fast ease-out, 1.35x -> 1x) on each item's word, glides between, lifts before 'alive'
    lp = [(s.at(x["at"]), x["item"]) for x in b.get("loupe", [])]
    if lp:
        ta_alive = s.at(alive[1]["alive_at"]) if alive else None
        tend = (ta_alive - .35) if ta_alive else t1
        def _aim(x):
            cx, cy, w, h, rot, _ = geo[x["item"]]; du, dv = (x.get("u", .5) - .5) * w, (x.get("v", .5) - .5) * h
            a = math.radians(rot); return cx + du * math.cos(a) - dv * math.sin(a), cy + du * math.sin(a) + dv * math.cos(a)
        pts = [[t, *_aim(x)] for (t, k), x in zip(lp, b.get("loupe", []))]
        body = (f"const K={J(pts)},R={R},M={mg},TE={tend:.3f};const L=document.getElementById('{i}L'),Li=document.getElementById('{i}Li');if(!L)return;"
                "let x=K[0][1],y=K[0][2],sc=1,op=0;"
                "const tin=K[0][0];if(t<tin-.4){op=0;}else{op=Math.min(1,(t-(tin-.4))/.25);let u=Math.min(1,Math.max(0,(t-(tin-.4))/.4));u=1-Math.pow(1-u,3);sc=1.35-.35*u;}"
                "for(let q=1;q<K.length;q++){const a=K[q-1],c=K[q],g0=c[0]-.55;if(t>=g0){let u=Math.min(1,(t-g0)/.55);const e=u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2;"
                " x=a[1]+(c[1]-a[1])*e;y=a[2]+(c[2]-a[2])*e;sc=Math.max(sc,1+.12*Math.sin(Math.PI*u));}}"
                "if(t>TE){const u=Math.min(1,(t-TE)/.3);op*=1-u;sc=1+.35*u;}"
                "L.style.opacity=op;L.style.transform='translate('+(x-R).toFixed(1)+'px,'+(y-R).toFixed(1)+'px) scale('+sc.toFixed(3)+')';"
                "Li.style.transform='translate('+(R-M*x).toFixed(1)+'px,'+(R-M*y).toFixed(1)+'px) scale('+M+')';")
        _drive(s, P(lp[0][0] - .6), t1, body)
        for q, (t, k) in enumerate(lp):
            s.sfx(t, "click" if q == 0 else "snick", -22 if q == 0 else -25)
    # reading cards
    for k, it in enumerate(items):
        if not (it.get("label") or it.get("tag")) or it.get("alive_at"): continue
        tl_ = s.at(it["label_at"]) if it.get("label_at") else next((t + .25 for t, kk in lp if kk == k), t0 + .6)
        s.T(f'tl.to("#{i}c{k}",{{opacity:1,duration:.12}},{tl_:.3f});'
            f'tl.to(".{i}cl{k}",{{strokeDashoffset:0,duration:.25,ease:"power2.out"}},{tl_:.3f});'
            f'tl.to(".{i}cp{k}",{{clipPath:"inset(0% 0% 0% 0%)",duration:.35,ease:"power2.out"}},{tl_ + .18:.3f});')
        toff = s.at(alive[1]["alive_at"]) - .1 if alive else t1
        s.txt(" ".join(x for x in (it.get("label"), it.get("tag")) if x), tl_ + .18, toff)
        if alive: s.T(f'tl.to("#{i}c{k}",{{opacity:0,duration:.2}},{P(toff - .05):.3f});')
    # alive: lifts off the glass, straightens, colour, enlarges ON its word; table dims behind it
    if alive:
        k, it, cx, cy, w, h, rot, AW, AH = alive; ta = s.at(it["alive_at"])
        sx0 = w / AW; dx, dy = cx - TW / 2, cy - TH / 2
        s.T(f'tl.fromTo("#{i}A",{{opacity:0,x:{dx:.0f},y:{dy:.0f},scale:{sx0:.3f},rotation:{rot}}},'
            f'{{opacity:1,x:0,y:0,scale:1,rotation:0,duration:.5,ease:"power3.out",immediateRender:true}},{P(ta - .12):.3f});'
            f'tl.set("#{i}A",{{opacity:1}},{P(ta - .1):.3f});tl.to("#{i}i{k}",{{opacity:0,duration:.1}},{P(ta - .12):.3f});'
            f'tl.to("#{i}dim",{{opacity:1,duration:.45}},{P(ta - .1):.3f});'
            '')
        s.T(f'tl.to("#{i}A",{{scale:1.04,duration:{max(.5, t1 - ta - .5):.2f},ease:"sine.inOut"}},{ta + .45:.3f});')
        s.sfx(ta - .1, "whoosh", -24)
        if it.get("label") or it.get("tag"):
            cap = " · ".join(x for x in (it.get("label"), it.get("tag")) if x)
            s.T(f'tl.fromTo("#{i}Ac",{{opacity:0,y:16}},{{opacity:1,y:0,duration:.3,immediateRender:true}},{ta + .35:.3f});')
            s.txt(cap, ta + .35, t1)
