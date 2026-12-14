"""Write the hosted student lesson and its self-contained HTML edition for the downloaded kit."""

import argparse
import base64
import html
import re
from pathlib import Path

HERE = Path(__file__).parent
ORIGIN = "https://purely-personal-founder-editor.vercel.app"
FILES = {"mark": "assets/mark.png", "rethink": "assets/classroom/rethink-latin.woff2",
         "portrait": "assets/classroom/practice-founder-portrait.webp", "opening": "assets/classroom/cut-opening.webp",
         "laptop": "assets/classroom/raw-laptop.webp", "return": "assets/classroom/cut-return.webp",
         "installshot": "assets/classroom/install.webp", "reviewshot": "assets/classroom/export-in-chrome.webp",
         "classicposter": "assets/classroom/cut-opening.webp", "headlineposter": "assets/classroom/headline-cut-poster.webp",
         "luts": "assets/map/founder-lut-portraits.webp", "finalposter": "assets/examples/finland-headline-poster.webp",
         "practicevtt": "assets/classroom/exercise.vtt", "finalvtt": "assets/examples/finland.vtt",
         "shotadd": "assets/classroom/plugins-add-menu.png", "shotupload": "assets/classroom/upload-plugin.png",
         "shotcode": "assets/classroom/code-button.png", "shotfolder": "assets/classroom/open-folder.png"}
MIME = {".png": "image/png", ".webp": "image/webp", ".woff2": "font/woff2", ".vtt": "text/vtt"}
PROMPT = """/founder-story-editor:edit Use founder-take.mp4, first-post-broll.mp4 and founder.srt in this folder. Make “My first post” as an 8.4-second vertical film. Start on Danny. Cut to the laptop at 00:03.33 on “Then I put my first post.” Return to Danny at 00:05.50 for “Then someone gave me a chance to be a speaker.”
Use Purely Personal, Clean Daylight, a chest-up interview crop and STYLE. Keep his voice continuous and centered subtitles inside the vertical safe area. Voice only, logo off. Work offline. Export the MP4 and give me its path."""
STYLES = {"promptclassic": "Classic with compact centered captions",
          "promptheadline": "Headline Cut with the top card “My first post had no plan.”, larger word-timed Rethink Sans subtitles and the Cinema Print finish"}


def page(public, version, online):
    values = {"version": version, "css": (HERE / "student.css").read_text(), "js": (HERE / "student.js").read_text()}
    for key, path in FILES.items():
        file = public / path
        values[key] = "/" + path if online else "data:" + MIME[file.suffix] + ";base64," + base64.b64encode(file.read_bytes()).decode()
    for key, value in STYLES.items():
        values[key] = html.escape(PROMPT.replace("STYLE", value), quote=True)
    values.update(home="/" if online else ORIGIN, map="/map" if online else ORIGIN+"/map",
                  team="/team.html" if online else ORIGIN+"/team.html",
                  upload="/downloads/founder-story-editor.zip" if online else ORIGIN+"/downloads/founder-story-editor.zip",
                  kit="/downloads/students.zip" if online else ORIGIN+"/downloads/students.zip",
                  classicvideo="/assets/classroom/classic.mp4" if online else "Style previews/Classic.mp4",
                  headlinevideo="/assets/classroom/headline-cut.mp4" if online else "Style previews/Headline Cut.mp4",
                  finalvideo="/assets/examples/finland-headline.mp4" if online else "Finished films/finland-headline.mp4",
                  classicfilm="/assets/examples/finland-cinematic.mp4" if online else "Finished films/finland.mp4",
                  master="/assets/examples/finland-headline-master.mp4" if online else "Finished films/finland-headline.mp4",
                  download='download="Starting over in Finland.mp4"' if online else 'target="_blank" rel="noopener"',
                  downloadname="Download the 1080p film" if online else "Open the included MP4")
    template = (HERE / "student.html").read_text().replace("@@css@@", values["css"]).replace("@@js@@", values["js"])
    return re.sub(r"@@([a-z]+)@@", lambda m: values[m[1]], template)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("public", type=Path)
    cli.add_argument("classroom", type=Path)
    cli.add_argument("version")
    args = cli.parse_args()
    (args.public / "students.html").write_text(page(args.public, args.version, True))
    (args.classroom / "Student installation.html").write_text(page(args.public, args.version, False))
