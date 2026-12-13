"""Public worldwide sound charts. Only the dated global views qualify."""

import html
import json
import re
import shutil
import subprocess
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import quote
from urllib.request import Request, urlopen

IG = "https://tracygram.com/instagram-trending-audio"
IG_DATA = "https://tracygram.com/api/trending-audio?region=global"
TT = "https://tik.observer/tiktok-songs"
LIMIT = 3 * 1024 * 1024


def read_public(url):
    # curl uses the local operating system's trust store, including on macOS.
    if shutil.which("curl"):
        response = subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                                   "--proto", "=https", "--proto-redir", "=https", "--max-time", "18",
                                   "--max-filesize", str(LIMIT), url], capture_output=True, timeout=22)
        if response.returncode:
            raise OSError("Public chart unavailable")
        body = response.stdout
    else:
        with urlopen(Request(url, headers={"User-Agent": "FounderStoryEditor/1.6"}), timeout=18) as response:
            body = response.read(LIMIT + 1)
    if len(body) > LIMIT:
        raise ValueError("Unexpected chart size")
    return body.decode("utf-8")


class TikTokWorldRows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_list = False
        self.row = None
        self.field = None
        self.rows = []
        self.updated = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class", "").split()
        if tag == "ol" and a.get("data-ssr") == "world-all":
            self.in_list = True
        if not self.in_list:
            return
        if tag == "li":
            self.row = {"id": a.get("data-song", "")}
        elif self.row is not None:
            if "sg-rank" in cls:
                self.field = "rank"
            elif "sg-mv" in cls:
                self.field = None
                self.row["movement"] = a.get("title", "")
            elif tag == "b":
                self.field = "title"
            elif tag == "small":
                self.field = None if cls else "artist"
            elif "sg-grow" in cls:
                self.field = "growth"

    def handle_data(self, text):
        if self.row is not None and self.field:
            self.row[self.field] = self.row.get(self.field, "") + text.strip()
        if " worldwide " in text.lower():
            match = re.search(r"As of ([A-Za-z]+ \d{1,2}, \d{4}),", text)
            if match:
                self.updated = datetime.strptime(match[1], "%B %d, %Y").date()

    def handle_endtag(self, tag):
        if tag == "li" and self.in_list and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        if tag == "ol" and self.in_list:
            self.in_list = False
        if tag in {"b", "small", "span", "i", "li"}:
            self.field = None


def worldwide_tiktok(today):
    from .founder_music import recent, valid_track
    chart = TikTokWorldRows()
    chart.feed(read_public(TT))
    if not chart.updated or not recent(str(chart.updated), today, 7):
        raise ValueError("Missing or stale worldwide TikTok chart date")
    out = []
    for row in chart.rows:
        title, artist, audio_id = row.get("title"), row.get("artist"), row["id"]
        if not valid_track(title, artist, audio_id) or not str(row.get("rank", "")).isdigit():
            continue
        rank = int(row["rank"])
        evidence = f"tik.observer worldwide chart #{rank}."
        for field in ("movement", "growth"):
            if row.get(field):
                evidence += " " + row[field].rstrip(".") + "."
        out.append(dict(id=audio_id, title=title, artist=artist, rank=rank, date=str(chart.updated),
                        verified_market="worldwide", source=TT, evidence=evidence,
                        url=f"https://www.tiktok.com/music/{quote(title.replace(' ', '-'), safe='-')}-{audio_id}"))
    if not out:
        raise ValueError("No verifiable worldwide TikTok recordings")
    return out


def worldwide_instagram(today):
    from .founder_music import recent, valid_track
    data = json.loads(read_public(IG_DATA))
    if data.get("region") != "global" or not data.get("success"):
        raise ValueError("No worldwide Instagram view")
    stamp = data.get("updated_at")
    when = recent(stamp / 1000, today, 7) if isinstance(stamp, (int, float)) else None
    if not when:
        raise ValueError("Missing or stale worldwide Instagram chart date")
    rising = {str(r.get("id")) for r in data.get("rising", []) if isinstance(r, dict)}
    out = []
    for row in data.get("tracks", []):
        audio_id = str(row.get("id") or "")
        title, artist, rank = row.get("title"), row.get("artist"), row.get("rank")
        if not valid_track(title, artist, audio_id) or not isinstance(rank, int) or rank < 1:
            continue
        evidence = f"TracyGram Global chart #{rank}."
        adds = row.get("reels_today")
        if isinstance(adds, int):
            evidence += f" Estimated {adds:,} new Reels per day."
        if audio_id in rising:
            evidence += " Listed under Rising fast."
        out.append(dict(id=audio_id, title=html.unescape(title), artist=html.unescape(artist), date=str(when),
                        rank=rank, verified_market="worldwide", source=IG, evidence=evidence,
                        rising_fast=audio_id in rising, url=f"https://www.instagram.com/reels/audio/{audio_id}/"))
    if not out:
        raise ValueError("No verifiable worldwide Instagram recordings")
    return out
