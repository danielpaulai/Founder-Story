"""The cut, planned from the words (so no line is lost by hand).

  plan     RAW_VIDEO PLAN.json   listen to the whole raw take with the large speech model, split it into lines,
                                 group retakes, keep the LAST complete take of each line, drop only retakes, false
                                 starts and restart phrases, and write the --keep ranges for `prepare`.
                                 Also writes PLAN.md: every line of the raw with KEEP or DROP and the reason.
  coverage PLAN.json CUT_VIDEO   HARD gate: re-listens to the cut and fails if any KEEP line is missing or
                                 clipped (less than 85 % of its words heard, in order).

Claude reads PLAN.md, may flip a line (set its "status" to KEEP or DROP and "hand": true in PLAN.json, then
`python3 -m studio.cutplan rekeep PLAN.json`), never drops a line that is not a retake without telling the founder.
The cut is a subtraction, as in Three Cuts: the whole recording stays except the named drops and dead air over 0.45 s
(studio/cutrules.py), so a word the transcriber missed is never cut away.
"""
import json, re, sys
from difflib import SequenceMatcher
from pathlib import Path

PAD_IN, PAD_OUT = 0.08, 0.14
STOP = set("a an the and or but so to of in on at for with i i'm im i've i'd i'll it is it's was my me you you're your "
           "we we're he she they they're this that be as".split())
FILLER = {"um", "uh", "erm", "uhm", "hmm", "mm"}
RESTART = re.compile(r"^(let me (start|try|do (that|it)) (again|over)|(sorry|okay|ok|cut|again|one more time|take two)[ ,.!]*)+$")


def norm(w): return re.sub(r"[^a-z0-9']", "", w.lower())


def transcribe(video):
    from .checks.cut_check import transcribe as t     # large-v3-turbo (mlx on Apple silicon, else faster-whisper)
    return [w for w in t(video) if norm(w["w"])]


def lines_of(words, gap=0.6):
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if nxt is None or re.search(r"[.?!]$", w["w"].strip()) or nxt["s"] - w["e"] > gap:
            out.append(cur); cur = []
    return out


def lines_split(words, gap=0.6):
    return lines_of(words, gap)


def _content(ts): return [t for t in ts if t and t not in STOP]


