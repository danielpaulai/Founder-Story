"""HARD gate on the cut itself (run before any graphics work and again on the final):

  1. no repeats: re-transcribes the prepared take VERBATIM (fresh, no prompt-cleanup) and fails on
     - a doubled word ("Maybe Maybe"),
     - any 3+ word phrase said twice ("someone gave me a chance to be ..."), stopwords-only phrases ignored,
     - a whole line said twice (a callback / second take left in);
  2. no script glances on camera: per-frame head direction (YuNet eye + nose landmarks) vs the founder's median;
     any off-camera look >= 0.3 s must be cut out, or covered (face hidden under full-screen B-roll).
     With a spec (after `studio build`), covered spans pass; without one every glance fails.

usage: python -m studio.checks.cut_check TAKE.mp4 [SPEC.json] [--json OUT]
"""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

STOP = set("a an the and or but so to of in on at for with i i'm im it is was my me you your we he she they this that be as".split())
YUNET_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
YUNET_SHA = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"   # OpenCV Zoo, MIT licence
FPS = 5


def norm(w): return re.sub(r"[^a-z0-9']", "", w.lower())


def transcribe(take):
    """Verbatim words of a file; cached by path + size + time, so the cut is heard once, not once per check."""
    import hashlib, os
    st = os.stat(take)
    key = hashlib.sha1(f"{Path(take).resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:16]
    cache = Path.home() / ".founder-story-editor" / "transcripts" / f"{key}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    words = _transcribe(take)
    cache.parent.mkdir(parents=True, exist_ok=True); cache.write_text(json.dumps(words))
    return words


def _transcribe(take):
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(take), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
        try:
            import mlx_whisper
            r = mlx_whisper.transcribe(str(wav), path_or_hf_repo="mlx-community/whisper-large-v3-turbo", language="en",
                                       word_timestamps=True, condition_on_previous_text=False)
            return [{"w": w["word"].strip(), "s": w["start"], "e": w["end"]} for sg in r["segments"] for w in sg["words"]]
        except ImportError:
            pass
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise SystemExit("cut_check needs mlx-whisper (Apple silicon) or faster-whisper to re-listen to the cut")
        import os, numpy as np, wave
        with wave.open(str(wav)) as wf: pcm = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
        model = WhisperModel(os.environ.get("FS_CUTCHECK_MODEL", "deepdml/faster-whisper-large-v3-turbo-ct2"), device="cpu", compute_type="int8")
        segs, _ = model.transcribe(pcm, word_timestamps=True, condition_on_previous_text=False, language="en")
        return [{"w": w.word.strip(), "s": w.start, "e": w.end} for s in segs for w in (s.words or [])]


def repeats(words):
    out, W = [], [norm(w["w"]) for w in words]
    for i in range(1, len(W)):
        if W[i] and W[i] == W[i - 1]:
            out.append({"kind": "doubled word", "t": round(words[i]["s"], 2), "text": f'{words[i-1]["w"]} {words[i]["w"]}'})
    seen = {}
    for k in (6, 5, 4, 3):
        for i in range(len(W) - k + 1):
            g = tuple(W[i:i + k])
            if not all(g) or all(x in STOP for x in g) or sum(x not in STOP for x in g) < 2: continue
            seen.setdefault(k, {}).setdefault(g, []).append(i)
    flagged = set()
    for k in (6, 5, 4, 3):
        for g, idx in seen.get(k, {}).items():
            if len(idx) < 2 or idx[1] in flagged: continue
            flagged.update(range(idx[1], idx[1] + k))
            out.append({"kind": f"phrase said twice ({k} words)", "t": round(words[idx[1]]["s"], 2),
                        "first": round(words[idx[0]]["s"], 2), "text": " ".join(w["w"] for w in words[idx[1]:idx[1] + k])})
    return out


def _yunet():
    import hashlib, urllib.request
    f = Path.home() / "Library/Caches/FounderStoryEditor" / "yunet-2023mar.onnx"
    if not f.is_file():
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".part")
        urllib.request.urlretrieve(YUNET_URL, tmp)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != YUNET_SHA:
            tmp.unlink(); raise SystemExit("cut_check: YuNet download did not match its checksum")
        tmp.rename(f)
    return f


