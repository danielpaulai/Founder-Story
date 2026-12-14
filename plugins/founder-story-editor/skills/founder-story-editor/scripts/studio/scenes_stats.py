"""Numbers and short statements: countup, keynote stat, flash cut words, tick list, before/after wipe, stickers,
face wipe transitions."""
import json, math, re
from .common import C, esc, J, P, proj, asset, sync, logo_path, LOGOS, ASSETS, _drive, _handles, _font_px, _Rnd




# ───── countup, face wipe ─────


EASE_JS = "const E=x=>x<=0?0:x>=1?1:1-Math.pow(1-x,3);"   # power3.out


def _fmt_js():
    return ("const FM=(v,dec)=>{const n=Math.abs(v).toFixed(dec);const p=n.split('.');p[0]=p[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g,',');"
            "return (v<0?'-':'')+p.join('.')};")


# ═════════════════════════ 1. countup: number lands on its word, optional segmented meter ═════════════════════════
def sc_countup(s, b):
    """Big number counting up and landing ON its word ("0 -> 25 employees", "$1.2M", "5 branches" + optional meter).
    keys: t0, t1, value + at (shorthand) OR steps [{value, at}] (each step counts on from the previous one), from (0),
    prefix ("$"), suffix ("x", "%", " GB"), unit (small word right of the number, e.g. "GB"), decimals (auto from value),
    count (count time .7 s; it LANDS at the word + .15), kicker, label (serif line under the number), label_at,
    font "heavy" (brand sans 900 italic) | "pixel" (Silkscreen) | "serif", size (number px, auto from length),
    meter {n (10), fill (n), at [words] (light in steps on words; default: follows the count), label, style "ram" | "bar"},
    panel (true: dark glass card), y (panel top 300), h (panel height auto), lift.
    Limits: up to ~7 characters of number at default size (auto-shrinks), 1 meter, 3-4 steps max (each step needs ~.8 s)."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("cu"); y0 = b.get("y", 300)
    steps = b.get("steps") or [{"value": b["value"], "at": b["at"]}]
    tas = [s.at(st["at"]) for st in steps]; vals = [float(st["value"]) for st in steps]
    dec = b.get("decimals", max((len(str(st["value"]).split(".")[1]) if "." in str(st["value"]) else 0) for st in steps))
    v0 = float(b.get("from", 0)); pre, suf, unit = b.get("prefix", ""), b.get("suffix", ""), b.get("unit", "")
    final = f"{pre}{vals[-1]:,.{dec}f}{suf}"; n = len(final)
    font = b.get("font", "heavy");
    if font == "pixel": _font_px(s)
    fam = {"heavy": "font-family:IT;font-weight:900;font-style:italic;letter-spacing:-.055em",
           "pixel": "font-family:PX;letter-spacing:-.02em", "serif": "font-family:IS;letter-spacing:-.03em"}[font]
    size = b.get("size", int(min(300 if font != "pixel" else 230, (820 if not unit else 640) / max(1, n) * (1.75 if font != "pixel" else 1.25))))
    m = b.get("meter"); mh = 0
    if m:
        mn = m.get("n", 10); mfill = m.get("fill", mn); ram = m.get("style", "ram") == "ram"
        segs = "".join(f'<div class="{i}sg" id="{i}g{k}" style="flex:1;height:100%;border-radius:8px;background:rgba(255,255,255,.07);'
                       f'box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.06)"></div>' for k in range(mn))
        pins = (f'<div style="position:absolute;left:34px;right:34px;bottom:-26px;height:22px;background:repeating-linear-gradient(90deg,{C.T("#C9A15A")} 0 9px,transparent 9px 17px);'
                f'border-radius:0 0 4px 4px;opacity:.85"></div>') if ram else ""
        mlab = (f'<div id="{i}ml" class="mono" style="position:absolute;left:0;top:-46px;font-size:22px;letter-spacing:.22em;color:{C.N("#9C958B")};text-transform:uppercase">{esc(m.get("label", ""))}</div>'
                f'<div id="{i}mc" class="mono" style="position:absolute;right:0;top:-46px;font-size:22px;letter-spacing:.12em;color:{C.ACC}">0/{mfill}</div>') if m.get("label") is not None else ""
        meter = (f'<div id="{i}m" style="position:relative;margin:{78 if m.get("label") is not None else 40}px auto 0;width:760px;height:{104 if ram else 64}px">{mlab}'
                 f'<div style="position:absolute;inset:0;padding:16px;border-radius:18px;background:#141210;border:1.5px solid rgba(255,255,255,.12);'
                 f'box-shadow:0 20px 50px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.08);display:flex;gap:10px">{segs}</div>{pins}</div>')
        mh = (104 if ram else 64) + 120
    else:
        meter = ""
    kick = f'<div class="kick" style="margin-bottom:18px">{esc(b.get("kicker", ""))}</div>' if b.get("kicker") else ""
    unit_h = (f'<span id="{i}u" style="display:inline-block;vertical-align:top;margin-left:22px;margin-top:{size * .14:.0f}px;text-align:left;'
              f'font-family:IT;font-weight:800;font-style:normal;font-size:{size * .3:.0f}px;line-height:1;letter-spacing:-.02em;color:{C.N("#F5F2EC")}">{esc(unit)}</span>') if unit else ""
    lab = (f'<div id="{i}l" style="font-family:IS;font-size:{b.get("lsize", 72)}px;line-height:1;color:{C.N("#D8D1C6")};margin-top:6px;opacity:0">{esc(b["label"])}</div>') if b.get("label") else ""
    ph = b.get("h", 120 + size * 1.02 + (90 if b.get("label") else 0) + mh + (60 if b.get("kicker") else 0))
    num = (f'<div style="white-space:nowrap;line-height:1"><span id="{i}n" style="display:inline-block;{fam};font-size:{size}px;line-height:1;color:{C.ACC};'
           f'font-variant-numeric:tabular-nums;text-shadow:0 0 60px {C.T("#F4863F", .38)},0 0 140px {C.T("#F4863F", .2)}">{esc(pre)}{v0:,.{dec}f}{esc(suf)}</span>{unit_h}</div>')
    panel = b.get("panel", True)
    pst = (f"background:linear-gradient(180deg,{C.N('#181513', .94)},rgba(14,12,11,.94));border:1.5px solid rgba(255,255,255,.12);border-radius:36px;"
           "box-shadow:0 50px 110px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.08)") if panel else ""
    hd = f'<div style="position:absolute;inset:-12px;border:2px solid {C.T("#F4863F", .0)};border-radius:44px" id="{i}f">{_handles(C.ACC, 14, -8)}</div>' if panel else ""
    inner = (f'<div id="{i}p" style="position:absolute;left:70px;top:{y0}px;width:940px;height:{ph:.0f}px;{pst};text-align:center;'
             f'display:flex;flex-direction:column;align-items:center;justify-content:center">{hd}{kick}{num}{lab}{meter}</div>')
    s.scene(t0, t1, inner, enter=b.get("enter", "rise"))
    if panel:   # the panel's selection frame flashes on, then rests quietly
        s.T(f'tl.fromTo("#{i}f",{{borderColor:"{C.T("#F4863F", .9)}",opacity:1}},{{borderColor:"{C.T("#F4863F", .0)}",duration:.6,ease:"power2.out"}},{t0 + .25:.3f});'
            f'tl.fromTo("#{i}f i",{{scale:0}},{{scale:1,duration:.22,ease:"back.out(3)",stagger:.03}},{t0 + .2:.3f});'
            f'tl.to("#{i}f i",{{opacity:0,duration:.3}},{t0 + .75:.3f});')
    if b.get("kicker"): s.txt(b["kicker"], t0, t1)
    cnt = b.get("count", .7)
    # count driver: value is a pure function of time; each step counts from the previous value and LANDS at its word + .15
    segs_js = J([[max(t0 + .1, ta + .15 - cnt), ta + .15, (vals[k - 1] if k else v0), vals[k]] for k, ta in enumerate(tas)])
    mfill = m.get("fill", m.get("n", 10)) if m else 0
    m_at = [s.at(w) for w in m.get("at", [])] if m else []
    meter_js = ""
    if m:
        if m_at:   # light in steps on the words
            meter_js = (f"const MA={J(m_at)};let L=0;for(let k=0;k<MA.length;k++){{const a=MA[k];const lo=Math.round({mfill}*k/MA.length),hi=Math.round({mfill}*(k+1)/MA.length);"
                        f"if(t>=a)L=lo+Math.min(hi-lo,Math.floor((t-a)/.06)+1);}}")
        else:      # follow the count
            meter_js = f"let L=Math.round({mfill}*Math.max(0,Math.min(1,(cur-{v0})/({vals[-1]}-{v0}||1))));"
        meter_js += (f"for(let k=0;k<{m.get('n', 10)};k++){{const e=document.getElementById('{i}g'+k);if(!e)continue;const on=k<L;"
                     f"e.style.background=on?'{C.ACC}':'rgba(255,255,255,.07)';e.style.boxShadow=on?'0 0 18px {C.T('#F4863F', .55)},inset 0 1px 0 rgba(255,255,255,.35)':'inset 0 0 0 1.5px rgba(255,255,255,.06)'}}"
                     f"const mc=document.getElementById('{i}mc');if(mc)mc.textContent=L+'/{mfill}';")
    body = (f"const S={segs_js};let cur={v0};for(const q of S){{if(t>=q[0])cur=q[2]+(q[3]-q[2])*E((t-q[0])/(q[1]-q[0]));}}"
            f"const el=document.getElementById('{i}n');if(el)el.textContent={J(pre)}+FM(cur,{dec})+{J(suf)};"
            # land pulse: tiny scale kick + glow bump for .25 s after each landing (pure function of t)
            f"let pk=0;for(const q of S){{const d=t-q[1];if(d>=0&&d<.3)pk=Math.max(pk,Math.sin(d/.3*Math.PI)*(1-d/.3));}}"
            f"if(el)el.style.transform='scale('+(1+.07*pk).toFixed(4)+')';" + meter_js)
    _drive(s, t0, t1, body, EASE_JS + _fmt_js())
    s.txt(final, tas[0], t1)
    for k, ta in enumerate(tas):
        st = ta + .15 - cnt
        for j in range(3): s.sfx(max(t0 + .1, st) + j * .19, "tick", -25)
        s.sfx(ta + .13, "slam" if k == len(tas) - 1 else "pop", -19 if k == len(tas) - 1 else -21)
    if b.get("label"):
        tl_ = s.at(b["label_at"]) if b.get("label_at") else tas[-1] + .25
        s.T(f'tl.fromTo("#{i}l",{{opacity:0,y:24,filter:"blur(8px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:.4,ease:"power3.out"}},{tl_:.3f});')
        s.txt(b["label"], tl_, t1)
    if m:
        s.T(f'tl.fromTo("#{i}m",{{opacity:0,y:30}},{{opacity:1,y:0,duration:.4,ease:"power3.out"}},{t0 + .2:.3f});')
        if m.get("label"): s.txt(m["label"], t0 + .2, t1)
        for a in m_at: s.sfx(a, "tick", -20)


# ═════════════════════════ 5. facewipe: clip-path wipe of the face wrapper ═════════════════════════
def fx_facewipe(s, t, dir="in", shape="circle", d=.45, cx=50, cy=42):
    """The face wrapper #fw reveals (in) or hides (out) through an animated clip-path. Works on any face mode (full or
    card) because it clips the wrapper's own box. Pure function of time (setter driver); outside the wipe the clip is 'none',
    so it never leaks into other face modes. 'out' also sets #fw opacity 0 at t + d."""
    i = s.id("fwp"); a = "true" if dir == "in" else "false"
    shp = {"circle": f"const r=(IN?p:1-p)*78;return 'circle('+r.toFixed(2)+'% at {cx}% {cy}%)';",
           # diagonal edge sweeping left -> right (in: the face fills in behind the edge, out: it is eaten by it)
           "diag": "const a=p*150-5;return IN?'polygon(0% 0%,'+a.toFixed(2)+'% 0%,'+(a-45).toFixed(2)+'% 100%,0% 100%)'"
                   ":'polygon('+a.toFixed(2)+'% 0%,100% 0%,100% 100%,'+(a-45).toFixed(2)+'% 100%)';",
           # curtain: rises from the bottom (in) / drops to the bottom (out)
           "up": "const q=(IN?1-p:p)*100;return 'inset('+q.toFixed(2)+'% 0% 0% 0%)';"}[shape]
    body = (f"const IN={a},W=document.getElementById('fw');if(!W)return;"
            f"const C=(p)=>{{{shp}}};let c='none';"
            f"if(t>={t - .02:.3f}&&t<{t + d:.3f})c=C(E(Math.max(0,(t-{t:.3f})/{d})));"
            f"W.style.clipPath=c;W.style.webkitClipPath=c;")
    ease = ("const E=x=>x<=0?0:x>=1?1:1-Math.pow(1-x,3);" if dir == "in" else      # in: power3.out (opens fast, settles)
            "const E=x=>x<=0?0:x>=1?1:x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;")           # out: power3.inOut
    _drive(s, P(t - .25), t + d + .05, body, ease)
    if dir == "out": s.T(f'tl.set("#fw",{{opacity:0}},{t + d:.3f});')
    s.sfx(t - .03, "swoosh", -21)
    return i


