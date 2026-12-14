"""sfxsynth.py: the studio SFX palette, synthesised (subtle, premium; no downloads, no licences).
make(kind) -> mono float32 @ 48 kHz, peak 1.0. Kinds: slam, swoosh, whoosh, pop, tick, click, type, ding, riser,
press, lock, cardhit (cardhit1..cardhit6 = pitch steps up per card), snick, degauss, enter, sweep, flaps, boing, paper, hum,
beep2, zap, ticktock, countup, wipe.
Optional: a folder of your own WAVs in $FOUNDER_SFX_KIT (pop.wav, click.wav, whoosh.wav, tick.wav, riser.wav) replaces those
five kinds. Credits: see NOTICE.md (the synthesis approach follows the MIT-licensed lemo-opuscar audio helpers)."""
import numpy as np
from pathlib import Path
from scipy.signal import butter, sosfilt

SR = 48000
import os
KIT = Path(os.environ["FOUNDER_SFX_KIT"]).expanduser() if os.environ.get("FOUNDER_SFX_KIT") else None
_rng = np.random.default_rng(11)
_cache = {}


def t_(d): return np.arange(int(round(d * SR))) / SR
def env(d, tau): return np.exp(-t_(d) / tau)
def noise(d):
    n = int(round(d * SR))
    return _rng.normal(0.0, 1.0, n)
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)
def lp(x, f): return sosfilt(butter(2, f, "low", fs=SR, output="sos"), x)
def hp(x, f): return sosfilt(butter(2, f, "high", fs=SR, output="sos"), x)
def norm(x): m = np.abs(x).max(); return (x / m).astype(np.float32) if m else x.astype(np.float32)


def _kit(name):
    if KIT is None: return None
    p = KIT / f"{name}.wav"
    if not p.exists(): return None
    import soundfile as sf
    x, sr = sf.read(p, always_2d=True); x = x.mean(1)
    if sr != SR:
        x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * SR / sr)), np.arange(len(x)), x)
    return norm(x)


def slam():
    """logo slam: sub thump + short filtered noise crack + air tail"""
    d = .7; tt = t_(d)
    sub = np.sin(2 * np.pi * (48 + 40 * np.exp(-tt / .05)) * tt) * env(d, .16)
    crack = hp(noise(d), 1800) * env(d, .012) * .5
    air = bp(noise(d), 3000, 9000) * env(d, .18) * .12
    return norm(sub + crack + air)


def swoosh():
    """soft UI move: band-passed noise sweeping up, sin^2 window"""
    d = .32; n = noise(d); out = np.zeros_like(n)
    for i in range(0, len(n), 480):
        hi = min(len(n), i + 480); f = 900 + 3200 * (i / len(n))
        out[i:hi] = bp(n[max(0, i - 2000):hi], f * .7, min(f * 1.3, 20000))[-(hi - i):]
    return norm(out * np.sin(np.pi * t_(d) / d) ** 2)


def typing():
    """6 soft key clicks over 0.5 s"""
    d = .55; out = np.zeros(int(d * SR))
    for k in range(6):
        a = int((k * .085 + _rng.random() * .02) * SR); c = hp(noise(.03), 2500) * env(.03, .003)
        c += np.sin(2 * np.pi * (1700 + _rng.random() * 600) * t_(.03)) * env(.03, .006) * .4
        out[a:a + len(c)] += c * (.6 + _rng.random() * .4)
    return norm(out)


def ding():
    """glassy two-partial bell, short"""
    d = .9; tt = t_(d)
    x = np.sin(2 * np.pi * 1568 * tt) * env(d, .22) + .45 * np.sin(2 * np.pi * 2349 * tt) * env(d, .12) + .2 * np.sin(2 * np.pi * 3136 * tt) * env(d, .06)
    return norm(x * (1 - np.exp(-tt / .002)))


def tick():
    d = .05; tt = t_(d)
    return norm(np.sin(2 * np.pi * 2600 * tt) * env(d, .006) + hp(noise(d), 4000) * env(d, .002) * .4)


def riser():
    d = 1.1; tt = t_(d); f = 300 + 2400 * (tt / d) ** 2
    x = bp(noise(d), 800, 8000) * (tt / d) ** 2 + .3 * np.sin(2 * np.pi * np.cumsum(f) / SR) * (tt / d) ** 3
    return norm(x * np.minimum(1, (d - tt) / .05))


