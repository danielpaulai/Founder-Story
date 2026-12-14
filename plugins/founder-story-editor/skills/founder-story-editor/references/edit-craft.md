# Edit craft: rules learned on real edits

House rules from Purely Personal's Three Cuts editor, applied to founder films. `check` tests the ones that can be measured; the edit-reviewer agent checks the rest.

## Cutting
- **Retakes hide in plain sight.** A founder restarts mid-sentence and the transcript merges both tries into one line. Read the transcript with timestamps and keep only the best take of each line.
- **No fragments.** A kept piece under 0.6 s ("the", "we'll") flashes as a jumpy gap. Drop it.
- **Cut in the silence between words.** Local transcripts run 0.1 to 0.15 s early. Pad each kept line about 0.15 s before and 0.3 s after, more after soft endings ("wasn't", "page").
- **Dead air.** No pause over 0.45 s survives. Pauses under 0.12 s are not worth cutting: they add a visible jump and save nothing.
- **Start on the word.** The first word lands under 0.3 s in. Nothing slow comes before it.

## Opening
- Something on screen changes in the first second: a push-in, a cut or a graphic.
- The face is on screen and the hook reads at 0.5 s. Open on the founder, not on a board.

## Picture
- Punch in on wide or chair shots (1.3 to 1.5x) and keep the eyes about a third of the way down, clear of the caption band.
- Use push-ins on the turns of the story, not on every line.
- **Story mood.** Drain the colour (`mood --look mono`) for the hard part and let it come back on the turn. Use it once per film. Graphics and B-roll keep their colour.
- Never end on a black or frozen frame. End on the founder.

## B-roll
- Real footage beats drawings: the founder's own clips and photos first.
- 1 to 3 s per shot, cut on the word that names the thing ("I put my first post" shows the post).
- Never in the first 2 s, never on the offer or the last line. The face comes back for every claim that needs trust.
- At most half the film. A landscape shot is not blown up past 1.6x to fill the phone: use split layout. A clip shorter than its slot freezes.
- Cutaways either touch (one sequence) or leave the founder on screen for 3 s. A one-second flash of the face between two cutaways reads as a glitch.

## Sound
- Master the voice to -14 LUFS and -1.5 dBTP (prepare --clean does this). Music sits well under the voice and ducks while they speak.
- No sound effect on an emotional line.

## Captions and honesty
- Fix brand and name spellings (Claude, not Cloud). Capitalise after a cut.
- Nothing on screen the founder did not say. Unsourced numbers get flagged, not drawn.
- Say that the check is transcript plus frames: the founder should watch it once with sound.
