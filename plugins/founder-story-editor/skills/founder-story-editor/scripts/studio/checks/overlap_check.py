#!/usr/bin/env python3
"""overlap_check.py: no-overlap + rounded-card gate for studio reels.

  python3 -m studio.checks.overlap_check <spec.json> [film.mp4] [--fps 4]   (or `edit.py studio check SPEC FILM`)

Rule 1 (no overlaps): nothing may touch or cover the face card; 40 px clear around it. For every held card / split position
in face_track (skipping 0.6 s after each move), the 8-40 px band OUTSIDE the card edge must be plain world (smooth gradient
+ the card's own soft shadow). Sharp edges or bright pixels in that band = a chip, label, window or caption crossing the card.
Rule 2 (rounded, filled): the 6 px strip just INSIDE each straight edge must be video, not the dark card colour (a gap there
means the video does not fill the card and its own square corners show).
Writes <spec>.overlap.json; exits 1 on FAIL. Each FAIL lists the time, the side and a crop saved next to the json.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

BAND_IN, BAND_OUT, SETTLE = 8, 40, 0.6


def _times(spec, sp):
    """face_track times may be word refs ("Finland", "word#2+0.2"): resolve them from the spec's words file"""
    ft = [dict(f) for f in spec.get("face_track", [])]
    if any(isinstance(f.get("t"), str) for f in ft):
        import re
        wf = Path(spec["words"]); wf = wf if wf.is_absolute() else Path(sp).parent / wf
        words = json.load(open(wf))["words"]
        norm = lambda x: re.sub(r"[^\w.']", "", x.lower()).strip(".")
        for f in ft:
            if not isinstance(f.get("t"), str): continue
            m = re.match(r"^(.+?)(?:#(\d+))?([+-][0-9.]+)?$", f["t"]); k = int(m.group(2) or 1); n = 0
            for w in words:
                if norm(w["word"]) == norm(m.group(1)):
                    n += 1
                    if n == k: f["t"] = w["start"] + float(m.group(3) or 0); break
            if isinstance(f["t"], str): f["t"] = -1
    return ft


def boxes(spec, sp="."):
    """[(t0, t1, (l,t,w,h))] held face-card boxes"""
    ft = sorted([f for f in _times(spec, sp) if isinstance(f.get("t"), (int, float)) and f["t"] >= 0], key=lambda f: f["t"]); dur = spec["dur"]; out = []
    for n, f in enumerate(ft):
        t1 = next((g["t"] for g in ft[n + 1:] if g["t"] > f["t"] and g["mode"] not in ("wash", "angle")), dur)   # angle = same card box, closer framing
        if f["mode"] == "card": b = f["box"]
        elif f["mode"] == "split":
            top = f.get("top", 960); m = f.get("margin", 24); b = [m, top, 1080 - 2 * m, 1920 - top - m]
        else: continue
        t0 = f["t"] + max(SETTLE, f.get("d", .5) + .15)
        if t1 - t0 > .2: out.append((t0, t1 - .15, tuple(b)))
    return out


