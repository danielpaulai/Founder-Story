# Drawn graphics: Stage Lab diagrams and motion scenes

`edit.py graphic PROJECT KIND --line "spoken phrase" …` draws a graphic in the project's brand kit, makes each item appear on the word that says it, and places it as the cutaway for that line. Everything is drawn in code from the founder's own words: no stock footage, no generated imagery. Run `edit.py graphics-gallery SHEET.png --brand ID` to see every kind in a brand. `graphics-gallery.jpg` beside this file shows every kind in the Purely Personal kit as drawn on the "Starting over in Finland" test reel.

## Choose the kind from what the line does

| The line… | Kind | Example from "Starting over in Finland" |
| --- | --- | --- |
| moves from one place or state to another | `journey` | "Almost 20 years ago, I moved to Finland" → `--item Home --item Finland` |
| lists things done, built or learned | `stack` | "I cleaned, I washed dishes, I worked in kindergartens" → three items, last one in the accent |
| gives numbers that matter | `stats` | "My five branches, my 25 employees" → `--item "5|branches" --item "25|employees"` |
| | `counter` | one big number: `--value 25 --start 0 --label employees` |
| says what was missing | `crossout` | "No plan, no niche, no clients" → each struck through as it is said |
| climbs stage by stage | `ladder` | "first post → trainer → speaker" |
| dates the milestones | `timeline` | `--item "2006|Moved to Finland" --item "2020|Opened LinkedIn"` |
| sets then against now | `compare` | `--left 2020 --right 2026 --item "No plan|Clear niche"` |
| describes a loop that feeds itself | `cycle` | post → trust → clients → post |
| shows something rising: sales, sign-ups, followers | `growth` | `--title "Sold out in 5 days" --item "Day 1|first sale" --item "Day 5|sold out"` |
| one line that should land alone, with no caption on screen | `statement` | `--text "You don't have to figure it all *alone*"` (only where captions are off; otherwise it repeats them) |

## Rules

- **Real footage first.** A drawing replaces missing B-roll. It never covers a moment the founder filmed or supplied.
- **Their words only.** Every label is a word or number the founder says in that stretch. For `when|what`, `number|label` and `left|right` items, the second part is what gets matched to the voice, so use the spoken words there (`"1,000s|founders trained"`).
- **Lands on the word.** Give `--line` the exact phrase where the graphic should start. The command prints each beat's offset. A beat with no spoken match builds evenly instead, so check the printout.
- **Room to read.** The last item needs at least its characters ÷ 15 + 1 s on screen after it lands; `check` reports it. Lengthen `--seconds` if not.
- **Keep the founder present.** Use `--layout split` (drawing on top, founder below) by default. Use `full` only for a short beat where the founder is not speaking to camera.
- **Pace.** About one graphic every 12–15 s, 15–60 % of the film covered by cutaways, the founder back for 3 s between cutaways unless they touch as one sequence, never the same kind twice in a row, and stay on the face for emotional lines ("I couldn't even buy her diapers").
- **One accent.** The last or most important item takes the brand accent; everything else stays in the ink and paper colours. `--theme dark` gives one dark band for a result or payoff section.
- **Look before export.** Open stills of each graphic in the preview. The corner logo is hidden while a drawn graphic is on screen, and spoken captions sit on the split seam.

## Ideas we built on

The drawing grammar (one claim, one accent, three to seven beats, labels that fit) follows the Purely Personal Stage Lab. Word-anchored visuals follow the open-source claude-editing-skills (MIT). The reading-time rule follows Lemo-Opuscar's readcheck idea. The pacing, opening and dead-air rules come from Purely Personal's Three Cuts editor. All drawing code here is our own.
