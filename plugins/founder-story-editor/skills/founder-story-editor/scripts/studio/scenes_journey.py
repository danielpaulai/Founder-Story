"""The journey map: a transit line drawn stop by stop on the spoken words."""
import json, math, re
from .common import C, esc, J, P, proj, asset, sync, logo_path, LOGOS, ASSETS, _drive, _handles, _font_px, _Rnd






def _css(s):
    if getattr(s, "_l2css", False): return
    s._l2css = True
    s.body.append('<style>'
                  f'.l2k{{font-family:"JB";font-size:23px;letter-spacing:.3em;text-transform:uppercase;color:{C.N("#9C958B")}}}'
                  f'.l2t{{font-family:"IS";color:{C.N("#F5F2EC")};letter-spacing:-.02em;line-height:1;white-space:nowrap}}'
                  '.l2glass{background:linear-gradient(180deg,rgba(255,255,255,.085),rgba(255,255,255,.025));border:1.5px solid rgba(255,255,255,.13);'
                  'box-shadow:0 40px 90px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.16)}</style>')


def _hl(text):
    return re.sub(r"\*([^*]+)\*", lambda m: f'<span style="color:{C.ACC}">{esc(m.group(1))}</span>', esc(text).replace("&#x27;", "'"))


def _area(b):
    y0 = b.get("y", 170); y1 = b.get("bottom", b.get("top", 1000) - 60)
    return y0, y1


def _head(s, i, b, y0, t0, t1, size=88):
    """kicker (mono) + one-line serif title. Returns (html, bottom y)."""
    h, yb = "", y0
    if b.get("kicker"):
        h += f'<div class="abs l2k" id="{i}k" style="left:0;right:0;top:{y0}px;text-align:center">{esc(b["kicker"])}</div>'
        yb = y0 + 40; s.txt(b["kicker"], t0, t1)
    if b.get("title"):
        sz = b.get("tsize", size)
        h += f'<div class="abs l2t" id="{i}t" style="left:0;right:0;top:{yb}px;text-align:center;font-size:{sz}px">{_hl(b["title"])}</div>'
        yb += sz * 1.08; s.txt(re.sub(r"\*", "", b["title"]), t0, t1)
    return h, yb


def _head_in(s, i, b, t0):
    if b.get("kicker"): s.T(f'tl.fromTo("#{i}k",{{opacity:0,letterSpacing:".6em"}},{{opacity:1,letterSpacing:".3em",duration:.5,ease:"power3.out",immediateRender:false}},{t0 + .02:.3f});')
    if b.get("title"): s.enter(f"#{i}t", t0 + .06, "rise", .45)


def _ats(s, items, key="at"):
    return [s.at(x[key]) for x in items]


# ═════════════════════════ 2. transit: the pipeline as a metro line ═════════════════════════
def _fillet_path(pts, r=26):
    """polyline -> SVG path with rounded corners (one fillet radius), collinear points pass straight"""
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for k in range(1, len(pts) - 1):
        ax, ay = pts[k - 1]; px, py = pts[k]; bx, by = pts[k + 1]
        v1 = (px - ax, py - ay); v2 = (bx - px, by - py); l1 = math.hypot(*v1); l2 = math.hypot(*v2)
        if l1 < 1 or l2 < 1 or abs(v1[0] * v2[1] - v1[1] * v2[0]) < 1e-3 * l1 * l2:
            d += f" L{px:.1f},{py:.1f}"; continue
        rr = min(r, l1 / 2, l2 / 2)
        d += f" L{px - v1[0] / l1 * rr:.1f},{py - v1[1] / l1 * rr:.1f} Q{px:.1f},{py:.1f} {px + v2[0] / l2 * rr:.1f},{py + v2[1] / l2 * rr:.1f}"
    d += f" L{pts[-1][0]:.1f},{pts[-1][1]:.1f}"
    return d


def _plen(pts):
    L = [0.0]
    for k in range(1, len(pts)): L.append(L[-1] + math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]))
    return L


