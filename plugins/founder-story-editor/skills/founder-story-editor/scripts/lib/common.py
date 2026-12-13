"""Shared helpers for the Video Studio engine: paths, ffmpeg, project loading, anchors."""
import json, os, re, subprocess, shutil, wave

ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VS_HOME = os.path.expanduser(os.environ.get("VIDEO_STUDIO_HOME", "~/.video-studio"))
VENV_PY = os.path.join(VS_HOME, "venv", "bin", "python")
DEEPFILTER = os.path.join(VS_HOME, "tools", "deep-filter")
FPS, SR = 30, 48000
BRAND = {"red": "#e90d41", "ink": "#1A1A1A", "dark": "#0F0F10", "font": "Rethink Sans"}
VERSION_LABELS = {"clean": "v1 clean", "cards": "v2 story cards", "stage": "v3 stage lab", "kinetic": "v4 kinetic", "fast": "v5 fast cut"}
ALL_VERSIONS = ["clean", "cards", "stage", "kinetic", "fast"]
# which scene types each version uses by default (a scene can override with "versions": [...])
VERSION_SCENES = {
    "clean":   {"tag", "end"},
    "cards":   {"tag", "title", "stamp", "stat", "checklist", "price", "cta", "end"},
    "stage":   {"tag", "title", "diagram", "stat", "checklist", "price", "cta", "end"},
    "kinetic": {"tag", "title", "stamp", "quote", "stat", "price", "cta", "end", "broll", "pop", "timer", "mood"},
    # fast cut: the social-ad editor's style (Ad concept 4): B-roll every few seconds, pop words, countdown hook,
    # grey "bad news" moments, cream boards, hard cuts and strong punch-ins
    "fast":    {"tag", "stamp", "quote", "stat", "price", "cta", "end", "broll", "pop", "timer", "mood"},
}
for _v in ("cards", "stage"):
    VERSION_SCENES[_v] |= {"broll"}
# minimal-reel moves (1.3.3): floating UI cards, diamond bullets, tilted screen mockups, growth lines, chapter titles, 3D stickers
VERSION_SCENES["cards"] |= {"uicard", "bullets", "growth", "sticker", "mockup"}
VERSION_SCENES["stage"] |= {"bullets", "growth", "chapter", "mockup"}
VERSION_SCENES["kinetic"] |= {"uicard", "bullets", "mockup", "growth", "chapter", "sticker"}
VERSION_SCENES["fast"] |= {"uicard", "bullets", "mockup", "growth", "chapter", "sticker"}
# effects (1.5): one-off picture moves (freeze, spotlight, bars, flash...) belong to the edit, so every version keeps them
for _v in VERSION_SCENES:
    VERSION_SCENES[_v] |= {"fx"}


def sh(args, **kw):
    """Run a command, raise with stderr on failure."""
    r = subprocess.run(args, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, args[:6]))}...\n{r.stderr[-2000:]}")
    return r.stdout


def probe(path):
    out = json.loads(sh(["ffprobe", "-v", "error", "-show_entries",
                         "stream=index,codec_type,width,height,r_frame_rate:stream_side_data=rotation:format=duration",
                         "-of", "json", path]))
    v = [s for s in out["streams"] if s["codec_type"] == "video"][0]
    num, den = v["r_frame_rate"].split("/")
    w, h = int(v["width"]), int(v["height"])
    rot = next((int(d.get("rotation", 0)) for d in v.get("side_data_list", []) if "rotation" in d), 0)
    if abs(rot) % 180 == 90:   # phone videos stored sideways with a rotate flag: ffmpeg decodes them upright
        w, h = h, w
    return {"width": w, "height": h, "fps": float(num) / float(den),
            "duration": float(out["format"]["duration"]),
            "audio_tracks": len([s for s in out["streams"] if s["codec_type"] == "audio"])}


# what `vs.py init` wrote before 1.6.11: in an older project these values are the init's, not the editor's choice,
# so a preset that sets the key wins over them (otherwise "preset": "youtube" never got its calm music or bar-off)
INIT_DEFAULTS = {"grade": "A", "music": {"mood": "bright", "level_db": -18}, "progress_bar": True, "auto_framing": True}


