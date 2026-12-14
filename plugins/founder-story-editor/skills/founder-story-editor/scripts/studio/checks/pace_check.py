"""Pace gate: does the picture keep changing INSIDE the frame? (studio reels)

usage: pace_check.py <video.mp4> [--json out.json] [--quiet]
Exit code 1 on FAIL.

Why: short-form edits that hold attention change something inside the frame every 0.5-1 s and cut every 1.5-2.4 s.
A scene-cut detector counts only full-frame cuts, so it under-counts composited reels like these.

How (low memory: frames are streamed from an ffmpeg pipe, 270x480 grey, never stored):
  1. sample at 10 fps, 3x3 box blur, diff against the previous frame
  2. split the frame into a 4 x 6 grid (4 across, 6 down; a cell is ~67x80 px)
  3. per cell: share of pixels that changed by > PIX levels (high-contrast change). Slow face / lip motion and
     soft camera pushes are low contrast, so they barely register here
  4. a cell has an ONSET when its share >= ONSET % AND >= 2 x its median over the previous 0.5 s + 1 %
     (so sustained motion, e.g. a talking face, does not keep firing; only new things appearing do)
  5. a frame is a CHANGE EVENT when its onset cells add up to >= MAJOR cell-% (~0.5 % of the frame: a card,
     a word slam, a panel, a step lighting up). Smaller onsets (a typed word, a caption word, a cursor, a head
     nod) are counted as "small" only. Events closer than REFRACTORY s are merged
  6. a HARD CUT is a frame where >= half the cells changed >= 10 %

Gate (on change events; hard cuts are reported, not gated):
  PASS  no gap > 2.5 s and >= 5 events / 10 s
  FAIL  a gap > 8 s, or < 3 events / 10 s
  WARN  in between (look at the listed gaps: is that stretch meant to breathe?)
Every gap > 2.0 s is listed with its time span and how many small changes it holds.
Captions, typed words and head nods land at ~4-10 cell-% and stay "small"; with MAJOR=8 captions alone would pass a reel.
"""
import argparse
import json
import subprocess
import sys

import numpy as np
from scipy.ndimage import uniform_filter

W, H, COLS, ROWS, FPS = 270, 480, 4, 6, 10
PIX = 40            # grey levels (0-255) a pixel must change by to count
ONSET = 2.0         # % of a cell
MAJOR = 12.0        # sum of onset cells' % for a change event (12 = 0.12 of one cell ~ 640 px ~ 0.5 % of the frame)
REFRACTORY = 0.4    # s
GAP_LIST, GAP_PASS, GAP_FAIL = 2.0, 2.5, 8.0
RATE_PASS, RATE_FAIL = 5.0, 3.0


def cell_changes(path):
    """yield (t, per-cell % of pixels changed > PIX) for each sampled frame after the first"""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={FPS},scale={W}:{H},format=gray",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    ch, cw = H // ROWS, W // COLS; prev = None; i = 0
    try:
        while True:
            b = p.stdout.read(W * H)
            if len(b) < W * H: break
            f = uniform_filter(np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32), 3)
            if prev is not None:
                d = (np.abs(f - prev)[:ch * ROWS, :cw * COLS] > PIX).reshape(ROWS, ch, COLS, cw)
                yield i / FPS, d.mean((1, 3)).ravel() * 100
            prev = f; i += 1
    finally:
        p.stdout.close(); p.wait()


def analyse(path):
    hist, events, small, cuts = [], [], [], []
    t = 0.0
    for t, h in cell_changes(path):
        base = np.median(hist[-5:], 0) if hist else np.zeros_like(h)
        on = (h >= ONSET) & (h >= 2 * base + 1.0)
        area = float(h[on].sum())
        if (h >= 10).mean() >= .5: cuts.append(round(t, 2))
        if area >= MAJOR:
            if not events or t - events[-1] >= REFRACTORY: events.append(round(t, 2))
        elif on.any():
            if not small or t - small[-1] >= REFRACTORY: small.append(round(t, 2))
        hist.append(h); hist = hist[-5:]
    dur = t + 1 / FPS
    edges = [0.0] + events + [round(dur, 2)]
    gaps = [(a, b) for a, b in zip(edges, edges[1:])]
    longest = max(b - a for a, b in gaps)
    rate = len(events) / max(dur, 1e-6) * 10
    listed = [{"from": a, "to": b, "len": round(b - a, 2), "small_changes": sum(a < s < b for s in small)}
              for a, b in gaps if b - a > GAP_LIST]
    ce = [0.0] + cuts + [round(dur, 2)]
    if longest <= GAP_PASS and rate >= RATE_PASS: status = "PASS"
    elif longest > GAP_FAIL or rate < RATE_FAIL: status = "FAIL"
    else: status = "WARN"
    return {"file": path, "status": status, "duration_s": round(dur, 2),
            "events": len(events), "events_per_10s": round(rate, 1), "longest_gap_s": round(longest, 2),
            "gaps_over_2s": listed, "small_changes": len(small),
            "hard_cuts": len(cuts), "hard_cuts_per_10s": round(len(cuts) / max(dur, 1e-6) * 10, 1),
            "longest_without_hard_cut_s": round(max(b - a for a, b in zip(ce, ce[1:])), 2),
            "thresholds": {"fps": FPS, "grid": f"{COLS}x{ROWS}", "pix_levels": PIX, "onset_pct": ONSET, "major_cell_pct": MAJOR,
                           "refractory_s": REFRACTORY, "pass": f"no gap > {GAP_PASS}s and >= {RATE_PASS}/10s",
                           "fail": f"gap > {GAP_FAIL}s or < {RATE_FAIL}/10s"},
            "event_times": events}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--json"); ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    r = analyse(a.video)
    if a.json: json.dump(r, open(a.json, "w"), indent=1)
    if not a.quiet:
        print(f"pace  {r['status']}  {r['events_per_10s']} change events / 10 s (target >= {RATE_PASS}), "
              f"longest gap {r['longest_gap_s']} s (target <= {GAP_PASS})")
        print(f"      hard cuts {r['hard_cuts']} ({r['hard_cuts_per_10s']} / 10 s, longest run {r['longest_without_hard_cut_s']} s; style 1.5-2.4 s)")
        for g in r["gaps_over_2s"]:
            print(f"      gap {g['from']:6.2f}-{g['to']:6.2f} s  ({g['len']:.1f} s, {g['small_changes']} small changes: text/caption/cursor only)")
    sys.exit(1 if r["status"] == "FAIL" else 0)
