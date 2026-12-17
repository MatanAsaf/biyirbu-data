#!/usr/bin/env python3
"""
sync_youtube.py - port of youtubeAPI.php (youtube_sync_all) for GitHub Actions.

Runs ONLY when started manually (workflow_dispatch: the "sync now" button in the admin
app, or the Actions tab on GitHub). The API key and the channel id come from the
repository secrets YT_API_KEY / YT_CHANNEL_ID via environment variables; they are never
written to any file.

What it does (same rules as the PHP version):
  * channel + statistics  -> overwritten with fresh YouTube data
  * playlists             -> core fields overwritten, admin fields PRESERVED
                             (class, category, type, class_key, category_key, type_key,
                              author, author_key)
  * videos                -> each playlist gets its list of videos, newest first
  * unknown keys (e.g. "ordering") are kept untouched
Difference from PHP: a playlist that no longer exists on the channel is removed.

Usage:  python scripts/sync_youtube.py youtube.json
"""
import datetime
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/youtube/v3/"
CORE_KEYS = ["playlistId", "title", "description", "thumbnail", "itemCount", "url", "publishedAt"]
ADMIN_KEYS = ["class", "category", "type", "class_key", "category_key", "type_key", "author", "author_key"]


def get(endpoint, **params):
    params["key"] = os.environ["YT_API_KEY"]
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        # never print the url (it contains the key)
        body = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(body)["error"]["message"]
        except Exception:
            msg = "HTTP %d" % e.code
        raise SystemExit("YouTube API error (%s): %s" % (endpoint, msg))
    if "error" in data:
        raise SystemExit("YouTube API error: " + data["error"].get("message", "?"))
    return data


def pick_thumb(snippet):
    t = snippet.get("thumbnails") or {}
    for k in ("maxres", "standard", "high", "medium", "default"):
        if t.get(k, {}).get("url"):
            return t[k]["url"]
    return ""


def paged(endpoint, **params):
    items, token = [], None
    while True:
        p = dict(params, maxResults=50)
        if token:
            p["pageToken"] = token
        d = get(endpoint, **p)
        items += d.get("items", [])
        token = d.get("nextPageToken")
        if not token:
            return items


def fetch_videos(playlist_id):
    out, seen = [], set()
    for it in paged("playlistItems", part="snippet,contentDetails", playlistId=playlist_id):
        cd = it.get("contentDetails", {})
        vid = cd.get("videoId")
        published = cd.get("videoPublishedAt")  # missing for private/deleted videos
        if not vid or not published or vid in seen:
            continue
        seen.add(vid)
        out.append({"id": vid, "title": it.get("snippet", {}).get("title", ""), "publishedAt": published})
    out.sort(key=lambda v: v["publishedAt"], reverse=True)  # newest first
    return out


def ensure_admin(pl):
    for k in ADMIN_KEYS:
        pl[k] = "" if pl.get(k) is None else str(pl[k])
    return pl


def main(path):
    channel_id = os.environ["YT_CHANNEL_ID"]
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)

    ch = get("channels", part="snippet,statistics", id=channel_id).get("items") or []
    if not ch:
        raise SystemExit("Channel not found")
    sn, st = ch[0].get("snippet", {}), ch[0].get("statistics", {})
    doc["channel"] = {
        "title": sn.get("title", ""), "description": sn.get("description", ""),
        "customUrl": sn.get("customUrl", ""), "publishedAt": sn.get("publishedAt", ""),
        "thumbnail": pick_thumb(sn),
    }
    doc["statistics"] = {
        "subscriberCount": int(st.get("subscriberCount", 0) or 0),
        "viewCount": int(st.get("viewCount", 0) or 0),
        "videoCount": int(st.get("videoCount", 0) or 0),
    }

    old = doc.get("playlists") or {}
    new, added = {}, 0
    for pl in paged("playlists", part="snippet,contentDetails", channelId=channel_id):
        pid = pl.get("id")
        if not pid:
            continue
        sn = pl.get("snippet", {})
        fresh = {
            "playlistId": pid, "title": sn.get("title", ""), "description": sn.get("description", ""),
            "thumbnail": pick_thumb(sn), "itemCount": int(pl.get("contentDetails", {}).get("itemCount", 0)),
            "url": "https://www.youtube.com/playlist?list=" + pid, "publishedAt": sn.get("publishedAt", ""),
        }
        merged = dict(old.get(pid) or {})
        if pid not in old:
            added += 1
        merged.update(fresh)              # core fields from YouTube
        ensure_admin(merged)              # admin fields kept as they were (or "")
        merged["videos"] = fetch_videos(pid)
        new[pid] = merged
    removed = [p for p in old if p not in new]
    doc["playlists"] = new
    doc["lastUpdateDate"] = datetime.datetime.now(datetime.timezone.utc).strftime("%d/%m/%Y")
    doc["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print("Sync OK: %d playlists (%d new, %d removed), %d videos"
          % (len(new), added, len(removed), sum(len(p["videos"]) for p in new.values())))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "youtube.json")
