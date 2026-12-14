---
description: Edit a founder's video into a finished vertical film — best takes, no repeats, their real photos and B-roll, story scenes, captions, music, checked
argument-hint: <video file or folder, optional photos, B-roll, references or brief>
---

Use the installed editor at `${CLAUDE_PLUGIN_ROOT}/skills/founder-story-editor/scripts/edit.py` (call it EDIT below) with the interpreter that setup printed (`~/.venvs/founder-story-editor/bin/python`). Read SKILL.md, `references/studio.md`, `references/caption-styles.md` and `references/edit-craft.md` first. Work in the current folder.

First run `EDIT doctor`. If its last line is not **READY**, stop and tell the founder to run `/founder-story-editor:setup`. Never install tools in the middle of an edit.

**Nothing optional stops the edit.** No logo (the handle shows in their accent), no fonts (the house typeface), no kit, no B-roll, no music file (voice and sound effects only), a missing photo or a mistyped word in one beat (that beat is skipped with a WARN and the film still builds). Fix what you can, and list every WARN for the founder at delivery. Only the quality gates stop a film: cut check, readcheck, layoutcheck, captions on the face.

**Their brand colours, always.** Run `EDIT brands` and use the founder's default kit from setup: every caption accent, title, label, highlight and graphic takes its colours from that kit. If no kit of theirs exists, ask for the accent, dark and light hex codes before editing and save them with `brand-save` (setup step 1). Never edit in another brand's colours.

**The style.** If the founder names a style, use it. Otherwise pick the best one for their story and say why in one line (`EDIT studio edit-styles` lists all 13 with their caption look, world, hook, pace, B-roll and music): `founder-film` is the default for a founder story; `poetic` or `cinematic` for a quiet emotional story; `collage` when there are many old photos; `interview`/`podcast-stack` for a conversation; `stage`/`bold-punch` for results and proof; `street` for energetic real-world footage; `raw` for a straight-talk take; `journal`/`explainer`/`clean-pro` for calm, light brands. The style sets the caption look (10 types), the world, the hook box and the pace; the hard rules below always win over the style.

**Everything we learned from founder feedback (keep all of it).** The rules below plus: the voice stays natural (no speed-up past 1.04, no chopped words, no echo; clean the room tone), every gap over 0.2 s inside a line is trimmed but no cut lands inside a sentence's breath, the best take of each line wins, the film opens on the founder's face and ends on it (never a full-screen card), B-roll lands on the word that names it (within 0.15 s), and captions never cover the face.

**Hard rules (every founder story, no exceptions)**

1. **Nothing said twice.** No doubled word ("Maybe maybe"), no phrase said twice, no line repeated later as a callback, no second take left in. Keep the single best, on-camera take of each line. When a line is restated, keep one version (trim the repeat where the cut stays clean).
2. **No script reading on camera.** Any look away from the lens of 0.3 s or more is cut out, or the face is hidden under full-screen real B-roll for that span. A smile tilt or a blink checked by eye on a 5 fps strip can be marked `gaze_ok` with the reason.
3. **No frameworks in a story.** No teaching diagrams, staircases, route maps, funnels, checklists, numbered steps or invented titles. Show each line with the founder's real photos and footage (kit first), their own words as titles, and the numbers they actually say.
4. **Never the same words twice on screen.** Labels and titles use the founder's own words; a caption is skipped while those words are on screen (the engine does this).
5. **Every picture shown whole.** A photo or clip keeps its own shape: never crop away heads, faces or the thing that matters, never blow it up past 1.5x, never grey out real photos, no magnifier or loupe effects. `layoutcheck` fails the build otherwise.
6. **Titles and labels never on the face.** The logo sits top-left; big titles sit above the face card; labels sit above the picture.
7. **Story music, not celebration music.** A reflective, cinematic underscore (soft piano, strings, ambient pads) that lifts gently at the turn. Never party, hype or "celebration" tracks. 12-16 dB under the voice, dipped under the hardest lines, ending on the founder's face (never on black).
8. **Gates.** `studio cutcheck` must PASS on the cut before any graphics, `readcheck` and `layoutcheck` on every build, and `studio check` on the final. A FAIL is never delivered.

