#!/usr/bin/env python3
"""studio engine: one HyperFrames composition per reel (HTML + GSAP, 1080x1920).

One visual WORLD made from the brand kit, the face video living inside it (full frame / card / split / hidden, always
rounded), scenes built in code that land on the spoken words, captions that never cover the face, a readcheck gate,
synthesised SFX, and a mix to -14 LUFS.

usage (normally through `edit.py studio ...`):
  python3 studio/engine.py build  SPEC.json            -> <proj>/index.html (+ SPEC.events.json); exit 2 on a readcheck FAIL
  python3 studio/engine.py stills SPEC.json t1 t2 ...  -> stills/t*.jpg + stills/sheet.jpg (one draft render, no full render)
  python3 studio/engine.py render SPEC.json            -> SPEC.video.mp4 (picture only; renders the LAST build)
  python3 studio/engine.py mix    SPEC.json            -> voice + music + SFX -> spec "out" (final, -14 LUFS)
  python3 studio/engine.py all    SPEC.json
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "studio"

from studio.brand_world import C, font_css, rgba, worlds
from studio.brand_world import mix as cmix
from studio.common import ASSETS, asset, sync

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
DATA = Path(os.environ.get("FOUNDER_STUDIO_HOME", "~/.founder-story-editor")).expanduser()
HF_VERSION = "0.8.185"
ENV = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}
W, H = 1080, 1920
WORLD_NAMES = ("brand-ink", "brand-paper", "brand-red")


def hyperframes():
    """the HyperFrames CLI: $FOUNDER_HYPERFRAMES, then the plugin's own install, then a local development install"""
    for c in (os.environ.get("FOUNDER_HYPERFRAMES"), DATA / "engine" / "node_modules" / ".bin" / "hyperframes"):
        if c and Path(c).is_file():
            return Path(c)
    raise SystemExit("HyperFrames is not installed: run `python3 setup_renderer.py` (needs Node 22 or later), "
                     "or point FOUNDER_HYPERFRAMES at a hyperframes binary")


CSS = r"""
__FONTS__
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;overflow:hidden;background:__BG__}
#root{position:relative;width:1080px;height:1920px;overflow:hidden;font-family:"IT",system-ui,sans-serif;color:__INK__;background:__BG__}
.abs{position:absolute}
.full{position:absolute;left:0;top:0;width:1080px;height:1920px}
.blob{position:absolute;border-radius:50%;filter:blur(110px)}
.gridbg{position:absolute;inset:-200px;background-image:linear-gradient(__LINE__ 1.5px,transparent 1.5px),linear-gradient(90deg,__LINE__ 1.5px,transparent 1.5px);background-size:120px 120px}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse 80% 70% at 50% 45%,transparent 55%,rgba(0,0,0,__VIG__))}
.grain{position:absolute;inset:0;opacity:__GRAIN__;mix-blend-mode:overlay;background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='260' height='260'><filter id='n'><feTurbulence baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")}
#fw{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden;z-index:5;clip-path:inset(0px round 0px)}
#fw video{position:absolute;left:0;top:0;width:1080px;height:1920px;transform-origin:0 0;filter:__GRADE__}
#fwring{position:absolute;inset:0;border-radius:inherit;pointer-events:none;z-index:6}
.scene{position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:3;opacity:0}
.over{z-index:8}
.ttl{position:absolute;left:0;right:0;text-align:center;font-family:"IS";font-weight:__HW__;font-size:118px;line-height:.95;letter-spacing:-.02em}
.heavy{font-family:"IT";font-weight:900;font-style:italic;letter-spacing:-.045em}
.kick{font-family:"JB";font-size:24px;letter-spacing:.28em;text-transform:uppercase;color:__MUTE__}
.glass{background:linear-gradient(180deg,rgba(255,255,255,.11),rgba(255,255,255,.035));border:1.5px solid rgba(255,255,255,.16);
 box-shadow:0 40px 90px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.22);border-radius:34px}
.light{background:#fff;border:1.5px solid rgba(0,0,0,.06);box-shadow:0 40px 80px rgba(0,0,0,.16),0 2px 6px rgba(0,0,0,.05);border-radius:34px;color:__DARK__}
.pill{position:absolute;display:inline-flex;align-items:center;gap:16px;padding:20px 30px;border-radius:999px;font-weight:800;font-size:44px;white-space:nowrap}
.pill.g{background:__PANEL62__;border:1.5px solid rgba(255,255,255,.22);color:#fff;box-shadow:0 18px 40px rgba(0,0,0,.35);backdrop-filter:blur(10px)}
.pill.w{background:#fff;color:__DARK__;box-shadow:0 18px 40px rgba(0,0,0,.28)}
.tick{width:46px;height:46px;border-radius:50%;background:__ACC__;display:inline-flex;align-items:center;justify-content:center}
.chip{display:inline-flex;align-items:center;gap:12px;padding:12px 22px;border-radius:999px;font-weight:700;font-size:30px}
.win{position:absolute;border-radius:28px;overflow:hidden}
.wbar{height:64px;display:flex;align-items:center;gap:12px;padding:0 24px}
.wbar i{width:16px;height:16px;border-radius:50%;display:block}
.wbar b{flex:1;text-align:center;font-family:"JB";font-weight:400;font-size:22px;margin-right:70px;opacity:.75}
.mono{font-family:"JB"}
.cur{position:absolute;width:40px;height:54px;z-index:30;filter:drop-shadow(0 6px 8px rgba(0,0,0,.45));opacity:0}
.ring{position:absolute;width:70px;height:70px;border-radius:50%;border:4px solid __ACC__;opacity:0;z-index:29}
.cap{position:absolute;left:60px;right:60px;text-align:center;z-index:20;opacity:0}
.capF{font-weight:850;font-size:76px;line-height:1.02;letter-spacing:-.03em;color:#fff;text-shadow:0 4px 18px rgba(0,0,0,.55),0 2px 3px rgba(0,0,0,.5)}
.capF .k{display:inline-block;background:__CAPACC__;color:__ONCAP__;padding:0 16px 4px;border-radius:14px;text-shadow:none;transform:rotate(-1.5deg)}
.capF .d{opacity:.55}
.capG span.box{display:inline-block;padding:10px 22px;border-radius:14px;background:__PANEL72__;color:#fff;font-weight:700;font-size:40px;letter-spacing:-.01em}
.capG .k{color:__CAPACC__}
.cap2{left:140px;right:auto;width:800px;white-space:nowrap}
.cap2 .w{display:inline-block;transform-origin:50% 72%;margin:0 .07em}
.capP .box{display:inline-block;padding:12px 26px 15px;border-radius:20px;background:__PANEL74__;border:1.5px solid rgba(255,255,255,.14);
 box-shadow:0 14px 34px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,255,255,.10);backdrop-filter:blur(12px);color:#fff;font-weight:800;font-size:1em;letter-spacing:-.015em;line-height:1.2}
.capP .w{opacity:.46}.capP .k{color:__CAPACC__}
.capK{font-weight:900;line-height:1.05;letter-spacing:-.035em;color:#fff;text-shadow:0 6px 24px rgba(0,0,0,.62),0 2px 4px rgba(0,0,0,.55)}
.capK .w{opacity:.5}
.capK::before,.capS::before{content:"";position:absolute;left:50%;top:50%;width:var(--sw,640px);height:150%;transform:translate(-50%,-50%);z-index:-1;
 background:radial-gradient(closest-side,rgba(0,0,0,.55),rgba(0,0,0,.28) 60%,transparent);filter:blur(6px)}
.capS{font-weight:700;line-height:1.12;letter-spacing:-.02em;color:#fff;text-shadow:0 4px 26px rgba(0,0,0,.85),0 2px 4px rgba(0,0,0,.7)}
.capS .w{opacity:.58}.capS .k{font-family:"IS";font-weight:__HW__;color:__CAPACC__;font-size:1.18em;letter-spacing:-.01em;line-height:.9}
.capB{font-weight:900;text-transform:uppercase;line-height:1;letter-spacing:.05em;color:#fff;}
.capB .w{opacity:.55}.capB .k{color:__CAPACC__}
.capB .w,.capO .w{position:relative;z-index:0}
.capB .w::before,.capO .w::before{content:attr(data-t);position:absolute;left:0;top:0;z-index:-1;color:#000;-webkit-text-stroke:var(--ol,14px) #000;filter:drop-shadow(0 8px 14px rgba(0,0,0,.4))}
.capO{--ol:18px}
.capH .box{display:inline-block;padding:12px 28px 15px;border-radius:18px;background:#fff;box-shadow:0 12px 30px rgba(0,0,0,.28);font-weight:800;line-height:1.2;letter-spacing:-.015em}
.capH .w{color:#a3a3a3}.capH .k{background:__CAPACC__;color:__ONCAP__;border-radius:9px;padding:0 .16em}
.capO{font-weight:900;text-transform:uppercase;line-height:1;letter-spacing:.07em;color:__CAPACC__;}
.capC{font-weight:800;line-height:1;letter-spacing:-.025em;color:#fff;text-shadow:0 4px 16px rgba(0,0,0,.6),0 1px 2px rgba(0,0,0,.6)}
.capC .in{display:inline-block;transform:scaleX(.9)}.capC .w{opacity:.5}.capC .k{color:__CAPACC__}
.capT{color:#fff;text-shadow:0 6px 24px rgba(0,0,0,.6),0 2px 4px rgba(0,0,0,.5);white-space:normal!important}
.capT .sm{display:block;font-weight:650;font-size:.4em;letter-spacing:-.01em;line-height:1.15;margin-bottom:.04em}
.capT .big{display:block;font-weight:900;text-transform:uppercase;letter-spacing:-.01em;line-height:.92;white-space:nowrap}.capT .k{color:__CAPACC__}
.capU{font-weight:600;line-height:1.15;letter-spacing:-.01em;color:#fff;text-shadow:0 2px 10px rgba(0,0,0,.75),0 1px 2px rgba(0,0,0,.7)}
.capU .k{color:__CAPACC__}
.capY{font-family:"IS";font-style:italic;font-weight:500;line-height:1.15;letter-spacing:-.005em;color:#fff;text-shadow:0 3px 18px rgba(0,0,0,.75)}
.capY .k{color:__CAPACC__}
.wash{position:absolute;inset:-20%;z-index:12;opacity:0;mix-blend-mode:screen;
 background:linear-gradient(115deg,transparent 20%,__WASH1__ 45%,__WASH2__ 60%,transparent 80%)}
.flash{position:absolute;inset:0;background:#fff;z-index:13;opacity:0}
"""