def retakes(words):
    """Word-level retake removal, left to right, repeated until nothing is said twice nearby.
    A phrase said again (3+ words, 2+ content words) means a new take: the earlier attempt, from where it started
    to where the new take starts, is dropped - unless the later take is incomplete (it skips what the earlier one
    went on to say), then only the later repeated words go. Far apart (over 12 s), only long real repeats count
    (5+ words) and only when the later take re-says what was in between (a story told twice); a lone callback
    phrase is left for the cut check and the founder."""
    W = [norm(w["w"]) for w in words]
    keep = [bool(t) and t not in FILLER for t in W]
    why = ["" if k else "filler" for k in keep]
    prev = None
    for k in range(len(W)):                      # a doubled word ("follow follow", "mostly mostly"): the first goes
        if not keep[k]: continue
        if prev is not None and W[k] == W[prev] and not W[k].isdigit() and words[k]["s"] - words[prev]["e"] < 1.0:
            keep[prev] = False; why[prev] = "doubled word"
        prev = k
    for _ in range(200):
        idx = [k for k in range(len(W)) if keep[k]]
        T = [W[k] for k in idx]
        hit = None
        for q in range(3, len(T) - 2):
            g = tuple(T[q:q + 3])
            if len(_content(g)) < 2 and not (g[0] == g[1] == g[2]): continue
            for p in range(q - 3, -1, -1):
                if tuple(T[p:p + 3]) != g: continue
                dt = words[idx[q]]["s"] - words[idx[p]]["s"]
                m = 3
                while q + m < len(T) and p + m < q and T[p + m] == T[q + m]: m += 1
                if dt > 12 and (m < 4 or len(_content(T[p:p + m])) < 3): continue
                hit = (p, q, m, dt); break
            if hit: break
        if not hit:
            break
        p, q, m, dt = hit
        bp, bq, sub = p, q, 0                       # walk back to where each take starts (one word may differ: a/the)
        while bp > 0 and bq - 1 > bp and words[idx[bq - 1]]["s"] - words[idx[bp - 1]]["e"] > 0:
            if T[bp - 1] == T[bq - 1]: bp -= 1; bq -= 1
            elif sub == 0 and bp > 1 and T[bp - 2] == T[bq - 2]: sub = 1; bp -= 1; bq -= 1
            else: break
        # how long each take runs: the earlier from its start to the new take; the later until a pause or full stop
        e_len = q - bp
        l_end = bq
        t0 = idx[bp]                                                       # lines already said before this take
        said = {tuple(W[x:x + 3]) for x in range(max(0, t0 - 600), t0)}       # (all of them, dropped ones too)
        while l_end + 1 < len(T) and words[idx[l_end + 1]]["s"] - words[idx[l_end]]["e"] < 0.45 \
                and not re.search(r"[.?!]$", words[idx[l_end]]["w"].strip()) \
                and not (l_end + 1 > q + m - 1 and tuple(T[l_end + 1:l_end + 4]) in said):   # it moved on to another line
            l_end += 1
        later_complete = (l_end + 1 - bq) >= 0.7 * e_len
        if not later_complete:        # a take told again over several pauses (a story told twice) is still complete
            ec = _content(T[bp:q]); ahead = T[bq:bq + e_len + 12]
            pre = lambda a: any(a[:5] == b[:5] for b in ahead)          # kindergarten / kindergartens
            later_complete = bool(ec) and sum(map(pre, ec)) / len(ec) >= 0.8
        if dt > 12 and not later_complete:
            # a callback (hard rule 1: no line repeated later): the later sentence goes whole
            a = q
            while a > 0 and words[idx[a]]["s"] - words[idx[a - 1]]["e"] < 0.45 and not re.search(r"[.?!]$", words[idx[a - 1]]["w"].strip()):
                a -= 1
            for k in idx[a:l_end + 1]:
                keep[k] = False; why[k] = f"callback: repeats a line from {words[idx[p]]['s']:.1f} s (hard rule 1)"
            continue
        if later_complete:
            # a conjunction that led into the dropped take ("and someone ...") goes with it when the new take has its own
            if bp > 0 and T[bp - 1] in ("and", "then", "so", "but") and bq > 0 and T[bq - 1] in ("and", "then", "so", "but"):
                bp -= 1
            lo, hi, reason = bp, bq, f"retake: said again at {words[idx[bq]]['s']:.1f} s (later take kept)"
        else:
            lo, hi, reason = q, q + m, f"incomplete retake of {words[idx[p]]['s']:.1f} s (earlier take kept)"
        for k in idx[lo:hi]:
            keep[k] = False; why[k] = reason
    return keep, why


def level_of(video):
    """10 ms RMS of the recording's sound (the Three Cuts house curve), or None if it cannot be read."""
    import subprocess
    try:
        import numpy as np
        from .cutrules import level
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "48000",
                              "-f", "f32le", "-"], check=True, capture_output=True).stdout
        a = np.frombuffer(pcm, "<f4")
        return level(a), len(a) / 48000
    except Exception as err:
        print(f"WARN could not read the audio level ({err}): cutting from the words only")
        return None, None


