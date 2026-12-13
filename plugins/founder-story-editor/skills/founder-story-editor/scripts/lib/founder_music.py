"""Find dated public music evidence and prepare a platform-specific export."""

import math
import re
import subprocess
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from . import founder_refs as refs
from .founder_tools import ffmpeg

PLATFORMS = ("instagram", "tiktok")
REPORT = "music-discovery.json"
_ERRORS = (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.TimeoutExpired)


def recent(raw, today, days):
    try:
        if isinstance(raw, (int, float)) or str(raw).isdecimal():
            value = datetime.fromtimestamp(int(raw), timezone.utc).date()
        else:
            value = date.fromisoformat(str(raw)[:10])
        return value if today - timedelta(days=days - 1) <= value <= today else None
    except (ValueError, OSError, OverflowError):
        return None


def valid_track(title, artist, audio_id):
    return bool(isinstance(title, str) and title.strip() and isinstance(artist, str) and artist.strip() and re.fullmatch(r"[0-9]+", str(audio_id or "")))


def tiktok(data, today):
    chart = data["data"]
    if chart.get("status_code", 0) != 0:
        raise ValueError("The TikTok chart is unavailable.")
    updated = recent((chart.get("chart_info") or {}).get("update_time"), today, 7)
    if not updated:
        raise ValueError("No TikTok chart dated within seven days.")
    rows = []
    for rank, entry in enumerate(chart["music_list"], 1):
        m = entry.get("music_info") or {}
        title, artist = m.get("title"), m.get("author")
        audio_id = str(m.get("id_str") or m.get("id") or "")
        if valid_track(title, artist, audio_id):
            rows.append(dict(id=audio_id, title=title, artist=artist, date=str(updated),
                             evidence=f"TikTok Viral 50, position {rank}", rank=rank,
                             url=f"https://www.tiktok.com/music/{quote(title.replace(' ', '-'), safe='-')}-{audio_id}"))
    return rows


def instagram(samples, today):
    tracks = {}
    uses = defaultdict(dict)
    for label, rows in samples:
        for post in rows:
            when = recent(post.get("taken_at"), today, 30)
            code = post.get("shortcode") or post.get("code")
            user = (post.get("owner") or post.get("user") or {}).get("username")
            if not when or not re.fullmatch(r"[A-Za-z0-9_-]+", str(code or "")) or not user:
                continue
            if post.get("is_ad") or post.get("is_paid_partnership"):
                continue
            attr = post.get("clips_music_attribution_info") or {}
            music = (post.get("clips_metadata") or {}).get("music_info") or {}
            asset = music.get("music_asset_info") or {}
            title = attr.get("song_name") or asset.get("title")
            artist = attr.get("artist_name") or asset.get("display_artist")
            audio_id = str(attr.get("audio_id") or asset.get("audio_cluster_id") or asset.get("id") or "")
            if not valid_track(title, artist, audio_id) or title.casefold() == "original audio":
                continue
            if attr.get("uses_original_audio") or attr.get("should_mute_audio"):
                continue
            tracks[audio_id] = (title, artist)
            previous = uses[audio_id].get(code)
            trending = label == "trending" or bool(previous and previous["trending_reel"])
            uses[audio_id][code] = {"creator": user, "date": str(when), "trending_reel": trending,
                                    "url": f"https://www.instagram.com/reel/{code}/"}
    rows = []
    for audio_id, (title, artist) in tracks.items():
        posts = sorted(uses[audio_id].values(), key=lambda p: p["date"], reverse=True)
        creators = len({p["creator"].casefold() for p in posts})
        trending_count = sum(p["trending_reel"] for p in posts)
        context = f"{trending_count} Reel(s) in the trending feed" if trending_count else "related public Reels"
        rows.append(dict(id=audio_id, title=title, artist=artist, date=posts[0]["date"],
                         evidence=f"Observed on {len(posts)} sampled Reel(s) by {creators} creator(s), {context}. Song growth unknown.",
                         creators=creators, trending_reels=trending_count, examples=posts,
                         url=f"https://www.instagram.com/reels/audio/{audio_id}/"))
    return sorted(rows, key=lambda x: (x["trending_reels"], x["creators"], x["date"]), reverse=True)


