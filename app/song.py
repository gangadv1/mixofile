"""Finds a song's album cover and a link to play it.

Two ways, and neither needs a key:
  - search():  from the song name and artist, using Apple's public music search
  - lookup():  from a Spotify link, using Spotify's public oEmbed endpoint

We keep only links to the covers, never copies of the pictures.
"""
import os
import re
from urllib.parse import urlparse

import requests

SPOTIFY_LINK = re.compile(
    r"https://open\.spotify\.com/(?:intl-[a-z-]+/)?track/([A-Za-z0-9]{22})")
COVER_HOSTS = (".scdn.co", ".spotifycdn.com", ".mzstatic.com")
PLAY_HOSTS = ("music.apple.com", "itunes.apple.com")


def safe_cover(url: str | None) -> str | None:
    """Only show pictures that come from Spotify or Apple."""
    try:
        u = urlparse(url or "")
        return url if u.scheme == "https" and (u.hostname or "").endswith(COVER_HOSTS) else None
    except ValueError:
        return None


def safe_link(url: str | None) -> str | None:
    try:
        u = urlparse(url or "")
        return url if u.scheme == "https" and u.hostname in PLAY_HOSTS else None
    except ValueError:
        return None


def track_id(link: str) -> str | None:
    match = SPOTIFY_LINK.match(link)
    return match.group(1) if match else None


def lookup(track: str) -> dict:
    """Returns {title, cover_url}. Both are None if Spotify can't be reached."""
    try:
        r = requests.get("https://open.spotify.com/oembed", timeout=5, params={
            "url": f"https://open.spotify.com/track/{track}"})
        r.raise_for_status()
        data = r.json()
        return {"title": data.get("title"), "cover_url": safe_cover(data.get("thumbnail_url"))}
    except (requests.RequestException, ValueError, AttributeError):
        return {"title": None, "cover_url": None}


def search(title: str, artist: str) -> list[dict] | None:
    """Up to six matches with different covers. None if Apple can't be reached."""
    try:
        r = requests.get("https://itunes.apple.com/search", timeout=5, params={
            "term": f"{title} {artist}", "media": "music", "entity": "song", "limit": 20,
            "country": os.getenv("MUSIC_COUNTRY") or "IN"})
        r.raise_for_status()
        results = r.json().get("results", [])
    except (requests.RequestException, ValueError, AttributeError):
        return None
    found, seen = [], set()
    for s in results:
        # Apple sends a tiny picture. Asking for 300x300 gives the same one, bigger.
        cover = safe_cover((s.get("artworkUrl100") or "").replace("100x100", "300x300"))
        if not cover or cover in seen:
            continue
        seen.add(cover)
        found.append({"title": s.get("trackName") or "", "artist": s.get("artistName") or "",
                      "album": s.get("collectionName") or "", "cover_url": cover,
                      "song_link": safe_link(s.get("trackViewUrl"))})
    return found[:6]