# ---- phase 3 kinds (2026-12-10). Own seeded noise per kind, so a sound never changes with call order. ----
def _nz(d, seed): return np.random.default_rng(seed).standard_normal(int(round(d * SR)))
def _sin(f, tt, ph=0.0): return np.sin(2 * np.pi * f * tt + ph)
def _glide(f0, f1, d, tau):
    """sine whose pitch glides f0 -> f1 with time constant tau"""
    tt = t_(d); f = f1 + (f0 - f1) * np.exp(-tt / tau); return np.sin(2 * np.pi * np.cumsum(f) / SR)
def _place(out, x, at, g=1.0):
    a = int(round(at * SR)); b = min(len(out), a + len(x)); out[a:b] += x[:b - a] * g; return out
def _tone(f, d, att=.004, rel=.02, h3=0.0):
    """soft beep: sine (+ a little 3rd harmonic), raised-cosine attack/release, no clicks"""
    tt = t_(d); x = _sin(f, tt) + h3 * _sin(3 * f, tt)
    e = np.ones_like(tt); na, nr = int(att * SR), int(rel * SR)
    e[:na] = .5 - .5 * np.cos(np.pi * np.arange(na) / na); e[-nr:] = .5 + .5 * np.cos(np.pi * np.arange(nr) / nr)
    return x * e
def _fin(x, fi=.0015, fo=.02):
    """no DC (20 Hz high-pass), click-free edges (raised-cosine fade in/out), peak 1.0"""
    x = hp(x - x.mean(), 20); x = x - x.mean()
    ni, no = max(1, int(fi * SR)), max(1, int(fo * SR))
    x[:ni] *= .5 - .5 * np.cos(np.pi * np.arange(ni) / ni); x[-no:] *= .5 + .5 * np.cos(np.pi * np.arange(no) / no)
    return norm(x)


def press():
    """felt keynote button press: soft low-mid body + felt (low-passed) contact, tiny release 70 ms later"""
    d = .2; tt = t_(d)
    body = _glide(260, 170, d, .02) * env(d, .03)
    felt = bp(_nz(d, 101), 500, 2500) * env(d, .007) * 1.6
    rel = lp(_nz(.03, 102), 3500) * env(.03, .004) * .18
    return _fin(_place(body + felt, rel, .07))


def lock():
    """hud target lock: low thump + plastic clack, then a soft 2-tone confirm beep"""
    d = .42; tt = t_(d)
    thump = _glide(110, 62, d, .03) * env(d, .045)
    clack = bp(_nz(d, 111), 1400, 5200) * env(d, .006) * .7
    x = thump + clack
    _place(x, _tone(1320, .055, rel=.015, h3=.08), .07, .28)
    _place(x, _tone(1760, .09, rel=.04, h3=.08), .135, .28)
    return _fin(x, fo=.03)


def cardhit(step=0):
    """card hit: a bright noise transient, a three-partial bell ring (A6 and two upper partials) and a low pitch drop; step = semitones up per card"""
    d = .65; tt = t_(d); k = 2 ** (step / 12)
    burst = hp(_nz(d, 121), 1600) * env(d, .009) * .55
    ring = (_sin(1760 * k, tt) * env(d, .22) + .55 * _sin(2637 * k, tt) * env(d, .13) + .3 * _sin(4186 * k, tt) * env(d, .06)) * .32
    ring *= 1 - np.exp(-tt / .0015)
    drop = _glide(95, 52, d, .05) * env(d, .14) * .9
    return _fin(burst + ring + drop, fo=.04)


def snick():
    """guillotine snick: a fast bright metal scrape (band rising 3 -> 8 kHz in 40 ms) into a tiny high ring"""
    d = .16; tt = t_(d); n = _nz(d, 131)
    lo, hi = bp(n, 2500, 4500), bp(n, 5500, 10000); w = np.clip(tt / .04, 0, 1)
    scrape = (lo * (1 - w) + hi * w) * np.clip(tt / .004, 0, 1) * env(d, .018)
    ring = _sin(5200, tt) * env(d, .03) * .25 + _sin(7350, tt) * env(d, .015) * .12
    return _fin(scrape + ring * np.clip((tt - .03) / .005, 0, 1), fo=.03)


def degauss():
    """CRT power-on: soft thump, a wobbling degauss buzz and a 50 Hz-family hum tail that dies away"""
    d = 1.0; tt = t_(d)
    thump = _glide(90, 48, d, .04) * env(d, .09)
    wob = 1 + .35 * np.sin(2 * np.pi * 9 * tt) * np.exp(-tt / .25)
    hum = (_sin(100, tt) + .7 * _sin(200, tt) + .5 * _sin(300, tt) + .3 * _sin(400, tt) + .15 * _sin(600, tt)) * wob
    hum = lp(hum, 1400) * (1 - np.exp(-tt / .02)) * env(d, .32) * .45
    crackle = bp(_nz(d, 141), 2500, 7000) * env(d, .02) * .2
    return _fin(thump + hum + crackle, fo=.08)


