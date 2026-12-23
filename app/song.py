"""Finds a song's real title and album cover from its Spotify link.

Uses Spotify's public oEmbed endpoint, so no Spotify key is needed. We keep only the
link to the cover, which loads from Spotify, and never a copy of the picture.
"""
import re
from urllib.parse import urlparse

import requests

LINK = re.compile(r"https://open\.spotify\.com/(?:intl-[a-z-]+/)?track/([A-Za-z0-9]{22})")


def track_id(link: str) -> str | None:
    match = LINK.match(link)
    return match.group(1) if match else None


def lookup(track: str) -> dict:
    """Returns {title, cover_url}. Both are None if Spotify can't be reached."""
    try:
        r = requests.get("https://open.spotify.com/oembed", timeout=5, params={
            "url": f"https://open.spotify.com/track/{track}"})
        r.raise_for_status()
        data = r.json()
        title, cover = data.get("title"), data.get("thumbnail_url") or ""
        url = urlparse(cover)
        safe = url.scheme == "https" and (url.hostname or "").endswith(
            (".scdn.co", ".spotifycdn.com"))
        return {"title": title, "cover_url": cover if safe else None}
    except (requests.RequestException, ValueError, AttributeError):
        return {"title": None, "cover_url": None}
