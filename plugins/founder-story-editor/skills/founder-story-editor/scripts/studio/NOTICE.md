# Studio lane: notices

The studio lane is part of the Founder Story Editor (Purely Personal). It contains code adapted from these open-source
projects. Their licences are reproduced below.

| Source | Licence | Used for |
|---|---|---|
| claude-editing-skills, Copyright (c) 2026 Artem Novitckii | MIT | the face-as-a-layer idea (the face video as one element that moves between full frame, card and split) and the 3 px selection-handle helper in `common.py` |
| lemo-opuscar, Copyright (c) 2026 LemoLab | MIT | the `noise()` helper and the filtered-noise synthesis approach in `sfxsynth.py`; the readcheck reading-time idea in `engine.py` |
| HyperFrames (npm `hyperframes` 0.8.185) | Apache-2.0 | the renderer; installed separately by `setup_renderer.py`, not vendored |
| GSAP 3.14.2 (`assets/gsap.min.js`) | GreenSock standard "no charge" licence, https://gsap.com/standard-license | the animation timeline inside each reel |
| JetBrains Mono, Silkscreen, Caveat (`assets/fonts`) | SIL Open Font License 1.1 (texts next to the fonts) | mono labels, pixel numbers, handwriting |
| Permanent Marker (`assets/fonts`) | Apache-2.0 (text next to the font) | marker notes in archive scenes |

Brand fonts and logos are never shipped here: each reel copies them from the selected brand kit.

## MIT licence (claude-editing-skills, lemo-opuscar)

Copyright (c) 2026 Artem Novitckii
Copyright (c) 2026 LemoLab


Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
