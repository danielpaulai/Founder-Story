"""Editing styles: one preset per look, from the Dec 2026 frame study of ten top creators' reels plus the two house
founder-film looks. A preset only fills what the spec leaves out (spec keys always win), and always uses the founder's
own brand colours: no preset carries a colour.

spec: "edit_style": "founder-film"   ->  world, caption_style, auto_angles filled in; hook / music / B-roll notes are the
brief Claude follows when it writes the beats. List them: edit.py studio edit-styles [NAME]
"""

STYLES = {
    # ── house looks (proven on founder stories) ──
    "founder-film": dict(
        look=dict(grain=.05, vig=.55, grade="", every=3.2, max_gap=4.6),
        world="brand-ink", caption_style="karaoke", hook="statement", auto_angles=True,
        music="reflective story score (piano / soft pulse), 12-14 dB under the voice, never a celebration track",
        broll="real photos whole in rounded cards above the face (split) and full-frame montages for the turn; mono grade on the low point",
        pace="one visual change every 1.5-2.5 s; hold the emotional lines on the face",
        best_for="founder stories (the default; the approved V1 look)"),
    "journal": dict(
        look=dict(grain=.04, vig=.12, grade="", every=None, max_gap=None),
        world="brand-paper", caption_style="pill", hook="statement", auto_angles=False,
        music="reflective story score, 14 dB under",
        broll="photos as journal screens, polaroids, stickers in the founder's words on paper",
        pace="calm; a new picture on each named thing",
        best_for="gentle personal stories, light brands"),
    # ── from the creator study (references/caption-styles.md) ──
    "stage": dict(
        look=dict(grain=.03, vig=.45, grade="contrast(1.06) saturate(1.05)", every=2.4, max_gap=3.4),
        world="brand-ink", caption_style="subtitle", hook="hookbox:ink", auto_angles=True,
        music="driving low pulse, 13 dB under",
        broll="stage / crowd / proof shots full-frame; quoted key phrase in the accent colour",
        pace="punch-in on every sentence start; fast",
        best_for="keynote and teaching clips (stage look)"),
    "cinematic": dict(
        look=dict(grain=.12, vig=.75, grade="contrast(1.08) saturate(.86) sepia(.08)", every=None, max_gap=None),
        world="brand-ink", caption_style="poem", hook="statement", auto_angles=False,
        music="cinematic ambient swell, 12 dB under",
        broll="lifestyle B-roll leads, face only on the key lines; film grain, soft vignette",
        pace="slow, held shots 2-3 s",
        best_for="aspirational journeys, travel, before/after lives"),
    "explainer": dict(
        look=dict(grain=.02, vig=.12, grade="brightness(1.03) saturate(1.04)", every=3.0, max_gap=4.2),
        world="brand-paper", caption_style="highlight", hook="hookbox:headline", auto_angles=True,
        music="light friendly pluck, 14 dB under",
        broll="title keyword as a big italic headline in the brand colour, one quiet lead-in line",
        pace="medium; a new line card per idea",
        best_for="friendly how-I-did-it stories"),
    "podcast-stack": dict(
        look=dict(grain=.04, vig=.5, grade="contrast(1.05)", every=2.6, max_gap=3.6),
        world="brand-ink", caption_style="stack", hook="statement", auto_angles=True,
        music="minimal tense pulse, 14 dB under",
        broll="split frames; plain paper statement cards with small bold caps between sections",
        pace="cut on every speaker beat",
        best_for="interview and conversation clips"),
    "collage": dict(
        look=dict(grain=.06, vig=.3, grade="", every=None, max_gap=None),
        world="brand-red", caption_style="subtitle", hook="statement", auto_angles=False,
        music="playful documentary score, 13 dB under",
        broll="paper-collage scenes on the brand colour: polaroids, stickers, notes, starbursts",
        pace="every named thing becomes a cut-out",
        best_for="documentary-style founder stories with lots of photos"),
    "street": dict(
        look=dict(grain=.03, vig=.4, grade="saturate(1.1) contrast(1.05)", every=2.2, max_gap=3.2),
        world="brand-ink", caption_style="outline", hook="hookbox:accent", auto_angles=True,
        music="upbeat light percussion, 13 dB under",
        broll="handheld real moments; one emoji-free stacked hook in the brand colour",
        pace="fast punch-ins, one word on screen at a time",
        best_for="energetic, real-world, people-first stories"),
    "raw": dict(
        look=dict(grain=.02, vig=.35, grade="contrast(1.04)", every=2.0, max_gap=3.0),
        world="brand-ink", caption_style="condensed", hook="none", auto_angles=True,
        music="none or a very low bed, 16 dB under",
        broll="almost none: tight face crop, the words carry it",
        pace="fast cuts, every pause removed",
        best_for="opinion, rants, straight-talk takes"),
    "interview": dict(
        look=dict(grain=.05, vig=.6, grade="sepia(.14) saturate(1.02) contrast(1.04)", every=3.0, max_gap=4.2),
        world="brand-ink", caption_style="subtitle", hook="hookbox:paper", auto_angles=True,
        music="warm moody bed, 14 dB under",
        broll="the question as stacked white boxes up top; warm grade",
        pace="medium, hold on reactions",
        best_for="Q&A and podcast answers"),
    "poetic": dict(
        look=dict(grain=.1, vig=.7, grade="grayscale(1) contrast(1.15) brightness(.95)", every=None, max_gap=None),
        world="brand-ink", caption_style="poem", hook="statement", auto_angles=False,
        music="emotional piano, 12 dB under",
        broll="the face in black and white (whole-film mono grade); real photos and clips stay in colour (hard rule: never grey out real photos); B-roll leads, face on the key lines",
        pace="slow, one line at a time",
        best_for="reflective, emotional turning points"),
    "clean-pro": dict(
        look=dict(grain=.02, vig=.35, grade="brightness(1.02)", every=None, max_gap=None),
        world="brand-ink", caption_style="subtitle", hook="hookbox:paper", auto_angles=False,
        music="soft corporate bed, 15 dB under",
        broll="close-up face, one white title box, minimal graphics",
        pace="calm and steady",
        best_for="advice from an operator, leadership"),
    "bold-punch": dict(
        look=dict(grain=.03, vig=.45, grade="contrast(1.08) saturate(1.08)", every=2.0, max_gap=3.0),
        world="brand-ink", caption_style="bold", hook="hookbox:ink", auto_angles=True,
        music="hard-hitting beat, 12 dB under",
        broll="full-frame proof, numbers as big cards",
        pace="very fast; caps captions with the spoken word lit",
        best_for="results, money, big claims"),
    # From Three Cuts' Red banner hook, the cut founders liked most: the face carries it, nothing gets in the way.
    "simple": dict(
        look=dict(grain=.02, vig=.4, grade="contrast(1.06) saturate(.96)", every=2.6, max_gap=3.4),
        world="brand-ink", caption_style="pill", hook="hookbox:paper", auto_angles=True,
        music="soft story bed, 14 dB under, or none",
        broll="almost none: the face full frame; a real photo only where a line names a place or a person",
        pace="steady punch-ins on cuts; 2-3 word captions with one accent word; the hook box only for the first 3 s",
        best_for="any founder, the safest first edit; the Three Cuts look"),
}
DEFAULT = "founder-film"
FILL = ("world", "caption_style")