def sc_facewipe(s, b):
    """beat shim: {"type":"facewipe","t":12.3 | "at":"word","dir":"in"|"out","shape":"circle"|"diag"|"up","d":.45,"cx":50,"cy":42}.
    Pair 'in' with a face_track entry at the same t (instant placement, "d":.01), so the clip reveals the face in its new
    place. 'out' replaces a face_track 'hide' (do not add a hide at the same time; add the next mode later as usual)."""
    t = s.at(b["at"]) if b.get("at") is not None else float(b["t"])
    fx_facewipe(s, t, b.get("dir", "in"), b.get("shape", "circle"), b.get("d", .45), b.get("cx", 50), b.get("cy", 42))




# ───── tick list, wipe, stickers ─────


CHECK = ('<svg width="{s}" height="{s}" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7" stroke="{c}" stroke-width="3.4" '
         'fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def _layer(s, i, t0, t1, inner, z, extra=""):
    s.body.append(f'<div id="{i}" style="position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:{z};opacity:0;pointer-events:none;{extra}">{inner}</div>')
    s.T(f'tl.set("#{i}",{{opacity:1}},{t0:.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});')


# ───────────────────────── 4. ticklist: pill checklist ─────────────────────────
def sc_ticklist(s, b):
    """Pill checklist: each row lands on its word with a + that turns into an accent tick,
    an accent selection frame jumps to the active row, the previous row greys out. Counter chip '2/4' on the title.
    keys: t0, t1, rows [{text, at, logo?}], title?, script? (2nd title part in the italic accent face), x (110), y (430),
    w (860), rh (row height 112), gap (24), reveal "word" (rows appear on their word) | "all" (all rows in at t0, tick on word),
    over (true: above the face at z 8), counter (true). Limit: 6 rows max at default size (y + rows must stay < 1560)."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("tk"); x0, y0, w = b.get("x", 110), b.get("y", 430), b.get("w", 860)
    rh, gap, rows = b.get("rh", 112), b.get("gap", 24), b["rows"]; n = len(rows)
    html = ""
    if b.get("title"):
        cnt = (f'<span id="{i}n" style="margin-left:22px;vertical-align:middle;display:inline-block;font-family:JB;font-size:26px;font-weight:500;'
               f'padding:8px 16px;border-radius:999px;background:rgba(20,18,16,.75);border:1.5px solid rgba(255,255,255,.22);color:#fff;letter-spacing:.06em">0/{n}</span>'
               if b.get("counter", True) else "")
        scr = f' <span style="font-family:IS;font-weight:400;font-style:normal;color:{C.ACC};letter-spacing:-.01em">{esc(b["script"])}</span>' if b.get("script") else ""
        html += (f'<div id="{i}t" style="position:absolute;left:{x0}px;top:{y0 - 140}px;font-weight:900;font-size:78px;letter-spacing:-.04em;color:#fff;'
                 f'text-shadow:0 4px 24px rgba(0,0,0,.45);white-space:nowrap">{esc(b["title"])}{scr}{cnt}</div>')
    for k, r in enumerate(rows):
        top = y0 + k * (rh + gap)
        logo = f'<img src="{asset(s, r["logo"])}" style="width:{rh * .44:.0f}px;height:{rh * .44:.0f}px;object-fit:contain;margin-left:auto;margin-right:12px">' if r.get("logo") else ""
        html += (f'<div id="{i}r{k}" style="position:absolute;left:{x0}px;top:{top}px;width:{w}px;height:{rh}px;border-radius:999px;background:rgba(16,14,12,.9);'
                 f'border:1.5px solid rgba(255,255,255,.14);box-shadow:0 18px 40px rgba(0,0,0,.35);display:flex;align-items:center;gap:26px;padding:0 30px 0 26px;opacity:0">'
                 f'<div style="position:relative;width:{rh * .56:.0f}px;height:{rh * .56:.0f}px;flex:none">'
                 f'<div id="{i}p{k}" style="position:absolute;inset:0;border-radius:50%;border:2.5px solid rgba(255,255,255,.4);color:rgba(255,255,255,.7);'
                 f'display:flex;align-items:center;justify-content:center;font-size:{rh * .36:.0f}px;font-weight:500;line-height:1">+</div>'
                 f'<div id="{i}c{k}" style="position:absolute;inset:0;border-radius:50%;background:{C.ACC};display:flex;align-items:center;justify-content:center;opacity:0">'
                 f'{CHECK.format(s=int(rh * .34), c="#fff")}</div></div>'
                 f'<div id="{i}x{k}" style="font-weight:800;font-size:{rh * .4:.0f}px;letter-spacing:-.02em;color:#fff;white-space:nowrap">{esc(r["text"])}</div>{logo}</div>')
    html += (f'<div id="{i}f" style="position:absolute;left:{x0 - 12}px;top:{y0 - 12}px;width:{w + 24}px;height:{rh + 24}px;border:3px solid {C.ACC};'
             f'border-radius:10px;opacity:0">{_handles(C.ACC, 16, -9)}</div>')
    _layer(s, i, t0, t1, html, 8 if b.get("over", True) else 4)
    if b.get("title"): s.enter(f"#{i}t", t0 + .02, "rise", .4); s.txt(b["title"] + (" " + b["script"] if b.get("script") else ""), t0, t1)
    tas = [s.at(r["at"]) for r in rows]
    if b.get("reveal", "word") == "all":
        s.T(f'tl.fromTo("#{i} [id^={i}r]",{{opacity:0,x:-50,filter:"blur(8px)"}},{{opacity:1,x:0,filter:"blur(0px)",duration:.35,ease:"power3.out",stagger:.08}},{t0 + .15:.3f});')
        s.sfx(t0 + .15, "swoosh", -23)
    for k, (r, ta) in enumerate(zip(rows, tas)):
        top = y0 + k * (rh + gap)
        if b.get("reveal", "word") != "all":
            s.T(f'tl.fromTo("#{i}r{k}",{{opacity:0,x:-60,scale:.94,filter:"blur(10px)"}},{{opacity:1,x:0,scale:1,filter:"blur(0px)",duration:.36,ease:"back.out(1.6)"}},{ta - .08:.3f});')
        s.T(f'tl.to("#{i}p{k}",{{opacity:0,rotation:90,duration:.18}},{ta + .1:.3f});'
            f'tl.fromTo("#{i}c{k}",{{opacity:0,scale:.3}},{{opacity:1,scale:1,duration:.3,ease:"back.out(3)"}},{ta + .1:.3f});')
        if k == 0: s.T(f'tl.fromTo("#{i}f",{{opacity:0,scale:1.08}},{{opacity:1,scale:1,duration:.25,ease:"power3.out"}},{ta + .05:.3f});')
        else:
            s.T(f'tl.to("#{i}f",{{top:{top - 12},duration:.3,ease:"power3.inOut"}},{ta - .02:.3f});'
                f'tl.to("#{i}r{k - 1}",{{opacity:.42,backgroundColor:"rgba(16,14,12,.55)",duration:.3}},{ta:.3f});'
                f'tl.to("#{i}c{k - 1}",{{backgroundColor:"{C.N("#6E6860")}",duration:.3}},{ta:.3f});')
        if b.get("title") and b.get("counter", True):
            s.T(f'tl.call(()=>{{document.querySelector("#{i}n").textContent="{k + 1}/{n}"}},null,{ta + .1:.3f});'
                f'tl.fromTo("#{i}n",{{scale:1.18,backgroundColor:"{C.ACC}"}},{{scale:1,backgroundColor:"rgba(20,18,16,.75)",duration:.35}},{ta + .1:.3f});')
        s.sfx(ta + .1, "tick", -19); s.txt(r["text"], ta, t1)
    s.T(f'tl.to("#{i}f",{{opacity:0,duration:.2}},{t1 - .45:.3f});'
        f'tl.to("#{i} > div",{{opacity:0,y:-20,duration:.22,stagger:.03,ease:"power2.in"}},{t1 - .4:.3f});')


# ───────────────────────── 5. wipe: before / after slider ─────────────────────────
def _panel(s, c, i):
    if c.get("img"):
        return (f'<img id="{i}" src="{asset(s, c["img"])}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:{c.get("fit", "cover")};'
                f'object-position:{c.get("pos", "50% 50%")};filter:{c.get("filter", "none")};background:{c.get("bg", "#111")}">')
    if c.get("html"): return f'<div id="{i}" style="position:absolute;inset:0;background:{c.get("bg", "#111")}">{c["html"]}</div>'
    return (f'<div id="{i}" style="position:absolute;inset:0;background:{c.get("bg", C.N("#1a1714"))};display:flex;align-items:center;justify-content:center;'
            f'font-weight:900;font-size:110px;letter-spacing:-.04em;color:{c.get("fg", "#fff")}">{esc(c.get("text", ""))}</div>')


def sc_wipe(s, b):
    """Before/after slider ("old shop vs new store"): the AFTER layer is revealed by a handle that wipes across on a word.
    keys: t0, t1, at (wipe word), back_at? (settle to 50/50), before/after {img | html | text, label, filter?, fit?, pos?, bg?},
    box [l,t,w,h] (default [70,560,940,820]), title?, kicker?, enter ('tilt'). For a 'before' made from the same image use
    before.filter e.g. 'grayscale(1) blur(6px) contrast(.8)'. Limit: one wipe per scene (use two scenes for more)."""
    t0, t1 = b["t0"], b["t1"]; i = s.id("wp"); l, tp, w, h = b.get("box", [70, 560, 940, 820])
    bf, af = b["before"], b["after"]
    chip = 'position:absolute;top:24px;padding:10px 20px;border-radius:999px;font-weight:800;font-size:30px;white-space:nowrap'
    inner = ""
    if b.get("title"):
        inner += (f'<div style="position:absolute;left:0;right:0;top:{tp - 210}px;text-align:center"><div class="kick">{esc(b.get("kicker", ""))}</div></div>'
                  f'<div class="ttl" id="{i}t" style="top:{tp - 160}px;font-size:{b.get("tsize", 112)}px">{esc(b["title"])}</div>')
    inner += (f'<div class="win" id="{i}w" style="left:{l}px;top:{tp}px;width:{w}px;height:{h}px;border-radius:36px;box-shadow:0 50px 110px rgba(0,0,0,.6),0 0 0 2px rgba(255,255,255,.16)">'
              f'<div id="{i}B" style="position:absolute;inset:0">{_panel(s, bf, i + "bi")}</div>'
              f'<div id="{i}A" style="position:absolute;inset:0;clip-path:inset(0 94% 0 0)">{_panel(s, af, i + "ai")}</div>'
              f'<div id="{i}bl" style="{chip};right:24px;background:rgba(17,17,17,.78);color:#fff;border:1.5px solid rgba(255,255,255,.22)">{esc(bf.get("label", "Before"))}</div>'
              f'<div id="{i}al" style="{chip};left:24px;background:{C.ACC};color:#fff;opacity:0">{esc(af.get("label", "After"))}</div>'
              f'<div id="{i}hd" style="position:absolute;top:0;bottom:0;left:6%;width:0">'
              f'<div style="position:absolute;top:0;bottom:0;left:-2.5px;width:5px;background:#fff;box-shadow:0 0 18px rgba(0,0,0,.45)"></div>'
              f'<div style="position:absolute;top:50%;left:-44px;width:88px;height:88px;margin-top:-44px;border-radius:50%;background:#fff;'
              f'box-shadow:0 10px 30px rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;gap:6px;color:#111;font-family:JB;font-size:36px;font-weight:700">'
              f'<span>&lsaquo;</span><span>&rsaquo;</span></div></div></div>')
    s.scene(t0, t1, inner, enter=b.get("enter", "tilt"))
    if b.get("title"): s.enter(f"#{i}t", t0 + .05, "rise", .45); s.txt(b["title"], t0, t1)
    ta = s.at(b["at"])
    s.T(f'tl.fromTo("#{i}bi",{{scale:1}},{{scale:1.07,duration:{t1 - t0:.3f},ease:"none"}},{t0:.3f});'
        f'tl.fromTo("#{i}ai",{{scale:1.07}},{{scale:1,duration:{t1 - t0:.3f},ease:"none"}},{t0:.3f});')
    def slide(p0, p1, t, d):
        s.T("(function(){const o={p:%.1f},A=document.querySelector('#%sA'),H=document.querySelector('#%shd');"
            "tl.fromTo(o,{p:%.1f},{p:%.1f,duration:%.2f,ease:'power3.inOut',immediateRender:false,onUpdate:()=>{A.style.clipPath='inset(0 '+(100-o.p)+'%% 0 0)';H.style.left=o.p+'%%'}},%.3f);})();"
            % (p0, i, i, p0, p1, d, t))
    if b.get("back_at"):
        slide(6, 94, ta - .1, 1.05); tb = s.at(b["back_at"]); slide(94, 50, tb, .6); s.sfx(tb, "tick", -22)
    else:
        slide(6, 94, ta - .1, 1.1)
    s.T(f'tl.fromTo("#{i}al",{{opacity:0,x:-20}},{{opacity:1,x:0,duration:.3,ease:"back.out(2)"}},{ta + .15:.3f});'
        f'tl.to("#{i}bl",{{opacity:0,duration:.2}},{ta + .55:.3f});')
    if b.get("back_at"): s.T(f'tl.to("#{i}bl",{{opacity:1,duration:.2}},{s.at(b["back_at"]) + .3:.3f});')
    s.sfx(ta - .1, "swoosh", -20)
    s.txt(bf.get("label", "Before"), t0, ta + .55); s.txt(af.get("label", "After"), ta + .15, t1)


# ───────────────────────── 7. stickers: handwritten tags ─────────────────────────
def sc_stickers(s, b):
    """Handwritten-style tag stickers ("Day one ✓") that pop onto a card or his face, wobble gently, optional
    hand-drawn arrow. keys: t1 (default end for all), items [{text, at, x, y, rot (-4), tone 'paper'|'acc'|'ink',
    size (58), arrow? 'left'|'right'|'down'|'up', t1?}]. x/y = sticker top-left. Keep ONE 'acc' sticker per reel.
    Limit: text <= ~22 chars per sticker (it does not wrap)."""
    tones = {"paper": (f"{C.N('#FFFDF6')}", f"{C.N('#15120F')}"), "acc": (C.ACC, "#FFFFFF"), "ink": ("#141210", "#FFFFFF")}
    for it in b["items"]:
        i = s.id("st"); ta = s.at(it["at"]); t1 = it.get("t1", b.get("t1", ta + 2)); rot = it.get("rot", -4); bg, fg = tones[it.get("tone", "paper")]
        fs = it.get("size", 58)
        arrow = ""
        if it.get("arrow"):
            dpath = {"right": "M10 40 C60 10 110 10 150 36 M128 14 L152 37 L122 50", "left": "M150 40 C100 10 50 10 10 36 M32 14 L8 37 L38 50",
                     "down": "M40 6 C12 50 16 96 44 140 M20 120 L45 142 L62 114", "up": "M40 140 C12 96 16 50 44 6 M20 28 L45 5 L62 32"}[it["arrow"]]
            pos = {"right": "left:100%;top:30%;margin-left:6px", "left": "right:100%;top:30%;margin-right:6px",
                   "down": "left:40%;top:100%;margin-top:4px", "up": "left:40%;bottom:100%;margin-bottom:4px"}[it["arrow"]]
            arrow = (f'<svg id="{i}a" width="160" height="150" viewBox="0 0 160 150" style="position:absolute;{pos};overflow:visible">'
                     f'<path d="{dpath}" fill="none" stroke="{bg if it.get("tone", "paper") != "paper" else C.N("#FFFDF6")}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" '
                     f'style="filter:drop-shadow(0 4px 6px rgba(0,0,0,.4))"/></svg>')
        s.body.append(f'<div id="{i}" style="position:absolute;left:{it["x"]}px;top:{it["y"]}px;z-index:10;opacity:0;pointer-events:none;transform:rotate({rot}deg)">'
                      f'<div style="position:relative;padding:10px 30px 18px;background:{bg};color:{fg};border-radius:12px;font-family:IS;font-size:{fs}px;line-height:1.05;'
                      f'white-space:nowrap;box-shadow:0 16px 34px rgba(0,0,0,.38),0 2px 0 rgba(0,0,0,.08)">{esc(it["text"])}'
                      f'<div style="position:absolute;left:50%;top:-16px;width:96px;height:30px;margin-left:-48px;background:{C.N("#FFF8E6", .62)};'
                      f'border:1px solid rgba(0,0,0,.06);transform:rotate({-rot * .8 + 2:.1f}deg)"></div></div>{arrow}</div>')
        s.T(f'tl.set("#{i}",{{opacity:1}},{ta - .04:.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});'
            f'tl.fromTo("#{i}",{{scale:1.7,rotation:{rot + 12},opacity:0}},{{scale:1,rotation:{rot},opacity:1,duration:.34,ease:"back.out(2.6)",immediateRender:false}},{ta - .04:.3f});'
            f'tl.to("#{i}",{{rotation:{rot + 1.6},duration:.9,ease:"sine.inOut",yoyo:true,repeat:{max(0, int((t1 - ta - .5) / .9))}}},{ta + .32:.3f});'
            f'tl.to("#{i}",{{opacity:0,scale:.85,duration:.18,ease:"power2.in"}},{t1 - .18:.3f});')
        if arrow:
            s.T("(function(){document.querySelectorAll('#%sa path').forEach(p=>{const L=p.getTotalLength();p.style.strokeDasharray=L;"
                "tl.fromTo(p,{strokeDashoffset:L},{strokeDashoffset:0,duration:.35,ease:'power2.out',immediateRender:true},%.3f)})})();" % (i, ta + .22))
        s.sfx(ta - .03, "pop", -20); s.txt(it["text"], ta, t1)




# ───── keynote stat, flash cut words ─────


def _fonts_css():
    return """.lm-bg{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}
.lm-c{position:absolute;overflow:hidden}"""


HASH = "const H=x=>{const v=Math.sin(x)*43758.5453;return v-Math.floor(v)};"


def _css(s):
    if not getattr(s, "_st_css", False):
        s._st_css = True
        s.body.append(f"<style>{_fonts_css()}</style>")


def _scene(s, b, inner, bg=None, over=False, enter="blurzoom", cut=False):
    """like s.scene, plus a static full-bleed background layer (never shifted by lift, never pushed)."""
    _css(s)
    t0, t1 = b["t0"], b["t1"]; i = s.id("lm"); lift = b.get("lift", 0)
    bgh = f'<div class="lm-bg" id="{i}bg" style="{bg}"></div>' if bg is not None else ""
    if isinstance(bg, tuple): bgh = f'<div class="lm-bg" id="{i}bg" style="{bg[0]}">{bg[1]}</div>'
    s.body.append(f'<div class="scene{" over" if over else ""}" id="{i}">{bgh}<div class="full" id="{i}c" style="top:{-lift}px">{inner.replace("§", i)}</div></div>')
    s.T(f'tl.set("#{i}",{{opacity:1}},{t0:.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});')
    if bg is not None and not cut:
        s.T(f'tl.fromTo("#{i}bg",{{opacity:0}},{{opacity:1,duration:.22,ease:"power2.out"}},{t0:.3f});')
    if enter: s.enter(f"#{i}c", t0, enter, .42)
    s.push(f"#{i}c", t0 + .42, t1, 1.0, 1.035)
    return i


def _frame(s, t0, t1, body, setup=""):
    """per-frame deterministic driver: body runs on every rendered frame with t (seconds) and f (frame number).
    Driven by a property SETTER that GSAP writes on each render, so it works even when the renderer seeks with events suppressed."""
    s.T("(function(){" + HASH + setup + "const F=function(t){const f=Math.round(t*30);" + body + "};let _v=0;const o={};"
        "Object.defineProperty(o,'v',{get(){return _v},set(x){_v=x;F(x)}});"
        f"tl.fromTo(o,{{v:{t0:.3f}}},{{v:{t0 + max(.05, t1 - t0):.3f},duration:{max(.05, t1 - t0):.3f},ease:'none',immediateRender:false}},{t0:.3f});}})();")


def _at(s, v, dflt):
    return s.at(v) if v is not None else dflt


# ═════════════════════════ keynote: light reveal + giant scrambled number ═════════════════════════
def sc_keynote(s, b):
    """b: kicker, name, name_at, number ("12,408" / "$0" / "1M"), number_at, label, tiles [text..] + tiles_at, crt_off (bool)"""
    t0, t1 = b["t0"], b["t1"]
    tn = _at(s, b.get("name_at"), t0 + .2); tnum = s.at(b["number_at"])
    num = str(b["number"]); chars = list(num)
    digs = "".join(f'<span id="§d{k}" style="display:inline-block;width:{.58 if ch.isdigit() else (.3 if ch in ",." else .62)}em;text-align:center">{esc(ch)}</span>' for k, ch in enumerate(chars))
    fs = b.get("size", 420 if len(num) <= 3 else 340 if len(num) <= 5 else int(340 * 5 / len(num)))
    tiles = b.get("tiles", [])
    tw = (880 - (len(tiles) - 1) * 20) / max(1, len(tiles))
    tl_html = "".join(f'<div class="abs" id="§t{k}" style="left:{40 + k * (tw + 20):.0f}px;top:870px;width:{tw:.0f}px;height:110px;border-radius:20px;background:{C.N("#1C1C1C")};border:1px solid rgba(255,255,255,.09);'
                      f'display:flex;align-items:center;justify-content:center;font-weight:650;font-size:40px;color:{C.N("#CFCFCF")};letter-spacing:-.01em">{esc(x)}</div>' for k, x in enumerate(tiles))
    grid = ("background-image:linear-gradient(rgba(255,255,255,.06) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.06) 1px,transparent 1px),"
            "linear-gradient(rgba(255,255,255,.03) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.03) 1px,transparent 1px);"
            "background-size:192px 192px,192px 192px,48px 48px,48px 48px;background-position:-1px -1px")
    bg = (f"background:radial-gradient(90% 40% at 50% 8%,{C.N('#262626')} 0%,transparent 70%),linear-gradient(180deg,{C.N('#0B0B0B')},{C.N('#171717')});",
          f'<div class="full" style="{grid};-webkit-mask-image:radial-gradient(70% 60% at 50% 40%,#000,transparent)"></div>')
    inner = (f'<div class="abs" id="§w" style="left:60px;top:300px;width:960px;height:1040px;border-radius:36px;background:{C.N("#141414")};border:1px solid rgba(255,255,255,.08);'
             f'box-shadow:0 60px 140px rgba(0,0,0,.6);overflow:hidden">'
             f'<div class="abs" id="§m" style="inset:0;--p:0;-webkit-mask-image:linear-gradient(62deg,#000 calc(var(--p)*140% - 20%),rgba(0,0,0,.07) calc(var(--p)*140%))">'
             f'<div class="abs mono" style="left:44px;top:46px;font-size:24px;letter-spacing:.28em;color:{C.MUTE};text-transform:uppercase">{esc(b.get("kicker", ""))}</div>'
             f'<div class="abs" id="§n" style="left:40px;right:40px;top:96px;font-weight:700;font-size:{b.get("nsize", 104)}px;letter-spacing:-.04em;color:{C.INK};line-height:1.05">{esc(b.get("name", ""))}</div>'
             f'<div class="abs" style="left:44px;right:44px;top:250px;height:1px;background:rgba(255,255,255,.08)"></div>'
             f'<div class="abs" id="§num" style="left:0;right:0;top:{560 - fs * .62:.0f}px;text-align:center;font-weight:600;font-size:{fs}px;line-height:1;letter-spacing:-.045em;color:{C.ACC};'
             f'text-shadow:0 0 50px {C.T("#F4863F", .45)},0 0 120px {C.T("#F4863F", .25)};white-space:nowrap">{digs}</div>'
             f'<div class="abs" id="§lb" style="left:0;right:0;top:{580 + fs * .45:.0f}px;text-align:center;font-family:IS;font-size:70px;color:{C.N("#CFCFCF")}">{esc(b.get("label", ""))}</div>'
             f'{tl_html}</div>'
             f'<div class="abs" id="§g" style="left:-600px;top:-200px;width:420px;height:1500px;transform:rotate(28deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.18),transparent);opacity:0"></div></div>')
    i = _scene(s, b, inner, bg, enter="rise")
    p = "#" + i
    sw = min(1.3, max(.6, tn - t0 + .3))
    s.T(f'tl.fromTo("{p}m",{{"--p":0}},{{"--p":1,duration:{sw:.2f},ease:"power2.inOut"}},{t0 + .1:.3f});'
        f'tl.fromTo("{p}g",{{x:0,opacity:1}},{{x:1900,opacity:1,duration:{sw:.2f},ease:"power2.inOut"}},{t0 + .1:.3f});')
    s.sfx(t0 + .05, "riser", -24)
    if b.get("name"):
        s.T(f'tl.fromTo("{p}n",{{opacity:0,y:30,filter:"blur(12px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:.45,ease:"power3.out"}},{tn - .05:.3f});')
        s.txt(b["name"], tn, t1)
    # scramble: digits jump through glyphs (hash per frame) and lock right-to-left on the number word
    nd = len(chars); locks = [tnum + .12 + (nd - 1 - k) * min(.12, .7 / max(1, nd)) for k in range(nd)]
    s.T(f'tl.fromTo("{p}num",{{opacity:0,scale:.92}},{{opacity:1,scale:1,duration:.3,ease:"power3.out"}},{tnum - .45:.3f});')
    _frame(s, tnum - .45, t1, f'const L={J(locks)},C={J(chars)},G="0123456789#%/*+=<>?$&@AXZ";'
           f'for(let k=0;k<C.length;k++){{const e=document.getElementById("{i}d"+k);if(!e)continue;const d=t-L[k];'
           f'if(d<0&&/[0-9]/.test(C[k])){{e.textContent=G[Math.floor(H(f*13.7+k*91.3)*G.length)];e.style.opacity=.55;e.style.transform="translateY("+((H(f*7.1+k)-.5)*30).toFixed(1)+"px)";e.style.filter="blur(3px)"}}'
           f'else{{e.textContent=C[k];e.style.opacity=1;e.style.filter="none";const dy=d<.3&&d>=0?-40*Math.exp(-d*14)*Math.cos(d*40):0;e.style.transform="translateY("+dy.toFixed(1)+"px)"}}}}')
    for k in range(nd):
        if chars[k].isdigit() and k % 2 == 0: s.sfx(locks[k], "tick", -25)
    s.txt(num, locks[0], t1)
    if b.get("label"):
        tlb = locks[0] + .15
        s.T(f'tl.fromTo("{p}lb",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.4,ease:"power3.out"}},{tlb:.3f});'); s.txt(b["label"], tlb, t1)
    if tiles:
        tt = s.at(b["tiles_at"]) if b.get("tiles_at") else locks[0] + .4
        for k, x in enumerate(tiles):
            s.T(f'tl.fromTo("{p}t{k}",{{opacity:0,y:120,x:{(k - (len(tiles) - 1) / 2) * -60:.0f},scale:.7}},{{opacity:1,y:0,x:0,scale:1,duration:.25,ease:"back.out(1.3)"}},{tt + k * .04:.3f});')
            s.txt(x, tt, t1)
        s.sfx(tt, "pop", -22)
    if b.get("crt_off", True):
        s.T(f'tl.to("{p}w",{{scaleY:.01,filter:"brightness(3)",duration:.1,ease:"power2.in"}},{t1 - .2:.3f});tl.to("{p}w",{{scaleX:0,duration:.08,ease:"power2.in"}},{t1 - .1:.3f});')


# ═════════════════════════ flash: punch cards between face shots ═════════════════════════
def sc_flash(s, b):
    """Over everything (covers the face) for a few frames per word, then holds the full line. b: cards [{word, at, field: red|black|paper}]
    (red = the kit accent, black = the kit ink, paper = the kit paper), line (the whole sentence, held, readcheck), line_at, kicker,
    key (word of the line in the accent). Each card is up for 9, 6, 4, then 3 frames. Use once per reel."""
    t0, t1 = b["t0"], b["t1"]
    red, ink, paper = C.BRAND, C.DARK, C.PAPER
    F = {"red": (red, paper, ink), "black": (ink, red, red), "paper": (paper, ink, red)}
    frames = [9, 6, 4, 3, 3, 3]
    inner = ""; cards = []
    for k, c in enumerate(b["cards"]):
        bgc, fg, rail = F[c.get("field", ["red", "black", "paper"][k % 3])]
        w = str(c["word"]); n = max(2, len(w))
        fs = min(1100, int(1750 / (.56 * n)))   # wider than the frame: the word bleeds off one edge
        left = [-40, 60, -120, 20][k % 4]
        inner += (f'<div class="full" id="§k{k}" style="opacity:0;background:{bgc};overflow:hidden">'
                  f'<div id="§r{k}" style="position:absolute;left:0;top:0;width:34px;height:1920px;background:{rail}"></div>'
                  f'<div id="§w{k}" style="position:absolute;left:{left}px;top:{960 - fs * .62:.0f}px;font-family:IT;font-weight:900;font-size:{fs}px;line-height:1;letter-spacing:-.05em;color:{fg};white-space:nowrap">{esc(w)}</div></div>')
        cards.append(s.at(c["at"]))
    tl_ = s.at(b["line_at"]) if b.get("line_at") else cards[-1] + .25
    line = esc(b["line"])
    if b.get("key"): line = line.replace(esc(b["key"]), f'<span style="color:{C.BRAND}">{esc(b["key"])}</span>', 1)
    inner += (f'<div class="full" id="§L" style="opacity:0;background:{C.PAPER}">'
              f'<div style="position:absolute;left:0;top:0;width:34px;height:1920px;background:{C.BRAND}"></div>'
              f'<div class="abs mono" style="left:110px;top:560px;font-size:26px;letter-spacing:.3em;color:{C.N("#6D6A63")};text-transform:uppercase">{esc(b.get("kicker", ""))}</div>'
              f'<div id="§Lt" style="position:absolute;left:110px;right:80px;top:620px;font-family:IS;font-size:{b.get("lsize", 132)}px;line-height:1.02;letter-spacing:-.02em;color:{C.DARK}">{line}</div></div>')
    i = _scene(s, b, inner, None, over=True, enter=None)
    p = "#" + i
    for k, ta in enumerate(cards):
        nxt = cards[k + 1] if k + 1 < len(cards) else tl_
        dur = min(frames[min(k, len(frames) - 1)] / 30, max(.067, nxt - ta - .02))
        nf = max(2, round(dur * 30))
        js = f'tl.set("{p}k{k}",{{opacity:1}},{ta:.3f});tl.set("{p}k{k}",{{opacity:0}},{ta + nf / 30:.3f});'
        js += f'tl.fromTo("{p}r{k}",{{scaleY:0,transformOrigin:"50% 0"}},{{scaleY:1,duration:.1,ease:"steps(3)"}},{ta:.3f});'
        for j in range(nf):          # slam: x1.08 -> x1.02 -> 1, jitter 12 px then 2 px (seeded, per frame)
            sc = [1.08, 1.02][j] if j < 2 else 1
            amp = 12 if j < 2 else 2
            hx = ((k * 31 + j * 17) * 2654435761 % 1000) / 1000 - .5; hy = ((k * 13 + j * 29) * 2246822519 % 1000) / 1000 - .5
            js += f'tl.set("{p}w{k}",{{scale:{sc},x:{hx * 2 * amp:.1f},y:{hy * 2 * amp:.1f}}},{ta + j / 30:.3f});'
        s.T(js)
    s.T(f'tl.set("{p}L",{{opacity:1}},{tl_:.3f});tl.fromTo("{p}Lt",{{opacity:0,y:24}},{{opacity:1,y:0,duration:.3,ease:"power3.out"}},{tl_:.3f});'
        f'tl.fromTo("{p}Lt",{{scale:1}},{{scale:1.04,duration:{max(.3, t1 - tl_):.2f},ease:"none"}},{tl_:.3f});')
    s.txt(b["line"], tl_, t1)
    s.sfx(cards[0], "slam", -17)
    for ta in cards[1:]: s.sfx(ta, "tick", -23)