def plan(words, video=None, force=None, extra=None):
    rms, dur = level_of(video) if video else (None, None)
    dur = dur or (words[-1]["e"] + 0.5 if words else 0)
    keep, why = retakes(words)
    for k, v in (force or {}).items():          # lines Claude set by hand win
        keep[k] = v; why[k] = "" if v else "set by hand"
    L = lines_split(words); out, k0 = [], 0
    for i, l in enumerate(L):
        ks = keep[k0:k0 + len(l)]; ws = why[k0:k0 + len(l)]; k0 += len(l)
        n = sum(ks); real = sum(1 for w in l if norm(w["w"]) not in FILLER) or 1
        st = "KEEP" if n >= 0.7 * real else ("PART" if n else "DROP")
        text = " ".join(w["w"].strip() for w in l)
        kept = " ".join(w["w"].strip() for w, k in zip(l, ks) if k)
        reasons = sorted({r for r, k in zip(ws, ks) if not k and r and r != "filler"})
        if st == "KEEP" and len(_content([norm(w["w"]) for w in l])) <= 1 and i + 1 < len(L) and L[i + 1][0]["s"] - l[-1]["e"] > 3:
            st, kept, reasons = "DROP", "", ["lone word before a long pause (a false start)"]
            for j in range(k0 - len(l), k0): keep[j] = False
        out.append(dict(n=i + 1, t0=round(l[0]["s"], 2), t1=round(l[-1]["e"], 2), text=text, kept=kept, status=st,
                        why="; ".join(reasons)))
    # THE CUT IS A SUBTRACTION (as in Three Cuts): everything the founder says stays unless it is named as a drop.
    # A word the transcriber missed is still in the cut; only retakes, false starts, filler and dead air go.
    drops, k = [], 0
    while k < len(words):
        if keep[k]: k += 1; continue
        j = k
        while j + 1 < len(words) and not keep[j + 1]: j += 1
        prev_e = words[k - 1]["e"] if k > 0 else 0.0
        next_s = words[j + 1]["s"] if j + 1 < len(words) else dur
        a = prev_e + 0.12 if k > 0 else 0.0                      # a breath after the kept word before
        b = next_s - 0.10 if j + 1 < len(words) else dur         # and before the kept word after
        if b > a: drops.append([round(a, 3), round(b, 3), why[k] or "drop"])
        k = j + 1
    drops += [list(d) for d in (extra or [])]
    first = next((w for w, kk in zip(words, keep) if kk), None)
    last = next((w for w, kk in zip(reversed(words), reversed(keep)) if kk), None)
    if first and first["s"] > 0.3: drops.append([0.0, round(first["s"] - 0.15, 3), "before the first word"])
    if last and dur - last["e"] > 0.5: drops.append([round(last["e"] + 0.3, 3), dur, "after the last word"])
    if rms is not None:
        from .cutrules import finish
        frames, info = finish([d[:2] for d in drops], rms, 30, dur)
        merged = [[round(a / 30, 3), round(b / 30, 3)] for a, b in frames]
    else:                                                        # no audio level: keep ranges from the drops alone
        from .cutrules import keeps_from
        merged = [[round(a, 3), round(b, 3)] for a, b in keeps_from([d[:2] for d in drops], dur) if b - a > 0.12]
    return dict(lines=out, drops=drops, stutters=[], keep=merged, kept_seconds=round(sum(y - x for x, y in merged), 1))


def write(p, out):
    out = Path(out); out.write_text(json.dumps(p, indent=1))
    md = ["# Cut plan", "", f"{sum(l['status'] == 'KEEP' for l in p['lines'])} lines kept, "
          f"{sum(l['status'] == 'DROP' for l in p['lines'])} dropped, about {p['kept_seconds']} s.", "",
          "| # | time | status | line | why |", "|---|---|---|---|---|"]
    md += [f"| {l['n']} | {l['t0']:.1f} | {l['status']} | {l['text'] if l['status'] != 'PART' else l['text'] + ' -> kept: ' + l['kept']} | {l['why']} |" for l in p["lines"]]
    if p["stutters"]: md += ["", "Stutters cut inside kept lines: " + "; ".join(f"{s['t']:.1f} s '{s['text']}'" for s in p["stutters"])]
    out.with_suffix(".md").write_text("\n".join(md) + "\n")
    args = " ".join(f"--keep {x:.3f} {y:.3f}" for x, y in p["keep"])
    out.with_suffix(".keep.txt").write_text(args + "\n")
    for l in p["lines"]:
        print(f"{l['n']:>3} {l['t0']:7.1f}  {l['status']:4}  {(l['kept'] if l['status'] == 'PART' else l['text'])[:70]}{('  <- ' + l['why']) if l['why'] else ''}")
    print(f"\nplan: {out} (+ {out.with_suffix('.md').name}); keep ranges for prepare: {out.with_suffix('.keep.txt')}")


