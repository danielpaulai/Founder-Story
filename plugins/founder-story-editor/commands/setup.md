---
description: One-time setup. First the founder's brand colours, then the video tools, then the rest of the brand kit. Ends with the exact message to paste next.
argument-hint: "[brand name, website or brand guide (optional)]"
---

Setup has four steps, in this order. Do not install anything or ask anything else before step 1 is answered.

**Step 1. Brand colours first (the most important answer).** Every caption, title, highlight and graphic in their films uses these colours, so ask for them before anything else, in one short message:

> Before I install anything: what are your brand colours? Send 2 or 3 hex codes:
> 1. **Accent** (your one strong colour, used for highlights and the spoken word), e.g. `#E90D41`
> 2. **Dark** (text on light backgrounds), e.g. `#0F0F10`
> 3. **Light** (background for light scenes), e.g. `#FAF8F4`
> Don't have hex codes? Send your website or brand guide and I'll read them from it.

If they send a website or brand guide, read the colours from it and confirm them in one line ("Accent #…, dark #…, light #…: right?"). If they give only the accent, derive a near-black dark and an off-white light from it and say so. Never pick their colours yourself without asking, and never fall back to another brand's colours. For Purely Personal itself use the built-in `purely-personal` kit (red #E90D41, black #0F0F10, cream #FAF8F4, Rethink Sans) and go to step 2.

**Step 2. Tools (everything, in one run).** Run `${CLAUDE_PLUGIN_ROOT}/skills/founder-story-editor/scripts/setup_renderer.py` with a local Python 3.10 or newer (prefer python3.12, then python3, then python). Quote the full path. It makes a private virtual environment and installs everything the edit needs: Pillow, numpy, scipy, soundfile, onnxruntime, faster-whisper (transcription and the cut check), OpenCV (script-glance check) and the HyperFrames motion engine (needs Node.js 22 or newer). It supplies FFmpeg readers if FFmpeg is missing. If it says Node.js 22 is missing, install it from nodejs.org (or `brew install node` on a Mac) and run it again. On Ubuntu without venv, tell the founder to install `python3-venv`. Then run `edit.py doctor` with the interpreter setup printed. Its last line is the verdict: **READY** means go on; **NOT READY** names what is missing, so fix it and run setup again. Never call the core packages optional. The "extra studio tools" line is not needed for /edit. If setup already ran on this computer and doctor says READY, say so in one line and go to step 3.

**Step 3. The rest of the brand kit (all optional).** Ask in one message, and make clear each one is optional ("skip" is fine):
- Brand or business name, and the social handle to show on videos.
- **Logo (optional).** A PNG, ideally on a transparent background. No logo? The films show the handle in their accent colour instead.
- **Fonts (optional).** Their heading and body font files (.ttf/.otf) or a Google Font name. If they have none, **suggest two pairings that suit their colours** and let them pick one or say "skip" (then the house typeface stays):

| Their accent feels | Suggest (Google Fonts, free) |
| --- | --- |
| Warm and bold (reds, oranges, hot pink) | Rethink Sans + Instrument Serif, or Archivo Black + Inter |
| Calm and trusted (blues, navy, teal) | Manrope + Fraunces, or Plus Jakarta Sans + Lora |
| Natural and growing (greens, olive, earth) | DM Sans + DM Serif Display, or Outfit + Libre Baskerville |
| Premium and creative (purple, gold, black) | Sora + Playfair Display, or Space Grotesk + Cormorant |
| Bright and playful (yellow, lime, cyan) | Poppins + Gloock, or Nunito Sans + Bricolage Grotesque |

Say in one line why ("your red reads bold, so a heavy sans for titles and a soft serif for the story words"). After they pick, download only the official font files from Google Fonts.

**Colour advice (always).** Check their accent reads on both their dark and their light colour. If it is too pale to read on the light colour (a pale yellow or lime) or too dark to show on the dark colour (a navy accent on near-black), suggest a slightly deeper or brighter shade of the same colour for text, keep theirs for shapes, and let them choose. If they gave only one colour, suggest the dark and light that suit it.

Save the kit with `brand-save ID --name NAME --accent '#HEX' --ink '#HEX' --paper '#HEX' --handle HANDLE --logo LOGO.png --heading-font FONT.ttf --body-font FONT.ttf`, leaving out what was not supplied: the logo and fonts are optional; the three colours from step 1 are always supplied. Use a short lowercase ID such as `northwind`. Make it the default for every future edit with `brand-default ID`.

Show the brand working: run `graphics-gallery BRAND-PREVIEW.png --brand ID` and open the image in the conversation. Ask whether the colours look right, and save again if they want a change.

**Step 4. Show exactly what to do next.** End with this, filled in with their details, so they can copy and paste it:

> Setup is done. Your brand **NAME** (accent #HEX) is saved and every edit will use it.
>
> **Next:**
> 1. Put your talking-head video in a folder. Add any photos or short clips (B-roll) of the people, places and moments you talk about, if you have them. No B-roll is fine too.
> 2. Open that folder in Claude Code.
> 3. Paste this:
>
> ```
> /founder-story-editor:edit Edit my founder story video in this folder into a vertical film for Instagram Reels and TikTok. Use my photos and clips in this folder on the lines they show. Show me the stills before the final render, then give me the MP4.
> ```
>
> Want a particular look? Add "in the STYLE style" (styles: founder-film, journal, stage, cinematic, explainer, podcast-stack, collage, street, raw, interview, poetic, clean-pro, bold-punch). Leave it out and I'll pick the best one for your story.
