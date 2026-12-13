# Founder Story Editor

Purely Personal’s Claude Code plugin turns a founder interview and moving B-roll into a vertical film. It includes two teaching styles, six colour looks, a Cinema Print finish, Rethink Sans titles and subtitles, with larger word-timed text and real italic leads in Headline Cut, editable caption files, dialogue cleanup and a music and sound-effects workflow.

## Install inside Claude Code

Paste this command in an open Claude Code session.

```text
/plugin install founder-story-editor --marketplace danielpaulai/Founder-Story
```

Open a new session or run `/reload-plugins`. On a new computer, run `/founder-story-editor:setup` to prepare the local Python renderer. Open Claude Code in your footage folder and run `/founder-story-editor:edit`.

The equivalent command in Terminal is `claude plugin install founder-story-editor --marketplace danielpaulai/Founder-Story`. If an older Claude Code does not recognize `--marketplace`, run `/plugin marketplace add danielpaulai/Founder-Story` and then `/plugin install founder-story-editor@founder-story`.

## Start the first edit

- [Student installation, footage and first lesson](https://purely-personal-founder-editor.vercel.app/students.html)
- [Team teaching guide and session workbooks](https://purely-personal-founder-editor.vercel.app/team.html)
- [Visual workflow and colour lab](https://purely-personal-founder-editor.vercel.app/map)
- [Plugin ZIP for Claude’s Plugins → Add → Upload plugin](https://purely-personal-founder-editor.vercel.app/downloads/founder-story-editor.zip)

The practice footage and example films are distributed through the student guide. Python 3.10+ and Pillow power the core renderer. It can use system FFmpeg and ffprobe or the Python media packages installed by setup. Additional studio integrations install their runtimes on demand. Connected trend research needs an authorized provider.

## Repository layout

| Location | Contents |
| --- | --- |
| `.claude-plugin/marketplace.json` | GitHub marketplace catalog used by Claude Code |
| `plugins/founder-story-editor/.claude-plugin/plugin.json` | Plugin identity and release version |
| `plugins/founder-story-editor/commands/` and `agents/` | Editor commands and music orchestrator |
| `plugins/founder-story-editor/skills/` | Editor and opening-title skills, Python renderer, brand, LUTs, references and two session workbooks |
| `classroom/` | Student lesson source and GitHub installer |
| `tools/package_plugin.py` | Build and validate the single-plugin ZIP from the installable source |

## Update or build

Run these commands in Terminal to update the installed plugin. Reload plugins or open a fresh Claude Code session afterward.

```sh
claude plugin marketplace update founder-story
claude plugin update founder-story-editor@founder-story --scope user
```

Maintainers can run `python3 tools/package_plugin.py` to create `dist/founder-story-editor.zip`. Build the upload from the plugin directory through this script. GitHub’s repository download contains the marketplace and teaching material and is intended for source checkout. Component-specific licences and attribution ship beside the fonts, LUTs, segmentation model and subtitle and shot-finding libraries.
