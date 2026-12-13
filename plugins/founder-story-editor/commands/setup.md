---
description: Prepare and check the local Python video renderer after installing the plugin
---

Run the installed plugin's `${CLAUDE_PLUGIN_ROOT}/skills/founder-story-editor/scripts/setup_renderer.py` with a local Python 3.10 or newer. Prefer python3.12 if present, otherwise check python3 or python. Quote the full script path. This creates a dedicated user virtual environment, installs Pillow and supplies media readers from Python packages if FFmpeg or ffprobe is missing. On Ubuntu with venv unavailable, tell the user that the python3-venv package is required. Run the installed edit.py doctor with the interpreter path printed by setup. Report whether the core editor is ready and show the next command, `/founder-story-editor:edit`.