def add_usage_sample(track, today):
    payload = refs.call("scrapecreators.x.v1-instagram-audio-reels", "--query", "audio_id=" + track["id"])
    weeks = [set(), set()]
    for row in payload["reels"]:
        post = row.get("media") or row
        when = recent(post.get("taken_at"), today, 14)
        user = (post.get("user") or post.get("owner") or {}).get("username")
        if when and user and not post.get("is_ad") and not post.get("is_paid_partnership"):
            weeks[(today - when).days // 7].add(user.casefold())
    current, previous = map(len, weeks)
    track["sampled_creators_last_7_days"] = current
    track["sampled_creators_previous_7_days"] = previous
    track["evidence"] += f" Audio-page sample counted {current} creators in the last seven days and {previous} in the preceding seven."
    if previous and current >= 3 and current > previous:
        track["evidence"] += " Usage rose within this sample."

def discover(topic, market):
    from concurrent.futures import ThreadPoolExecutor
    today = date.today()
    topic = topic.strip()
    if not 1 <= len(topic) <= 120:
        raise ValueError("Use a short public search topic, between 1 and 120 characters.")
    market = (market or "WORLDWIDE").strip().upper()
    if market in {"GLOBAL", "WW"}:
        market = "WORLDWIDE"
    if market != "WORLDWIDE" and not re.fullmatch(r"[A-Z]{2}", market):
        raise ValueError("Use worldwide or a two-letter audience country code.")
    report = {"checked": str(today), "topic": topic, "audience_market": market,
              "provider_market": None, "instagram": [], "tiktok": [], "warnings": []}
    calls = {
        "trending": ("scrapecreators.x.v1-instagram-reels-trending",),
        "related": ("scrapecreators.x.v2-instagram-reels-search", "--query", "query=" + topic,
                    "--query", "date_posted=last-month"),
        "chart": ("tikhub.x.tiktok-app-v3-fetch-music-chart-list", "--query", "scene=1",
                  "--query", "cursor=0", "--query", "count=20"),
    }
    samples = []
    world = {}
    from .founder_world_charts import worldwide_instagram, worldwide_tiktok
    with ThreadPoolExecutor(max_workers=len(calls) + 2) as pool:
        jobs = {name: pool.submit(refs.call, *args) for name, args in calls.items()}
        if market == "WORLDWIDE":
            world = {"instagram": pool.submit(worldwide_instagram, today), "tiktok": pool.submit(worldwide_tiktok, today)}
        for name, job in jobs.items():
            try:
                payload = job.result()
                if name == "chart":
                    report["tiktok"] = tiktok(payload, today)
                else:
                    if not isinstance(payload.get("reels"), list):
                        raise ValueError("Reels were unavailable.")
                    samples.append((name, payload["reels"]))
            except _ERRORS:
                report["warnings"].append(f"{name} lookup returned no usable current evidence.")
    report["instagram"] = instagram(samples, today)
    if report["instagram"]:
        try:
            add_usage_sample(report["instagram"][0], today)
        except _ERRORS:
            report["warnings"].append("Instagram audio history was unavailable.")
    if world:
        report["context_only"] = {p: report[p] for p in PLATFORMS}
        for platform, job in world.items():
            try:
                report[platform] = job.result()
            except _ERRORS:
                report[platform] = []
                report["warnings"].append(f"No dated worldwide {platform} chart could be verified.")
        report["provider_market"] = "worldwide" if any(report[p] for p in PLATFORMS) else None
    return report


def select(report, platform, audio_id, offset, cleared_audio=None):
    item = next((r for r in report[platform] if r["id"] == audio_id), None)
    if not item:
        raise ValueError(f"Choose an audio ID from the {platform} music-discovery.json results.")
    if not math.isfinite(offset) or offset < 0:
        raise ValueError("The recording in-point must be a nonnegative number of seconds.")
    selected = {k: item[k] for k in ("id", "title", "artist", "url", "evidence", "date")}
    if report["audience_market"] == "WORLDWIDE" and item.get("verified_market") != "worldwide":
        raise ValueError("This sound has no dated worldwide chart evidence.")
    if item.get("source"):
        selected["source"] = item["source"]
        selected["verified_market"] = item.get("verified_market")
    selected.update(platform=platform, checked=report["checked"], market=report["audience_market"], offset=offset)
    if cleared_audio:
        path = Path(cleared_audio).expanduser().resolve(strict=True)
        # Verify that this in-point contains decodable audio before saving a mix choice.
        probe = subprocess.run([ffmpeg(), "-v", "error", "-ss", str(offset), "-i", str(path),
                                "-map", "0:a:0", "-t", "0.05", "-ac", "1", "-f", "s16le", "-"],
                               capture_output=True, timeout=30)
        if probe.returncode or not probe.stdout:
            raise ValueError("The cleared audio file has no playable sound at this in-point.")
        selected["file"] = str(path)
    return selected


def cue_text(cue):
    medium = "Mixed into this export from the supplied cleared audio." if cue.get("file") else (
        "Add this recording in the platform's music picker to the dialogue-only export. "
        "Check availability for the account, territory and placement. Start near 10% under speech, then audition on a phone."
    )
    if cue.get("project_score"):
        medium = (f"The exported film contains {cue['project_score']}. For this alternate chart recording, "
                  "use a dialogue-only export in the platform music picker.")
    market_evidence = ("Worldwide chart: " + cue["source"]) if cue.get("verified_market") == "worldwide" else "Provider market unreported."
    return (f"{cue['platform'].title()} music cue\n{cue['title']} — {cue['artist']}\n{cue['url']}\n"
            f"Start at video 0:00 with the recording at {cue['offset']:g} s.\n{medium}\n"
            f"Evidence dated {cue['date']}. {cue['evidence']}\nChecked {cue['checked']}. "
            f"Intended market {cue.get('market') or 'unspecified'}. {market_evidence}\n")


def add_parser(sub):
    p = sub.add_parser("music-options", help="refresh public Instagram and TikTok music evidence for this edit")
    p.add_argument("project")
    p.add_argument("--topic", default="founder story", help="short public topic for related Reels")
    p.add_argument("--market", help="worldwide (default) or an explicitly requested audience country")
    p = sub.add_parser("music-select", help="pin a native sound or a cleared copy for one platform")
    p.add_argument("project")
    p.add_argument("platform", choices=PLATFORMS)
    p.add_argument("audio_id")
    p.add_argument("--in-point", type=float, default=0)
    p.add_argument("--cleared-audio", help="local audio file cleared for the intended use")