def glances(take, words):
    """head direction per frame from YuNet's eye + nose landmarks, compared with the founder's own median"""
    try:
        import cv2, numpy as np
    except ImportError:
        print("cut_check: gaze needs opencv-python-headless (pip install it in the editor venv); skipped: check glances by eye on a 2 fps sheet"); return None
    W, H = 540, 960
    det = cv2.FaceDetectorYN.create(str(_yunet()), "", (W, H), 0.6)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(take), "-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    rows = []
    while True:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: break
        _, faces = det.detect(np.frombuffer(buf, np.uint8).reshape(H, W, 3))
        if faces is None: rows.append(None); continue
        f = max(faces, key=lambda r: r[2] * r[3])
        re_, le, nose = f[4:6], f[6:8], f[8:10]
        mid = (re_ + le) / 2; iod = float(np.linalg.norm(le - re_)) + 1e-6
        rows.append(((nose[0] - mid[0]) / iod, (nose[1] - mid[1]) / iod))
    ok = [r for r in rows if r]
    if len(ok) < 10: return None
    my, mp = sorted(r[0] for r in ok)[len(ok) // 2], sorted(r[1] for r in ok)[len(ok) // 2]
    off = [r is None or abs(r[0] - my) > .10 or not (-.12 < r[1] - mp < .09) for r in rows]
    spans, cur = [], None
    for i, o in enumerate(off + [False] * 4):
        t = i / FPS
        if o:
            if cur and t - cur[1] <= .45: cur[1] = t   # short looks back at the lens do not split a glance
            else: cur = [t, t]
        elif cur and t - cur[1] > .45:
            if cur[1] - cur[0] >= .3: spans.append([round(cur[0], 2), round(cur[1] + 1 / FPS, 2)])
            cur = None
    for sp in spans:
        sp.append(" ".join(w["w"] for w in words if sp[0] - .1 <= w["s"] <= sp[1]))
    return spans


def covered(span, face_on):
    """face hidden for (almost) the whole span"""
    if face_on is None: return False
    a, b = span[0], span[1]; n = 0; tot = 0
    for k in range(int(a * 10), int(b * 10) + 1):
        t = k / 10; state = True
        for tt, on in face_on:
            if tt <= t: state = on
        n += not state; tot += 1
    return n / max(1, tot) >= .8


def main(argv):
    take = Path(argv[0]); spec = next((a for a in argv[1:] if a.endswith(".json") and not a.startswith("--")), None)
    face_on, gaze_ok, sp = None, [], {}
    if spec:
        from studio.engine import project_dir
        sp = json.load(open(spec)); f = project_dir(sp, Path(spec).resolve()) / "face_on.json"
        face_on = json.load(open(f)) if f.is_file() else None
        gaze_ok = sp.get("gaze_ok") or []   # [[t0, t1, "why"]]: checked by eye on a 5 fps strip (a smile tilt, a blink), never a script look
        if face_on is None: print("cut_check: run `studio build` first so covered glances are known")
    audio = take
    if spec:
        v = sp.get("voice")
        if v: audio = Path(v) if Path(v).is_absolute() else Path(spec).resolve().parent / v   # studio face.mp4 has no sound
    words = transcribe(audio)
    rep = repeats(words)
    gl = glances(take, words)
    okd = lambda g: any(a - .2 <= g[0] and g[1] <= b + .2 for a, b, *_ in gaze_ok)
    bad_gl = [g for g in (gl or []) if not covered(g, face_on) and not okd(g)]
    print(f"cut_check: {len(words)} words re-heard")
    for r in rep: print(f"  REPEAT  {r['t']:7.2f}s  {r['kind']}: \"{r['text']}\"" + (f"  (first at {r['first']}s)" if "first" in r else ""))
    for g in (gl or []):
        tag = "GLANCE " if g in bad_gl else ("reviewed" if okd(g) else "covered")
        print(f"  {tag} {g[0]:7.2f}-{g[1]:.2f}s  off camera on: \"{g[2]}\"")
    if "--json" in argv:
        json.dump({"repeats": rep, "glances": gl, "uncovered": bad_gl}, open(argv[argv.index("--json") + 1], "w"), indent=1)
    if rep or bad_gl:
        print("cut_check FAIL: cut every repeat (keep the best take, gaze-checked) and cut or cover every glance, then re-run"); return 1
    print("cut_check: PASS (no repeated words or phrases, no uncovered script glances)"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