def frame(video, t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(np.float32) if len(raw) == 1920 * 1080 * 3 else None


def grad(g):
    gx = np.abs(np.diff(g, axis=1))[:-1, :]; gy = np.abs(np.diff(g, axis=0))[:, :-1]
    return np.maximum(gx, gy)


def world_info(spec, sp="."):
    """(bg luminance, light?, grid?) of the spec's world, from the brand kit"""
    try:
        from studio.engine import load_brand
        from studio.brand_world import worlds
        prof, _ = load_brand(spec, sp)
        w = worlds(prof)[spec.get("world", "brand-ink")]; h = w["bg"].lstrip("#")
        lum = sum(int(h[i:i + 2], 16) for i in (0, 2, 4)) / 3
        return lum, bool(w["light"]), bool(w.get("grid"))
    except Exception as e:
        print("overlap_check: world unknown, assuming a dark world:", e)
        return 12.0, False, False


WORLD = (12.0, False, False)


def check(img, b):
    l, t, w, h = b; g = img.mean(axis=2); bad = []
    bg_lum, light, grid = WORLD
    if grid:   # thin grid lines are world, not objects: a 5 px median removes 1-2 px lines, keeps chips / windows / text blocks
        from scipy.ndimage import median_filter
        G = grad(median_filter(g, size=5))
    else:
        G = grad(g)
    r = 60   # skip the rounded corner zones
    sides = {"top": (slice(max(0, t - BAND_OUT), max(0, t - BAND_IN)), slice(l + r, l + w - r)),
             "bottom": (slice(min(1919, t + h + BAND_IN), min(1919, t + h + BAND_OUT)), slice(l + r, l + w - r)),
             "left": (slice(t + r, t + h - r), slice(max(0, l - BAND_OUT), max(0, l - BAND_IN))),
             "right": (slice(t + r, t + h - r), slice(min(1079, l + w + BAND_IN), min(1079, l + w + BAND_OUT)))}
    for side, (ys, xs) in sides.items():
        band = G[ys, xs]; lum = g[ys, xs]
        if band.size == 0: continue                     # card touches the frame edge (split margin) -> nothing outside
        edges = float((band > 18).mean())
        # dark world: a bright pixel = an object. light world: an object = far from the paper colour (card shadow stays < ~70 off)
        bright = float((lum > 150).mean()) if not light else float((np.abs(lum - bg_lum) > 150).mean())   # soft drop shadows of dark panels stay under ~140 off; objects show as edges
        if edges > .006 or bright > .01: bad.append(dict(side=side, edges=round(edges, 4), bright=round(bright, 4), kind="overlap"))
    inner = {"top": img[t + 2:t + 8, l + r:l + w - r], "bottom": img[t + h - 8:t + h - 2, l + r:l + w - r],
             "left": img[t + r:t + h - r, l + 2:l + 8], "right": img[t + r:t + h - r, l + w - 8:l + w - 2]}
    # the same strip 14-20 px further in: dark footage (a dark wall at the frame edge) continues there; a gap does not
    deeper = {"top": img[t + 16:t + 22, l + r:l + w - r], "bottom": img[t + h - 22:t + h - 16, l + r:l + w - r],
              "left": img[t + r:t + h - r, l + 16:l + 22], "right": img[t + r:t + h - r, l + w - 22:l + w - 16]}
    for side, px in inner.items():
        if px.size == 0: continue
        dark = float((px.max(axis=2) < 22).mean())
        if dark > .6 and abs(float(px.mean()) - float(deeper[side].mean())) > 6:
            bad.append(dict(side=side, dark=round(dark, 3), kind="gap (video does not fill the card)"))
    return bad


def main():
    a = sys.argv[1:]; sp = Path(a[0]); spec = json.load(open(sp))
    fps = float(a[a.index("--fps") + 1]) if "--fps" in a else 4.0
    vid = next((x for x in a[1:] if x.endswith((".mp4", ".mov"))), None) or (sp.parent / spec["out"]).resolve()
    global WORLD; WORLD = world_info(spec, sp)
    if not Path(vid).exists():                       # a failed render must never "PASS" with nothing checked
        print(f"overlap_check: FAIL  (video not found: {vid})"); sys.exit(1)
    res = []; fails = 0
    for t0, t1, b in boxes(spec, sp):
        t = t0
        while t < t1:
            img = frame(vid, t); n_read = globals().get("n_read", 0) + (img is not None); globals()["n_read"] = n_read
            if img is not None:
                bad = check(img, b)
                if bad:
                    fails += 1; res.append(dict(t=round(t, 2), box=b, problems=bad))
                    l, tp, w, h = b; y0, x0 = max(0, tp - 120), max(0, l - 80)
                    from PIL import Image
                    Image.fromarray(img[y0:min(1920, tp + h + 120), x0:min(1080, l + w + 80)].astype(np.uint8)).save(sp.with_suffix(f".overlap_{t:.2f}.jpg"))
            t += 1 / fps
    if boxes(spec, sp) and not globals().get("n_read"):
        print("overlap_check: FAIL  (no frames could be read)"); sys.exit(1)
    out = dict(result="FAIL" if fails else "PASS", checked=len(boxes(spec, sp)), fails=res[:40])
    json.dump(out, open(sp.with_suffix(".overlap.json"), "w"), indent=1)
    for r in res[:12]: print(f"  {r['t']:6.2f}s  " + "; ".join(f"{p['side']} {p['kind']}" for p in r["problems"]))
    print(f"overlap_check: {out['result']}  ({len(res)} bad frames over {out['checked']} held card positions)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