# light worlds: scenes are drawn for a dark world, so light text that sits straight on the paper would vanish.
# LIGHT_CSS turns translucent glass into ink cards; LIGHT_JS (runs once on load, before any frame is captured) walks every
# element with its own text: light text with no solid background behind it -> world ink; faint white chips -> faint dark chips.
# Text inside dark cards, logos, the face and the captions is left alone.
LIGHT_CSS = """
.glass{background:linear-gradient(180deg,__CARD1__,__CARD2__)!important;border:1.5px solid rgba(0,0,0,.25)!important;box-shadow:0 30px 70px rgba(0,0,0,.22)!important}
.vig{display:none}
"""
LIGHT_JS = r"""
(function(){const INK="__INK__",PAPER="__PAPER__";
 const rgba=c=>{const m=(c||"").match(/rgba?\(([^)]+)\)/);if(!m)return null;const v=m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);return [v[0],v[1],v[2],v.length>3?v[3]:1]};
 const lum=v=>(.2126*v[0]+.7152*v[1]+.0722*v[2])/255;
 function bgOf(el){const cs=getComputedStyle(el);const b=rgba(cs.backgroundColor);
   if(b&&b[3]>.35)return b;const g=cs.backgroundImage||"";if(g.includes("gradient")){const all=[...g.matchAll(/rgba?\([^)]+\)/g)].map(x=>rgba(x[0]));
     if(all.length){const a=all.reduce((s,v)=>s+v[3],0)/all.length;if(a>.35){const L=all.reduce((s,v)=>s+lum(v),0)/all.length;return [L*255,L*255,L*255,a]}}}
   if(el.tagName==="IMG"||el.tagName==="VIDEO"||el.tagName==="CANVAS"||el.tagName==="svg")return [0,0,0,1];return null}
 const root=document.getElementById("root");
 root.querySelectorAll("*").forEach(el=>{ if(el.closest(".cap,#fw,#world,.vig,.grain"))return;
   const cs=getComputedStyle(el); const b=rgba(cs.backgroundColor);
   if(b&&b[3]>0&&b[3]<=.35&&lum(b)>.8){el.style.backgroundColor="rgba(20,20,22,"+Math.min(.09,b[3]).toFixed(2)+")";
     const bc=rgba(cs.borderTopColor);if(bc&&lum(bc)>.8&&bc[3]<.6)el.style.borderColor="rgba(20,20,22,.16)";}
   const own=[...el.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());if(!own)return;
   const c=rgba(cs.color);if(!c)return;
   const dark=lum(c)<.35; if(!dark&&lum(c)<.72)return;
   let a=el,bg=null;while(a&&a!==root){bg=bgOf(a);if(bg)break;a=a.parentElement}
   const anc=bg&&a&&a.tagName!=="IMG"&&a.tagName!=="VIDEO"&&a.tagName!=="CANVAS"&&a.tagName!=="svg";
   if(dark){ if(anc&&lum(bg)<.35&&!el.style.color){el.style.color=PAPER} return; }
   if(!bg){ const sc=el.closest(".scene"); const r=el.getBoundingClientRect();
     if(sc&&r.width>0){ const pts=[[.5,.5],[.2,.5],[.8,.5]];
       for(const [fx,fy] of pts){ const under=document.elementsFromPoint(r.left+r.width*fx,r.top+r.height*fy)
           .filter(u=>u!==el&&!el.contains(u)&&!u.contains(el)&&sc.contains(u));
         for(const u of under){const b2=bgOf(u);if(b2){bg=b2;break}}
         if(bg)break; } } }
   if(!bg||lum(bg)>.6){el.style.color=c[3]<.9?"rgba(18,18,18,"+Math.max(.45,c[3]).toFixed(2)+")":INK;el.style.textShadow="none"}
 });})();
"""


def esc(s): return html.escape(str(s), quote=True)


# ───────────────────────── brand + project dir ─────────────────────────
def load_brand(spec, sp):
    """spec "brand": a folder written by `studio prep` (brand.json + heading.ttf / heading-italic.ttf / body.ttf / logo.png),
    a saved kit id, or a .brand.zip. Returns (profile, {asset name: bytes})."""
    ref = str(spec.get("brand", "purely-personal"))
    p = Path(ref) if os.path.isabs(ref) else (Path(sp).parent / ref)
    if p.is_dir() and (p / "brand.json").is_file():
        prof = json.loads((p / "brand.json").read_text())
        files = {n: (p / n).read_bytes() for n in ("heading.ttf", "heading-italic.ttf", "body.ttf", "logo.png") if (p / n).is_file()}
        return prof, files
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    from lib import founder_brand as fb
    return fb.unpack(fb.resolve(str(p) if p.is_file() else ref))


def project_dir(spec, sp):
    """one project dir per reel (never shared): spec "proj", else <spec dir>/<spec name>.proj"""
    sp = Path(sp)
    d = Path(spec["proj"]) if spec.get("proj") else sp.parent / (sp.stem + ".proj")
    d = d if d.is_absolute() else (sp.parent / d)
    return d.resolve()


