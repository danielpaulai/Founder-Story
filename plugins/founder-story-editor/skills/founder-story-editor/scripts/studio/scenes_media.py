"""B-roll carriers: the real recording / photo in a rounded window (screen), three proof cards (story3),
before -> after (compare)."""
import json, os, re, subprocess
from pathlib import Path
from .common import C, esc, J, P, proj, asset, sync, logo_path, LOGOS, ASSETS, _drive, _handles, _font_px, _Rnd






def _probe(p):
    try:
        o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "json", str(p)], capture_output=True, text=True).stdout
        st = json.loads(o)["streams"][0]; return st["width"], st["height"]
    except Exception:
        try:
            from PIL import Image
            return Image.open(p).size
        except Exception:
            return 1920, 1080


def _copy(s, src):
    p = Path(s.rel(src))
    if not p.exists(): raise SystemExit(f"screen: recording not found: {src}")
    return asset(s, src, sub="screen"), p


def _chip_logo(s, c):
    """optional logo before the chip text (chip.logo = 'logo:brand' or an image path)"""
    if not c.get("logo"): return ""
    return f'<img src="{asset(s, c["logo"])}" style="height:34px;width:34px;vertical-align:-7px;margin-right:12px">'


def sc_screen(s, b):
    """A real recording / photo (B-roll, screen capture, screenshot) in a rounded window that tilts in.
    keys: t0, t1, src (video or image), frame "browser" | "phone" | "none", box [l, t, w, h] (default browser [60, 330, 960, 640],
    phone [300, 220, 480, 900]), crop [x, y, w, h] (0-1 of the source), from (video start s), rate (playback speed),
    url / title (window bar text), zooms [{at, z, x, y}] (push onto a region), rings [{at, box [x, y, w, h] 0-1, t1?}]
    (accent ring + dim around a region), ring_dim (.28), ring_xfade, clicks [{at, x, y}] (cursor click ripples),
    chip {text, at, logo?} (accent label at the bottom of the window), lift."""
    t0, t1 = s.at(b["t0"]), s.at(b["t1"]); b["t0"], b["t1"] = t0, t1; i = s.id("scr")   # times may be spoken words
    frame = b.get("frame", "browser"); lift = b.get("lift", 0)
    l, tp, w, h = b.get("box", [300, 220, 480, 900] if frame == "phone" else [60, 330, 960, 640]); tp -= lift
    bar = 0 if frame in ("phone", "none") else 64
    vw, vh = w, h - bar                                   # visible screen area inside the window
    rel, path = _copy(s, b["src"]); sw, sh = _probe(path)
    fit = b.get("fit") or ("cover" if frame == "browser" or "crop" in b else "contain")
    if fit == "contain":   # the window takes the picture's own shape inside the box: nothing cropped, never past 1.5x
        k0 = min(vw / sw, vh / sh, b.get("max_mag", 1.5))
        nw, nh = round(sw * k0), round(sh * k0)
        l, tp = round(l + (w - nw) / 2), round(tp + (vh - nh) / 2 if b.get("valign", "middle") == "middle" else tp)
        w, h = nw, nh + bar; vw, vh = nw, nh
    cx, cy, cw, ch = b.get("crop", [0, 0, 1, 1])
    # element size so the crop region covers the visible area (object-fit: cover, centred on the crop)
    k = max(vw / (cw * sw), vh / (ch * sh)); ew, eh = sw * k, sh * k
    ex = -(cx * ew) - ((cw * ew) - vw) / 2; ey = -(cy * eh) - ((ch * eh) - vh) / 2
    zmax = max([1] + [z.get("z", 1) for z in b.get("zooms", [])])
    mag = k * zmax
    if mag > 1.5: print(f"screen WARN {b['src']}: magnified {mag:.2f}x native (>1.5x looks soft): record at a higher resolution or crop less")
    shown_w, shown_h = vw / (ew / sw) / sw, vh / (eh / sh) / sh   # share of the picture visible in the window
    if "crop" not in b and (shown_w < .75 or shown_h < .75):
        s.layout.append((str(b["src"]), f"screen window shows only {shown_w:.0%} x {shown_h:.0%} of it (cropped)"))
    if mag > 1.5 + 1e-3 and zmax <= 1: s.layout.append((str(b["src"]), f"magnified {mag:.2f}x"))
    is_vid = path.suffix.lower() in (".mp4", ".mov", ".webm", ".m4v")
    media = (f'<video id="{i}v" class="clip" src="{rel}" muted playsinline data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" '
             f'data-media-start="{b.get("from", 0)}" style="position:absolute;left:{ex:.1f}px;top:{ey:.1f}px;width:{ew:.1f}px;height:{eh:.1f}px"></video>'
             if is_vid else
             f'<img id="{i}v" src="{rel}" style="position:absolute;left:{ex:.1f}px;top:{ey:.1f}px;width:{ew:.1f}px;height:{eh:.1f}px">')
    if bar:
        label = esc(b.get("url") or b.get("title") or "")
        barh = (f'<div class="wbar" style="height:{bar}px;background:#1b1917;border-bottom:1px solid rgba(255,255,255,.08)">'
                f'<i style="background:{C.T("#FF5F57")}"></i><i style="background:{C.T("#FEBC2E")}"></i><i style="background:#28c840"></i>'
                + (f'<b style="margin:auto;background:rgba(255,255,255,.07);border-radius:10px;padding:6px 22px;color:{C.N("#BDB6AB")};font-weight:500">{label}</b>'
                   if frame == "browser" else f'<b style="color:#ddd">{label}</b>') + '</div>')
    else:
        barh = ""
    rad = 64 if frame == "phone" else 28
    rings = "".join(f'<div id="{i}r{n}" style="position:absolute;opacity:0;border:5px solid {C.ACC};border-radius:18px;'
                    f'box-shadow:0 0 0 9999px rgba(0,0,0,{b.get("ring_dim", .28)}),0 0 30px {C.T("#F4863F", .55)};left:{r["box"][0] * vw:.0f}px;top:{r["box"][1] * vh:.0f}px;'
                    f'width:{r["box"][2] * vw:.0f}px;height:{r["box"][3] * vh:.0f}px"></div>' for n, r in enumerate(b.get("rings", [])))
    clicks = "".join(f'<div id="{i}c{n}" class="ring" style="left:{c["x"] * vw - 35:.0f}px;top:{c["y"] * vh - 35:.0f}px"></div>'
                     for n, c in enumerate(b.get("clicks", [])))
    chip = (f'<div id="{i}ch" class="chip" style="position:absolute;left:0;right:0;margin:auto;width:max-content;bottom:28px;z-index:3;'
            f'background:{C.ACC};color:{C.ON_ACC};font-size:32px;padding:14px 28px;opacity:0">{_chip_logo(s, b["chip"])}{esc(b["chip"]["text"])}</div>') if b.get("chip") else ""
    title = f'<div class="ttl" id="{i}t" style="top:{max(120, tp - 230)}px">{esc(b["title"])}</div>' if b.get("title") else ""
    inner = (title +
             f'<div class="win" id="{i}w" style="left:{l}px;top:{tp}px;width:{w}px;height:{h}px;border-radius:{rad}px;background:#0e0d0c;'
             f'border:1.5px solid rgba(255,255,255,.14);box-shadow:0 60px 120px rgba(0,0,0,.6)">{barh}'
             f'<div style="position:absolute;left:0;top:{bar}px;width:{vw}px;height:{vh}px;overflow:hidden">'
             f'<div id="{i}z" style="position:absolute;inset:0;transform-origin:50% 50%">{media}{rings}{clicks}</div></div>{chip}</div>')
    s.scene(t0, t1, inner, enter="tilt")
    if b.get("title"): s.enter(f"#{i}t", t0 + .05, "rise"); s.txt(b["title"], t0, t1)
    if b.get("rate", 1) != 1 and is_vid:
        s.T(f'tl.call(()=>{{const v=document.querySelector("#{i}v");if(v)v.playbackRate={b["rate"]}}},null,{t0:.3f});')
    for z in b.get("zooms", []):
        ta = s.at(z["at"]); zz = z.get("z", 1.6); d = z.get("d", .6)
        # move the chosen point to the window centre while scaling, so the named button fills the window
        tx = (0.5 - z.get("cx", .5)) * vw * zz if zz > 1 else 0; ty = (0.5 - z.get("cy", .5)) * vh * zz if zz > 1 else 0
        lim_x = vw * (zz - 1) / 2; lim_y = vh * (zz - 1) / 2
        tx = max(-lim_x, min(lim_x, tx)); ty = max(-lim_y, min(lim_y, ty))
        s.T(f'tl.to("#{i}z",{{scale:{zz},x:{tx:.1f},y:{ty:.1f},duration:{d},ease:"power3.inOut"}},{P(ta - .1):.3f});')
        s.sfx(ta, "swoosh", -26)
    rs = b.get("rings", [])
    for n, r in enumerate(rs):
        ta = s.at(r["at"]); te = s.at(rs[n + 1]["at"]) if n + 1 < len(rs) else t1
        gap = 0 if b.get("ring_xfade") and n + 1 < len(rs) else .2   # ring_xfade: rings hand over with no un-dim gap
        s.T(f'tl.fromTo("#{i}r{n}",{{opacity:0,scale:1.15}},{{opacity:1,scale:1,duration:.3,ease:"back.out(2)",immediateRender:false}},{ta:.3f});'
            f'tl.to("#{i}r{n}",{{opacity:0,duration:.2}},{P(te - gap):.3f});')
        s.sfx(ta, "pop", -22)
    for n, c in enumerate(b.get("clicks", [])):
        ta = s.at(c["at"])
        s.T(f'tl.fromTo("#{i}c{n}",{{opacity:.95,scale:.3}},{{opacity:0,scale:1.5,duration:.5,ease:"power2.out",immediateRender:false}},{ta:.3f});')
        s.sfx(ta, "click", -20)
    if b.get("chip"):
        ta = s.at(b["chip"]["at"])
        s.T(f'tl.fromTo("#{i}ch",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.3,ease:"back.out(2)",immediateRender:false}},{ta:.3f});')
        s.sfx(ta, "ding", -21)
        if b["chip"].get("until"):   # opt-in: chip leaves on this word (so it does not ride over later rings)
            s.T(f'tl.to("#{i}ch",{{opacity:0,y:12,duration:.25}},{s.at(b["chip"]["until"]):.3f});')






