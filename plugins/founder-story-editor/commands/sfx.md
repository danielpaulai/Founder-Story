---
description: Find or make sound effects for a scene and audition them under dialogue
argument-hint: <project folder, scene or action>
---
Read the installed founder-story-editor skill. Its helper is under skills/founder-story-editor/scripts/edit.py at the plugin root. Use the supplied project, real footage and transcript to identify the visible action and its timing. Choose the onset by listening to the recording and checking the picture.

Search approved local recordings with `sfx-catalog LIBRARY`. For an everyday sound, use `sfx-search "description" --limit 5` and import a suitable CC0 result with `sfx-fetch UUID LIBRARY`. Keep its source.json with the WAV. For a designed accent, or when no recording fits, use `studio effect DESCRIPTION OUTPUT.wav`. Check the selected file with `studio measure FILE.wav`. Use the reported attack and peak as guides when trimming and setting the cue; the dialogue-led audition decides the final level.

Preserve the chosen score and existing cue decisions. Add the relative effect_file to a transcript-grounded beat, set its offset, in-point, duration and level, and use music-score with the edited brief and --sfx-library. Return a short audition, the effect stem and the source credit and timecode from sound-cues.csv. A request to find or audition candidates can stop before applying them to the project.

$ARGUMENTS
