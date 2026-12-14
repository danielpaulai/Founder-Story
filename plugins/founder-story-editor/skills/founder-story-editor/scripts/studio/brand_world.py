"""Brand kit -> studio worlds, palette and font aliases.

Every colour a scene draws comes from here, at build time: the engine calls `use(world)` once per reel and the
scene modules read `C.ACC`, `C.INK`, `C.A(.3)` … (never a constant fixed at import).

Worlds made from one kit:
  brand-ink    dark: ink background, paper text, accent
  brand-paper  light: paper background, ink text, accent (light rules: LIGHT_CSS / LIGHT_JS, pill captions)
  brand-red    bold stage: accent background, paper text; graphic accents turn paper, caption accents stay accent
"""
import colorsys
import re


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4))


def hexc(c):
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(v))) for v in c)


def mix(a, b, t):
    """a -> b by t (0..1), hex in, hex out"""
    x, y = rgb(a), rgb(b)
    return hexc([x[k] + (y[k] - x[k]) * t for k in range(3)])


def lum(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = rgb(h)
    return .2126 * ch(r) + .7152 * ch(g) + .0722 * ch(b)


def rgba(h, a):
    r, g, b = rgb(h)
    return f"rgba({r},{g},{b},{a})"


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + .05) / (lb + .05)


def on(bg, dark="#111111", light="#FFFFFF"):
    """readable text colour on a fill"""
    return light if contrast(bg, light) >= contrast(bg, dark) else dark


def worlds(profile):
    acc, ink, paper = profile["accent"], profile["ink"], profile["paper"]
    deep = mix(acc, ink, .72)
    base = dict(dark=ink, paper=paper, brand=acc)
    return {
        "brand-ink": dict(**base, bg=ink, ink=paper, mute=mix(paper, ink, .45), acc=acc, cap_acc=acc, line="rgba(255,255,255,.12)",
                          card="rgba(255,255,255,.06)", light=False, grid=False, grain=.06,
                          blobs=[(acc, .26, 18, 20, 44), (deep, .40, 84, 62, 52), (mix(paper, ink, .8), .35, 40, 90, 58)]),
        "brand-paper": dict(**base, bg=paper, ink=ink, mute=mix(ink, paper, .48), acc=acc, cap_acc=acc, line=rgba(ink, .07),
                            card="#FFFFFF", light=True, grid=False, grain=.035,
                            blobs=[(mix(acc, paper, .72), .45, 20, 18, 44), ("#FFFFFF", .7, 78, 60, 48), (mix(ink, paper, .9), .5, 35, 90, 55)]),
        "brand-red": dict(**base, bg=acc, ink=paper, mute=mix(paper, acc, .38), acc=paper, cap_acc=acc, line="rgba(255,255,255,.14)",
                          card="rgba(255,255,255,.08)", light=False, grid=False, grain=.05,
                          blobs=[(mix(acc, "#FFFFFF", .25), .35, 20, 18, 46), (mix(acc, ink, .45), .45, 82, 64, 52), (mix(acc, ink, .3), .4, 40, 92, 58)]),
    }


class Palette:
    """the current reel's colours (set by the engine before any scene runs).

    Scene code was drawn for a dark world, so the module-level names keep that meaning:
      ACC   graphic accent           INK  light text for dark surfaces    MUTE  quiet text on dark surfaces
      T(c)  any warm / accent-family tint of the source design, re-coloured onto this world's accent (same lightness)
      N(c)  any warm neutral (cream, umber, warm grey), re-made as a neutral between the kit's ink and paper
    Light worlds flip text that lands on paper with LIGHT_JS (engine)."""
    def set(self, w):
        self.w = w
        self.ACC, self.BG, self.LIGHT = w["acc"], w["bg"], w["light"]
        self.DARK, self.PAPER = w["dark"], w["paper"]
        self.BRAND = w["brand"]                                  # the kit accent itself (flash cards, caption accents)
        self.WINK = w["ink"]                                     # the world's own text colour (dark on paper worlds)
        self.INK = self.PAPER                                    # light text on dark panels / dark worlds
        self.MUTE = mix(self.PAPER, self.DARK, .42)
        self.HALO = mix(w["bg"], "#000000", .45)                 # soft outline behind labels drawn on the world
        self.WMUTE = w["mute"]                                   # quiet text straight on the world background
        self.ON_ACC = on(self.ACC)                               # text on an accent fill
        self.DIM = mix(self.PAPER, self.DARK, .66)
        self.SAND = mix(self.PAPER, self.ACC, .14)                # light "lit" line tone (transit main line)
        self.RUST = mix(self.ACC, self.DARK, .3)                 # secondary line tone (transit branch)
        self.TONES = [self.T(c) for c in ("#2A1D15", "#3A271B", "#4E3322", "#6B4128", "#8E5530")]

    def A(self, a, c=None):
        """accent (or any hex) as rgba(...) with alpha a"""
        return rgba(c or self.ACC, a)

    def T(self, src, a=None):
        """accent-family re-colour: the source design's orange #F4863F (H23 S89 L60) maps to ACC exactly; lighter / darker /
        duller shades of it keep their lightness and dullness relative to it"""
        h, l, s = colorsys.rgb_to_hls(*[v / 255 for v in rgb(src)])
        out = mix(self.ACC, "#FFFFFF", (l - .6) / .4) if l >= .6 else mix(self.ACC, "#000000", (.6 - l) / .6)
        dull = max(0.0, min(1.0, 1 - s / .89))
        if dull > .02:
            g = hexc([round(255 * colorsys.rgb_to_hls(*[v / 255 for v in rgb(out)])[1])] * 3)
            out = mix(out, g, dull)
        return rgba(out, a) if a is not None else out

    def N(self, src, a=None):
        """warm neutral -> brand neutral of the same lightness (between the kit's ink and paper)"""
        l = colorsys.rgb_to_hls(*[v / 255 for v in rgb(src)])[1]
        lo = colorsys.rgb_to_hls(*[v / 255 for v in rgb(self.DARK)])[1]
        hi = colorsys.rgb_to_hls(*[v / 255 for v in rgb(self.PAPER)])[1]
        if l <= lo:
            out = mix(self.DARK, "#000000", (lo - l) / max(lo, .01))
        elif l >= hi:
            out = mix(self.PAPER, "#FFFFFF", (l - hi) / max(1 - hi, .01))
        else:
            out = mix(self.DARK, self.PAPER, (l - lo) / (hi - lo))
        return rgba(out, a) if a is not None else out


C = Palette()


def font_css(fonts):
    """@font-face block: IT (body/heading sans), IS (italic accent face), ISR (upright display), JB (mono)"""
    return ("@font-face{font-family:\"IT\";src:url(\"assets/fonts/" + fonts["body"] + "\") format(\"truetype\");font-weight:100 900}"
            "@font-face{font-family:\"IS\";src:url(\"assets/fonts/" + fonts["italic"] + "\") format(\"truetype\");font-weight:100 900;font-style:normal}"
            "@font-face{font-family:\"ISR\";src:url(\"assets/fonts/" + fonts["heading"] + "\") format(\"truetype\");font-weight:100 900}"
            "@font-face{font-family:\"JB\";src:url(\"assets/fonts/JetBrainsMono-500.woff2\") format(\"woff2\")}")


def safe_name(s):
    return re.sub(r"[^a-z0-9-]+", "-", str(s).lower()).strip("-")