def sc_transit(s, b):
    """keys: t0, t1, kicker, title, line {name, color}, stations [{label, at}] (3-6, label <= 12 chars) drawn left -> right,
    shape "step" (low level, 45-degree climb, high level) | "flat", branch {name, color, at_join (word the branch reaches the
    interchange), join (index of the main station it meets, default the last), stations [{label, at}] (0-2, from its origin)},
    counter (true: STOP 02/05 plate), y, top, lift. Map = dark printed sheet, slight tilt; terminus pulses in the accent."""
    _css(s)
    t0, t1 = b["t0"], b["t1"]; i = s.id("tr"); y0, y1 = _area(b)
    head, hb = _head(s, i, b, y0, t0, t1)
    st = b["stations"][:6]; n = len(st); ln = b.get("line", {}); br = b.get("branch")
    MX, MY, MW = 70, hb + 30, 940; MH = y1 - MY
    c1 = ln.get("color", C.SAND); c2 = (br or {}).get("color", C.RUST)
    # layout (sheet-local)
    mx0, mx1 = 110, MW - 110; dx = (mx1 - mx0) / max(1, n - 1)
    ylo, yhi = MH * .70, MH * .40
    if br: ylo, yhi = MH * .74, MH * .50
    dy = min(ylo - yhi, dx - 50)
    yhi = ylo - dy
    flat = b.get("shape", "step") == "flat" or n < 3
    half = n // 2
    spos = [(mx0 + k * dx, (ylo if (flat or k < half) else yhi) if not flat else MH * .6) for k in range(n)]
    pts = [spos[0]]
    for k in range(1, n):
        (xa, ya), (xb, yb) = spos[k - 1], spos[k]
        if abs(yb - ya) > 1:
            cxe = xb - 36; pts += [(cxe - abs(yb - ya), ya), (cxe, yb)]
        pts.append((xb, yb))
    pts = [(-40, pts[0][1])] + pts             # the line enters from the sheet edge
    L = _plen(pts); total = L[-1]
    sL = [L[pts.index(p)] for p in spos]
    path1 = _fillet_path(pts)
    # branch geometry: from above, vertical then 45 degrees into the interchange
    bpts, bL, bsp, j = [], [], [], None
    if br:
        j = br.get("join", n - 1); jx, jy = spos[j]; dd = min(110, jy - 60)
        top = 40; bx = jx - dd
        bpts = [(bx, top - 60), (bx, jy - dd), (jx, jy)]
        bL = _plen(bpts)
        nb = len(br.get("stations", [])[:2])
        bsp = [(bx, top + 40 + (jy - dd - top - 60) * (q + 1) / (nb + 1)) for q in range(nb)]
    # svg
    hatch = "".join(f'<line x1="{x}" y1="0" x2="{x - MH}" y2="{MH}" stroke="{C.T("#E9D3B4", .035)}" stroke-width="2"/>' for x in range(0, MW + int(MH), 46))
    svg = (f'<svg class="abs" width="{MW}" height="{MH}" style="left:0;top:0;overflow:visible">{hatch}'
           f'<path d="{path1}" fill="none" stroke="{C.T("#E9D3B4", .09)}" stroke-width="16" stroke-linecap="round" stroke-dasharray="2 14"/>'
           f'<path id="{i}L1" d="{path1}" fill="none" stroke="{c1}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round" '
           f'stroke-dasharray="{total:.1f} {total + 10:.1f}" stroke-dashoffset="{total:.1f}"/>')
    if br:
        p2 = _fillet_path(bpts); bt = bL[-1]
        svg += (f'<path d="{p2}" fill="none" stroke="{C.T("#E9D3B4", .09)}" stroke-width="16" stroke-linecap="round" stroke-dasharray="2 14"/>'
                f'<path id="{i}L2" d="{p2}" fill="none" stroke="{c2}" stroke-width="16" stroke-linecap="round" stroke-linejoin="round" '
                f'stroke-dasharray="{bt:.1f} {bt + 10:.1f}" stroke-dashoffset="{bt:.1f}"/>')
    svg += (f'<rect id="{i}trn" x="-17" y="-8" width="34" height="16" rx="8" fill="{C.N("#FFF8EE")}" stroke="{C.N("#15110E")}" stroke-width="3" opacity="0"/>'
            f'<circle id="{i}tip" r="11" fill="{C.T("#FFF3E2")}" opacity="0" style="filter:drop-shadow(0 0 10px {C.T("#FFDCAA", .95)}) drop-shadow(0 0 26px {C.T("#F4863F", .8)})"/>'
            f'<circle id="{i}tip2" r="11" fill="{C.T("#FFF3E2")}" opacity="0" style="filter:drop-shadow(0 0 10px {C.T("#FFDCAA", .95)}) drop-shadow(0 0 26px {C.T("#F4863F", .8)})"/></svg>')
    # stops + labels (html, sheet-local)
    stops = ""
    for k, (x, y) in enumerate(spos):
        inter = br is not None and k == j; term = k == n - 1
        if inter:
            stops += (f'<div class="abs" id="{i}ix" style="left:{x - 34}px;top:{y - 19}px;width:68px;height:38px;border-radius:19px;background:{C.N("#FFF8EE")};'
                      f'border:4px solid {C.N("#15110E")};box-shadow:0 0 0 3px {c1};opacity:0;z-index:3"></div>'
                      f'<div class="abs" id="{i}ixs" style="left:{x - 34}px;top:{y - 19}px;width:68px;height:38px;border-radius:19px;background:rgba(0,0,0,.55);filter:blur(8px);opacity:0;z-index:2"></div>')
        stops += (f'<div class="abs" id="{i}s{k}" style="left:{x - 15}px;top:{y - 15}px;width:30px;height:30px;border-radius:50%;background:{C.N("#15110E")};'
                  f'border:5px solid {c1};transform:scale(0);z-index:2"></div>'
                  f'<div class="abs" id="{i}rg{k}" style="left:{x - 15}px;top:{y - 15}px;width:30px;height:30px;border-radius:50%;border:4px solid {C.ACC if term else c1};opacity:0;z-index:1"></div>')
        above = (y < ylo - 1) if not flat else (k % 2 == 1)      # high level: label above, low level: below
        if inter and br: above = False
        ly = y - 82 if above else y + 32
        stops += (f'<div class="abs" id="{i}l{k}" style="left:{x - 150}px;width:300px;top:{ly}px;text-align:center;font:800 {b.get("lsize", 36)}px IT;letter-spacing:-.01em;'
                  f'color:{C.ACC if term else C.INK};white-space:nowrap;clip-path:inset(0 100% 0 0)">{esc(st[k]["label"])}</div>')
    for q, (x, y) in enumerate(bsp):
        stops += (f'<div class="abs" id="{i}bs{q}" style="left:{x - 13}px;top:{y - 13}px;width:26px;height:26px;border-radius:50%;background:{C.N("#15110E")};border:5px solid {c2};transform:scale(0);z-index:2"></div>'
                  f'<div class="abs" id="{i}bl{q}" style="{"right:" + str(int(MW - x + 30)) if x > MW * .6 else "left:" + str(int(x + 30))}px;top:{y - 22}px;font:800 32px IT;color:{C.INK};white-space:nowrap;clip-path:inset(0 100% 0 0)">{esc(br["stations"][q]["label"])}</div>')
    # line bullets (name chips)
    bul = ""
    if ln.get("name"):
        bul += (f'<div class="abs" id="{i}b1" style="left:28px;top:{spos[0][1] - 84}px;display:flex;align-items:center;gap:10px;font:700 24px JB;color:{c1};letter-spacing:.12em;text-transform:uppercase">'
                f'<i style="display:block;width:30px;height:12px;border-radius:6px;background:{c1}"></i>{esc(ln["name"])}</div>')
    if br and br.get("name"):
        bx0 = bpts[0][0]
        bul += (f'<div class="abs" id="{i}b2" style="left:{bx0 + 28}px;top:14px;display:flex;align-items:center;gap:10px;font:700 24px JB;color:{c2};letter-spacing:.12em;text-transform:uppercase">'
                f'<i style="display:block;width:30px;height:12px;border-radius:6px;background:{c2}"></i>{esc(br["name"])}</div>')
    ctr = ""
    if b.get("counter", True):
        ctr = (f'<div class="abs" style="left:22px;top:20px;padding:10px 16px;border-radius:12px;background:{C.N("#0E0B09")};border:1.5px solid rgba(255,255,255,.12);'
               f'font:600 22px JB;letter-spacing:.16em;color:{C.MUTE}">STOP <span id="{i}cn" style="color:{C.INK}">00</span>/{n:02d}</div>')
    sheet = (f'<div class="abs" id="{i}M" style="left:{MX}px;top:{MY}px;width:{MW}px;height:{MH}px;border-radius:30px;overflow:hidden;'
             f'background:radial-gradient(120% 90% at 18% 0%,{C.N("#2A211B")} 0%,{C.N("#17120F")} 55%,{C.N("#110D0B")} 100%);border:1.5px solid rgba(255,255,255,.1);'
             f'box-shadow:0 50px 110px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.08);transform:perspective(1700px) rotateX(13deg);transform-origin:50% 100%">'
             f'<div class="abs" id="{i}in" style="left:0;top:0;width:{MW}px;height:{MH}px">{svg}{stops}{bul}</div>{ctr}</div>')
    s.scene(t0, t1, head + sheet, enter="rise")
    _head_in(s, i, b, t0)
    s.T(f'tl.fromTo("#{i}M",{{rotateX:22,y:40,opacity:0}},{{rotateX:13,y:0,opacity:1,duration:.7,ease:"power3.out",immediateRender:false}},{t0 + .1:.3f});'
        f'tl.to("#{i}M",{{rotateX:6,duration:{max(.5, t1 - t0 - .8):.2f},ease:"sine.inOut"}},{t0 + .8:.3f});')
    ats = _ats(s, st)
    # pen-tip schedule: tip reaches station k (length sL[k]) at ats[k]; starts at the sheet edge
    seg = []; prevL, prevT = 0.0, t0 + .3
    for k in range(n):
        ta = ats[k]; d = max(.3, min(1.0, ta - prevT - .05))
        seg.append([P(ta - d), ta, prevL, sL[k]]); prevL, prevT = sL[k], ta
    bseg = []
    if br:
        bats = _ats(s, br.get("stations", [])[:2]); tj = s.at(br["at_join"])
        bsl = [bL[0] + (bsp[q][1] - bpts[0][1]) for q in range(len(bsp))]
        pl, pt = 0.0, (bats[0] - .9 if bats else tj - 1.2)
        for q, ta in enumerate(bats + [tj]):
            Lq = bsl[q] if q < len(bats) else bL[-1]; d = max(.3, min(1.0, ta - pt - .05))
            bseg.append([P(ta - d), ta, pl, Lq]); pl, pt = Lq, ta
    js_setup = (f"const S1={J(seg)},S2={J(bseg)},T1={total:.1f},T2={(bL[-1] if br else 0):.1f};"
                f"const p1=document.getElementById('{i}L1'),p2=document.getElementById('{i}L2'),tip=document.getElementById('{i}tip'),tip2=document.getElementById('{i}tip2'),"
                f"trn=document.getElementById('{i}trn'),cn=document.getElementById('{i}cn');"
                "const Ez=x=>x<=0?0:x>=1?1:(x<.5?2*x*x:1-Math.pow(-2*x+2,2)/2);"
                "const LEN=(S,t)=>{let L=0,mv=false;for(const q of S){if(t>=q[1])L=q[3];else if(t>q[0]){L=q[2]+(q[3]-q[2])*Ez((t-q[0])/(q[1]-q[0]));mv=true;break}else break;}return [L,mv]};")
    body = ("const a=LEN(S1,t);p1.style.strokeDashoffset=(T1-a[0]).toFixed(1);"
            "if(a[0]>0){const q=p1.getPointAtLength(a[0]);tip.setAttribute('cx',q.x);tip.setAttribute('cy',q.y);}tip.setAttribute('opacity',a[1]?1:0);"
            "if(p2){const c=LEN(S2,t);p2.style.strokeDashoffset=(T2-c[0]).toFixed(1);if(c[0]>0){const q=p2.getPointAtLength(c[0]);tip2.setAttribute('cx',q.x);tip2.setAttribute('cy',q.y);}tip2.setAttribute('opacity',c[1]?1:0);}"
            # train capsule shuttles on finished track (from the 2nd stop on), facing its tangent
            f"const fin=S1.length>1&&t>=S1[1][1]?LEN(S1,t)[0]:0;if(fin>80){{const per=Math.max(1.6,fin/260),ph=((t-S1[1][1])/per)%2,u=ph<1?ph:2-ph;"
            "const l=40+(fin-80)*(u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2),q=p1.getPointAtLength(l),q2=p1.getPointAtLength(Math.min(fin,l+2));"
            "const ang=Math.atan2(q2.y-q.y,q2.x-q.x)*57.2958;trn.setAttribute('transform','translate('+q.x.toFixed(1)+','+q.y.toFixed(1)+') rotate('+ang.toFixed(1)+')');trn.setAttribute('opacity',1);}"
            "else trn.setAttribute('opacity',0);"
            "if(cn){let c=0;for(const q of S1)if(t>=q[1])c++;cn.textContent=(c<10?'0':'')+c;}")
    _drive(s, t0, t1, body, js_setup)
    for k, ta in enumerate(ats):
        s.T(f'tl.fromTo("#{i}s{k}",{{scale:.6}},{{scale:1,duration:.28,ease:"back.out(3)",immediateRender:false}},{ta:.3f});tl.set("#{i}s{k}",{{scale:0}},{t0:.3f});'
            f'tl.to("#{i}s{k}",{{background:"{C.ACC if k == n - 1 else C.N("#FFF8EE")}",duration:.15}},{ta:.3f});'
            f'tl.fromTo("#{i}rg{k}",{{scale:1,opacity:.95}},{{scale:3.2,opacity:0,duration:.6,ease:"power2.out",immediateRender:false}},{ta:.3f});'
            f'tl.to("#{i}l{k}",{{clipPath:"inset(0 0% 0 0)",duration:.35,ease:"power2.out"}},{ta + .04:.3f});')
        s.txt(st[k]["label"], ta, t1)
        if k < n - 1 and (br is None or k != j): s.sfx(ta, "tick", -24)
    if ln.get("name"): s.enter(f"#{i}b1", ats[0] - .1, "pop", .35); s.txt(ln["name"], ats[0], t1)
    # terminus: you are here (pure function of time)
    te = ats[-1]
    _drive(s, te + .6, t1, f"const r=document.getElementById('{i}rg{n - 1}');const u=((t-{te + .6:.3f})/1.1)%1;"
           "r.style.opacity=(0.9*(1-u)).toFixed(3);r.style.transform='scale('+(1+2.4*u).toFixed(3)+')';")
    s.sfx(te, "ding", -22)
    if br:
        for q in range(len(bsp)):
            ta = bats[q]
            s.T(f'tl.set("#{i}bs{q}",{{scale:0}},{t0:.3f});tl.fromTo("#{i}bs{q}",{{scale:.6}},{{scale:1,duration:.28,ease:"back.out(3)",immediateRender:false}},{ta:.3f});'
                f'tl.to("#{i}bs{q}",{{background:"{C.N("#FFF8EE")}",duration:.15}},{ta:.3f});tl.to("#{i}bl{q}",{{clipPath:"inset(0 0% 0 0)",duration:.35}},{ta + .04:.3f});')
            s.txt(br["stations"][q]["label"], ta, t1)
        if br.get("name"): s.enter(f"#{i}b2", (bats[0] if bats else tj - 1) - .2, "pop", .35); s.txt(br["name"], (bats[0] if bats else tj - 1), t1)
        # the interchange drops in from 3.4x (shadow first), and two rings ripple out in the line colours
        s.T(f'tl.fromTo("#{i}ix",{{opacity:0,scale:3.4,y:-40}},{{opacity:1,scale:1,y:0,duration:.4,ease:"power3.in",immediateRender:false}},{tj - .4:.3f});'
            f'tl.fromTo("#{i}ixs",{{opacity:0,scale:2.4,x:40,y:40}},{{opacity:1,scale:1.1,x:6,y:8,duration:.4,ease:"power3.in",immediateRender:false}},{tj - .4:.3f});'
            f'tl.fromTo("#{i}rg{j}",{{scale:1,opacity:1,borderColor:"{c2}"}},{{scale:5,opacity:0,duration:.9,ease:"power2.out",immediateRender:false}},{tj:.3f});'
            f'tl.fromTo("#{i}in",{{y:0}},{{y:5,duration:.05,yoyo:true,repeat:3}},{tj:.3f});')
        s.sfx(tj, "slam", -24)