def enter():
    """keyboard Enter: a deeper key clack plus a soft thump (bigger than `type`)"""
    d = .2; tt = t_(d)
    clack = bp(_nz(d, 151), 1200, 4500) * env(d, .006) * 1.8
    clack = _place(clack, bp(_nz(.04, 152), 1800, 5000) * env(.04, .004) * .4, .055)
    thump = _glide(150, 85, d, .02) * env(d, .035) * .6
    return _fin(clack + thump, fo=.03)


def sweep():
    """sheet sweep: a run of 9 soft ticks speeding up and rising in pitch (1.8 -> 3.4 kHz)"""
    d = .5; out = np.zeros(int(d * SR)); at = 0.0
    for k in range(9):
        f = 1800 + 1600 * k / 8; g = .55 + .45 * k / 8
        c = _sin(f, t_(.03)) * env(.03, .005) + hp(_nz(.03, 160 + k), 3500) * env(.03, .0015) * .3
        _place(out, c, at, g); at += .07 - .045 * k / 8
    return _fin(out, fo=.03)


def flaps():
    """split-flap burst: 10 small plastic flap clicks, irregular, settling (one burst per row)"""
    d = .4; out = np.zeros(int(d * SR)); r = np.random.default_rng(171); at = 0.0
    for k in range(10):
        n = _nz(.025, 172 + k)
        c = hp(n, 2500) * env(.025, .0015) * .5 + bp(n, 1500 + 900 * r.random(), 3800) * env(.025, .005)
        _place(out, c, at, .5 + .5 * r.random() * (1 - k / 14)); at += .022 + .018 * r.random()
    return _fin(lp(out, 11000), fo=.03)


def boing():
    """rank card landing: a soft wooden thud with a short damped downward bend (gentle, not a cartoon spring)"""
    d = .42; tt = t_(d)
    thud = _glide(120, 70, d, .02) * env(d, .05)
    bend = _glide(420, 230, d, .06) * (1 + .1 * np.sin(2 * np.pi * 16 * tt)) * env(d, .09) * .5
    tap = lp(_nz(d, 181), 3000) * env(d, .004) * .5
    return _fin(thud + bend * (1 - np.exp(-tt / .004)) + tap, fo=.05)


def paper():
    """paper slide: band-passed rustle (1.2-7 kHz) with grainy texture, quick rise, slower fall"""
    d = .34; tt = t_(d); n = _nz(d, 191)
    grain = lp(np.abs(_nz(d, 192)), 40); grain = .6 + .8 * grain / grain.max()
    x = (bp(n, 1200, 3500) * .7 + bp(n, 3500, 7000) * .5) * grain
    e = np.minimum(tt / .05, 1) * np.exp(-np.maximum(tt - .05, 0) / .09)
    return _fin(x * e, fi=.004, fo=.04)


def hum():
    """xray belt hum: low motor hum (60 Hz family) with a little belt noise, fades in and out (0.9 s)"""
    d = .9; tt = t_(d)
    x = (.6 * _sin(60, tt) + _sin(120, tt) + .6 * _sin(240, tt) + .35 * _sin(360, tt) + .15 * _sin(480, tt)) * (1 + .08 * np.sin(2 * np.pi * 3 * tt))
    x = lp(x, 1200) + bp(_nz(d, 201), 400, 2500) * .08
    return _fin(x * np.sin(np.pi * tt / d) ** .6, fi=.02, fo=.06)


def beep2():
    """scanner verdict: soft 2-tone beep, C6 -> G6"""
    d = .26; out = np.zeros(int(d * SR))
    _place(out, _tone(1046.5, .085, rel=.02, h3=.1), 0)
    _place(out, _tone(1568, .12, rel=.05, h3=.1), .115)
    return _fin(out)


def zap():
    """trace pad arrival: soft electric crackle + a quick downward sine, short"""
    d = .22; tt = t_(d); r = np.random.default_rng(211)
    gate = np.zeros(len(tt))
    for _ in range(14):
        a = int(r.random() * .07 * SR); gate[a:a + int(.002 * SR)] += .4 + .6 * r.random()
    crack = bp(_nz(d, 212), 2500, 8000) * lp(gate, 2000) * 4 * env(d, .04)
    tone = _glide(2400, 650, d, .03) * env(d, .045) * .45
    return _fin(crack + tone, fo=.04)


