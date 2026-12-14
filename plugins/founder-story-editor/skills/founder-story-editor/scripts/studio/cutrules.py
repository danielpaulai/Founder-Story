# From the Three Cuts plugin (same owner): the house cut rules, shared so both plugins cut the same way.
"""House cut rules. Every skill imports this module (skills/*/cutrules.py re-exports it).

One dead-air limit and one minimum keep, wherever a plugin or skill cuts.

    rms = level(a48)                          10 ms RMS in dB of the raw audio (02_cut.py saves it as rms.npy)
    s, e = voiced(rms, s, e)                  a word span trimmed to where it actually sounds
    keeps, info = finish(cuts, rms, fps, dur) raw-second cuts [[a, b, kind], ...] -> keeps in frames, with the backstops:
        - no stretch quieter than -40 dB longer than AIR (0.45 s) survives anywhere on the cut timeline, joins included
          (it is cut down to 0.12 s after the sound before it + 0.10 s before the sound after it)
        - no keep shorter than 4 frames (a flash and a click, never speech)
        - no keep ends past the last whole frame of the recording
        - no 1-2 frame removal of silence between two keeps (a visible jump on the same framing, nothing heard gained)
"""
import numpy as np

AIR, QUIET = 0.45, -40


def level(a):
    """a: float mono samples at 48 kHz -> 10 ms RMS in dB, lightly smoothed (the same curve 02_cut.py has always used)."""
    h = 480; m = len(a) // h
    r = 20 * np.log10(np.sqrt((a[: m * h].reshape(m, h) ** 2).mean(1)) + 1e-9)
    return np.convolve(r, np.ones(3) / 3, "same")


def sounding(rms, s, e):
    """10 ms frames in [s, e) that start 3 frames in a row above -46 dB (sustained sound, not a click)."""
    return [k for k in range(int(s * 100), int(e * 100)) if 0 <= k and k + 2 < len(rms) and (rms[k:k + 3] > -46).all()]


def voiced(rms, s, e):
    """A word's span trimmed to where it actually sounds. Local transcripts stretch a word over the pause before or after
    it ("go." 4.40-8.78 s with the sound at 4.5-4.9). No sustained sound at all: the span is returned unchanged."""
    on = sounding(rms, s, e)
    if not on: return s, e
    return max(s, on[0] / 100 - 0.03), min(e, (on[-1] + 3) / 100 + 0.03)


def keeps_from(cuts, dur):
    """raw-second cuts -> raw-second keeps (cuts closer than 0.02 s merge)."""
    cuts = sorted(c for c in cuts if c[1] > c[0]); M = []
    for c in cuts:
        A, B = c[0], c[1]
        if M and A <= M[-1][1] + 0.02: M[-1][1] = max(M[-1][1], B)
        else: M.append([A, B])
    K, cur = [], 0.0
    for A, B in M:
        if A > cur: K.append([cur, min(A, dur)])
        cur = max(cur, B)
    if cur < dur: K.append([cur, dur])
    return [k for k in K if k[1] > k[0]]


def to_frames(K, fps, dur, mink, short):
    last = int(dur * fps + 1e-6); out = []
    for s, e in K:
        f0, f1 = round(s * fps), min(round(e * fps), last)
        if f1 - f0 >= mink: out.append([f0, f1])
        elif f1 > f0: short.append((f0, f1))
    return out


def join_slivers(keeps, rms, fps, gap=2):
    """Keeps split by a removal of `gap` frames or less are joined back when the removed frames are quiet: a 1-2 frame
    cut of silence only shows as a jump. A sliver that holds sound (a dropped word's edge) stays cut."""
    out = []
    for f0, f1 in keeps:
        if out and 0 < f0 - out[-1][1] <= gap:
            a, b = int(round(out[-1][1] / fps * 100)), int(round(f0 / fps * 100))   # the removed frames, in 10 ms steps
            seg = rms[a:max(b, a + 1)]
            if len(seg) and (seg < QUIET).all():
                out[-1][1] = f1; continue
        out.append([f0, f1])
    return out


def dead_air(keeps, rms, fps, air=AIR):
    """Quiet stretches longer than `air` on the CUT timeline (joins included) -> raw-second cuts that shrink them."""
    if not keeps: return []
    idx = np.concatenate([np.arange(int(round(s / fps * 100)), int(round(e / fps * 100))) for s, e in keeps])
    idx = idx[idx < len(rms)]; q = np.append(rms[idx] < QUIET, False); out = []; run = 0
    for k, v in enumerate(q):
        if v: run += 1; continue
        if run > air * 100:
            i0, i1 = k - run, k
            A, B = idx[i0 + 12] / 100, (idx[i1 - 11] + 1) / 100
            if B > A: out.append([float(A), float(B), "air"])
        run = 0
    return out


def finish(cuts, rms, fps, dur, air=None, mink=None):
    """-> (keeps in frames, {"air": [...], "short": [...], "left": [...]}). See the module doc.

    The quiet limit is always the house AIR. A caller that passes another `air` does not get a
    different cut: every skill, including short clips and stacked B-roll, uses this one rule.
    """
    air = AIR
    mink = mink or max(4, round(0.16 * fps)); short, extra = [], []
    keeps = to_frames(keeps_from(cuts, dur), fps, dur, mink, short)
    for _ in range(6):                   # dropping a sliver can join two quiet ends: repeat until nothing is left to fix
        more = dead_air(keeps, rms, fps, air)
        if not more: break
        extra += more; keeps = to_frames(keeps_from(list(cuts) + extra, dur), fps, dur, mink, short)
    keeps = join_slivers(keeps, rms, fps)
    return keeps, {"air": extra, "short": short, "left": dead_air(keeps, rms, fps, air), "mink": mink}
