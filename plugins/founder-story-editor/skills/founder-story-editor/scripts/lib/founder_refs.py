"""Public founder-story references through the optional Treg CLI."""

import json
import shutil
import statistics
import subprocess
from datetime import date, datetime, timedelta


def call(tool, *args):
    if not shutil.which("treg"):
        raise ValueError(
            "Reference search needs a connected Treg CLI. Local editing is available separately."
        )
    proc = subprocess.run(["treg", "call", tool, *args], capture_output=True, text=True, timeout=100)
    if proc.returncode:
        raise RuntimeError(f"Treg could not complete {tool}. Check the Treg connection or retry.")
    return json.loads(proc.stdout)


def day(raw):
    if isinstance(raw, str) and not raw.isdigit():
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone().date()
    return datetime.fromtimestamp(int(raw)).astimezone().date()


def search(platform, query):
    if platform == "instagram":
        data = call(
            "scrapecreators.x.v2-instagram-reels-search",
            "--query",
            "query=" + query,
            "--query",
            "date_posted=last-month",
        )
        for r in data["reels"]:
            if (
                not r.get("is_video")
                or r.get("product_type") != "clips"
                or r.get("is_paid_partnership")
                or r.get("is_ad")
            ):
                continue
            yield {
                "id": r["shortcode"],
                "creator": r["owner"]["username"],
                "url": r["url"],
                "published": day(r["taken_at"]),
                "seconds": r.get("video_duration"),
                "search_views": r.get("video_view_count"),
                "caption": r.get("caption") or "",
                "_video": r.get("video_url"),
            }
    else:
        data = call(
            "tikhub.tiktok.search.videos",
            "--query",
            "keyword=" + query,
            "--query",
            "publish_time=30",
            "--query",
            "count=30",
        )["data"]
        items = data.get("aweme_list") or [
            r.get("aweme_info", r) for r in data.get("search_item_list", data.get("data", []))
        ]
        for r in items:
            if (
                not r.get("aweme_id")
                or r.get("image_post_info")
                or r.get("is_ads")
                or (r.get("commerce_info") or {}).get("branded_content_type")
            ):
                continue
            a = r["author"]
            vid = r["video"]
            code = r["aweme_id"]
            urls = (vid.get("play_addr_h264") or vid.get("play_addr") or {}).get("url_list", [])
            yield {
                "id": code,
                "creator": a["unique_id"],
                "url": f"https://www.tiktok.com/@{a['unique_id']}/video/{code}",
                "published": day(r["create_time"]),
                "seconds": vid.get("duration", 0) / 1000,
                "search_views": r["statistics"].get("play_count"),
                "caption": r.get("desc") or "",
                "_account": a.get("sec_uid"),
                "_video": next((u for u in urls if "tiktokcdn" in u), next(iter(urls), None)),
            }


def feed(post, cursor):
    user = post["creator"]
    if post["platform"] == "instagram":
        body = {"username": user, "limit": 30}
        if cursor:
            body["cursor"] = str(cursor)
        data = call(
            "treg.instagram.user.reels",
            "--method",
            "POST",
            "--header",
            "X-Treg-Route-Prefer: tikhub",
            "--header",
            "X-Treg-Route-Max-Cost: 0.003",
            "--data",
            json.dumps(body),
        )["output"]
        entries = []
        for row in data.get("reels", []):
            r = row.get("media", row)
            if r.get("code") and r.get("taken_at"):
                flag = any(
                    r.get(key)
                    for key in (
                        "is_paid_partnership",
                        "coauthor_producers",
                        "is_ad",
                        "is_pinned",
                        "clips_tab_pinned_user_ids",
                        "timeline_pinned_user_ids",
                    )
                )
                entries.append(
                    (
                        r["code"],
                        day(r["taken_at"]),
                        r.get("video_duration"),
                        r.get("ig_play_count"),
                        flag or r.get("user", {}).get("username") != user,
                    )
                )
        return entries, data.get("next_cursor")
    if not post.get("_account"):
        return [], None
    args = ["--query", "sec_user_id=" + post["_account"], "--query", "count=35"]
    if cursor:
        args += ["--query", "max_cursor=" + str(cursor)]
    data = call("tikhub.x.tiktok-app-v3-fetch-user-post-videos", *args)["data"]
    entries = []
    for r in data.get("aweme_list") or data.get("itemList") or []:
        if r.get("aweme_id") and r.get("create_time"):
            flag = any(r.get(key) for key in ("is_ads", "is_top", "image_post_info")) or (
                r.get("commerce_info") or {}
            ).get("branded_content_type")
            entries.append(
                (
                    r["aweme_id"],
                    day(r["create_time"]),
                    r["video"].get("duration", 0) / 1000,
                    r["statistics"].get("play_count"),
                    bool(flag or r.get("author", {}).get("unique_id") != user),
                )
            )
    return entries, data.get("max_cursor") if data.get("has_more") else None