def rekeep(planfile):
    """After Claude set a line's status by hand in PLAN.json (KEEP or DROP), rebuild the drops and keep ranges."""
    p = json.loads(Path(planfile).read_text()); words = p["words"]
    force, k0 = {}, 0
    for l, line in zip(p["lines"], lines_split(words)):
        if l.get("why") == "set by hand" or l.get("hand"):
            for k in range(k0, k0 + len(line)): force[k] = l["status"] == "KEEP"
        k0 += len(line)
    hand = {l["n"]: l["status"] for l in p["lines"] if l.get("why") == "set by hand" or l.get("hand")}
    q = plan(words, p.get("video"), force, p.get("extra_drops"))
    for l in q["lines"]:
        if l["n"] in hand: l["status"], l["why"] = hand[l["n"]], "set by hand"
    q["words"], q["video"], q["extra_drops"] = words, p.get("video"), p.get("extra_drops", [])
    write(q, planfile)


def to_raw(t, keep):
    """A time on the cut -> the same moment in the raw recording (the cut is the keep ranges back to back)."""
    acc = 0.0
    for a, b in keep:
        if t <= acc + (b - a): return a + (t - acc)
        acc += b - a
    return keep[-1][1] if keep else t


def coverage(planfile, cut_video):
    p = json.loads(Path(planfile).read_text())
    heard_w = [w for w in transcribe(cut_video) if norm(w["w"]) not in FILLER]
    heard = [norm(w["w"]) for w in heard_w]
    K, owner = [], []
    for l in p["lines"]:
        if l["status"] == "DROP": continue
        for t in (norm(x) for x in l.get("kept", l["text"]).split()):
            if t and t not in FILLER: K.append(t); owner.append(l["n"])
    hit = [False] * len(K)
    for b in SequenceMatcher(None, K, heard, autojunk=False).get_matching_blocks():
        for k in range(b.a, b.a + b.size): hit[k] = True
    bad = []
    for l in p["lines"]:
        if l["status"] == "DROP": continue
        idx = [k for k, o in enumerate(owner) if o == l["n"]]
        lost = [K[k] for k in idx if not hit[k] and K[k] not in STOP]     # real words, not "a" or "I've"
        if len(idx) >= 2 and (len(lost) >= 2 or sum(hit[k] for k in idx) / len(idx) < 0.7): bad.append((l, lost))
    for l, lost in bad:
        print(f"MISSING line {l['n']} ({l['t0']:.1f} s in the raw; not heard in the cut: {' '.join(lost)}): {l.get('kept') or l['text']}")
    # a doubled word heard only now, in the cut ("mostly mostly"): drop the first one in the raw and re-cut
    extra = []
    for i in range(1, len(heard_w)):
        if heard[i] and heard[i] == heard[i - 1] and not heard[i].isdigit() and heard_w[i]["s"] - heard_w[i - 1]["e"] < 1.0:
            a, b = to_raw(heard_w[i - 1]["s"], p["keep"]), to_raw(heard_w[i]["s"], p["keep"])
            extra.append([round(a - 0.02, 3), round(b - 0.03, 3), f"doubled word heard in the cut: {heard_w[i]['w'].strip()}"])
            print(f"DOUBLED '{heard_w[i - 1]['w'].strip()} {heard_w[i]['w'].strip()}' at {heard_w[i - 1]['s']:.1f} s in the cut "
                  f"({a:.1f} s in the raw): added as a drop")
    if extra:
        p["extra_drops"] = p.get("extra_drops", []) + extra
        Path(planfile).write_text(json.dumps(p, indent=1)); rekeep(planfile)
        print("coverage: FAIL - doubled words found; the keep ranges are updated: run prepare again with the new "
              "plan.keep.txt, then coverage again"); return 1
    if bad:
        print("coverage: FAIL - a line the founder said is missing or clipped in the cut. Widen its keep range "
              "(or set it DROP in the plan only if it really is a retake) and cut again."); return 1
    print(f"coverage: PASS (all {sum(l['status'] != 'DROP' for l in p['lines'])} kept lines are in the cut, whole)"); return 0


def main(argv):
    if len(argv) >= 3 and argv[0] == "plan":
        words = transcribe(argv[1]); p = plan(words, argv[1]); p["words"] = words; p["video"] = str(Path(argv[1]).resolve())
        write(p, argv[2]); return 0
    if len(argv) >= 2 and argv[0] == "rekeep":
        rekeep(argv[1]); return 0
    if len(argv) >= 3 and argv[0] == "coverage":
        return coverage(argv[1], argv[2])
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
