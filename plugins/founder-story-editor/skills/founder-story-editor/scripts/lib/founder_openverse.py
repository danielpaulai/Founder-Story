"""Find CC0 audio in Openverse and import a verified recording into a Foley library."""

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from .founder_tools import ffmpeg

API = "https://api.openverse.org/v1/audio/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"


def request(url, destination, limit):
    curl = shutil.which("curl")
    if not curl:
        raise ValueError("Install curl to use Openverse audio.")
    process = subprocess.run([curl, "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
                              "--proto-redir", "=https", "--max-redirs", "4", "--connect-timeout", "10",
                              "--max-time", "50", "--max-filesize", str(limit), "--retry", "1",
                              "--user-agent", "FounderStoryEditor/1.9", "--output", str(destination), url],
                             capture_output=True, timeout=115)
    if process.returncode:
        raise ValueError("Openverse or the audio host could not complete this request. Try another result.")
    if not 0 < destination.stat().st_size <= limit:
        raise ValueError("The Openverse response exceeded its download limit.")


def metadata(path):
    with tempfile.TemporaryDirectory() as work:
        result = Path(work) / "response.json"
        request(API + path, result, 2_000_000)
        return json.loads(result.read_bytes())


def receipt(item):
    if (item.get("license") or "").lower() != "cc0" or (item.get("license_url") or "").rstrip("/") != CC0.rstrip("/"):
        raise ValueError("The sound does not have a verified CC0 dedication.")
    sound_id = str(uuid.UUID(item["id"]))
    return {"id": sound_id, "title": item["title"], "creator": item.get("creator") or "",
            "source": item.get("foreign_landing_url") or "", "license": "CC0", "license_url": CC0,
            "openverse": "https://openverse.org/audio/" + sound_id, "duration_ms": item.get("duration")}


def search(query, limit):
    if not query.strip() or not 1 <= limit <= 20:
        raise ValueError("Enter a sound description and select between 1 and 20 results.")
    result = metadata("?" + urlencode({"q": query.strip(), "license": "cc0", "page_size": limit}))
    candidates = []
    for item in result.get("results", []):
        try:
            candidates.append(receipt(item))
        except (ValueError, KeyError):
            continue
    return candidates


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(sound_id, folder):
    try:
        sound_id = str(uuid.UUID(sound_id))
    except ValueError as exc:
        raise ValueError("Choose an Openverse audio UUID from sfx-search.") from exc
    item = metadata(sound_id + "/")
    info = receipt(item)
    if info["id"] != sound_id:
        raise ValueError("Openverse returned a different recording.")
    url = item.get("url") or ""
    if urlsplit(url).scheme != "https" or not urlsplit(url).hostname:
        raise ValueError("This result has no HTTPS recording. Choose another sound.")
    root = Path(folder).expanduser().resolve()
    root.mkdir(exist_ok=True, parents=True)
    leaf = root / ("openverse-" + sound_id)
    if leaf.is_symlink() or not leaf.resolve().is_relative_to(root):
        raise ValueError("Choose a sound library location inside the supplied folder.")
    def cached():
        origin = json.loads((leaf / "source.json").read_bytes())
        filename = origin["file"]
        path = leaf / filename
        if (Path(filename).name != filename or path.is_symlink() or origin["id"] != sound_id
                or origin["license_url"] != CC0 or checksum(path) != origin["sha256"]):
            raise ValueError("The imported sound has changed. Choose a new library folder.")
        return path
    if leaf.exists():
        return cached()
    with tempfile.TemporaryDirectory(dir=root) as work:
        temp = Path(work)
        imported = temp / "entry"
        imported.mkdir()
        original = temp / "recording"
        request(url, original, 32 * 1024 * 1024)
        filename = (re.sub(r"[^a-z0-9]+", "-", info["title"].lower()).strip("-")[:65] or "sound") + ".wav"
        wave = imported / filename
        cmd = [ffmpeg(), "-v", "error", "-protocol_whitelist", "file,pipe", "-i", str(original), "-map", "0:a:0",
               "-vn", "-t", "120", "-ar", "48000", "-ac", "2", "-map_metadata", "-1", "-c:a", "pcm_s16le", str(wave)]
        if subprocess.run(cmd, capture_output=True, timeout=60).returncode or wave.stat().st_size <= 100:
            raise ValueError("The selected download could not be decoded as audio.")
        info.update(file=filename, sha256=checksum(wave), recording_url=url)
        (imported / "source.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n")
        try:
            imported.rename(leaf)
        except OSError:
            if not leaf.is_dir():
                raise
            return cached()
    return leaf / filename