VIDEO_EXT = (".mp4", ".webm", ".mov")


def _rich(text, serif=False, col=None):
    """'*word*' -> accent colour (or the italic accent face when serif=True)"""
    col = col or C.ACC
    sty = f"font-family:IS;font-weight:400;font-style:normal;letter-spacing:-.01em;font-size:1.18em;color:{col}" if serif else f"color:{col}"
    return re.sub(r"\*([^*]+)\*", lambda m: f'<span style="{sty}">{m.group(1)}</span>', esc(text))


def _plain(text): return re.sub(r"\*", "", str(text))


def _media(s, src, t0, t1, fit="cover", vid="", start=0, pad=0, bg="#141210"):
    """img or seekable <video class="clip"> filling its box"""
    a = asset(s, src)
    st = f"position:absolute;inset:0;width:100%;height:100%;object-fit:{fit};padding:{pad}px;box-sizing:border-box;background:{bg}"
    if a.lower().endswith(VIDEO_EXT):
        return (f'<video id="{vid}" class="clip" src="{a}" muted playsinline data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" '
                f'data-media-start="{start}" style="{st}"></video>')
    return f'<img src="{a}" style="{st}">'


# ═════════════════════════ 2. story3 (storytelling) ═════════════════════════
def _story_card(s, i, k, c, x, y, w, h, t_land, t1, rot):
    lab = (f'<div class="mono" style="position:absolute;left:0;right:0;top:{h + 14}px;text-align:center;font-size:21px;letter-spacing:.2em;'
           f'text-transform:uppercase;color:{C.N("#9C958B")}">{esc(c["label"])}</div>') if c.get("label") else ""
    if c.get("src"):
        logo = c["src"].startswith("logo:")
        inner = _media(s, c["src"], t_land, t1, "contain" if logo or c.get("fit") == "contain" else "cover", f"{i}v{k}", c.get("from", 0),
                       pad=int(w * .16) if logo else 0)
        if c.get("pos"): inner = inner.replace("object-fit:cover", f"object-fit:cover;object-position:{c['pos']}")
    elif c.get("big"):
        inner = (f'<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;'
                 f'background:radial-gradient(120% 100% at 50% 10%,{C.N("#2A2522")},#121110);text-align:center;padding:20px">'
                 f'<div style="font-family:IT;font-weight:900;font-style:italic;font-size:{w * .3:.0f}px;line-height:1;letter-spacing:-.05em;color:{C.ACC};'
                 f'text-shadow:0 0 40px {C.T("#F4863F", .35)}">{esc(c["big"])}</div>'
                 f'<div style="font:600 {w * .085:.0f}px/1.15 IT;color:{C.N("#BDB2A2")}">{esc(c.get("small", ""))}</div></div>')
    else:
        raise SystemExit("story3: each card needs src (image / video / logo:name) or big (+ small)")
    return (f'<div id="{i}c{k}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;transform:rotate({rot}deg)">'
            f'<div style="position:absolute;inset:0;border-radius:{w * .09:.0f}px;overflow:hidden;border:1.5px solid rgba(255,255,255,.16);'
            f'box-shadow:0 34px 70px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.12);background:#141210">{inner}</div>{lab}</div>')


