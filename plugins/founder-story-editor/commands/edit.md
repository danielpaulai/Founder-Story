---
description: Edit a founder's video into a branded vertical film — cut, frame, captions, B-roll or drawn graphics, music, check
argument-hint: <video file or folder, optional B-roll, references or brief>
---

Use the installed editor at `${CLAUDE_PLUGIN_ROOT}/skills/founder-story-editor/scripts/edit.py` (call it EDIT below) with the interpreter that setup printed, and read the accompanying SKILL.md, `references/edit-craft.md` and `references/graphics.md`. Work in the current folder. The founder's brand from setup is the default; use another kit only when they name one.

**Hard rules (every founder story, no exceptions)**

1. **Nothing said twice.** No doubled word ("Maybe maybe"), no phrase said twice ("someone gave me a chance to be a trainer… someone gave me a chance to be a speaker"), no line repeated later as a callback, no second take left in. Keep the single best, on-camera take of each line. When the founder restates a line, keep one version (trim the repeated part where the cut stays clean, e.g. "Then someone gave me a chance to be a speaker").
2. **No script reading on camera.** Any look away from the lens of 0.3 s or more (at a script, a laptop, notes) is cut out, or the face is hidden under full-screen real B-roll for that span. Never show it. A smile tilt or a blink checked by eye on a 5 fps strip can be marked `gaze_ok` with the reason.
3. **No frameworks in a story.** A founder story is not a lesson: no Stage Lab or teaching diagrams, staircases, route maps, funnels, numbered steps or invented titles ("Any work", "The 3 phases"). Show the line with the founder's real photos and footage (kit first), the founder's own words as statements, and the numbers they actually say.
4. **Never the same words twice on screen.** A caption is skipped while the same words are already on screen as a title, label or chip (the engine does this). Labels use the founder's own words.
5. **Gate.** `edit.py studio cutcheck TAKE [SPEC]` re-listens to the cut and watches the head. It must PASS on the prepared take before any graphics work, and `studio check` runs it again on the final. A FAIL is never delivered.

Follow these steps in order. Keep the founder's real words and order of events. Show a picture at each choice and recommend one option.

1. **Read the video.** Transcribe the take (init does this) and read the full transcript with timestamps. Find the story: the start, the loss or turning point, the decision, the result and the invitation. Note every retake, every repeated phrase and every look away from the lens (a script glance).
2. **Cut it.** Pick the best take of each line and drop retakes, false starts and dead air. Run `EDIT prepare VIDEO CUT-FOLDER --clean --cut-pauses --transcript WORDS.json --keep FROM TO …` with one `--keep` per chosen line, padded about 0.15 s before and 0.3 s after the words. A founder story usually lands at 45–90 s. Then run `EDIT studio cutcheck CUT-FOLDER/take.mp4` and recut until it PASSES (rule 1 and 2). Then `EDIT init PROJECT --video CUT-FOLDER/take.mp4 --transcript CUT-FOLDER/words.json`.
3. **Frame it.** Run `EDIT review PROJECT --frames`. For a wide or full-body shot use `frame PROJECT fill --zoom 1.3–1.5 --focus-y …` so the eyes sit about a third of the way down and the face stays above the caption band (y 1040–1260). Never magnify more than 1.5x. Add a gentle push on two to four turning points with `motion`.
4. **Colour.** Run `looks` on a clear frame, show it, recommend one, then `look PROJECT NAME` and `match-color PROJECT --finish cinema-print`. For the hard stretch of the story (the loss, the low point), drain the colour with `mood PROJECT --at START END --look mono` so it returns on the turn. Use it once.
5. **Opening and captions.** Give three or four grounded hooks with the video-opening-title skill, preview them with `opening-options`, apply with `opening --pick`. Offer Classic or Headline Cut captions with `style PROJECT --variation …`.
6. **Pictures over the words.** Go line by line:
   - The founder supplied B-roll or photos: match each to the line it shows (`cue`, then `choose --file`). Real footage always comes first.
   - A known founder: run `EDIT studio kit --match "NAME"`. A kit (e.g. `danny`) holds their real photos, B-roll and a line-by-line shot map (KIT.md); prep with `--kit NAME` and use it first.
   - No footage for a line that counts (years, branches, people): a number counting on its word, in the founder's words. Never a framework, diagram, step chart or invented title (rule 3). Split layout by default so the founder stays on screen.
   - Emotional, personal lines: stay on the founder's face with captions only.
   - Skip any placeholder cue nobody can supply with `choose PROJECT N --skip`.
7. **Sound.** For music, run `music-options` (worldwide) and the music-orchestrator agent, or `music-score PROJECT --brief BRIEF.json --source original --apply` for an original offline score under the voice. Follow the SKILL.md music rules.
8. **Preview, check and deliver.** Run `preview PROJECT --mode say-it` and look at stills at the opening, each graphic, each cutaway and the last second. Fix what you see: text over the face, a graphic that covers the logo or caption, a beat that lands late. Then `export PROJECT --mode say-it` and `check PROJECT` (studio lane: `studio check SPEC FILM`, which re-runs the cut check). Fix every FAIL and explain any WARN. Then run the edit-reviewer agent on the project and fix what it finds. Return the MP4, cover, caption text, SRT and the check result.

Ask the founder only for choices that matter (look, opening, caption style, music) and keep going on everything else. Use the shot-finder, stabilize and caption-file actions when footage needs them.

$ARGUMENTS
