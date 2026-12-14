---
description: One-time setup — install the video tools, then save the founder's brand colours, fonts and logo
argument-hint: "[brand name, website or brand guide (optional)]"
---

Setup has two parts. Finish both, then tell the founder the next step is `/founder-story-editor:edit`.

**1. Tools (everything, in one run).** Run `${CLAUDE_PLUGIN_ROOT}/skills/founder-story-editor/scripts/setup_renderer.py` with a local Python 3.10 or newer (prefer python3.12, then python3, then python). Quote the full path. It makes a private virtual environment and installs everything the edit needs: Pillow, numpy, scipy, soundfile, onnxruntime, faster-whisper (transcription and the cut check), OpenCV (script-glance check) and the HyperFrames motion engine (needs Node.js 22 or newer). It supplies FFmpeg readers if FFmpeg is missing. If it says Node.js 22 is missing, install it from nodejs.org (or `brew install node` on a Mac) and run it again. On Ubuntu without venv, tell the founder to install `python3-venv`. Then run `edit.py doctor` with the interpreter setup printed. Its last line is the verdict: **READY** means go on; **NOT READY** names what is missing, so fix it and run setup again. Never call the core packages optional. The "extra studio tools" line (OpenMontage and the rest) is not needed for /edit. If setup already ran on this computer and doctor says READY, say so in one line and skip to part 2.

**2. Brand.** Ask these together in one short message, and accept "skip" for any of them:
- Brand or business name, and the social handle to show on videos.
- Two or three brand colours as hex codes: the accent (one strong colour for highlights), the dark text colour and the light background colour. If they give a website or brand guide instead, read the colours from it and confirm them.
- The logo file (PNG, ideally on a transparent background).
- Heading and body font files (.ttf or .otf). A Google Font name is fine: download the font's official files from Google Fonts. Without fonts the kit keeps the Purely Personal typeface.

For Purely Personal itself, use the built-in `purely-personal` kit (red #E90D41, black #0F0F10, cream #FAF8F4, Rethink Sans) and skip the questions.

Save the kit with `brand-save ID --name NAME --accent '#HEX' --ink '#HEX' --paper '#HEX' --handle HANDLE --logo LOGO.png --heading-font FONT.ttf --body-font FONT.ttf`, leaving out what was not supplied. Use a short lowercase ID such as `northwind`. Make it the default for every future edit with `brand-default ID`.

Show the brand working before finishing: run `graphics-gallery BRAND-PREVIEW.png --brand ID` and open the image in the conversation. It draws every diagram and motion graphic in their colours and fonts. Ask whether the colours look right, and save again if they want a change. End with: "Setup is done. Next step: put your video (and any photos or clips) in a folder, open that folder in Claude Code and run /founder-story-editor:edit."
