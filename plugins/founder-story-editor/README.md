# Founder Story Editor for Claude Code

Install directly inside Claude Code.

```text
/plugin install founder-story-editor --marketplace danielpaulai/Founder-Story
```

Open a new session or run `/reload-plugins`. Run `/founder-story-editor:setup` once on a new computer, then `/founder-story-editor:edit` in your footage folder. For Claude’s Customize → Plugins uploader, download the [plugin ZIP](https://purely-personal-founder-editor.vercel.app/downloads/founder-story-editor.zip) and select it while it is still zipped.


Start Claude Code in a folder containing your recordings or a portable founder edit. Run `/founder-story-editor:edit` with that folder, your Drive links, and your reference Reels or TikToks. Claude uses the installed editor to review the story, match moving B-roll, preview a grade, prepare audio and export a vertical film. It can return two offline session workbooks.

The local editor needs Python with Pillow, FFmpeg and ffprobe. Use the connected Treg CLI for fresh, public music evidence. Every new edit checks current worldwide charts for both platforms. The story’s location does not restrict music discovery. A cleared recording can be mixed into the film. The project score is included in spoken platform exports. Use --dialogue-only for a separate in-app upload. Run `/founder-story-editor:music` to refresh a project independently. Run /founder-story-editor:score for the music orchestrator, an offline or licensed score, editable Foley and a dialogue-led audition. The approved brand, selected footage and platform cues travel in the editable project.

Two commands cover the whole job. `/founder-story-editor:setup` installs the tools and saves your brand colours, fonts and logo once. `/founder-story-editor:edit` takes a video and does the rest: picks the best takes, frames, grades, writes the opening, adds captions, matches your own B-roll, and where you have none, uses cinematic story scenes in your brand (statements, polaroids, montages, colour mood) that land on the words you say. It finishes with a delivery check.

**Clean cuts, one file (1.14.0):** the cut now works like Three Cuts: everything you say stays except the retakes,
doubled words, callbacks and dead air it names, and two checks re-hear the cut (nothing missing, nothing said twice).
All working files go in a hidden work folder; your folder gets only the finished reel. Faster too: one listen
(transcripts are cached), previews at 10 fps, renders on every core, and the fast Apple-chip speech engine.

**Your look, your colours (1.13.0):** setup asks for your brand colours first, then every caption, title and graphic uses them. Pick one of 14 editing styles (or let Claude pick the best for your story) and 10 caption types plus 4 hook-title boxes, built from a frame-by-frame study of ten top creators' reels: see `skills/founder-story-editor/references/caption-styles.md`.

**Hard rules in every edit:** nothing is said twice (no doubled word, repeated phrase or callback line), the founder never reads a script on camera (any glance is cut or covered with real B-roll), and a founder story gets no frameworks or teaching diagrams, only the founder's real photos, footage and own words. `edit.py studio cutcheck` re-listens to the cut and watches the head, and nothing that fails it is delivered. Danny Paul's reference kit (real photos, B-roll and a line-by-line shot map) is built in: `edit.py studio kit danny`.

Run `/founder-story-editor:openings` to compare headline angles on the same frame. The plugin connects every suggestion to a spoken payoff and renders the selected Instagram-style title in front of the film. For native editable text, ask for a clean opening and the in-app timing sheet.

The dedicated `/founder-story-editor:video-opening-title` skill works from a transcript without any footage or external service. The standalone `video-opening-title.zip` provides the same skill for personal Claude Code projects as `/video-opening-title`.

Run `/founder-story-editor:map` to open the interactive [visual workflow map](https://purely-personal-founder-editor.vercel.app/map). Add a stage such as `colour`, `captions` or `sound` to jump to its demonstration.

Run `/founder-story-editor:sfx` with a project and a visible action. The editor can find a CC0 recording through Openverse or generate a sound with Earshot. It checks the sound, spots it against the picture and returns a dialogue-led audition and a cue sheet.


## Editing choices

Student sessions offer Classic and Headline Cut. Headline Cut combines an accent card with progressively revealed uppercase payoffs. Story Collage stays selectable on existing projects. Preview the three newer creative looks, Stock 500T, Rich Slide and Mono Silver, on the same frame as the three house looks. Apply a camera-appropriate display transform before using them on log or HDR sources.

Use `/founder-story-editor:shot-finder` for shot boundaries and possible repeated B-roll, `/founder-story-editor:stabilize` for handheld inserts and `/founder-story-editor:caption-handoff` for ASS or WebVTT subtitles. The editor uses FFmpeg, dHash and pysubs2. Sources and licences are in the installed skill assets.

Use `/founder-story-editor:cinema` to preview a Cinema Print finish and export the film with the chosen look, grade, camera moves and mix. Headline Cut uses a larger foreground hook and word-timed subtitle groups.