def ticktock():
    """real clock: a woody tick, then a lower tock 0.5 s later (one per second of a countdown)"""
    d = .62; out = np.zeros(int(d * SR))
    def wood(f, seed):
        c = bp(_nz(.06, seed), f * .9, f * 2.2) * env(.06, .004) + _sin(f, t_(.06)) * env(.06, .009) * .6
        return c * (1 - np.exp(-t_(.06) / .0004))
    _place(out, wood(2300, 221), 0); _place(out, wood(1500, 222), .5, .9)
    return _fin(out, fo=.03)


def countup():
    """counter roll: ~18 fast soft ticks that slow down at the end (0.85 s)"""
    d = .85; out = np.zeros(int(d * SR)); at = 0.0; k = 0
    while at < .78:
        c = _sin(3000, t_(.02)) * env(.02, .0025) + hp(_nz(.02, 230 + k), 5000) * env(.02, .001) * .25
        _place(out, c, at, .45 + .35 * min(1, at / .4)); at += .03 + .07 * (at / .78) ** 3; k += 1
    return _fin(out, fo=.04)


def wipe():
    """soft air swish for a wipe: broadband air crossfading low -> high band, quick rise, slow fade"""
    d = .38; tt = t_(d); n = _nz(d, 241)
    w = np.clip(tt / d, 0, 1)
    x = bp(n, 700, 2500) * (1 - w) + hp(bp(n, 2500, 9000), 2000) * w * .8
    e = np.sin(np.pi * np.minimum(tt / .14, 1) / 2) ** 2 * np.exp(-np.maximum(tt - .14, 0) / .08)
    return _fin(lp(x, 10000) * e, fi=.005, fo=.05)


# ── base kinds that the engine used to take from a house WAV kit: synthesised here ──
def pop():
    """soft UI pop: a sine blip gliding 880 -> 420 Hz over 70 ms with a tiny noise tick"""
    d = .14; tt = t_(d)
    f = 420 + 460 * np.exp(-tt / .018)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env(d, .035) + hp(_nz(d, 201), 2500) * env(d, .004) * .25
    return _fin(x, fi=.001, fo=.03)


def click():
    """dry mouse click: two very short filtered noise ticks 25 ms apart"""
    d = .07; x = np.zeros(int(d * SR))
    for at, g in ((0.0, 1.0), (.025, .55)):
        k = int(at * SR); n = int(.006 * SR)
        x[k:k + n] += bp(_nz(.006, 211 + k), 1800, 7000)[:n] * np.exp(-np.arange(n) / (SR * .0012)) * g
    return _fin(x, fi=.0005, fo=.01)


def whoosh():
    """wide air whoosh: band-passed noise with a slow rise and fall, centre sweeping 600 -> 2400 Hz"""
    d = .55; tt = t_(d); n = _nz(d, 221)
    lo, hi = bp(n, 300, 1200), bp(n, 1200, 4800)
    w = np.clip(tt / d, 0, 1)
    e = np.sin(np.pi * np.clip(tt / d, 0, 1)) ** 2
    return _fin((lo * (1 - w) + hi * w) * e, fi=.01, fo=.08)


SYN = dict(pop=pop, click=click, whoosh=whoosh, slam=slam, swoosh=swoosh, type=typing, ding=ding, riser=riser, tick=tick,
           press=press, lock=lock, cardhit=cardhit, snick=snick, degauss=degauss, enter=enter, sweep=sweep, flaps=flaps,
           boing=boing, paper=paper, hum=hum, beep2=beep2, zap=zap, ticktock=ticktock, countup=countup, wipe=wipe)
# suggested event gains (dB under the voice) so tonal / sustained kinds sit as quietly as the clicks; peak stays 1.0 like the rest
SUGGEST_DB = dict(press=-22, lock=-22, cardhit=-20, snick=-22, degauss=-24, enter=-22, sweep=-22, flaps=-24, boing=-22,
                  paper=-22, hum=-32, beep2=-30, zap=-22, ticktock=-20, countup=-22, wipe=-23)
for _k in range(1, 7): SYN[f"cardhit{_k}"] = (lambda k=_k: cardhit(2 * k))   # card k: +2k semitones


def make(kind):
    if kind in _cache: return _cache[kind]
    x = None
    if kind in ("pop", "click", "whoosh", "tick", "riser"): x = _kit(kind)
    if x is None: x = SYN.get(kind, swoosh)()
    _cache[kind] = x
    return x
