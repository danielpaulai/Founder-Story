"""words.py: get a Founder Story project ready for the studio lane (`edit.py studio prep PROJECT`).

Writes into PROJECT/studio/ (or --out):
  face.mp4      the take, 1080x1920 30 fps, no audio (optionally only --from..--to, times rebased to 0)
  voice48.wav   the take's sound at 48 kHz stereo (the mix reads it)
  words.json    {"words": [{"word", "start", "end"}]} with the transcript's punctuation (engine format)
  face.json     {"face_box": "x0,y0,x1,y1"} (0-1 of the frame, forehead..chin) from Apple Vision, OpenCV or a default
  brand/        the project's brand kit: brand.json, heading.ttf, heading-italic.ttf, body.ttf, logo.png
  spec.json     a starter spec (one card + split + full face track, pill captions, no beats yet) to write beats into
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SWIFT = r"""
import Foundation
import Vision
import AppKit
// prints "x0,y0,x1,y1" (0-1, top-left origin) of the largest face in each image path given
for path in CommandLine.arguments.dropFirst() {
  guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("none"); continue }
  let req = VNDetectFaceRectanglesRequest()
  try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
  let faces = (req.results ?? []).sorted { $0.boundingBox.width * $0.boundingBox.height > $1.boundingBox.width * $1.boundingBox.height }
  if let f = faces.first?.boundingBox {
    print(String(format: "%.4f,%.4f,%.4f,%.4f", f.minX, 1 - f.maxY, f.maxX, 1 - f.minY))
  } else { print("none") }
}
"""
DEFAULT_BOX = "0.33,0.33,0.62,0.53"


def to_engine(words, t0=0.0, t1=None):
    """[{w, s, e}] (Founder Story take.words) -> engine words, clipped to t0..t1 and rebased to 0"""
    out = []
    for x in words:
        w, s, e = (x.get("w") or x.get("word") or "").strip(), float(x.get("s", x.get("start", 0))), float(x.get("e", x.get("end", 0)))
        if not w or s < t0 - .01 or (t1 is not None and e > t1 + .01): continue
        out.append({"word": w, "start": round(s - t0, 3), "end": round(e - t0, 3)})
    return {"words": out}


def _vision_helper():
    if sys.platform != "darwin" or not shutil.which("xcrun"):
        return None
    import hashlib
    tag = hashlib.sha256(SWIFT.encode()).hexdigest()[:16]
    cache = Path.home() / "Library/Caches/FounderStoryEditor" / ("facebox-" + tag)
    binary = cache / "facebox"
    if binary.is_file():
        return binary
    try:
        cache.mkdir(parents=True, exist_ok=True)
        src = cache / "facebox.swift"; src.write_text(SWIFT)
        subprocess.run(["xcrun", "swiftc", "-O", str(src), "-o", str(binary)], capture_output=True, check=True, timeout=120)
        return binary
    except (OSError, subprocess.SubprocessError):
        return None


def face_box(video, duration, samples=5):
    """median face box over a few frames: Apple Vision (macOS), else OpenCV if installed, else a default (with a warning)"""
    with tempfile.TemporaryDirectory() as tmp:
        frames = []
        for k in range(samples):
            f = Path(tmp) / f"f{k}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{duration * (k + .5) / samples:.2f}", "-i", str(video), "-frames:v", "1", str(f)])
            if f.exists(): frames.append(f)
        boxes = []
        helper = _vision_helper()
        if helper and frames:
            r = subprocess.run([str(helper), *map(str, frames)], capture_output=True, text=True)
            boxes = [[float(v) for v in ln.split(",")] for ln in r.stdout.split() if ln != "none"]
        if not boxes and frames:
            try:
                import cv2
                cc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
                for f in frames:
                    im = cv2.imread(str(f)); h, w = im.shape[:2]
                    d = cc.detectMultiScale(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 1.1, 5, minSize=(w // 10, w // 10))
                    if len(d):
                        x, y, fw, fh = max(d, key=lambda r: r[2] * r[3]); boxes.append([x / w, y / h, (x + fw) / w, (y + fh) / h])
            except ImportError:
                pass
    if not boxes:
        print("face box: no face found (no Apple Vision / OpenCV): using the default " + DEFAULT_BOX + "; set spec \"face_box\" if captions land on the face")
        return DEFAULT_BOX, "default"
    med = [sorted(b[i] for b in boxes)[len(boxes) // 2] for i in range(4)]
    return ",".join(f"{v:.3f}" for v in med), "vision" if helper else "opencv"


def starter_spec(dur, world):
    """a working skeleton: card face for the hook, split, full; pill captions; beats to be written"""
    return {
        "world": world, "dur": round(dur, 2), "brand": "brand", "face": "face.mp4", "voice": "voice48.wav", "words": "words.json",
        "out": "reel.mp4", "caption_style": "pill", "accent_words": [], "spell": {},
        "face_track": [
            {"t": 0, "mode": "full"},
            {"t": round(min(dur * .3, 8), 2), "mode": "split", "top": 900},
            {"t": round(min(dur * .6, 16), 2), "mode": "full"},
        ],
        "captions": [[0, round(dur, 2), "pill"]],
        "beats": [],
        "music": None,
    }


def prep(project, out=None, start=0.0, end=None, world="brand-ink"):
    project = Path(project).resolve()
    state = json.loads((project / "founder-story.json").read_text())
    take = state.get("take") or {}
    if not take.get("file") or not take.get("words"):
        raise SystemExit("prep needs a project with a prepared take and its words (run the normal prepare / transcribe steps first)")
    src = Path(take["file"]); src = src if src.is_absolute() else project / src
    dur_all = float((take.get("probe") or {}).get("duration") or 0)
    end = min(end, dur_all) if (end and dur_all) else (end or dur_all)
    dur = end - start
    d = Path(out).resolve() if out else project / "studio"
    d.mkdir(parents=True, exist_ok=True)
    cut = ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *cut, "-i", str(src), "-an", "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30",
                    "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-g", "30", "-keyint_min", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(d / "face.mp4")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *cut, "-i", str(src), "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(d / "voice48.wav")], check=True)
    words = to_engine(take["words"], start, end)
    (d / "words.json").write_text(json.dumps(words, indent=0))
    box, how = face_box(d / "face.mp4", dur)
    (d / "face.json").write_text(json.dumps({"face_box": box, "source": how}))
    # brand kit -> brand/ (engine reads brand.json + fonts + logo from here)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from lib import founder_brand as fb
    profile, assets = fb.selected(project, state)
    bd = d / "brand"; bd.mkdir(exist_ok=True)
    (bd / "brand.json").write_text(json.dumps(profile, indent=1))
    for name, data in assets.items():
        (bd / name).write_bytes(data)
    sp = d / "spec.json"
    if not sp.exists():
        spec = starter_spec(dur, world); spec["face_box"] = box
        sp.write_text(json.dumps(spec, indent=1))
    print(f"studio prep: {d}  ({dur:.1f}s, {len(words['words'])} words, face box {box} [{how}], brand {profile.get('name')})")
    print(f"next: write beats into {sp}, then `edit.py studio stills {sp} 2 5 8` and `edit.py studio all {sp}`")
    return d