**Steps, in order.** Show a picture at each choice and recommend one option. Keep the founder's real words and order of events.

1. **Read the video.** `EDIT init PROJECT --video VIDEO --brand KIT` transcribes it. Read the whole transcript with timestamps. Find the story: who they are, the start, the loss or low point, the decision, the result, the invitation. Mark every retake, every repeated phrase and every look away from the lens.
2. **Cut it.** Pick the best take of each line (on camera, clean, energetic) and drop retakes, false starts, repeats and dead air. Run `EDIT prepare VIDEO CUT --clean --transcript WORDS.json --keep FROM TO …` with one `--keep` per chosen line, padded about 0.08 s before and 0.14 s after the words. A founder story lands at 60-90 s. Then `EDIT studio cutcheck CUT/take.mp4` and recut until it PASSES. Then `EDIT init PROJECT2 --video CUT/take.mp4 --transcript CUT/words.json --brand KIT`.
3. **Gather the real pictures.** Run `EDIT studio kit --match "FOUNDER NAME"`. A kit (Danny Paul: `danny`) holds their real photos, B-roll and a line-by-line shot map in KIT.md: use it first. Add the founder's own photos and clips from the folder. Look at every picture before using it (no text cards, no other people's faces as the subject, no black frames). Never generate a stand-in for a real person.
4. **Prep the film.** `EDIT studio prep PROJECT2 --out FILM --style STYLE --kit KIT` (the style from above; add `--world` only to override it). It writes face.mp4, voice, words, the face box, the brand, and a starter spec.json already set to the style's caption look, world and pace.
5. **Write the spec, line by line** (`references/studio.md`). The shape that works:
   - 0-4 s: the founder's face in a card with the hook above it in their words: a `statement` ("if you don't know me / I'M DANNY.") or the style's `hookbox` (ink / accent / paper / headline); `brandmark` (logo top-left) for the whole film.
   - Places, people and the past: their real photos as `screen` (frame "none": the window takes the photo's shape) or `polaroids`, one per spoken word.
   - The loss: a `statement` ("then came / COVID."), `grade` desat on the face, a `countup` of the numbers they say.
   - The low point: stay on the face (the still moment), or a `montage` of their real clips with a label in their words.
   - The turn: `statement` with the date, then clips of what they did.
   - Proof: a `montage` of real stage, client and event footage with labels in their words, cut on each word.
   - The invitation: back on the face, a last `statement`, a follow pill, and end on the face.
   - `face_track`: card / split while graphics show, `hide` under full-screen montage (and to cover any glance), `full` with `cut` punches about 1.2 on the emotional lines, `auto_angles` on. Change the picture every 1.1-2.5 s.
   - `music`: a story underscore (rule 7) with `dips` under the hardest lines. Use a cleared track the founder supplies, or ask the music-orchestrator agent for an original reflective score (`EDIT music-score PROJECT2 --brief BRIEF.json --source original`, mood reflection → hope) and set `music.track` to the `music.wav` it writes. Never a party, hype or celebration track.
6. **Look before rendering.** `EDIT studio stills FILM/spec.json T1 T2 …` with a time in every beat, then open `stills/sheet.jpg`. Fix what you see: a cropped head, an empty half-frame, a title on the face, a label late, a picture that does not match the words. Repeat until the sheet is clean and readcheck and layoutcheck PASS.
7. **Render and check.** `EDIT studio all FILM/spec.json` (one render at a time, about 4 s per second of film), then `EDIT studio check FILM/spec.json FILM/OUT.mp4`. Make a contact sheet of the final at 1.5 s, look at every frame, and run the edit-reviewer agent. Fix every FAIL; a WARN needs a reason. Loudness is -14 LUFS.
8. **Deliver.** Return the MP4 path, a voice-only version, a one-line caption and the check results. Open the video for the founder.

When the founder asks for a change ("use the other take", "logo off", "this clip a second later"), edit the spec, re-run stills for that beat, then render and check again.

The older one-pass editor (`EDIT preview/export`, `style`, `graphic`) stays available for a quick captioned cut when the founder asks for one, or when the motion engine cannot be installed; the hard rules still apply.

$ARGUMENTS