def benchmark(post, today):
    seen = {}
    cursor = None
    mature_by = today - timedelta(days=3)
    for _ in range(6):
        rows, next_cursor = feed(post, cursor)
        seen.update((r[0], r) for r in rows)
        peers = [
            r
            for r in seen.values()
            if r[0] != post["id"]
            and not r[4]
            and r[3] is not None
            and r[2]
            and post["seconds"]
            and 0.5 * post["seconds"] <= r[2] <= 2 * post["seconds"]
            and abs((r[1] - post["published"]).days) <= 28
            and r[1] <= mature_by
        ]
        target = seen.get(post["id"])
        if not next_cursor or next_cursor == cursor or (target and len(peers) >= 12):
            break
        cursor = next_cursor
    median = statistics.median(r[3] for r in peers) if peers else None
    metric = {
        "profile_plays": target[3] if target else None,
        "peer_median": median,
        "n": len(peers),
        "times_median": None,
        "peers": [{"id": r[0], "date": r[1].isoformat(), "seconds": r[2], "plays": r[3]} for r in peers],
    }
    if (
        target
        and target[3] is not None
        and not target[4]
        and target[1] <= mature_by
        and len(peers) >= 5
        and median
    ):
        metric["times_median"] = round(target[3] / median, 2)
    return metric


def inspect_video(post):
    url = post.get("_video")
    if not url:
        return "Video unavailable for footage review."
    payload = {
        "contents": [
            {
                "parts": [
                    {"fileData": {"fileUri": url.replace("http://", "https://", 1), "mimeType": "video/mp4"}},
                    {
                        "text": "Watch this public post. Report the first frame, 2–4 timed edit beats, sound, and last image in 100 words. If footage cannot be viewed say so. Identify an interview or a third-party retelling when observable."
                    },
                ]
            }
        ]
    }
    data = call(
        "google-ai.video-understand.gemini-3-8-flash",
        "--method",
        "POST",
        "--query",
        "model=gemini-3.8-flash",
        "--data",
        json.dumps(payload),
    )
    return (
        " ".join(
            p.get("text", "")
            for c in data.get("candidates", [])
            for p in c.get("content", {}).get("parts", [])
        ).strip()
        or "No footage analysis returned."
    )


def references(query, platforms, exclude, limit, compare, inspect):
    today = date.today()
    start = today - timedelta(days=29)
    errors = []
    posts = []
    for platform in platforms:
        try:
            seen = {}
            for r in search(platform, query):
                if start <= r["published"] <= today and r["creator"].lower() not in exclude:
                    seen[r["id"]] = r
            ordered = sorted(seen.values(), key=lambda r: r["search_views"] or 0, reverse=True)[:limit]
        except (RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
            errors.append(f"{platform}: {exc}")
            continue
        for i, r in enumerate(ordered):
            r["platform"] = platform
            for count, field, action, args in [
                (compare, "comparison", benchmark, (r, today)),
                (inspect, "footage", inspect_video, (r,)),
            ]:
                if i < count:
                    try:
                        r[field] = action(*args)
                    except (RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired):
                        r[field] = None
                        errors.append(f"{field} unavailable for {r['url']}")
            posts.append(
                {
                    **{k: v for k, v in r.items() if not k.startswith("_")},
                    "published": r["published"].isoformat(),
                }
            )
    if errors and not posts:
        raise ValueError("Reference search incomplete. " + " ".join(errors))
    return {
        "query": query,
        "from": start.isoformat(),
        "through": today.isoformat(),
        "posts": posts,
        "warnings": errors,
    }