def apply(spec):
    """fill world / caption_style / auto_angles from spec["edit_style"] where the spec leaves them out"""
    name = spec.get("edit_style")
    if not name: return None
    if name not in STYLES: raise SystemExit(f"edit_style must be one of {', '.join(STYLES)}; got {name!r}")
    st = STYLES[name]
    for k in FILL:
        spec.setdefault(k, st[k])
    lk = st["look"]
    if st["auto_angles"] and "auto_angles" not in spec:
        spec["auto_angles"] = {"every": lk["every"], "max_gap": lk["max_gap"]} if lk.get("every") else True
    spec.setdefault("film_look", {k: lk[k] for k in ("grain", "vig", "grade")})
    return st


def show(name=None):
    names = [name] if name else list(STYLES)
    for n in names:
        if n not in STYLES: raise SystemExit(f"unknown style {n!r}; styles: {', '.join(STYLES)}")
        st = STYLES[n]
        lk = st["look"]
        print(f"{n}{'  (default)' if n == DEFAULT else ''}\n  best for : {st['best_for']}\n  captions : {st['caption_style']}   world: {st['world']}   hook: {st['hook']}"
              f"\n  look     : grade {lk['grade'] or 'natural'}, grain {lk['grain']}, vignette {lk['vig']}, punch-in every {lk['every'] or '-'} s"
              f"\n  pace     : {st['pace']}\n  B-roll   : {st['broll']}\n  music    : {st['music']}\n")
