---
description: Find current Instagram and TikTok music and prepare the selected platform mix
argument-hint: <existing project folder, public topic, audience country or cleared recording>
---

Read `${CLAUDE_PLUGIN_ROOT}/skills/founder-story-editor/SKILL.md`. Use its bundled editor to run `music-options` on the named project. For a new film, use the edit command first. Use the worldwide default unless the founder explicitly asks for a local market. The film location is separate. Read music-discovery.json and give the best supported choice for each requested platform, its dated evidence, native link and how the recording fits the voice. Use `music-select` to save the picks. If a matching cleared audio file is supplied, use `--cleared-audio`; otherwise keep the native choice as an alternate and build a licensed or original project score using the music-orchestrator agent. Run `export --platform-music` when the founder wants the mix and return the actual music-on video, the attribution, and music-cue.txt. Use export --dialogue-only for an additional native upload.

$ARGUMENTS