def apply_presets(cfg):
    """Project settings over preset defaults: "preset": "hype" or ["ad", "urgent"] (later presets win; the project wins over all,
    except values an older `vs.py init` wrote by itself, see INIT_DEFAULTS). Nested dicts (music, fx) merge one level deep."""
    names = cfg.get("preset") or []
    names = [names] if isinstance(names, str) else names
    if not names:
        return cfg
    lib = json.load(open(os.path.join(ENGINE, "presets.json")))
    out = {}
    for n in names:
        if n not in lib: raise KeyError(f"unknown preset \"{n}\" (presets: {', '.join(k for k in lib if not k.startswith('_'))})")
        for k, v in lib[n].items():
            if k.startswith("_"): continue
            out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    for k, v in cfg.items():
        if k in out and v == INIT_DEFAULTS.get(k, object()): continue
        out[k] = {**out.get(k, {}), **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class Project:
    """A project folder: project.json + work/ + outputs."""

    def __init__(self, path):
        self.file = os.path.abspath(path if path.endswith(".json") else os.path.join(path, "project.json"))
        self.dir = os.path.dirname(self.file)
        self.raw = json.load(open(self.file))
        self.cfg = apply_presets(self.raw)
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.work, exist_ok=True)
        info = self.cfg.get("probe") or probe(self.cfg["source"])
        self.src_w, self.src_h = info["width"], info["height"]
        vertical = self.src_h > self.src_w
        self.orient = self.cfg.get("orientation", "auto")
        if self.orient == "auto":
            self.orient = "vertical" if vertical else "horizontal"
        self.W, self.H = (1080, 1920) if self.orient == "vertical" else (1920, 1080)

    version = None  # clean | cards | stage | kinetic (None = single render)

    def p(self, *parts):
        """Shared files: transcript, cut, words, voice."""
        return os.path.join(self.work, *parts)

    def pv(self, *parts):
        """Per-version files: overlay config, frames, music, mix, checks."""
        d = self.work if not self.version else os.path.join(self.work, f"v-{self.version}")
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, *parts)

    def save(self):
        json.dump(self.raw, open(self.file, "w"), indent=2)   # never bake the preset's values into project.json

    @property
    def out_path(self):
        name = self.cfg.get("output") or (re.sub(r"[^\w\- ]", "", self.cfg.get("title", "edit")).strip() + " - edited.mp4")
        if self.version:
            name = name[:-4] + f" - {VERSION_LABELS.get(self.version, self.version)}.mp4"
        return name if os.path.isabs(name) else os.path.join(self.dir, name)


def load_wav(path):
    import numpy as np
    w = wave.open(path)
    return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768, w.getframerate()


def write_wav(path, a, sr=SR):
    import numpy as np
    w = wave.open(path, "w"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()


def env_db(a, sr, win_s=0.01):
    """Short-time energy in dB, one value per win_s."""
    import numpy as np
    win = int(win_s * sr)
    return 20 * np.log10(np.sqrt(np.convolve(a ** 2, np.ones(win) / win, mode="same")) + 1e-9)[::win]


def norm(w):
    return re.sub(r"[^\w']", "", w).lower()


class Anchors:
    """Resolve anchors against the cut's word timings.

    Anchor forms (all accept "offset": seconds):
      12.5                                   -> output seconds
      {"t": 12.5}                            -> output seconds
      {"word": "laptop"}                     -> first word match
      {"phrase": "bring your laptop"}        -> start of first matching phrase
      {"word": "What", "after": <anchor>}    -> first match at/after another anchor
      {"word": "what", "nth": 3}             -> third occurrence
      {"end": <anchor>}                      -> end time of the anchored word
      {"src": 45.2}                          -> source time mapped through the cut
    """

    def __init__(self, words, pieces=None):
        self.words = words
        self.pieces = pieces or []

    def src_to_out(self, src):
        for p in self.pieces:
            if p["a"] - 1e-6 <= src < p["b"] + 1e-6:
                return p["out"] + (src - p["a"])
        nxt = [p for p in self.pieces if p["a"] > src]
        return nxt[0]["out"] if nxt else (self.pieces[-1]["out"] if self.pieces else 0.0)

    def _find(self, toks, after, nth):
        n = 0
        for i in range(len(self.words) - len(toks) + 1):
            if self.words[i]["s"] < after - 1e-6:
                continue
            if all(norm(self.words[i + k]["w"]) == toks[k] for k in range(len(toks))):
                n += 1
                if n == nth:
                    return i
        raise KeyError(f"anchor not found: {' '.join(toks)} after {after:.2f}s (#{nth})")

    def __call__(self, a):
        if a is None:
            return None
        if isinstance(a, (int, float)):
            return float(a)
        off = a.get("offset", 0.0)
        if "t" in a:
            return a["t"] + off
        if "src" in a:
            return self.src_to_out(a["src"]) + off
        if "end" in a:
            inner = a["end"]
            t = self(inner)
            i = min(range(len(self.words)), key=lambda k: abs(self.words[k]["s"] - t))
            return self.words[i]["e"] + off
        after = self(a["after"]) if "after" in a else 0.0
        toks = [norm(x) for x in (a.get("phrase") or a["word"]).split()]
        i = self._find(toks, after, a.get("nth", 1))
        return self.words[i]["s"] + off


def find_python():
    return VENV_PY if os.path.exists(VENV_PY) else shutil.which("python3")
