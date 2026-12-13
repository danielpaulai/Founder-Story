---
description: Edit a founder story in Claude Code from its footage, references and music brief
argument-hint: <project folder, footage, Drive links, reference videos or brief>
---

Use the installed editor at `${CLAUDE_PLUGIN_ROOT}/skills/founder-story-editor/scripts/edit.py` and read the accompanying SKILL.md. In Claude Code, use the working folder for the source list and write new projects and exports there. A local or synced Drive folder provides media bytes. Inspect supplied style references or use clearly identified prior observations. Use the founder’s own footage in the film.

For a new creative edit, use the dedicated title skill at `${CLAUDE_PLUGIN_ROOT}/skills/video-opening-title/SKILL.md`. Read the transcript, give three or four grounded hooks, show them on one actual opening frame with opening-options and use opening --pick for the selected or recommended working cut. Use Instagram-style foreground text by default.

For each new editing session, restore or initialize the project, then run `music-options PROJECT --topic "a short public topic" --market worldwide` once. Worldwide is the default even when the story names a country. Use a country only when the founder explicitly asks for a local audience. Read the dated worldwide chart rows for each platform. Require upward movement or the provider’s rising label before calling a sound globally rising. Use a fresh lookup even on a previously edited project. Skip it when the founder asks for an offline edit or no discovery. This lookup sends only the public topic to Treg. Never send the founder’s transcript or private Drive links to the music service. Match the options to the scene and voice, choose a recording for each supported platform with `music-select`, and export the selected versions using `--platform-music`. Use the music-orchestrator agent to spot grounded story beats and build the project soundtrack with music-score --apply. Mix the project score into the master and both platform films, or the matching cleared recording when supplied. Explicit --dialogue-only makes an additional voice-only copy for an in-app sound. Follow the founder’s preference for silence. With style --variation story-collage use the proof panels and highlighted caption treatment; classic returns to the saved standard style. If a feed has no useful evidence, say so and finish the edit. For a request solely for session guides, return the two original HTML guides directly.

Offer students Classic and Headline Cut before exporting. Use `style PROJECT --variation classic` or `style PROJECT --variation headline-cut` as chosen. Preserve story-collage for legacy sessions. Use the script’s shot-finder, stabilize and caption-file actions when requested.

$ARGUMENTS
