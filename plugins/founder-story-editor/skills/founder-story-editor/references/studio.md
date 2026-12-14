# Studio lane: motion reels on the brand kit

The studio lane turns a prepared founder take into a short vertical reel (1080x1920, 30 fps) where the founder's face,
the graphics and the captions live in ONE animated composition. Graphics are drawn in code (HTML + GSAP, rendered with
HyperFrames) and land on the exact spoken word. Everything takes its colours and fonts from the project's brand kit.

Use it for a story reel cut from a longer take: a number that counts up on "25 employees", a route that draws from
"Home" to "Finland", a self-drawing diagram for "step by step", a B-roll clip in a phone frame, a fast word flash.

## Setup (once)

```
python3 setup_renderer.py
```

This installs numpy, scipy and soundfile into the plugin renderer and, when Node.js 22 or later is present, HyperFrames
0.8.185 into `~/.founder-story-editor/engine`. Without Node 22 the setup says so; the rest of the editor still works.
The renderer is found in this order: `$FOUNDER_HYPERFRAMES`, `~/.founder-story-editor/engine/node_modules/.bin/hyperframes`,
then a local development install.

## Commands

```
edit.py studio prep PROJECT [--from S --to S] [--out DIR] [--world brand-ink|brand-paper|brand-red]
edit.py studio build  SPEC.json            write the composition (fails if a text is not on screen long enough)
edit.py studio stills SPEC.json 1.5 4 9    one draft render, frames at those times + stills/sheet.jpg
edit.py studio render SPEC.json            picture only -> SPEC.video.mp4 (renders the last build)
edit.py studio mix    SPEC.json            voice + music + sound effects -> spec "out", -14 LUFS
edit.py studio all    SPEC.json            build + render + mix
edit.py studio check  SPEC.json FILM.mp4   cut gate, no-overlap gate and pace gate
edit.py studio cutcheck TAKE.mp4 [SPEC]    HARD: no repeated word / phrase / line, no uncovered script glance
edit.py studio kit [NAME] [--match NAME]   founder reference kits (real photos, B-roll, KIT.md shot map)
edit.py studio edit-styles [NAME]          the 13 editing styles (caption look, world, hook, pace, B-roll, music)
edit.py studio prep PROJECT --style NAME   starter spec set to a style (default founder-film)
```

`prep --kit danny` links a kit into the studio folder as `kit/` (use `kit/photos/<name>.jpg`, `kit/broll/<name>.mp4`).

