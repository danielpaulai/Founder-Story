"""Write the two self-contained founder session workbooks."""
import base64
import os
import tempfile
from pathlib import Path

NAMES = ("founder-pre-session.html", "founder-during-session.html")
ASSETS = Path(__file__).resolve().parents[1] / "assets"
BUNDLED = Path(__file__).resolve().parents[2] / "guides"


def data_url(path, media_type):
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{media_type};base64,{data}"


def documents():
    if all((BUNDLED / name).is_file() for name in NAMES):
        return {name: (BUNDLED / name).read_bytes() for name in NAMES}
    folder = ASSETS / "founder-guides"
    fonts = ASSETS / "brand" / "founder-fonts"
    styles = (folder / "session.css").read_text(encoding="utf-8")
    for token, name in (("{{FONT}}", "RethinkSans"), ("{{BODY_FONT}}", "Inter")):
        styles = styles.replace(token, data_url(fonts / (name + ".ttf"), "font/ttf"))
        licence = (fonts / (name + "-OFL.txt")).read_text(encoding="utf-8")
        styles = f"/* {licence} */\n{styles}"
    common = {"{{CSS}}": styles, "{{JS}}": (folder / "session.js").read_text(encoding="utf-8"),
              "{{LOGO}}": data_url(ASSETS / "brand" / "logo-mark.png", "image/png")}
    media = {"INTERVIEW": ("interview.jpg", "image/jpeg"), "DETAIL": ("detail.jpg", "image/jpeg"),
             "DAYLIGHT": ("clean-daylight.jpg", "image/jpeg"), "WARM": ("warm-film.jpg", "image/jpeg"),
             "COOL": ("cool-contrast.jpg", "image/jpeg")}
    files = {}
    for name in NAMES:
        page = (folder / name).read_text(encoding="utf-8")
        for key, (asset, mime) in media.items():
            token = "{{" + key + "}}"
            if token in page:
                page = page.replace(token, data_url(folder / asset, mime))
        for token, value in common.items():
            page = page.replace(token, value)
        files[name] = page.encode("utf-8")
    return files


def write_guides(output):
    folder = Path(output).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, data in documents().items():
        target = folder / name
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as handle:
            temp = Path(handle.name)
            try:
                handle.write(data)
                handle.flush()
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
        try:
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
        written.append(target)
    return written