def sc_story3(s, b):
    """Three proof cards land across the top TOGETHER (one beat, ~.35 s, stagger .05), a bold black-box title (1-2 lines,
    '*word*' = accent) and a small white subtitle box under them; then a slow parallax (cards drift up at different speeds,
    title drifts down) until t1.
    keys: t0, t1, at (landing word, default t0), cards [exactly 3 x {src ("logo:x" | image | .mp4/.webm | animated .webp,
          converted to mp4), fit ("cover" | "contain"), pos (object-position, e.g. "50% 0%"), from (video start s),
          label (small mono caption under the card, optional) | big + small (a number / word card: from the spec only)}],
          title (string or [line1, line2], ~22 chars per line max), subtitle (one short line), sub_at (default = at),
          top (face top, 1140), y (cards top, 170), size (card px, auto 300), lift.
    Limits: real assets only (his post, screenshot, demo still, logo); no invented handles / comments / numbers."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("st"); top = b.get("top", 1140)
    ta = s.at(b["at"]) if b.get("at") else t0
    cs = b["cards"]
    if len(cs) != 3: raise SystemExit("story3 needs exactly 3 cards")
    tl_ = b["title"] if isinstance(b["title"], list) else [b["title"]]
    w = b.get("size", 310); gap = (1080 - 3 * w) // 4; has_lab = any(c.get("label") for c in cs)
    tsz = b.get("tsize", 70); LH = tsz + 46
    need = w + (50 if has_lab else 0) + 56 + len(tl_) * LH + (70 if b.get("subtitle") else 0)
    y = b.get("y", int(150 + max(0, (top - 60 - 150 - need) * .42)))   # sits in the middle of the free space above the face
    if y + need > top - 60:                      # shrink the cards to stay clear of the face
        w = int(max(220, w - (y + need - (top - 60)))); gap = (1080 - 3 * w) // 4
        need = w + (50 if has_lab else 0) + 56 + len(tl_) * LH + (70 if b.get("subtitle") else 0)
        if y + need > top - 60: raise SystemExit(f"story3: does not fit above the face (needs {need}px from y {y}, face top {top})")
    rots = b.get("tilt", [-3.5, 0, 3.5])
    cards = "".join(_story_card(s, i, k, c, gap + k * (w + gap), y + (14 if k != 1 else 0), w, w, ta, t1, rots[k]) for k, c in enumerate(cs))
    ty = y + w + (50 if has_lab else 0) + 56
    lines = "".join(f'<div style="text-align:center;margin-bottom:14px"><span style="display:inline-block;background:#050505;color:#fff;'
                    f'font:800 {tsz}px/1 IT;letter-spacing:-.035em;padding:14px 30px 18px;border-radius:18px;'
                    f'border:1.5px solid rgba(255,255,255,.14);box-shadow:0 26px 60px rgba(0,0,0,.65)">{_rich(l)}</span></div>' for l in tl_)
    sub = (f'<div id="{i}s" style="position:absolute;left:0;right:0;top:{ty + len(tl_) * LH + 6}px;text-align:center"><span style="display:inline-block;'
           f'background:{C.INK};color:#141210;font:700 38px/1 IT;letter-spacing:-.015em;padding:10px 22px 13px;border-radius:12px;'
           f'box-shadow:0 18px 40px rgba(0,0,0,.45)">{esc(b["subtitle"])}</span></div>') if b.get("subtitle") else ""
    inner = cards + f'<div id="{i}t" style="position:absolute;left:0;right:0;top:{ty}px">{lines}</div>' + sub
    s.scene(t0, t1, inner, enter=None)
    ids = [f"#{i}c{k}" for k in range(3)]
    s.T(f'tl.fromTo({ids},{{opacity:0,scale:.7,y:40,filter:"blur(10px)"}},{{opacity:1,scale:1,y:0,filter:"blur(0px)",duration:.34,'
        f'stagger:.05,ease:"back.out(1.7)",immediateRender:true}},{P(ta - .05):.3f});'.replace("'", '"'))
    s.T(f'tl.fromTo("#{i}t",{{opacity:0,scale:.75,y:24}},{{opacity:1,scale:1,y:0,duration:.32,ease:"back.out(1.8)",immediateRender:true}},{P(ta + .02):.3f});')
    tsub = s.at(b["sub_at"]) if b.get("sub_at") else ta + .06
    if sub: s.T(f'tl.fromTo("#{i}s",{{opacity:0,scale:.75,y:20}},{{opacity:1,scale:1,y:0,duration:.3,ease:"back.out(1.8)",immediateRender:true}},{P(tsub):.3f});')
    # parallax: three depths drifting apart slowly (pure tweens, no per-frame code)
    d = max(.5, t1 - ta - .4)
    for k, (dy, dx) in enumerate([(-26, -10), (-44, 0), (-18, 10)]):
        s.T(f'tl.to("#{i}c{k}",{{y:{dy},x:{dx},duration:{d:.2f},ease:"sine.inOut"}},{ta + .36:.3f});')
    s.T(f'tl.to("#{i}t",{{y:12,duration:{d:.2f},ease:"sine.inOut"}},{ta + .36:.3f});')
    s.sfx(ta, "cardhit3", -21); s.sfx(ta + .05, "swoosh", -25)
    s.txt(" ".join(_plain(l) for l in tl_), ta, t1)
    if b.get("subtitle"): s.txt(b["subtitle"], tsub, t1)
    for c in cs:
        if c.get("label"): s.txt(c["label"], ta, t1)
        if c.get("big"): s.txt(c["big"] + " " + c.get("small", ""), ta, t1)


# ═════════════════════════ 3. compare (explainer: compare / list) ═════════════════════════
def _cmp_card(s, side, t0, t1, w, h, after):
    """text card (big '*word*' = italic accent, small) or a real image / video / logo; after = the cream 'result' card"""
    rad = 30
    if side.get("src"):
        logo = side["src"].startswith("logo:")
        body = _media(s, side["src"], t0, t1, "contain" if logo else "cover", pad=int(w * .2) if logo else 0,
                      bg=f"{C.N('#F5F2EC')}" if after and logo else "#141210")
        cap = (f'<div style="position:absolute;left:0;right:0;bottom:0;padding:60px 20px 22px;text-align:center;font:800 {w * .11:.0f}px/1.05 IT;'
               f'color:#fff;letter-spacing:-.02em;background:linear-gradient(180deg,transparent,rgba(0,0,0,.82))">{_rich(side["big"], True)}</div>') if side.get("big") else ""
        return body + cap
    big_col = "#17171B" if after else f"{C.N('#8F867A')}"; small_col = f"{C.N('#5E574F')}" if after else f"{C.N('#6E665C')}"
    icon = ""
    if side.get("logo"):
        icon = f'<img src="{asset(s, side["logo"])}" style="width:{w * .26:.0f}px;height:{w * .26:.0f}px;object-fit:contain;margin-bottom:{h * .04:.0f}px">'
    fs = w * (.3 if len(_plain(side.get("big", ""))) <= 6 else .22)
    return (f'<div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:24px;'
            f'background:{"linear-gradient(180deg," + C.N("#FBF8F2") + "," + C.N("#EDE6DA") + ")" if after else "radial-gradient(120% 100% at 50% 10%," + C.N("#24201D") + ",#121110)"}">{icon}'
            f'<div style="font-family:IT;font-weight:900;font-style:italic;font-size:{fs:.0f}px;line-height:.95;letter-spacing:-.05em;color:{big_col}">'
            f'{_rich(side.get("big", ""), True)}</div>'
            f'<div style="font:600 {w * .085:.0f}px/1.2 IT;color:{small_col};margin-top:{h * .04:.0f}px">{esc(side.get("small", ""))}</div></div>')


def sc_compare(s, b):
    """Explainer compare on the dark world: title (one '*serif*' word, accent italic accent face) from t0; BEFORE card rises on
    left.at (dull, dark); dashed '?' slot appears on right.at; the hand-drawn accent arrow draws itself on arrow_at; the AFTER
    card (cream paper, dark ink) wipes in over the slot on right.reveal_at and the before card dims. Variant "list": up to 4
    numbered rows, each landing on its word.
    keys: t0, t1, title ("Days to *minutes*"), title_at (t0), top (face top, 1100), y (title top, 170), variant ("compare"|"list"),
          left  {label ("Before"), at, big ("Days"), small ("with a designer"), src (image / video / logo:x instead of text),
                 logo (small icon over the text), chip (plain mono tag, from the spec), chip_at},
          right {label ("After"), at (slot, default arrow_at - .4), reveal_at (default arrow_at + .35), big, small, src, logo},
          arrow_at, items [{text ("Open the *repo*"), at}] for variant "list", lift.
    Limits: big text <= ~10 chars per line; the after card is the ONE bright thing; claims / numbers only from his words."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("cp"); top = b.get("top", 1100); y = b.get("y", 170)
    tsz = b.get("tsize", 92)
    tt = s.at(b["title_at"]) if b.get("title_at") else t0
    title = (f'<div id="{i}t" style="position:absolute;left:40px;right:40px;top:{y}px;text-align:center;font-family:IT;font-weight:800;'
             f'font-size:{tsz}px;line-height:1.02;letter-spacing:-.04em;color:{C.INK}">{_rich(b["title"], True)}</div>')
    s.txt(_plain(b["title"]), tt, t1)
    avail = top - 60 - (y + tsz * 1.25 + 40)
    if b.get("variant") == "list":
        items = b["items"][:4]; rh = int(min(150, (avail - 40) / max(1, len(items))))
        rows = "".join(
            f'<div id="{i}r{k}" style="display:flex;align-items:center;gap:30px;height:{rh}px;padding:0 34px;'
            f'{"border-top:1.5px solid rgba(255,255,255,.07);" if k else ""}">'
            f'<div style="width:{rh * .58:.0f}px;height:{rh * .58:.0f}px;flex:none;border-radius:{rh * .16:.0f}px;background:{C.ACC};color:#141210;'
            f'display:flex;align-items:center;justify-content:center;font:900 {rh * .34:.0f}px IT;font-style:italic">{k + 1}</div>'
            f'<div style="font:700 {min(58, rh * .4):.0f}px/1.05 IT;letter-spacing:-.025em;color:{C.INK}">{_rich(it["text"], True)}</div></div>'
            for k, it in enumerate(items))
        ly = int(y + tsz * 1.25 + 40)
        panel = (f'<div id="{i}p" style="position:absolute;left:70px;top:{ly}px;width:940px;padding:20px 0;border-radius:30px;'
                 f'background:linear-gradient(180deg,{C.N("#181513", .94)},rgba(14,12,11,.94));border:1.5px solid rgba(255,255,255,.12);'
                 f'box-shadow:0 50px 110px rgba(0,0,0,.6)">{rows}</div>')
        if ly + 40 + rh * len(items) > top - 60: raise SystemExit("compare list: does not fit above the face; fewer items or raise y")
        s.scene(t0, t1, title + panel, enter=None)
        s.enter(f"#{i}t", P(tt - .05), "rise", .42); s.enter(f"#{i}p", t0 + .1, "tilt", .4)
        for k, it in enumerate(items):
            ta = s.at(it["at"])
            s.T(f'tl.fromTo("#{i}r{k}",{{opacity:0,x:-50}},{{opacity:1,x:0,duration:.32,ease:"back.out(1.6)",immediateRender:true}},{P(ta - .04):.3f});')
            s.sfx(ta, "tick", -22); s.txt(_plain(it["text"]), ta, t1)
        return
    L, R = b["left"], b["right"]
    aa = s.at(b["arrow_at"]); la = s.at(L["at"]) if L.get("at") else t0 + .1
    ra = s.at(R["at"]) if R.get("at") else aa - .4
    rv = s.at(R["reveal_at"]) if R.get("reveal_at") else aa + .35
    W = b.get("card_w", 400); ly = int(y + tsz * 1.25 + 40)                 # labels row
    H = int(min(b.get("card_h", 520), top - 60 - ly - 54 - 20))
    off = int(max(0, (top - 60 - (ly + 54 + H)) * .45)); ly += off; cy = ly + 54   # centre title + cards in the free space
    title = title.replace(f"top:{y}px", f"top:{y + off}px", 1)
    if H < 300: raise SystemExit(f"compare: only {H}px for the cards above the face; raise y / lower the face")
    xl, xr = 60, 1080 - 60 - W
    lab = lambda x, txt, idd, col: (f'<div id="{idd}" class="mono" style="position:absolute;left:{x}px;width:{W}px;top:{ly}px;text-align:center;'
                                    f'font-size:24px;letter-spacing:.26em;text-transform:uppercase;color:{col}">{esc(txt)}</div>')
    chip = (f'<div id="{i}ch" class="mono" style="position:absolute;left:{xl + 20}px;top:{cy + 20}px;z-index:3;background:rgba(255,255,255,.1);'
            f'border:1.5px solid rgba(255,255,255,.22);color:{C.INK};font-size:22px;padding:7px 14px;border-radius:10px;opacity:0">{esc(L["chip"])}</div>') if L.get("chip") else ""
    left = (f'<div id="{i}L" style="position:absolute;left:{xl}px;top:{cy}px;width:{W}px;height:{H}px;border-radius:30px;overflow:hidden;'
            f'border:1.5px solid rgba(255,255,255,.12);box-shadow:0 40px 90px rgba(0,0,0,.6);transform:rotate(-2deg)">{_cmp_card(s, L, t0, t1, W, H, False)}</div>')
    slot = (f'<div id="{i}Q" style="position:absolute;left:{xr}px;top:{cy}px;width:{W}px;height:{H}px;border-radius:30px;border:4px dashed {C.N("#F5F2EC", .28)};'
            f'display:flex;align-items:center;justify-content:center;font:300 {W * .4:.0f}px IS;color:{C.N("#F5F2EC", .3)}">?</div>')
    right = (f'<div id="{i}R" style="position:absolute;left:{xr}px;top:{cy}px;width:{W}px;height:{H}px;border-radius:30px;overflow:hidden;'
             f'box-shadow:0 40px 100px rgba(0,0,0,.6),0 0 0 2px {C.T("#F4863F", .0)};clip-path:inset(0 100% 0 0 round 30px);transform:rotate(2deg)">'
             f'{_cmp_card(s, R, t0, t1, W, H, True)}</div>')
    # hand-drawn arrow: from the before card's top-right edge, arcing over the gap, into the after card
    ax0, ax1, ay = xl + W - 40, xr + 30, cy + H * .34
    path = f"M{ax0},{ay + 30} C{ax0 + 70},{ay - 90} {ax1 - 90},{ay - 100} {ax1},{ay - 6}"
    head = f"M{ax1 - 40},{ay - 26} L{ax1 + 2},{ay - 4} L{ax1 - 22},{ay + 34}"
    arrow = (f'<svg id="{i}A" style="position:absolute;left:0;top:0;overflow:visible;z-index:4;opacity:0" width="1080" height="1920">'
             f'<path id="{i}ap" d="{path}" fill="none" stroke="{C.ACC}" stroke-width="9" stroke-linecap="round"/>'
             f'<path id="{i}ah" d="{head}" fill="none" stroke="{C.ACC}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" opacity="0"/></svg>')
    inner = (title + lab(xl, L.get("label", "Before"), f"{i}l0", f"{C.N('#8F867A')}") + lab(xr, R.get("label", "After"), f"{i}l1", C.ACC)
             + left + chip + slot + right + arrow)
    s.scene(t0, t1, inner, enter=None)
    s.enter(f"#{i}t", P(tt - .05), "rise", .42)
    s.T(f'tl.fromTo(["#{i}l0","#{i}L"],{{opacity:0,y:50}},{{opacity:1,y:0,duration:.36,stagger:.05,ease:"power3.out",immediateRender:true}},{P(la - .05):.3f});')
    s.T(f'tl.fromTo(["#{i}l1","#{i}Q"],{{opacity:0,y:40}},{{opacity:1,y:0,duration:.32,stagger:.05,ease:"power3.out",immediateRender:true}},{P(ra - .05):.3f});')
    s.T("(function(){const p=document.querySelector('#%sap'),L=p.getTotalLength();p.style.strokeDasharray=L;"
        "tl.fromTo(p,{strokeDashoffset:L},{strokeDashoffset:0,duration:.4,ease:'power2.inOut',immediateRender:true},%.3f);})();" % (i, P(aa - .12)))
    s.T(f'tl.set("#{i}A",{{opacity:1}},{P(aa - .12):.3f});tl.to("#{i}ah",{{opacity:1,duration:.06}},{aa + .26:.3f});')
    s.T(f'tl.to("#{i}R",{{clipPath:"inset(0 0% 0 0 round 30px)",duration:.36,ease:"power3.out"}},{P(rv - .06):.3f});'
        f'tl.fromTo("#{i}R",{{scale:1.07}},{{scale:1,duration:.45,ease:"power3.out",immediateRender:false}},{P(rv - .06):.3f});'
        f'tl.to("#{i}R",{{boxShadow:"0 40px 100px rgba(0,0,0,.6),0 0 0 3px {C.T("#F4863F", .9)}",duration:.2}},{rv + .25:.3f});'
        f'tl.to("#{i}R",{{boxShadow:"0 40px 100px rgba(0,0,0,.6),0 0 60px {C.T("#F4863F", .28)}",duration:.6}},{rv + .5:.3f});'
        f'tl.to("#{i}Q",{{opacity:0,duration:.2}},{rv + .3:.3f});'
        f'tl.to("#{i}L",{{opacity:.5,scale:.95,filter:"saturate(.4)",duration:.4}},{rv:.3f});')
    if L.get("chip"):
        tc = s.at(L["chip_at"]) if L.get("chip_at") else la + .5
        s.T(f'tl.fromTo("#{i}ch",{{opacity:0,scale:.5}},{{opacity:1,scale:1,duration:.25,ease:"back.out(2.4)",immediateRender:false}},{P(tc - .03):.3f});')
        s.txt(L["chip"], tc, t1); s.sfx(tc, "pop", -24)
    s.sfx(la, "pop", -22); s.sfx(aa - .1, "swoosh", -23); s.sfx(rv, "cardhit4", -21)
    s.txt(_plain(L.get("big", "")) + " " + L.get("small", ""), la, t1); s.txt(_plain(R.get("big", "")) + " " + R.get("small", ""), rv, t1)
    s.txt(L.get("label", "Before"), la, t1); s.txt(R.get("label", "After"), ra, t1)