`prep` needs a project whose take has been prepared and transcribed. It writes into `PROJECT/studio/` (or `--out`):
`face.mp4` (the take or the excerpt, 1080x1920, keyframe every second, no sound), `voice48.wav`, `words.json`
(word timings with punctuation, rebased to the excerpt), `face.json` (where the face is, found with Apple Vision on
macOS, OpenCV if installed, else a default with a warning), `brand/` (the kit's brand.json, fonts and logo) and a
starter `spec.json`. Each spec renders in its own project folder (spec `"proj"`, default `<spec name>.proj`), never shared.
Only one render runs at a time on the machine (a lock in `~/.founder-story-editor`).

## The spec

```json
{
 "world": "brand-ink", "dur": 15.6, "brand": "brand", "proj": "proj",
 "face": "face.mp4", "voice": "voice48.wav", "words": "words.json", "out": "reel.mp4",
 "face_box": "0.387,0.416,0.544,0.506",
 "caption_style": "pill", "accent_words": ["Finland", "COVID"], "spell": {"linkedin": "LinkedIn"},
 "face_track": [{"t": 0, "mode": "split", "top": 1000}, {"t": 4.3, "mode": "full"},
                {"t": "COVID", "mode": "cut", "punch": 1.18}],
 "captions": [[0, 9.2, "pill"], [11.0, 15.6, "pill"]],
 "beats": [{"type": "countup", "t0": 0, "t1": 1.5, "value": 20, "at": "20", "label": "years ago"}],
 "music": {"track": "../sound/underscore.wav", "under": 18, "start": 0.5, "dips": [[9.2, 11.0]]}
}
```

- Times are seconds, or a spoken word: `"Finland"`, `"I#7"` (the 7th time "I" is said), `"work+0.25"`, `"step#2-0.1"`.
- `brand`: the folder `prep` wrote, a saved kit id, or a `.brand.zip`.
- `spell`: how a word is written in captions. Captions never invent spellings; only these replace the transcript.
- `music` is optional (founder stories: a reflective cinematic underscore, never a celebration track): `under` = dB under the voice, `start` = when it fades in, `dips` = 6 dB lower spans.
- `out_nomusic`: also write a version with voice and effects only.
- `face_full_scale` (1.22), `face_native_w` (caps magnification at 1.5x the source), `auto_angles` (true or
  `{min_hold, every, max_gap}`: hard wide/close cuts on sentence starts inside long card or split holds), `angle_zoom` (1.25).

## Face modes (`face_track`)

| mode | what | keys |
|---|---|---|
| `full` | full frame | `punch` (zoom factor), `d` (move time) |
| `cut` | hard cut to a new full-frame zoom | `punch` |
| `split` | graphics above, face fills the bottom in a rounded card | `top` (960), `margin` (24), `eye`, `r` |
| `card` | face in a rounded card anywhere | `box` [l, t, w, h], `s`, `eye`, `r`, `sfx` |
| `hide` | face off (the graphic owns the frame) | |
| `wash` | an accent light sweep + whoosh at a section change | |
| `angle` | hard cut to a `wide` or `close` framing inside the held card / split | `of` |

The face video always covers its card (no gaps) and the corners are always rounded.

## Captions

`captions` is a list of `[from, to, look]` (or `[from, to, look, y]`); spans with no entry have no captions.
Ten looks (full table, gallery and the creator study: `caption-styles.md`): `pill`, `karaoke`, `serif`, `bold`,
`highlight`, `outline` (one word at a time), `condensed`, `stack`, `subtitle`, `poem`. Light worlds switch the white-text
looks to a box (karaoke/serif to pill; condensed/stack/subtitle/poem to highlight). Every look uses the brand accent.
Hard rule built in: a caption never sits on the face. It moves below the chin, then below the card; if neither fits,
the build stops and says so. Captions stay above y 1770 (platform UI).

## Worlds

| world | background | text | graphic accent | captions accent |
|---|---|---|---|---|
| `brand-ink` | kit ink, soft accent glows | kit paper | kit accent | kit accent |
| `brand-paper` | kit paper, light glows | kit ink | kit accent | kit accent |
| `brand-red` | kit accent (bold stage) | kit paper | kit paper | kit accent |

Fonts: the kit's heading, heading-italic and body fonts (copied into each reel); JetBrains Mono for small labels.
Every scene colour is computed from the world at build time; source design colours are re-hued onto the kit accent.

## Story scenes (founder stories: use these first)

`hookbox` (the opening title in a box: `variant` ink / accent / paper / headline, `lines` in the founder's words, optional
`at` per line, `lead` for headline; see `caption-styles.md`).


- `brandmark`: logo + handle top-left for the whole reel (`white`/`hide` spans for light shots / full-screen moments).
- `statement`: a two-level title OFF the face: small italic kicker + huge caps words that land per word
  (`kicker`, `kicker_at`, `words [{text, at, accent}]`, `y`, `size` auto to one line). The founder's own words only.
- `polaroids`: real photos drop as white-framed prints over a blurred copy, one per word, optional red `stamp`.
- `grade`: colour mood on the face for a span: `look` desat (the loss, ~55 %), mono, dim; warm return on `t1`.
- `panels`: N stacked rounded clips, each with big caps text on its word (e.g. NO PLAN / NO NICHE / NO CLIENTS).
- `montage`: hard cuts per word through real clips/photos with accent labels; default fit `contain` (blurred
  backdrop + exact-size window, never magnified past `max_mag` 1.5). Use to cover a script glance with real footage.

Frame-study defaults (68 reels studied frame by frame): change the picture every 1.1-1.6 s, punch x1.2 on cuts only,
slow push about +2.5 %/s, loss beat desaturated not black and white, end on the founder's face (never on black).

## Scenes (`beats`, each `{"type": ..., "t0", "t1", ...}`)

Core
- `logo`: logo slam (`logo`: `"logo:brand"` or an image), optional wordmark and chips. Use: the company name.
- `pills`: glass (`look` "g") or white ("w") pills over the face, one per word: `pills [{text, at, x, y}]`, `tick`.
  Place them above the head; pills are not moved off the face automatically.
- `chart`: bars grow and numbers count on their words: `title`, `bars [{label, value, at, accent, fmt}]`. Use: before/after numbers.
- `mark`: circle / underline / arrow drawn on a word: `at`, `box`, `kind`. Use: point at something on screen.
- `result`: a glowing player with a real video: `title`, `video`, `kicker`, `credit`. Use: the outcome shown for real.

Media
- `screen`: a real clip or photo in a rounded window: `src`, `frame` browser|phone|none, `box`, `crop`, `zooms`, `rings`,
  `clicks`, `chip`. Use: B-roll, the first post, a screenshot. `fit` defaults to `contain` for frame none/phone without
  a `crop`: the window takes the picture's own shape inside `box` (centred, `valign` middle|top), never past `max_mag`
  1.5x, so nothing is cut. `fit: cover` (browser default) fills the box and crops.
- `story3`: three proof cards land together with a bold title. Use: three receipts (posts, press, photos).
- `compare`: before card, a drawn arrow, after card (`left`, `right`, `arrow_at`), or a numbered list variant.

Journey (not in founder stories: hard rule 3)
- `transit`: a route map that draws station by station: `stations [{label, at}]`, `shape` step|flat, `branch`, `counter`.
  Use: moves, career steps, "from A to B".

Archive (archival looks: prints go grey and the loupe magnifies; not for a founder's real photos)
- `lighttable`: screenshots on a light table, one lifts and comes alive (`items`, `alive_at`, `strike_at`).
- `evidence`: an investigation board with pinned photos, notes and strings (`items`, `strings`, `marks`, `zoom`).
- `headline`: a news-style card; `source` and `date` are required. Use: press coverage, a real announcement.
- `physical`: a number as stacked blocks or coins with an honest unit (`stacks`, `material`, `legend`).
- `pictogram`: people as figures, some lit (`n`, `highlight`, `steps`, `stat`). Use: "1 in 10", team size.

Stats
- `countup`: a big number counting onto its word: `value`+`at` or `steps`, `prefix`, `suffix`, `label`, `kicker`, `font`,
  `meter`. Use: "20 years", "five branches", "25 employees".
- `keynote`: a stage-style name + number + tiles (`name`, `number`, `label`, `tiles`).
- `flash`: full-frame word cards for a few frames each, then the held line: `cards [{word, at, field red|black|paper}]`,
  `line`, `line_at`, `key`. Covers the face; use once per reel on the hardest line.
- `ticklist`: a checklist, each row ticks on its word (`rows`, `title`, `reveal`). Max 6 rows.
- `wipe`: before/after slider revealed on a word (`before`, `after`, `at`).
- `stickers`: handwritten tag stickers on a card or the face (`items [{text, at, x, y, tone, arrow}]`).
- `facewipe`: a shaped wipe that reveals or hides the face (`t`/`at`, `dir`, `shape`); pair with a face_track entry.

Diagram (teaching reels only, never in a founder story: hard rule 3)
- `diagram`: a teaching drawing that draws itself above the face: elements from a shape library (node, arrow, road,
  ladder, block, mountain, flag, door, loop, scale, funnel, iceberg, timeline, ...), each on its word, ONE accent element,
  a punch line (`"Built *my own*"`), themes glass|chalk|neon|blueprint|paper, `face_top`. Lay it out from a scenario:
  ```
  python3 studio/diagram_plan.py plan scenario.json --words words.json -o beat.json
  python3 studio/diagram_plan.py --fit "Slowly, step by step, I built something of my own."
  python3 studio/diagram_plan.py --list
  ```
  scenario: `{"idea", "metaphor" (optional), "beats": [{"text", "at"}], "punch", "punch_at", "title", "t0", "t1", "face_top"}`.

## Gates

- `studio cutcheck` (HARD): re-transcribes the cut verbatim (mlx-whisper, else faster-whisper large-v3-turbo) and fails
  on a doubled word, a 3+ word phrase said twice or a repeated line; watches the head 5x a second (YuNet, OpenCV Zoo,
  downloaded once and checksum-verified; needs `opencv-python-headless`) and fails on any look away from the lens
  >= 0.3 s unless the face is hidden then (built spec) or the span is in spec `gaze_ok [[t0, t1, "why"]]`.
- captions: a caption is skipped while its words are already on screen (no word shown twice).
- `layoutcheck` (every build, HARD): fails when a window shows less than 75 % of a picture's width or height (a cropped
  head), a picture is blown up past 1.5x, or a panel shows less than 60 % of its clip. Waive a reviewed item with spec
  `layout_ok: ["src", ...]`.
- readcheck (every build): each text must stay up 0.6 s + 0.22 s per word. A FAIL stops the build (exit 2): move `t1`
  later or land the text on an earlier word.
- `studio check`: overlap gate (nothing within 40 px of a held face card; the video fills the card) and pace gate
  (something new in the frame at least 5 times per 10 s, no still stretch over 2.5 s; WARN is advice, FAIL is not).
- Look at `stills/sheet.jpg` before rendering the full reel.

## Render times (M1, 8 GB)

15.6 s excerpt with six scenes: draft stills 35 s, full render 64 s, mix 10 s. 6 s excerpt: draft 18 s.
Plan roughly 4-5 s of render per second of reel at delivery quality. Render one reel at a time.

## Credits

See `scripts/studio/NOTICE.md` (MIT: claude-editing-skills, lemo-opuscar; Apache-2.0: HyperFrames; font licences).
