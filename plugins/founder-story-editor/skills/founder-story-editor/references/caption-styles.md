# Caption types, hook boxes and editing styles

![10 caption types and 4 hook boxes](caption-gallery.jpg)

Every look below draws its colours from the founder's brand kit (setup step 1). No look carries a colour of its own: "accent" always means the founder's accent hex.

## Where these came from

In December 2026 we watched recent reels from ten top creators, frame by frame, and wrote down how each one captions, titles, frames and paces a talking-head video. We took the techniques (size, weight, position, motion, rhythm), not anyone's branding, fonts, footage or words.

| Creator | What we saw | Became |
| --- | --- | --- |
| Alex Hormozi | Clean white captions mid-frame with soft shadow, the quoted key phrase in a highlight colour; the hook in a black box, bold white italic caps; punch-ins on sentence starts | `subtitle` captions, `hookbox: ink`, style `stage` |
| Iman Gadzhi | Cinematic lifestyle B-roll leads, film grain and vignette, few or no burned-in captions, slow held shots | style `cinematic` |
| Ali Abdaal | Big title at the top with one italic accent word; captions in a white rounded box, the spoken word dark, the rest grey | `highlight` captions, `hookbox: headline`, style `explainer` |
| Dan Koe (with Jun Yuh) | Stacked podcast split; caption on the seam: a few small words over one huge bold caps key word; plain paper statement cards | `stack` captions, style `podcast-stack` |
| Steven Bartlett | Paper-collage scenes on a bold colour field (notes, cut-outs, starbursts); small two-line lowercase captions | style `collage` (uses `subtitle`) |
| Simon Squibb | Hook in bright colour boxes, one line per box; one word on screen at a time, bold, coloured, thick dark outline; punch-ins | `outline` captions, `hookbox: accent`, style `street` |
| GaryVee | Tight podcast crop; condensed bold lowercase 1-3 words with the speaker's punctuation kept | `condensed` captions, style `raw` |
| Chris Williamson | The question in stacked white rounded boxes, black text; warm moody grade; small white captions | `hookbox: paper`, style `interview` |
| Jay Shetty | Black-and-white B-roll, small italic captions centred, slow and emotional | `poem` captions, style `poetic` |
| Leila Hormozi | Close-up face, one white title box with black bold text, small calm captions | style `clean-pro` |

## The 10 caption types (`caption_style`, or per range in `captions`)

| Type | Look | Use it for |
| --- | --- | --- |
| `pill` | dark glass pill, spoken words brighten, accent word in accent | light (paper) worlds, journal stories |
| `karaoke` | big heavy white words, the spoken word lights in the accent | the default founder film (V1) |
| `serif` | white words, the accent word in the italic accent face | reflective dark films |
| `bold` | caps with a dark outline, the spoken word turns the accent | results, money, big claims |
| `highlight` | white box, grey words turn dark as said, accent word marked in the accent | friendly explainers, light brands |
| `outline` | ONE word at a time, accent fill, thick dark outline, pops in | energetic street / people stories |
| `condensed` | tight condensed lowercase, punctuation kept | straight-talk, rants, podcast clips |
| `stack` | small lead-in words over one huge caps key word (accent word, else the longest) | conversation clips, punchy lines |
| `subtitle` | small quiet white text, accent word coloured | interviews, stage clips, calm advice |
| `poem` | italic, slow soft fade | emotional turning points, black-and-white beats |

On a light (paper) world the white-text types switch automatically to a readable box (`karaoke`/`serif` → `pill`; `condensed`/`stack`/`subtitle`/`poem` → `highlight`). Every type obeys the hard rules: never on the face, never repeating words already on screen.

## The 4 hook boxes (`hookbox` beat)

```json
{"type": "hookbox", "variant": "ink", "t0": 0.2, "t1": 3.8, "lines": ["I lost everything", "in one month"], "at": ["lost", "month"]}
```

| Variant | Look |
| --- | --- |
| `ink` | one black box, bold white italic caps |
| `accent` | one box per line in the brand accent, bold text in the readable on-accent colour |
| `paper` | one white rounded box per line, black bold text |
| `headline` | no box: big italic caps in the accent, small caps lead-in line (`lead`) |

Lines are the founder's own words, max about 22 characters each, above the head (default `y` 230). The `statement` scene stays the default founder-story title.

## The 14 editing styles (`edit_style`, or `studio prep --style`)

`edit.py studio edit-styles` prints them all; `edit.py studio edit-styles NAME` prints one. A style fills `world`, `caption_style` and `auto_angles` where the spec leaves them out, and gives Claude the brief for hook, pace, B-roll and music. Spec keys always win, and the hard rules always win over a style.

| Style | Captions | World | Hook | Best for |
| --- | --- | --- | --- | --- |
| `founder-film` (default) | karaoke | brand-ink | statement | founder stories (the approved V1 look) |
| `journal` | pill | brand-paper | statement | gentle personal stories (the V2 look) |
| `stage` | subtitle | brand-ink | hookbox ink | keynote and teaching clips |
| `cinematic` | poem | brand-ink | statement | aspirational journeys |
| `explainer` | highlight | brand-paper | hookbox headline | friendly how-I-did-it stories |
| `podcast-stack` | stack | brand-ink | statement | interview and conversation clips |
| `collage` | subtitle | brand-red | statement | documentary stories with many photos |
| `street` | outline | brand-ink | hookbox accent | energetic real-world stories |
| `raw` | condensed | brand-ink | none | straight-talk takes |
| `interview` | subtitle | brand-ink | hookbox paper | Q&A and podcast answers |
| `poetic` | poem | brand-ink | statement | emotional turning points |
| `clean-pro` | subtitle | brand-ink | hookbox paper | operator advice, leadership |
| `bold-punch` | bold | brand-ink | hookbox ink | results, money, big claims |
| `simple` | pill | brand-ink | hookbox paper | any founder, the safest first edit (Three Cuts Red banner look) |

Music in every style is a story or mood bed under the voice, never a celebration track in a founder story (hard rule 7).
