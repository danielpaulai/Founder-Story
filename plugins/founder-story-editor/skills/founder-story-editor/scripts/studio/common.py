"""Helpers shared by every studio scene module: escaping, the reel's project dir, asset copies, per-frame drivers."""
import hashlib
import json
import os
import shutil
import subprocess
from html import escape as _e
from pathlib import Path

from .brand_world import C  # noqa: F401  (re-exported for the scene modules)

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
LOGOS = ASSETS / "logos"          # optional extra marks: logos/<name>.png (+ <name>_white.png); logo:brand = the kit logo


def esc(x): return _e(str(x), quote=True)
def J(x): return json.dumps(x)
def P(x): return max(0.0, x)      # never a negative timeline position (GSAP would shift every earlier child)


def proj():
    p = os.environ.get("STUDIO_PROJ")
    if not p:
        raise SystemExit("studio: no project dir (the engine sets STUDIO_PROJ for each reel)")
    return Path(p)


def sync(src, dst):
    """copy unless dst is the SAME file (same size + mtime; copy2 keeps the mtime). Never 'copy when newer'."""
    src, dst = Path(src), Path(dst)
    if dst.exists():
        a, b = src.stat(), dst.stat()
        if a.st_size == b.st_size and abs(a.st_mtime - b.st_mtime) < 1:
            return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _dark_mark(p):
    try:
        from PIL import Image
        im = Image.open(p).convert("RGBA").resize((64, 64))
        px = [q for q in im.getdata() if q[3] > 128]
        return sum(.3 * q[0] + .59 * q[1] + .11 * q[2] for q in px) / max(1, len(px)) < 70
    except Exception:
        return False


def has_logo():
    return not (proj() / "assets" / "brand" / ".no-logo").exists()


def logo_path(name, dark=True):
    if name == "brand":
        p = proj() / "assets" / "brand" / "logo.png"
        if not p.exists():      # the logo is optional: a transparent 1 px stand-in keeps every scene building
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                                        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"))
            (p.parent / ".no-logo").touch()
            print("WARN this brand kit has no logo: the handle is shown instead")
        return p
    p, pw = LOGOS / (name + ".png"), LOGOS / (name + "_white.png")
    if dark and pw.exists() and p.exists() and _dark_mark(p):
        return pw
    return p


def asset(s, src, dark=True, sub="m"):
    """'assets/..' as is; 'logo:<name>' -> studio/assets/logos (white variant on dark when the mark is near-black),
    'logo:brand' -> the kit logo; any file path is copied into <proj>/assets/<sub>/ under a name unique to its source path.
    An animated webp/gif becomes an mp4 once (a seekable <video>, deterministic in the render)."""
    if not src:
        return ""
    src = str(src)
    if src.startswith(("assets/", "http", "data:")):
        return src
    if src.startswith("logo:"):
        p = logo_path(src[5:], dark)
        if src[5:] == "brand":
            return "assets/brand/logo.png"
    else:
        p = Path(s.rel(src))
    if not p.exists():
        raise SystemExit(f"studio: asset not found: {src}")
    tag = hashlib.sha1(str(p.resolve()).encode()).hexdigest()[:8]
    d = proj() / "assets" / sub
    d.mkdir(parents=True, exist_ok=True)
    if p.suffix.lower() in (".webp", ".gif"):
        try:
            from PIL import Image
            im = Image.open(p)
            n = getattr(im, "n_frames", 1)
        except Exception:
            n = 1
        if n > 1:
            dst = d / f"{tag}-{p.stem}.mp4"
            if not dst.exists():
                tmp = d / f"_{tag}_frames"
                tmp.mkdir(exist_ok=True)
                dur = 0
                for k in range(n):
                    im.seek(k)
                    im.convert("RGB").save(tmp / f"f{k:04d}.png")
                    dur += im.info.get("duration", 40)
                fps = max(5, min(60, round(n / max(.1, dur / 1000))))
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(tmp / "f%04d.png"), "-vf",
                                "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                                "-movflags", "+faststart", str(dst)], check=True)
                shutil.rmtree(tmp, ignore_errors=True)
            return f"assets/{sub}/{dst.name}"
    dst = d / f"{tag}-{p.name}"
    sync(p, dst)
    return f"assets/{sub}/{dst.name}"


def _drive(s, t0, t1, body, setup=""):
    """per-frame deterministic driver: `body` runs on every rendered frame with t (timeline seconds). A property
    SETTER is the hook, so it also works when the renderer seeks with events suppressed."""
    d = max(.05, t1 - t0)
    s.T("(function(){" + setup + "const F=function(t){" + body + "};let _v=0;const o={};"
        "Object.defineProperty(o,'v',{get(){return _v},set(x){_v=x;F(x)}});"
        f"tl.fromTo(o,{{v:{t0:.3f}}},{{v:{t0 + d:.3f},duration:{d:.3f},ease:'none',immediateRender:false}},{t0:.3f});}})();")


def _handles(col, size=16, off=-9, fill="#fff"):
    """four square selection handles on the corners of the parent box"""
    return "".join(f'<i class="hd" style="position:absolute;{a}:{off}px;{b}:{off}px;width:{size}px;height:{size}px;background:{fill};'
                   f'border:3px solid {col};border-radius:3px;display:block"></i>' for a in ("top", "bottom") for b in ("left", "right"))


def _font_px(s):
    """Silkscreen pixel font (OFL) + one @font-face per reel"""
    if getattr(s, "_px", False):
        return
    s.body.append('<style>@font-face{font-family:"PX";src:url("assets/fonts/Silkscreen-Regular.ttf") format("truetype")}'
                  '.px{font-family:"PX";text-transform:uppercase;letter-spacing:.02em}</style>')
    s._px = True


class _Rnd:
    """seeded LCG for hand-drawn jitter (Python side only, so every render is identical)"""
    def __init__(s, seed): s.x = (seed * 2654435761 + 12345) & 0xFFFFFFFF

    def __call__(s, a=-1.0, b=1.0):
        s.x = (1103515245 * s.x + 12345) & 0x7FFFFFFF
        return a + (b - a) * (s.x / 0x7FFFFFFF)