def prepare_proj(proj, profile, files):
    (proj / "compositions").mkdir(parents=True, exist_ok=True)
    (proj / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    hj = proj / "hyperframes.json"
    if not hj.exists():
        hj.write_text(json.dumps({"paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
                                  "media": {"autoProxy": True}}, indent=1))
    sync(ASSETS / "gsap.min.js", proj / "assets" / "gsap.min.js")
    for f in (ASSETS / "fonts").iterdir():
        if f.suffix in (".ttf", ".woff2"):
            sync(f, proj / "assets" / "fonts" / f.name)
    names = {}
    for role, key in (("heading", "heading.ttf"), ("italic", "heading-italic.ttf"), ("body", "body.ttf")):
        data = files.get(key) or files.get("heading.ttf") or files.get("body.ttf")
        if data:
            out = proj / "assets" / "fonts" / f"brand-{role}.ttf"
            if not out.exists() or out.read_bytes() != data:
                out.write_bytes(data)
            names[role] = out.name
    if files.get("logo.png"):
        (proj / "assets" / "brand").mkdir(exist_ok=True)
        lp = proj / "assets" / "brand" / "logo.png"
        if not lp.exists() or lp.read_bytes() != files["logo.png"]:
            lp.write_bytes(files["logo.png"])
        (proj / "assets" / "brand" / ".no-logo").unlink(missing_ok=True)
    return names


# ───────────────────────── the reel ─────────────────────────
class Reel:
    def __init__(s, spec, spec_path):
        s.spec, s.sp = spec, Path(spec_path).resolve()
        s.proj = project_dir(spec, s.sp)
        os.environ["STUDIO_PROJ"] = str(s.proj)
        s.profile, s.files = load_brand(spec, s.sp)
        ws = worlds(s.profile)
        from . import styles as _styles
        _styles.apply(spec)     # edit_style fills world / caption_style / auto_angles the spec leaves out
        name = spec.get("world", "brand-ink")
        if name not in ws:
            raise SystemExit(f"world must be one of {', '.join(ws)}; got {name!r}")
        s.wname, s.w = name, ws[name]
        C.set(s.w)
        if s.w["light"]:   # light world: karaoke / serif captions (white + dark glow) go muddy on paper -> the dark pill reads everywhere
            sw = s.LIGHT_SWAP
            if spec.get("caption_style") in sw: spec["caption_style"] = sw[spec["caption_style"]]
            for c in spec.get("captions") or []:
                if isinstance(c, list):
                    for i, v in enumerate(c):
                        if isinstance(v, str) and v in sw: c[i] = sw[v]
        s.body, s.js, s.ev, s.texts = [], [], [], []   # html chunks, js lines, sound events, readcheck texts
        s.geo = []   # (t, (l, t, w, h, x, y, scale) | None): where the face is on screen, for caption placement
        s.n = 0
        s.cap_moves = []
        s.layout = []   # (beat, problem): media cropped hard or magnified, checked by layoutcheck
        s.words = json.load(open(s.rel(spec["words"])))["words"]

    def rel(s, p): return p if os.path.isabs(p) else str((s.sp.parent / p).resolve())
    def id(s, p="e"): s.n += 1; return f"{p}{s.n}"

    def at(s, w, k=1, off=0.0):
        """time of the k-th occurrence of a spoken word (case/punct-insensitive) + off; numbers pass through.
        "word", "word#2" (2nd time it is said), "word+0.2", "word#2-0.1"."""
        if isinstance(w, (int, float)): return float(w)
        m = re.match(r"^(.+?)(?:#(\d+))?([+-][0-9.]+)?$", str(w)); key, k2, o = m.group(1), m.group(2), m.group(3)
        k = int(k2) if k2 else k; off = float(o) if o else off
        n = 0
        norm = lambda x: re.sub(r"[^\w.']", "", x.lower()).strip(".")
        for x in s.words:
            if norm(x["word"]) == norm(key):
                n += 1
                if n == k: return round(x["start"] + off, 3)
        raise SystemExit(f"word not found in the transcript: {w!r}")

    def T(s, js): s.js.append(js)
    def sfx(s, t, kind, gain=-18): s.ev.append({"t": round(t, 3), "s": kind, "db": gain})

    # ───── shared motion helpers ─────
    def enter(s, sel, t, kind="blurzoom", d=.45):
        t = max(0, t)
        if kind == "blurzoom":
            s.T(f'tl.fromTo("{sel}",{{opacity:0,scale:1.12,filter:"blur(22px)"}},{{opacity:1,scale:1,filter:"blur(0px)",duration:{d},ease:"power3.out"}},{t:.3f});')
        elif kind == "rise":
            s.T(f'tl.fromTo("{sel}",{{opacity:0,y:60,filter:"blur(10px)"}},{{opacity:1,y:0,filter:"blur(0px)",duration:{d},ease:"power3.out"}},{t:.3f});')
        elif kind == "pop":
            s.T(f'tl.fromTo("{sel}",{{opacity:0,scale:.6}},{{opacity:1,scale:1,duration:{d},ease:"back.out(2.2)"}},{t:.3f});')
        elif kind == "tilt":
            s.T(f'tl.fromTo("{sel}",{{opacity:0,y:120,rotateX:24,scale:.92,transformPerspective:1400,filter:"blur(8px)"}},{{opacity:1,y:0,rotateX:0,scale:1,filter:"blur(0px)",duration:{d + .15},ease:"power3.out"}},{t:.3f});')

    def leave(s, sel, t, d=.28):
        s.T(f'tl.to("{sel}",{{opacity:0,scale:.94,filter:"blur(14px)",duration:{d},ease:"power2.in"}},{max(0, t - d):.3f});')

    def push(s, sel, t0, t1, a=1.0, b=1.07):
        s.T(f'tl.fromTo("{sel}",{{scale:{a}}},{{scale:{b},duration:{max(.05, t1 - t0):.3f},ease:"none"}},{t0:.3f});')

    def scene(s, t0, t1, inner, over=False, enter="blurzoom"):
        i = s.id("sc")
        s.body.append(f'<div class="scene{" over" if over else ""}" id="{i}"><div class="full" id="{i}c" style="top:{-getattr(s, "_lift", 0)}px">{inner}</div></div>')
        if s.w["light"]:   # light world: a hard 1-frame cut-out of a dark panel blinks on paper -> short cross-fade out
            s.T(f'tl.set("#{i}",{{opacity:1}},{t0:.3f});tl.to("#{i}",{{opacity:0,duration:.22,ease:"power1.in"}},{t1:.3f});')
        else:
            s.T(f'tl.set("#{i}",{{opacity:1}},{t0:.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});')
        if enter: s.enter(f"#{i}c", t0, enter, .42)
        s.push(f"#{i}c", t0 + .42, t1, 1.0, 1.045)
        return i

    def cursor(s, x0, y0, x1, y1, t, click=True):
        c, r = s.id("cu"), s.id("rg")
        svg = (f'<svg class="cur" id="{c}" viewBox="0 0 17 23" style="left:{x0}px;top:{y0}px"><path d="M1 1 L1 18 L5.5 14 L8.5 21 L11 20 L8 13 L14 13 Z" '
               f'fill="#fff" stroke="#111" stroke-width="1.3" stroke-linejoin="round"/></svg><div class="ring" id="{r}"></div>')
        s.T(f'tl.to("#{c}",{{opacity:1,duration:.15}},{max(0, t - .55):.3f});tl.to("#{c}",{{left:{x1},top:{y1},duration:.45,ease:"power3.inOut"}},{max(0, t - .5):.3f});')
        if click:
            s.T(f'tl.to("#{c}",{{scale:.8,duration:.07,yoyo:true,repeat:1}},{t:.3f});'
                f'tl.fromTo("#{r}",{{left:{x1 - 22},top:{y1 - 22},opacity:.95,scale:.3}},{{opacity:0,scale:1.5,duration:.5,ease:"power2.out",immediateRender:false}},{t:.3f});')
            s.sfx(t, "click", -20)
        return svg

    # ───── face (one video, modes: full / cut / card / split / hide / wash / angle) ─────
    def face_mode(s, t, mode, d=.5, punch=None):
        if mode == "hide":
            s.geo.append((t, None)); s._cur = None
            # clamp at 0: a negative position makes GSAP shift every earlier child later
            s.T(f'tl.to("#fw",{{opacity:0,duration:.2}},{max(0, t - .1):.3f});'); s._hidden = True; return
        if getattr(s, "_hidden", False) and mode != "full":   # coming back from hidden: place, then fade + rise in
            s._hidden = False
            s.face_mode(t, mode, .01)
            s.T(f'tl.fromTo("#fw",{{opacity:0,y:40}},{{opacity:1,y:0,duration:.35,ease:"power3.out",immediateRender:false}},{t:.3f});')
            return
        s._hidden = False
        if mode == "full":
            m = dict(l=0, t=0, w=1080, h=1920, r=0); m["s"], m["x"], m["y"] = s.full_geo(punch or 1.0); s._cur = None
        else:   # card: dict(box=[l,t,w,h], s, eye, r); the video always COVERS the card
            l, tp, w, h = mode["box"]; sc = max(mode.get("s", .78), w / 1080 + .005, h / 1920 + .005)
            x = min(0, max(w - 1080 * sc, w / 2 - 550 * sc)); y = min(0, max(h - 1920 * sc, (mode.get("eye") or h * .42) - 800 * sc))
            m = dict(l=l, t=tp, w=w, h=h, r=max(28, mode.get("r") or 44), s=sc, x=x, y=y)   # rounded corners always, no gaps
            s._cur = dict(l=l, t=tp, w=w, h=h, base=sc, eye=(mode.get("eye") or h * .42), cover=max(w / 1080 + .005, h / 1920 + .005), at=t, d=d)
        s.geo.append((t, (m["l"], m["t"], m["w"], m["h"], m["x"], m["y"], m["s"])))
        if d <= .02:
            s.T(f'tl.set("#fw",{{opacity:1,left:{m["l"]},top:{m["t"]},width:{m["w"]},height:{m["h"]},borderRadius:{m["r"]},clipPath:"inset(0px round {m["r"]}px)"}},{max(0, t):.3f});'
                f'tl.set("#fv",{{x:{m["x"]:.1f},y:{m["y"]:.1f},scale:{m["s"]:.3f}}},{max(0, t):.3f});')
        else:
            s.T(f'tl.set("#fw",{{opacity:1}},{max(0, t - .01):.3f});'
                f'tl.to("#fw",{{left:{m["l"]},top:{m["t"]},width:{m["w"]},height:{m["h"]},borderRadius:{m["r"]},clipPath:"inset(0px round {m["r"]}px)",duration:{d},ease:"power3.inOut"}},{t:.3f});'
                f'tl.to("#fv",{{x:{m["x"]:.1f},y:{m["y"]:.1f},scale:{m["s"]:.3f},duration:{d},ease:"power3.inOut"}},{t:.3f});')
        ring = "0 0 0 2px rgba(255,255,255,.22),0 40px 90px rgba(0,0,0,.55)" if mode != "full" else "none"
        s.T(f'tl.set("#fwring",{{boxShadow:"{ring}"}},{t:.3f});')
        if d > .2 and mode != "full":
            kind = mode.get("sfx", "swoosh") if isinstance(mode, dict) else "swoosh"   # face_track entry "sfx": kind or "none"
            if kind != "none": s.sfx(t, kind, -22)

    def full_geo(s, punch=1.0):
        """full-frame face: face_full_scale (1.22) x punch, capped so a low-resolution face is never magnified past 1.5x
        its native size (spec face_native_w); the frame edges never show"""
        sc = min(s.spec.get("face_full_scale", 1.22) * punch, s.spec.get("face_native_w", 4000) * 1.5 / 1080)
        x = min(0, max(1080 - 1080 * sc, 550 - 550 * sc)); y = min(0, max(1920 - 1920 * sc, 760 - 800 * sc))
        return sc, x, y

    def face_cut(s, t, punch):
        """hard cut on the full-frame face with a new punch (no animation)"""
        sc, fx, fy = s.full_geo(punch); s._hidden = False; s._cur = None; s.geo.append((t, (0, 0, 1080, 1920, fx, fy, sc)))
        s.T(f'tl.set("#fw",{{y:0,left:0,top:0,width:1080,height:1920,borderRadius:0,clipPath:"inset(0px round 0px)",opacity:1}},{t:.3f});'
            f'tl.set("#fv",{{x:{fx:.1f},y:{fy:.1f},scale:{sc:.3f}}},{t:.3f});tl.set("#fwring",{{boxShadow:"none"}},{t:.3f});')

    # ───── two framings of one take: hard cuts wide <-> close inside a held card / split ─────
    def angle_scales(s):
        c = getattr(s, "_cur", None)
        if not c: return None
        cap = s.spec.get("face_native_w", 4000) * 1.5 / 1080
        close = min(cap, c["base"] * s.spec.get("angle_zoom", 1.25))
        wide = max(c["cover"], min(c["base"], close / s.spec.get("angle_zoom", 1.25)))
        return (wide, close) if close / wide >= 1.12 else None

    def angle_geo(s, of):
        c = s._cur; sc = s.angle_scales()[0 if of == "wide" else 1]; w, h = c["w"], c["h"]
        x = min(0, max(w - 1080 * sc, w / 2 - 550 * sc)); y = min(0, max(h - 1920 * sc, c["eye"] - 800 * sc))
        return (c["l"], c["t"], w, h, x, y, sc)

    def angle_room(s, of):
        """a caption still fits under the chin inside the card, or under the card, in this framing"""
        l, tp, w, h, x, yv, sc = s.angle_geo(of); f_bot = tp + yv + s.face_rows()[1] * sc; hc = getattr(s, "_hcap", 118)
        return f_bot + 24 + hc <= min(tp + h - 18, 1770) or tp + h + 44 + hc <= 1770

    def snap_word(s, t):
        """never cut inside a word: a time inside a word moves to that word's start"""
        for k, w in enumerate(s.words):
            if w["start"] - .02 < t < w["end"]:
                prev = s.words[k - 1]["end"] if k else 0
                return round(max(prev, w["start"] - .03), 3)
        return round(t, 3)

    def angle(s, t, of):
        if of not in ("wide", "close"): raise SystemExit(f"angle 'of' must be wide|close, got {of!r}")
        if not s.angle_scales():
            print(f"angle @{t:.2f}s skipped: no held card/split, or no zoom room under the native cap"); return False
        c = s._cur
        if not s.angle_room(of):
            print(f"angle @{t:.2f}s skipped: the {of} framing leaves no caption room under the chin or under the card"); return False
        if t < c["at"] + c["d"] + .05: print(f"angle @{t:.2f}s WARNING: inside the card move ({c['at']:.2f}+{c['d']}s), the tween wins")
        g = s.angle_geo(of); s.geo.append((t, g))
        s.T(f'tl.set("#fv",{{x:{g[4]:.1f},y:{g[5]:.1f},scale:{g[6]:.3f}}},{max(0, t):.3f});')   # hard cut: no tween, no sfx
        return True

    def sentence_starts(s):
        out = []
        for k in range(1, len(s.words)):
            p, w = s.words[k - 1], s.words[k]; e = p["word"].strip()[-1:]
            st = 2 if e in '.?!:"' else 1 if (e == "," or w["start"] - p["end"] >= .3) else 0
            if st: out.append((round(max(p["end"], w["start"] - .03), 3), st))
        return out

    def auto_angles(s, held):
        """held: [(t0, t1, cur)] card/split stretches. Inside each held > min_hold s: close / wide / close ... on sentence
        starts, one cut per ~3-4 s, never in the first 2.5 s or the last 1.5 s."""
        o = s.spec.get("auto_angles"); o = o if isinstance(o, dict) else {}
        mh, gap, mx = o.get("min_hold", 5.0), o.get("every", 3.2), o.get("max_gap", 4.6)
        starts = s.sentence_starts(); n = 0
        for t0, t1, cur in held:
            if t1 - t0 <= mh: continue
            s._cur = cur
            if not s.angle_scales(): print(f"auto_angles {t0:.2f}-{t1:.2f}s: no zoom room under the native cap, skipped"); continue
            if not s.angle_room("close"):
                print(f"auto_angles {t0:.2f}-{t1:.2f}s: close framing leaves no caption room, skipped"); continue
            last, of = t0, "close"; a = cur["at"] + cur["d"] + .3
            while True:
                lo, hi = max(a, last + gap), min(last + mx, t1 - 1.5)
                win = [c for c in starts if lo <= c[0] <= hi]
                pick = max(win, key=lambda c: (c[1], -c[0])) if win else next((c for c in starts if c[0] > hi and c[0] <= t1 - 1.5), None)
                if not pick: break
                s.angle(pick[0], of); n += 1; last = pick[0]; of = "wide" if of == "close" else "close"
        s._cur = None
        if n: print(f"auto_angles: {n} wide/close cuts")
        return n

    def wash(s, t):
        """light-leak sweep in the accent, with a whoosh (a section change)"""
        i = s.id("wa"); s.body.append(f'<div class="wash" id="{i}"></div>')
        s.T(f'tl.fromTo("#{i}",{{opacity:0,x:-700}},{{opacity:1,x:0,duration:.25,ease:"power2.out"}},{max(0, t - .2):.3f});'
            f'tl.to("#{i}",{{opacity:0,x:700,duration:.35,ease:"power2.in"}},{t + .05:.3f});')
        s.sfx(max(0, t - .2), "whoosh", -20)

    # ───────────────────────── core scenes ─────────────────────────
    def sc_logo(s, b):
        """logo slam: big logo on the world (or a bleed colour), blur-in, glow; optional wordmark + chips.
        keys: t0, t1, logo ("logo:brand" or an image path), at, y (560), size (340), radius, bleed, glow, word, word_at,
        wsize (128), wcolor, chips [{text, at, bg?, fg?}]"""
        t0, t1 = b["t0"], b["t1"]; tl_ = s.at(b.get("at", t0))
        bg = f'<div class="full" style="background:{b["bleed"]}"></div>' if b.get("bleed") else ""
        glow = b.get("glow", s.w["acc"]); src = asset(s, b["logo"], not s.w["light"]); y = b.get("y", 560); sz = b.get("size", 340)
        inner = (bg + f'<div class="abs" style="left:290px;top:{y}px;width:500px;height:500px;border-radius:50%;background:{glow};opacity:.42;filter:blur(120px)" id="LG"></div>'
                 f'<img class="abs" id="LI" src="{src}" style="left:{540 - sz / 2}px;top:{y + 250 - sz / 2}px;width:{sz}px;height:{sz}px;object-fit:contain;border-radius:{b.get("radius", 0)}px">')
        if b.get("word"):
            inner += f'<div class="abs heavy" id="LW" style="left:0;right:0;top:{y + 560}px;text-align:center;font-size:{b.get("wsize", 128)}px;color:{b.get("wcolor", s.w["ink"])}">{esc(b["word"])}</div>'
        for k, c in enumerate(b.get("chips", [])):
            inner += (f'<div class="chip abs" id="LC{k}" style="left:0;right:0;margin:auto;width:max-content;top:{y + 740 + k * 86}px;'
                      f'background:{c.get("bg", "rgba(255,255,255,.1)")};color:{c.get("fg", s.w["ink"])};border:1.5px solid rgba(255,255,255,.18)">{esc(c["text"])}</div>')
        sid = s.scene(t0, t1, inner, enter=None)
        p = f"#{sid}"
        for x in re.findall(r'id="(L[A-Z0-9]+)"', inner):
            s.body[-1] = s.body[-1].replace(f'id="{x}"', f'id="{sid}{x}"')
        s.T(f'tl.fromTo("{p}LI",{{opacity:0,scale:1.35,filter:"blur(26px)"}},{{opacity:1,scale:1,filter:"blur(0px)",duration:.38,ease:"power3.out"}},{max(0, tl_ - .08):.3f});'
            f'tl.fromTo("{p}LG",{{opacity:0,scale:.6}},{{opacity:.42,scale:1,duration:.6,ease:"power2.out"}},{max(0, tl_ - .08):.3f});')
        if b.get("word"):
            tw = s.at(b.get("word_at", tl_ + .25)); s.enter(f"{p}LW", tw, "rise", .4); s.txt(b["word"], tw, t1)
        for k, c in enumerate(b.get("chips", [])): s.enter(f"{p}LC{k}", s.at(c["at"]), "pop", .35); s.sfx(s.at(c["at"]), "pop", -22); s.txt(c["text"], s.at(c["at"]), t1)
        s.T(f'tl.to("{p}LI",{{scale:1.06,duration:{max(.05, t1 - tl_):.2f},ease:"none"}},{tl_ + .3:.3f});')
        s.sfx(max(0, tl_ - .05), "slam", -16)

    def sc_pills(s, b):
        """over the face: glass (look "g") or white ("w") pills that land one per word, optional tick.
        keys: t0, t1, pills [{text, at, x, y, size (46)}], look, tick"""
        t0, t1 = b["t0"], b["t1"]; inner = ""; ids = []
        for k, p in enumerate(b["pills"]):
            i = s.id("pl"); ids.append((i, p))
            tick = ('<span class="tick"><svg width="26" height="26" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7" stroke="#fff" stroke-width="3.4" '
                    'fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></span>') if b.get("tick") else ""
            inner += f'<div class="pill {b.get("look", "g")}" id="{i}" style="left:{p["x"]}px;top:{p["y"]}px;font-size:{p.get("size", 46)}px">{tick}{esc(p["text"])}</div>'
        s.scene(t0, t1, inner, over=True, enter=None)
        for i, p in ids:
            ta = s.at(p["at"]); s.txt(p["text"], ta, t1)
            s.T(f'tl.fromTo("#{i}",{{opacity:0,x:-40,scale:.85,filter:"blur(8px)"}},{{opacity:1,x:0,scale:1,filter:"blur(0px)",duration:.38,ease:"back.out(1.8)"}},{max(0, ta - .05):.3f});')
            s.sfx(max(0, ta - .03), "pop", -21)

    def sc_result(s, b):
        """result reveal: a glowing player with a real video, optional kicker and a credit chip.
        keys: t0, t1, title, video, from (0), kicker, credit, credit_y (1350)"""
        t0, t1 = b["t0"], b["t1"]; vid = s.id("rv"); src = asset(s, b["video"], sub="m")
        inner = (f'<div class="abs" style="left:0;right:0;top:330px;text-align:center"><div class="kick">{esc(b.get("kicker", ""))}</div></div>'
                 f'<div class="ttl" id="XT" style="top:380px">{esc(b["title"])}</div>'
                 f'<div class="abs" style="left:160px;top:700px;width:760px;height:560px;border-radius:50%;background:{s.w["acc"]};opacity:.28;filter:blur(120px)"></div>'
                 f'<div class="win glass" id="XW" style="left:60px;top:640px;width:960px;height:668px;padding:0">'
                 f'<video id="{vid}" class="clip" src="{src}" muted playsinline data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-media-start="{b.get("from", 0)}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover"></video></div>')
        if b.get("credit"):
            inner += (f'<div class="chip abs" style="left:0;right:0;margin:auto;width:max-content;top:{b.get("credit_y", 1350)}px;background:rgba(255,255,255,.1);'
                      f'border:1.5px solid rgba(255,255,255,.2);color:{s.w["mute"]};font-size:26px">{esc(b["credit"])}</div>')
        sid = s.scene(t0, t1, inner)
        for x in ["XT", "XW"]: s.body[-1] = s.body[-1].replace(f'id="{x}"', f'id="{sid}{x}"')
        s.enter(f"#{sid}XT", t0 + .05, "rise"); s.enter(f"#{sid}XW", t0 + .1, "tilt"); s.txt(b["title"], t0, t1)
        s.sfx(t0 + .1, "riser", -20)

    def sc_chart(s, b):
        """bars grow and numbers count on their words. keys: t0, t1, title, kicker, bars [{label, value, at, accent?, fmt ("${n}")}]"""
        t0, t1 = b["t0"], b["t1"]; i = s.id("ch"); mx = max(x["value"] for x in b["bars"]); acc = s.w["acc"]
        rows = ""
        for k, x in enumerate(b["bars"]):
            col = acc if x.get("accent") else "rgba(255,255,255,.28)"
            rows += (f'<div class="abs" style="left:80px;top:{k * 170}px;width:920px;height:150px">'
                     f'<div style="font-size:38px;font-weight:700;color:{s.w["mute"]}">{esc(x["label"])}</div>'
                     f'<div class="abs" id="{i}b{k}" style="left:0;top:58px;height:74px;width:{max(90, 620 * x["value"] / mx):.0f}px;border-radius:18px;background:{col};transform-origin:0 50%"></div>'
                     f'<div class="abs heavy" id="{i}n{k}" style="left:{max(90, 620 * x["value"] / mx) + 24:.0f}px;top:52px;font-size:70px;white-space:nowrap;color:{acc if x.get("accent") else s.w["ink"]}">0</div></div>')
        inner = (f'<div class="abs" style="left:0;right:0;top:330px;text-align:center"><div class="kick">{esc(b.get("kicker", ""))}</div></div>'
                 f'<div class="ttl" id="{i}t" style="top:380px">{esc(b["title"])}</div><div class="abs" style="left:0;top:680px;width:1080px">{rows}</div>')
        s.scene(t0, t1, inner); s.enter(f"#{i}t", t0 + .05, "rise"); s.txt(b["title"], t0, t1)
        for k, x in enumerate(b["bars"]):
            ta = s.at(x["at"]); fmt = json.dumps(x.get("fmt", "{n}"))
            s.T(f'tl.fromTo("#{i}b{k}",{{scaleX:0}},{{scaleX:1,duration:.7,ease:"power3.out",immediateRender:true}},{ta:.3f});')
            s.T("(function(){const o={n:0},el=document.querySelector('#%sn%d');tl.to(o,{n:%s,duration:.7,ease:'power3.out',"
                "onUpdate:()=>{el.textContent=%s.replace('{n}',Math.round(o.n).toLocaleString('en-US'))}},%.3f);})();" % (i, k, x["value"], fmt, ta))
            s.sfx(ta, "tick", -20); s.txt(x["label"], ta, t1)

    def sc_mark(s, b):
        """telestrator: marker circle / underline / arrow drawn over anything on its word.
        keys: at, t1 (at + 1.4), box [x, y, w, h], kind circle|underline|arrow, color (accent), width (10)"""
        i = s.id("mk"); ta = s.at(b["at"]); t1 = b.get("t1", ta + 1.4); x, y, w, h = b["box"]; col = b.get("color", s.w["acc"])
        kind = b.get("kind", "circle")
        if kind == "circle":
            d = (f"M{x + w * .1},{y + h * .05} C{x + w * .6},{y - h * .12} {x + w * 1.08},{y + h * .1} {x + w * 1.04},{y + h * .55} "
                 f"C{x + w},{y + h * 1.06} {x + w * .2},{y + h * 1.1} {x - w * .04},{y + h * .6} C{x - w * .1},{y + h * .2} {x + w * .25},{y - h * .04} {x + w * .55},{y - h * .02}")
        elif kind == "underline":
            d = f"M{x},{y + h} C{x + w * .3},{y + h - 8} {x + w * .7},{y + h + 10} {x + w},{y + h - 4}"
        else:   # arrow from (x,y) to (x+w, y+h)
            d = f"M{x},{y} Q{x + w * .6},{y - 40} {x + w},{y + h} M{x + w - 34},{y + h - 6} L{x + w},{y + h} L{x + w - 6},{y + h - 36}"
        s.body.append(f'<svg class="abs" id="{i}" style="left:0;top:0;z-index:9;opacity:0;overflow:visible" width="1080" height="1920"><path d="{d}" fill="none" stroke="{col}" stroke-width="{b.get("width", 10)}" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        s.T(f'tl.set("#{i}",{{opacity:1}},{ta:.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});')
        s.T("(function(){const p=document.querySelector('#%s path'),L=p.getTotalLength();p.style.strokeDasharray=L;"
            "tl.fromTo(p,{strokeDashoffset:L},{strokeDashoffset:0,duration:.45,ease:'power2.out',immediateRender:true},%.3f);})();" % (i, ta))
        s.sfx(ta, "swoosh", -24)

    # ───── readcheck: every text must stay up long enough to read (0.6 s to notice + 0.22 s per word) ─────
    def txt(s, text, on, off, words=None):
        s.texts.append((str(text), float(on), float(off), words or len(str(text).split())))

    def readcheck(s):
        bad = []
        for text, on, off, n in s.texts:
            need = .6 + .22 * n
            if off - on < need: bad.append(f"  {text!r}: on {off - on:.2f}s, needs {need:.2f}s (at {on:.2f})")
        print("readcheck:", "PASS" if not bad else "FAIL\n" + "\n".join(bad))
        return not bad

    # ───────────────────────── captions ─────────────────────────
    def face_rows(s):
        """the face (forehead..chin) as source rows of the face video: spec face_box or face.json next to the face clip"""
        if not hasattr(s, "_frows"):
            fb = s.spec.get("face_box")
            if not fb:
                fj = Path(s.rel(s.spec["face"])).parent / "face.json"
                fb = json.load(open(fj))["face_box"] if fj.exists() else "0.33,0.33,0.62,0.53"
            x0, y0, x1, y1 = [float(v) for v in str(fb).split(",")] if isinstance(fb, str) else fb
            s._frows = (y0 * 1920 - 60, y1 * 1920 + 105)   # + hair above, + chin below (source px)
        return s._frows

    def cap_y(s, t, y, h, text="", wpx=None):
        """HARD RULE: a caption never sits on the face. Below the chin inside the card, else just below the card."""
        g = None
        for tg, gg in s.geo:
            if tg <= t + .05: g = gg
        if wpx is not None: return s._cap_place(t, y, h, text, wpx, g)
        if not g: return y
        l, tp, w, hh, x, yv, sc = g; top_src, chin_src = s.face_rows()
        f_top, f_bot = tp + yv + top_src * sc, tp + yv + chin_src * sc
        if y + h < f_top - 10 or y > f_bot + 10: return y
        below = f_bot + 24
        if below + h <= min(tp + hh - 18, 1770): s.cap_moves.append((round(t, 2), y, round(below), text)); return round(below)
        under = tp + hh + 26
        if under + h <= 1770: s.cap_moves.append((round(t, 2), y, round(under), text)); return round(under)
        raise SystemExit(f"caption on the face at {t:.2f}s ('{text.strip()}'): no room below the chin or the card: change the face box")

    def _cap_place(s, t, y, h, text, wpx, g):
        full_fit = min(1.0, 800 / wpx)
        y = min(y, 1770 - h)
        if not g: return round(y), full_fit
        l, tp, w, hh, x, yv, sc = g; top_src, chin_src = s.face_rows()
        f_top, f_bot = tp + yv + top_src * sc, tp + yv + chin_src * sc
        full = w >= 1080 and hh >= 1920

        def ok(yc):
            if yc < 140 or yc + h > 1770: return None
            if not (yc + h < f_top - 10 or yc > f_bot + 10): return None          # on the face
            if full: return full_fit
            if yc + h <= tp - 44 or yc >= tp + hh + 44: return full_fit           # clear of the card (40 px band)
            if yc >= tp + 18 and yc + h <= tp + hh - 18:                          # inside the card: must fit its width
                f = min(1.0, min(800, w - 48) / wpx)
                return f if f >= .72 else None
            return None                                                         # would cross a card edge
        for k, yc in enumerate((y, f_bot + 24, tp + hh + 44)):
            f = ok(yc)
            if f:
                if k: s.cap_moves.append((round(t, 2), round(y), round(yc), text))
                return round(yc), f
        raise SystemExit(f"caption on the face at {t:.2f}s ('{text.strip()}'): no room below the chin or the card "
                         f"(caption {h}px high, bottom limit 1770): raise the card, lower the `eye` or use a smaller look")

    # caption looks. pill / karaoke / serif: house looks. The rest come from the Dec 2026 study of ten top creators'
    # reels (references/caption-styles.md): bold, highlight, outline, condensed, stack, subtitle, poem.
    LOOKS2 = {"pill": dict(cls="capP", fs=46, h=86, k=.56, pad=56), "karaoke": dict(cls="capK", fs=84, h=90, k=.60, pad=0),
              "serif": dict(cls="capS", fs=62, h=76, k=.56, pad=0),
              "bold": dict(cls="capB", fs=78, h=88, k=.66, pad=24),         # caps, black outline, spoken word in the accent
              "highlight": dict(cls="capH", fs=48, h=86, k=.56, pad=60),    # white box, grey words go dark as said, accent word marked
              "outline": dict(cls="capO", fs=96, h=104, k=.68, pad=30, one=True),   # ONE word at a time, accent fill, thick outline
              "condensed": dict(cls="capC", fs=82, h=86, k=.50, pad=0),     # tight condensed lowercase, punctuation kept
              "stack": dict(cls="capT", fs=104, h=150, k=.66, pad=0),       # small lead-in words over one huge caps key word
              "subtitle": dict(cls="capU", fs=46, h=62, k=.52, pad=0),      # quiet podcast subtitle, accent word coloured
              "poem": dict(cls="capY", fs=58, h=72, k=.48, pad=0)}          # italic accent face, slow fade: emotional, black-and-white beats
    LIGHT_SWAP = {"karaoke": "pill", "serif": "pill", "condensed": "highlight", "stack": "highlight", "subtitle": "highlight", "poem": "highlight"}

    def spellmap(s):
        if not hasattr(s, "_spell"):
            s._spell = {k.lower(): v for k, v in s.spec.get("spell", {}).items()}
        return s._spell

    def cap_word(s, raw):
        """display form of one spoken word: quotes + trailing punctuation off, spec "spell" applied"""
        clean = re.sub(r"[.,:;!?]+$", "", raw.strip().strip('"').strip("'")).strip('"')
        return s.spellmap().get(clean.lower(), clean)

    def chunk2(s, ws):
        """chunks: <= 3 words / ~16 chars, hard break on sentence ends + pauses >= .6 s, soft on commas, no 1-word orphans"""
        segs, cur = [], []
        for k, w in enumerate(ws):
            cur.append(w)
            nxt = ws[k + 1] if k + 1 < len(ws) else None
            if w["word"].strip()[-1:] in '.?!:"' or not nxt or nxt["start"] - w["end"] >= .6: segs.append(cur); cur = []
        if cur: segs.append(cur)
        out = []
        for sg in segs:
            n = len(sg); L = [len(s.cap_word(w["word"])) for w in sg]

            def cost(i, j):
                m = j - i; ln = sum(L[i:j]) + m - 1
                if m > 1 and ln > 22: return 1e9
                c = 1.0 + max(0, ln - 16) * .5
                if m == 1 and n > 1: c += 2.2
                for q in range(i, j - 1):
                    if sg[q]["word"].strip().endswith(","): c += 1.6
                    if sg[q + 1]["start"] - sg[q]["end"] >= .35: c += 2.5
                return c
            best = [0.0] + [1e18] * n; back = [0] * (n + 1)
            for j in range(1, n + 1):
                for i in range(max(0, j - 3), j):
                    v = best[i] + cost(i, j)
                    if v < best[j]: best[j], back[j] = v, i
            parts, j = [], n
            while j > 0: parts.append(sg[back[j]:j]); j = back[j]
            out += parts[::-1]
        return out

    def captions(s, looks):
        """chunks of 1-3 words; look per time range: 'pill' / 'karaoke' / 'serif' (or legacy 'F' big / 'G' small) / None"""
        ws = s.words; acc = set(w.lower() for w in s.spec.get("accent_words", [])); s.cap_moves = []
        style = s.spec.get("caption_style")
        if style and style not in s.LOOKS2: raise SystemExit(f"caption_style must be one of {list(s.LOOKS2)}, got {style!r}")
        chunks, cur = [], []
        for w in ws:
            cur.append(w)
            end_punct = w["word"].strip()[-1:] in ".,:?!\""
            if len(cur) >= 3 or end_punct or len(" ".join(x["word"].strip() for x in cur)) > 16:
                chunks.append(cur); cur = []
        if cur: chunks.append(cur)
        lk = lambda l: l[0] if isinstance(l, tuple) else l
        new_ranges = [(a, b) for a, b, l in looks if lk(l) in s.LOOKS2 or (style and lk(l) in ("F", "G"))]
        if new_ranges:
            inr = lambda t: any(a <= t < b for a, b in new_ranges)
            chunks = [c for c in chunks if not inr(c[0]["start"] + .01)] + [c for c in s.chunk2(ws) if inr(c[0]["start"] + .01)]
            chunks.sort(key=lambda c: c[0]["start"])

        def look_at(t):
            for a, b, l in reversed(looks):
                if a <= t < b: return l
            return None
        geo_t = sorted(tg for tg, _ in s.geo)
        nw = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
        shown = [(set(nw(x) for x in tx.split() if len(nw(x)) > 1), on, off) for tx, on, off, _ in s.texts]
        s.cap_dupes = 0
        for k, c in enumerate(chunks):
            t0 = c[0]["start"]; t1 = chunks[k + 1][0]["start"] if k + 1 < len(chunks) else c[-1]["end"] + .3
            t1 = min(t1, c[-1]["end"] + .6)
            l = look_at(t0 + .01)
            if not l: continue
            # HARD RULE: never say the same words twice on screen. A caption whose words are already on screen
            # (a statement title, a label, a chip) is skipped while that text is up.
            cw = [nw(w["word"]) for w in c if len(nw(w["word"])) > 1]
            if cw and any(on - .35 <= c[-1]["start"] and t0 <= off - .1 and sum(x in ws for x in cw) / len(cw) >= .6 for ws, on, off in shown):
                s.cap_dupes += 1; continue
            mode, y = l if isinstance(l, tuple) else (l, None)
            big = 1.0
            if style and mode in ("F", "G"): big = 1.15 if mode == "F" else 1.0; mode = style
            i = s.id("cp")
            if mode in s.LOOKS2 and s.LOOKS2[mode].get("one"):
                for j, w in enumerate(c):
                    wt0 = max(t0, w["start"]); wt1 = c[j + 1]["start"] if j + 1 < len(c) else t1
                    s.caption2(s.id("cp"), [w], wt0, max(wt1, wt0 + .12), mode, y, big, acc, geo_t)
                continue
            if mode in s.LOOKS2:
                s.caption2(i, c, t0, t1, mode, y, big, acc, geo_t); continue
            txt = []
            for w in c:
                clean = s.cap_word(w["word"].strip().strip('"'))
                txt.append(f'<span class="k">{esc(clean)}</span>' if clean.lower() in acc else esc(clean))
            body = " ".join(txt)
            hh = 118 if mode == "F" else 72; ln = " ".join(w["word"] for w in c); y0 = y or (1330 if mode == "F" else 1440)
            yy = s.cap_y(t0, y0, hh, ln)
            if mode == "F":
                s.body.append(f'<div class="cap capF" id="{i}" style="top:{yy}px">{body}</div>')
            else:
                s.body.append(f'<div class="cap capG" id="{i}" style="top:{yy}px"><span class="box">{body}</span></div>')
            s.T(f'tl.fromTo("#{i}",{{opacity:0,y:14,scale:.96}},{{opacity:1,y:0,scale:1,duration:.12,ease:"power2.out"}},{t0:.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});')

    def caption2(s, i, c, t0, t1, mode, y, big, acc, geo_t):
        L = s.LOOKS2[mode]; fs = L["fs"] * big; h = round(L["h"] * big)
        words = [s.cap_word(w["word"]) for w in c]
        if mode == "condensed":     # keeps the speaker's punctuation ("might be:", "scale of life,")
            words = [s.cap_word(w["word"]) + re.sub(r"^.*?([.,:;!?]*)$", r"\1", w["word"].strip().strip('"')) for w in c]
        ak = next((j for j, w in enumerate(words) if w.lower().strip(".,:;!?") in acc), None)       # ONE accent word per chunk
        if mode == "stack" and ak is None and words:     # the key word: the accent word, else the longest
            ak = max(range(len(words)), key=lambda j: len(words[j]))
        wpx = L["pad"]
        for j, w in enumerate(words):
            k = L["k"] * (1.18 * .9 if (mode == "serif" and j == ak) else 1.0)
            wpx += len(w) * fs * k + (fs * .28 if j else 0)
        if mode == "karaoke": wpx *= 1.06
        if mode == "condensed": wpx *= .9
        if mode == "stack":         # width = the wider of the two lines
            wpx = max(len(words[ak]) * fs * L["k"], sum(len(w) for j, w in enumerate(words) if j != ak) * fs * .4 * .56 + fs * .12 * len(words))
        y0 = y or 1440; ln = " ".join(words)
        yy, fit = s.cap_y(t0, y0, h, ln, wpx)
        spans = " ".join(f'<span class="w{" k" if j == ak else ""}" id="{i}w{j}" data-t="{esc(w)}">{esc(w)}</span>' for j, w in enumerate(words))
        inner = f'<span class="box">{spans}</span>' if mode in ("pill", "highlight") else spans
        if mode == "condensed": inner = f'<span class="in">{spans}</span>'
        if mode == "stack":
            sm = " ".join(f'<span class="w" id="{i}w{j}">{esc(w)}</span>' for j, w in enumerate(words) if j != ak)
            inner = (f'<span class="sm">{sm}</span>' if sm else "") + f'<span class="big w k" id="{i}w{ak}">{esc(words[ak])}</span>' 
        s.body.append(f'<div class="cap cap2 {L["cls"]}" id="{i}" style="top:{yy}px;font-size:{fs * fit:.1f}px;--sw:{min(900, wpx * fit + 120):.0f}px">{inner}</div>')
        ent = {"karaoke": '{opacity:0,y:18,scale:.9},{opacity:1,y:0,scale:1,duration:.16,ease:"back.out(2)"',
               "bold": '{opacity:0,scale:.8},{opacity:1,scale:1,duration:.12,ease:"back.out(2.5)"',
               "outline": '{opacity:0,scale:.55,rotation:-4},{opacity:1,scale:1,rotation:0,duration:.14,ease:"back.out(3)"',
               "stack": '{opacity:0,y:20},{opacity:1,y:0,duration:.16,ease:"power3.out"',
               "poem": '{opacity:0,y:6,filter:"blur(6px)"},{opacity:1,y:0,filter:"blur(0px)",duration:.42,ease:"power2.out"',
               "subtitle": '{opacity:0},{opacity:1,duration:.08,ease:"none"'}.get(mode,
              '{opacity:0,y:14,scale:.96},{opacity:1,y:0,scale:1,duration:.12,ease:"power2.out"')
        # an entrance never outlasts its caption (a 0.42 s fade on a 0.3 s chunk kept two captions on screen)
        cap_d = max(.05, (t1 - t0) * .45)
        ent = re.sub(r"duration:([0-9.]+)", lambda m: f"duration:{min(float(m.group(1)), cap_d):.2f}", ent)
        s.T(f'tl.fromTo("#{i}",{ent}}},{t0:.3f});tl.set("#{i}",{{opacity:0}},{t1:.3f});')
        ca = s.w["cap_acc"]
        for j, w in enumerate(c):                                                  # active word lights as it is SAID
            ta = max(t0, w["start"]); sel = f"#{i}w{j}"
            if mode == "karaoke":
                s.T(f'tl.set("{sel}",{{opacity:1,color:"{ca}",scale:1.06}},{ta:.3f});')
                if j + 1 < len(c):
                    s.T(f'tl.set("{sel}",{{color:"{ca if j == ak else "#fff"}",scale:1}},{max(ta + .01, c[j + 1]["start"]):.3f});')
            elif mode == "bold":          # the word being said turns the accent, then back to white (accent word stays)
                s.T(f'tl.set("{sel}",{{opacity:1,color:"{ca}"}},{ta:.3f});')
                if j + 1 < len(c) and j != ak:
                    s.T(f'tl.set("{sel}",{{color:"#fff"}},{max(ta + .01, c[j + 1]["start"]):.3f});')
            elif mode == "highlight":     # grey -> ink as it is said
                if j != ak: s.T(f'tl.set("{sel}",{{color:"#111111"}},{ta:.3f});')
            elif mode in ("subtitle", "poem", "outline", "stack"):
                pass                      # whole line shows at once: these looks read as calm text, not karaoke
            else:
                s.T(f'tl.set("{sel}",{{opacity:1}},{ta:.3f});')
        for tg in geo_t:            # a face move while the chunk is up: re-place it (hard rule)
            if t0 + .05 < tg < t1 - .05:
                y2, f2 = s.cap_y(tg, y0, h, ln, wpx)
                if (y2, f2) != (yy, fit): s.T(f'tl.set("#{i}",{{top:{y2},fontSize:{fs * f2:.1f}}},{tg:.3f});'); yy, fit = y2, f2

    # ───────────────────────── assemble ─────────────────────────
    def _ftrack(s, f):
        """one face_track entry: full / cut / card / split / hide / wash"""
        t = s.at(f["t"]) if isinstance(f["t"], str) else f["t"]
        md = f["mode"]
        if md == "split":   # graphics above, face fills the bottom, rounded corners
            top = f.get("top", 960); mg = f.get("margin", 24); bw = 1080 - 2 * mg; bh = 1920 - top - mg
            sc = max(f.get("s", 1.0), bw / 1080 + .01, bh / 1920 + .01)
            s.face_mode(t, {"box": [mg, top, bw, bh], "s": sc, "eye": f.get("eye", bh * .28), "r": f.get("r", 44), "sfx": f.get("sfx", "swoosh")}, f.get("d", .5)); return t
        if md == "cut": s.face_cut(t, f.get("punch", 1.0))
        elif md == "wash": s.wash(t)
        elif md == "card": s.face_mode(t, {"box": f["box"], "s": f.get("s", .78), "eye": f.get("eye"), "r": f.get("r", 44), "sfx": f.get("sfx", "swoosh")}, f.get("d", .5))
        elif md in ("full", "hide"): s.face_mode(t, md, f.get("d", .5), f.get("punch"))
        else: raise SystemExit(f"face_track mode must be full|cut|card|split|hide|wash|angle, got {md!r}")
        return t

    def build(s):
        sp = s.spec; w = s.w
        names = prepare_proj(s.proj, s.profile, s.files)
        s.skipped = []
        for b in sp["beats"]:
            s._lift = b.get("lift", 0)
            fn = scene_fn(b["type"])
            nb, nj, ne, nt = len(s.body), len(s.js), len(s.ev), len(s.texts)
            try:
                fn(s, b)
            except (SystemExit, KeyError, FileNotFoundError, ValueError) as err:
                # an optional or mistyped input (a missing photo, a word not in the transcript, a missing key) must not
                # stop the film: undo the half-built beat, warn, and keep going. Hard-rule gates are not caught here.
                del s.body[nb:], s.js[nj:], s.ev[ne:], s.texts[nt:]
                s.skipped.append(f'{b.get("type")} at {b.get("t0", b.get("t", "?"))}: {err}')
                print(f"WARN beat skipped ({b.get('type')} at {b.get('t0', b.get('t', '?'))}): {err}")
        st = sp.get("caption_style"); s._hcap = round(s.LOOKS2[st]["h"] * 1.15) if st else 118
        ents = []   # (t, mode, card geometry after it) for auto_angles
        for f in sp.get("face_track", []):
            if f["mode"] == "angle":   # two-camera feel: hard cut to a wider / closer framing of the current card or split
                ta = s.snap_word(s.at(f["t"])); s.angle(ta, f.get("of", "close")); ents.append((ta, "angle", None)); continue
            t = s._ftrack(f); ents.append((t, f["mode"], dict(s._cur) if getattr(s, "_cur", None) else None))
        if sp.get("auto_angles"):
            nb = [e for e in ents if e[1] != "wash"]
            held = [(e[0], nb[k + 1][0] if k + 1 < len(nb) else sp["dur"], e[2]) for k, e in enumerate(nb)
                    if e[2] and e[1] != "angle" and not (k + 1 < len(nb) and nb[k + 1][1] == "angle")]
            s.auto_angles(held)
        s.geo.sort(key=lambda g: g[0])
        json.dump([[round(t, 3), g is not None] for t, g in s.geo], open(s.proj / "face_on.json", "w"))   # for checks.cut_check
        s.captions([(c[0], c[1], (c[2], c[3]) if len(c) > 3 else c[2]) for c in sp.get("captions") or [[0, sp["dur"], sp.get("caption_style") or "G"]]])
        if getattr(s, "cap_dupes", 0): print(f"captions: {s.cap_dupes} chunks skipped (their words are already on screen)")
        if s.cap_moves: print(f"captions: {len(s.cap_moves)} moved off the face (below the chin / card), e.g. " + "; ".join(f"{m[0]}s {m[1]}->{m[2]}" for m in s.cap_moves[:4]))
        blobs = "".join(f'<div class="blob" id="bl{k}" style="left:{x - r}%;top:{y - r * .56}%;width:{r * 2}%;height:{r * 1.12}%;background:{c};opacity:{o}"></div>'
                        for k, (c, o, x, y, r) in enumerate(w["blobs"]))
        for k in range(len(w["blobs"])):
            s.T(f'tl.fromTo("#bl{k}",{{x:0,y:0}},{{x:{[-120, 140, -80][k % 3]},y:{[90, -110, 60][k % 3]},duration:{sp["dur"]},ease:"sine.inOut"}},0);')
        world = f'<div class="full" id="world">{blobs}{"<div class=gridbg id=gb></div>" if w["grid"] else ""}</div>'
        hw = min(900, max(500, int(s.profile.get("heading_weight", 700))))
        panel = cmix(w["dark"], "#000000", .15)
        fl = sp.get("film_look") or {}     # the edit style's grain / vignette / whole-film grade
        rep = {"__FONTS__": font_css(names) if names else font_css({"body": "none", "italic": "none", "heading": "none"}),
               "__BG__": w["bg"], "__INK__": w["ink"], "__MUTE__": w["mute"], "__ACC__": w["acc"], "__CAPACC__": w["cap_acc"],
               "__ONCAP__": C.ON_ACC if w["cap_acc"] == w["acc"] else "#FFFFFF", "__DARK__": w["dark"], "__LINE__": w["line"],
               "__GRADE__": fl.get("grade") or "none", "__GRAIN__": str(fl.get("grain", w["grain"])), "__VIG__": str(fl.get("vig", ".12" if w["light"] else ".55")), "__HW__": str(hw),
               "__PANEL62__": rgba(panel, .62), "__PANEL72__": rgba(panel, .72), "__PANEL74__": rgba(panel, .74),
               "__WASH1__": rgba(cmix(w["acc"], "#FFFFFF", .5), .8), "__WASH2__": rgba(w["acc"], .65)}
        css = CSS
        for k, v in rep.items(): css = css.replace(k, v)
        if w["light"]:
            css += LIGHT_CSS.replace("__CARD1__", cmix(w["dark"], "#FFFFFF", .12)).replace("__CARD2__", w["dark"])
        light_js = LIGHT_JS.replace("__INK__", w["ink"]).replace("__PAPER__", w["paper"]) if w["light"] else ""
        ft = sp.get("face_track", [])
        fs0, fx0, fy0 = s.full_geo(1.0)
        # skip the full-frame init when a t=0 entry is a card / split (two zero-duration #fv sets at 0 collide in GSAP)
        init_face = "" if any(not isinstance(f["t"], str) and f["t"] <= 0.001 and f["mode"] in ("card", "split") for f in ft) else f'tl.set("#fv",{{x:{fx0:.1f},y:{fy0:.1f},scale:{fs0:.3f}}},0);'
        sync(s.rel(sp["face"]), s.proj / "assets" / "face.mp4")
        doc = f"""<!doctype html><html lang="en"><head><meta charset="UTF-8"/><meta name="viewport" content="width=1080, height=1920"/>
<script src="assets/gsap.min.js"></script><style>{css}</style></head><body>
<div id="root" data-composition-id="reel" data-start="0" data-duration="{sp['dur']}" data-width="1080" data-height="1920">
{world}
<div id="fw"><video id="fv" class="clip" src="assets/face.mp4" muted playsinline data-start="0" data-duration="{sp['dur']}"></video><div id="fwring"></div></div>
{"".join(s.body)}
<div class="vig"></div><div class="grain"></div>
</div>
<script>{light_js}
const tl=gsap.timeline({{paused:true}});
{init_face}
{chr(10).join(s.js)}
tl.set({{}},{{}},{sp['dur']});
window.__timelines=window.__timelines||{{}};window.__timelines["reel"]=tl;
</script></body></html>"""
        (s.proj / "index.html").write_text(doc)
        json.dump(sorted(s.ev, key=lambda e: e["t"]), open(s.sp.with_suffix(".events.json"), "w"), indent=0)
        if getattr(s, "skipped", None): print(f"WARN {len(s.skipped)} beat(s) skipped, the film still built: fix them for the final if they matter")
        print("built", s.proj / "index.html", f"({s.wname}, {len(sp['beats'])} beats, {len(s.js)} js lines, {len(s.ev)} sfx events)")
        return s.readcheck() & s.layoutcheck()

    def layoutcheck(s):
        """HARD: real photos and B-roll are shown whole (heads, faces, the thing that matters): no window may cut away
        more than a quarter of a picture's height or width, or blow it up past 1.5x. spec "layout_ok": ["src", ...] waives
        a reviewed item."""
        ok = set(s.spec.get("layout_ok") or [])
        bad = [f"  {src}: {why}" for src, why in s.layout if src not in ok]
        print("layoutcheck:", "PASS" if not bad else "FAIL\n" + "\n".join(bad) + "\n  fix: frame \"none\" + no crop (the window takes the picture's shape), a box closer to its shape, or a montage")
        return not bad


# ───── scenes: explicit allow-list (no glob: nothing unported can ever load) ─────
def _registry():
    from studio import scenes_archive as A, scenes_diagram as D, scenes_journey as J, scenes_media as M, scenes_stats as S, scenes_story as ST
    return {
        "logo": Reel.sc_logo, "pills": Reel.sc_pills, "chart": Reel.sc_chart, "mark": Reel.sc_mark, "result": Reel.sc_result,
        "screen": M.sc_screen, "story3": M.sc_story3, "compare": M.sc_compare,
        "transit": J.sc_transit,
        "lighttable": A.sc_lighttable, "evidence": A.sc_evidence, "headline": A.sc_headline, "physical": A.sc_physical,
        "pictogram": A.sc_pictogram,
        "countup": S.sc_countup, "keynote": S.sc_keynote, "flash": S.sc_flash, "ticklist": S.sc_ticklist, "wipe": S.sc_wipe,
        "stickers": S.sc_stickers, "facewipe": S.sc_facewipe,
        "diagram": D.sc_diagram,
        "brandmark": ST.sc_brandmark, "statement": ST.sc_statement, "hookbox": ST.sc_hookbox, "polaroids": ST.sc_polaroids, "grade": ST.sc_grade,
        "panels": ST.sc_panels, "montage": ST.sc_montage,
    }


SCENES = None


def scene_fn(kind):
    global SCENES
    if SCENES is None: SCENES = _registry()
    if kind not in SCENES:
        raise SystemExit(f"unknown beat type {kind!r}; studio scenes: {', '.join(sorted(SCENES))}")
    return SCENES[kind]


# ───────────────────────── render / stills / mix ─────────────────────────
def _render_lock():
    """one HyperFrames render at a time on this machine (parallel jobs wait; a lock older than 15 min is stale)"""
    DATA.mkdir(parents=True, exist_ok=True)
    lk = DATA / "studio-render.lock"
    while True:
        try: lk.mkdir(); return lk
        except FileExistsError:
            if time.time() - lk.stat().st_mtime > 900: lk.rmdir()
            time.sleep(3)


def render(spec, sp, out=None, draft=False):
    proj = project_dir(spec, sp)
    if not (proj / "index.html").exists(): raise SystemExit("build first: no index.html in " + str(proj))
    out = str(Path(out or Path(sp).with_suffix(".video.mp4")).resolve())
    # speed: every core renders (auto workers); the stills draft only needs frames to look at, so 10 fps
    cmd = [str(hyperframes()), "render", "-f", "10" if draft else str(spec.get("fps", 30)), "-q", "draft" if draft else "delivery",
           "-w", os.environ.get("FS_RENDER_WORKERS", "auto"), "-o", out, "--quiet"]
    lk = _render_lock(); t = time.time()
    try: subprocess.run(cmd, cwd=proj, env=ENV, check=True)
    finally: lk.rmdir()
    print(f"rendered {out} in {time.time() - t:.0f}s"); return out


def stills(spec, sp, ts):
    """fast check: render a draft once (re-rendered when index.html is newer), pull frames at the asked times + a contact sheet"""
    proj = project_dir(spec, sp)
    tmp = str(Path(sp).with_suffix(".draft.mp4").resolve())
    if not Path(tmp).exists() or os.path.getmtime(tmp) < os.path.getmtime(proj / "index.html"):
        render(spec, sp, tmp, draft=True)
    d = Path(sp).parent / "stills"; d.mkdir(exist_ok=True)
    files = []
    for t in ts:
        f = d / f"t{float(t):05.2f}.jpg"; files.append((float(t), f))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", tmp, "-frames:v", "1", "-vf", "scale=540:-1", str(f)], check=True)
    try:
        from PIL import Image, ImageDraw
        cols = min(4, len(files)); rows = (len(files) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 360, rows * 660), "#202020"); dr = ImageDraw.Draw(sheet)
        for k, (t, f) in enumerate(files):
            im = Image.open(f).convert("RGB").resize((360, 640))
            x, y = (k % cols) * 360, (k // cols) * 660; sheet.paste(im, (x, y)); dr.text((x + 8, y + 642), f"{t:.2f}s", fill="#FFFFFF")
        sheet.save(d / "sheet.jpg", quality=88); print("sheet", d / "sheet.jpg")
    except Exception as e:
        print("contact sheet skipped:", e)
    print("stills in", d)


def mix(spec, sp):
    """voice (already clean) + music bed (ducked) + synthesised SFX on the scene events -> final mp4 at -14 LUFS"""
    import numpy as np
    import soundfile as sf
    from studio import sfxsynth as X
    SR = 48000; sp = Path(sp).resolve()
    rel = lambda p: p if os.path.isabs(p) else str((sp.parent / p).resolve())
    v, sr = sf.read(rel(spec["voice"]), always_2d=True)
    if sr != SR:     # resample instead of stopping
        tmpv = sp.with_suffix(".voice48.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", rel(spec["voice"]), "-ar", str(SR), str(tmpv)], check=True)
        v, sr = sf.read(tmpv, always_2d=True); print(f"WARN voice was {sr} Hz: resampled to 48 kHz")
    n = len(v); out = np.zeros((n, 2)); out[:, :2] = v[:, :2] if v.shape[1] > 1 else np.repeat(v, 2, 1)
    m = spec.get("music")
    if m and not (m.get("track") and Path(rel(m["track"])).exists()):
        print(f"WARN music track not found ({m.get('track')!r}): mixing voice + sound effects only; add a track and run mix again")
        m = None
    if m:
        tmp = sp.with_suffix(".music.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(m.get("offset", 0)), "-i", rel(m["track"]), "-t", str(spec["dur"] + 1), "-ar", str(SR), "-ac", "2", str(tmp)], check=True)
        mu, _ = sf.read(tmp, always_2d=True); mu = mu[:n]
        g = np.full(n, 10 ** (-m.get("under", 18) / 20))
        s0 = int(m.get("start", 0) * SR); g[:s0] = 0
        fade = int(.6 * SR); g[s0:s0 + fade] *= np.linspace(0, 1, min(fade, n - s0))
        for a, b in m.get("dips", []):
            g[int(a * SR):int(b * SR)] *= 10 ** (-6 / 20)
        g[-int(1.0 * SR):] *= np.linspace(1, 0, int(1.0 * SR))
        out[:len(mu)] += mu * g[:len(mu), None]
        tmp.unlink()
    evf = sp.with_suffix(".events.json")
    ev = json.load(open(evf)) if evf.exists() else []     # sound effects are optional: none listed -> voice (+ music) only
    if not evf.exists(): print("WARN no sound-effect list (build writes it): mixing without sound effects")

    def add_sfx(buf):
        last = -9
        for e in ev:
            if e["t"] - last < .12 and e["s"] in ("pop", "tick", "click"): continue
            snd = X.make(e["s"]); a = int(max(0, e["t"]) * SR); b = min(n, a + len(snd))
            if b > a: buf[a:b] += (snd[:b - a] * 10 ** (e["db"] / 20))[:, None]
            last = e["t"]
    add_sfx(out)
    wav = sp.with_suffix(".mix.wav"); sf.write(wav, out, SR)
    video = str(sp.with_suffix(".video.mp4")); final = rel(spec["out"])
    if not Path(video).exists(): raise SystemExit("render first: " + video)
    Path(final).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-af", "loudnorm=I=-14:TP=-2:LRA=7,alimiter=limit=0.76:attack=2:release=60:level=false", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-profile:v", "high", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                    "-movflags", "+faststart", "-shortest", final], check=True)
    if spec.get("out_nomusic"):   # voice + sfx only (add a platform sound in the app)
        out2 = np.zeros((n, 2)); out2[:] = v[:, :2] if v.shape[1] > 1 else np.repeat(v, 2, 1); add_sfx(out2)
        wav2 = sp.with_suffix(".mix2.wav"); sf.write(wav2, out2, SR); f2 = rel(spec["out_nomusic"]); Path(f2).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", str(wav2), "-map", "0:v", "-map", "1:a", "-af", "loudnorm=I=-14:TP=-2:LRA=7,alimiter=limit=0.76:attack=2:release=60:level=false",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", "-shortest", f2], check=True)
        wav2.unlink()
    wav.unlink()
    print("final", final)


def main(argv):
    if len(argv) < 2 or argv[0] not in ("build", "stills", "render", "mix", "all"):
        print(__doc__); return 2
    cmd, sp = argv[0], argv[1]; spec = json.load(open(sp))
    if cmd in ("build", "all", "stills"):
        ok = Reel(spec, sp).build()
        if not ok:
            print("readcheck FAIL: hold each text longer (later t1 / earlier word) before rendering"); return 2
    if cmd == "stills": stills(spec, sp, argv[2:] or [1, 3, 5])
    if cmd in ("render", "all"): render(spec, sp)
    if cmd in ("mix", "all"): mix(spec, sp)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
