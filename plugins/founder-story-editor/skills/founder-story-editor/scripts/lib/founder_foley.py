"""Spot recordings from a local sound library and mix them at their picture cues."""

import csv
import io
import json
import math
import re
import subprocess
from pathlib import Path

from .founder_tools import ffmpeg

AUDIO = {".wav", ".aif", ".aiff", ".flac", ".mp3", ".ogg", ".opus", ".m4a", ".aac"}
TAGS = {"keys": ("keyboard", "typing", "keystroke", "keys"), "air": ("air", "cabin", "ambience", "wind"),
        "lift": ("lift", "swell", "riser"), "click": ("click", "tap", "switch"),
        "whoosh": ("whoosh", "swoosh", "swish"), "impact": ("impact", "thump", "hit")}


def catalog(directory):
    root = Path(directory).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Choose the folder containing your sound effects.")
    return {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*"))
            if p.suffix.lower() in AUDIO and not any(s.startswith(".") for s in p.relative_to(root).parts)
            and p.is_file() and p.resolve().is_relative_to(root)}


def bind(beats, directory, brief, effects=True):
    if not effects:
        return {}
    files = catalog(directory) if directory else {}
    selected = {}
    for i, beat in enumerate(beats):
        spec = brief["beats"][i] if brief else {}
        requested = spec.get("effect_file")
        name = None
        if requested is not None:
            if not isinstance(requested, str) or requested not in files:
                raise ValueError("Choose an exact relative filename from sfx-catalog and pass its folder with --sfx-library.")
            name = requested
        elif beat.get("effect") and files:
            tokens = TAGS.get(beat["effect"], ())
            def weight(candidate):
                words = re.findall(r"[a-z0-9]+", str(Path(candidate).with_suffix("")).casefold())
                return sum(len(tokens)-idx for idx,t in enumerate(tokens) if t in words)
            ranked = sorted(files, key=lambda n: (-weight(n), n))
            if ranked and weight(ranked[0]):
                name = ranked[0]
        if not name and beat.get("effect") in {"click","whoosh","impact"}:
            raise ValueError(f"Choose a local {beat['effect']} recording from sfx-catalog.")
        if name:
            def number(key, default, low, high):
                n = spec.get(key, default)
                if isinstance(n,bool) or not isinstance(n,(float,int)) or not math.isfinite(n) or not low <= n <= high:
                    raise ValueError(f"Choose {key} between {low:g} and {high:g}.")
                return n
            key = f"effect_{i+1:02d}"
            beat.update(sample=name, asset=key, effect=beat.get("effect") or "custom",
                        effect_in=number("effect_in",0,0,86400), effect_seconds=number("effect_seconds",.65,.03,30),
                        effect_level_db=number("effect_level_db",-23,-60,-10), effect_offset=number("effect_offset",0,-2,2))
            path = files[name]
            receipt = path.parent / "source.json"
            if path.parent.name.startswith("openverse-") and receipt.is_file():
                from .founder_openverse import CC0, checksum
                origin = json.loads(receipt.read_bytes())
                if (origin.get("file") != path.name or origin.get("license_url") != CC0
                        or origin.get("sha256") != checksum(path)):
                    raise ValueError("The recording no longer matches its Openverse receipt.")
                beat["sample_source"] = {key: origin[key] for key in ("title", "creator", "source", "license", "license_url", "openverse")}
            selected[key] = path
    return selected


def mix(stage, score, files, audio):
    from . import founder_synthesis as synth
    events = [b for b in score["beats"] if b.get("asset")]
    if not events:
        synth.effects(stage / "effects.wav", score)
        return
    base = stage / "synth.wav"
    synth.effects(base, {**score, "beats":[b for b in score["beats"] if not b.get("asset")]})
    inputs, filters, labels = ["-i", base], [], ["[0:a]"]
    for i, beat in enumerate(events, 1):
        at = beat["at"] + beat["effect_offset"]
        if not 0 <= at < score["duration"]:
            raise ValueError(f"The effect at {beat['quote']} starts outside this edit.")
        length = min(beat["effect_seconds"], score["duration"]-at)
        spec = ["-ss", str(beat["effect_in"]), "-t", f"{length:.6f}", "-i", str(files[beat["asset"]])]
        check = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-nostats", *spec, "-map","0:a:0",
                                "-af","volumedetect","-f","null","-"], capture_output=True,text=True)
        peak = re.search(r"max_volume:\s*([-\d.]+)\s*dB",check.stderr)
        if check.returncode or not peak or float(peak[1]) <= -90:
            raise ValueError(f"The selected excerpt of {beat['sample']} has no usable sound.")
        inputs += spec
        gain = beat["effect_level_db"] - float(peak[1])
        fade = min(.035,length/3)
        filters.append(f"[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,"
                       f"volume={gain:.3f}dB,afade=in:d={min(.004,fade)},afade=out:st={length-fade}:d={fade},"
                       f"adelay={round(at*48000)}S:all=1[s{i}]")
        labels.append(f"[s{i}]")
    filters.append("".join(labels)+f"amix=inputs={len(labels)}:duration=first:normalize=0[fx]")
    audio([*inputs,"-filter_complex",";".join(filters),"-map","[fx]","-ar","48000","-ac","2",
           "-c:a","pcm_s16le",stage/"effects.wav"])
    base.unlink()


def cue_sheet(score):
    buffer = io.StringIO(newline="")
    out = csv.writer(buffer)
    out.writerow(("edit_seconds","quote","mood","score_gain_db","effect","effect_seconds_on_timeline","sample","peak_target_dbfs","source","license"))
    for beat in score["beats"]:
        at = beat["at"]
        fx_at = round(at+beat.get("effect_offset",0),4) if beat.get("effect") and at is not None else ""
        out.writerow((at if at is not None else "",beat["quote"],beat["mood"],beat["gain_db"],beat.get("effect") or "",
                      fx_at,beat.get("sample") or ("procedural" if beat.get("effect") else ""),beat.get("effect_level_db",""),
                      beat.get("sample_source",{}).get("source",""),beat.get("sample_source",{}).get("license","")))
    return buffer.getvalue()
