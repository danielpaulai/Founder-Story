# Put the chosen headline on the footage

Without an editor, hand back the exact copy, a recommended line break, a timing cue and placement. With Founder Story Editor installed, use its bundled scripts/edit.py or the film’s local founder-editor launcher. The editor’s slash command is `/founder-story-editor:openings`. Keep the film’s approved brand and shot choices.

1. Choose a clear, representative frame with the eyes open. Use a frame from the graded vertical edit where possible. Render each candidate on the same frame and background. Set the title in front of the footage, with the full block and each line horizontally centered. Check it at phone size and through the opening camera move. If the face or application controls conflict with the title, adjust the vertical position or shorten the copy.
2. Run `opening-options PROJECT --frame CLEAN-FRAME.png --option "First headline" --option "Second headline" --option "Third headline"`. Alternatively use `--at SECONDS` on an attached take. Open the returned JPEG. Applying an option is separate from previewing it.
3. For an edit, run `opening PROJECT --pick 1 --seconds 3.5` with the chosen number and a readable duration for the footage. The command replaces an older depth title and keeps the configured subject relight. The normal master and platform dialogue renders include the title.
4. For editable platform text, use `export PROJECT --mode say-it --native-text instagram --native-opening`, or substitute tiktok. The text sheet carries the words, start, end and position. When the founder asks to preview ideas only, return the sheet without changing the saved selection.

Inspect the encoded first frame, a frame during the title and one just after it clears. At 1080 pixels wide, the selected title should center at x = 540. The lower subtitles share this centerline. Wrap them inside symmetric safe margins for the action rail. The editor does not need to publish anything to preview or render an opening.
