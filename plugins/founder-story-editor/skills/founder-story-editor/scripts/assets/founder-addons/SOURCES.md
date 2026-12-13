# Editing integrations

- **B-roll Finder** uses FFmpeg scene-change scores and Ben Hoyt’s dHash 1.4. The editor compares two frames per candidate, applies a conservative colour and contrast check and flags possible repeats for an editor to review. A repeat flag never removes a clip. [dHash](https://github.com/benhoyt/dhash) · [FFmpeg scdet](https://ffmpeg.org/ffmpeg-filters.html#scdet)
- **Stabilize** uses the Deshake filter in the user’s FFmpeg installation. It writes a new MP4 and retains the source’s audio tracks. Compare the subject, intentional pans and mirrored edges before choosing the corrected take. [FFmpeg Deshake](https://ffmpeg.org/ffmpeg-filters.html#deshake)
- **Caption Handoff** uses Tadeáš Řehák’s pysubs2 1.8.0 for SRT, WebVTT and self-contained ASS styling instructions. The receiving machine needs the named font to reproduce the ASS appearance. WebVTT retains millisecond timing. ASS uses centiseconds. [pysubs2](https://github.com/tkarabela/pysubs2) · [Format documentation](https://pysubs2.readthedocs.io/en/latest/supported-formats.html)

The Python sources are unmodified from the published wheels. Version 1.8.0 of pysubs2 supports Python 3.10 and 3.11 in the classroom installation. The files are distributed under their included MIT licences.

| Distribution | SHA-256 of upstream wheel |
| --- | --- |
| [dhash 1.4](https://pypi.org/project/dhash/1.4/) | `759e1f7bdc99c3fb271ab5672a0f843ae274a7ea6794423618797cc12c680296` |
| [pysubs2 1.8.0](https://pypi.org/project/pysubs2/1.8.0/) | `05716f5039a9ebe32cd4d7673f923cf36204f3a3e99987f823ab83610b7035a0` |
