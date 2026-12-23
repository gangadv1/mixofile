"""The web server: checks input, calls storage and the AI, returns JSON."""
import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

from . import learning, memo, song, storage

load_dotenv()
STATIC = Path(__file__).parent.parent / "static"
COOKIE = "mixofile_id"
KEY = r"[\w-]{43}"  # what an owner id looks like
LOGOS = ("spotify", "apple")


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.init()
    yield
    storage.close()


app = FastAPI(title="Mixofile", lifespan=lifespan)


# Who is asking? A random id in a cookie: no login, no email. ---------------

def set_owner(response: Response, value: str) -> None:
    response.set_cookie(COOKIE, value, max_age=60 * 60 * 24 * 365, httponly=True,
                        samesite="lax",
                        secure=os.getenv("SECURE_COOKIES", "").lower() == "true")


def get_owner(request: Request, response: Response) -> str:
    # The page says which database it was using. If the server has restarted with an
    # empty one, stop here so the page can put its copy back before anything changes.
    page = request.headers.get("x-drive")
    if page and page != storage.drive_name():
        raise HTTPException(409, "restarted")
    owner = request.cookies.get(COOKIE, "")
    request.state.new = not re.fullmatch(KEY, owner)
    if request.state.new:
        owner = secrets.token_urlsafe(32)
        set_owner(response, owner)
    return owner


Owner = Annotated[str, Depends(get_owner)]


def found(value):
    if not value:
        raise HTTPException(404, "That isn't here any more.")
    return value


# What the browser may send ------------------------------------------------

def short_text(most: int, least: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=least,
                                            max_length=most)]


Color = Literal["pink", "yellow", "blue", "green", "purple", "orange"]
Picture = Literal["bus", "mic", "mango", "cake", "book", "star"]
Feeling = Literal["song", "miss", "here", "sorry", "thanks", "smile"]
LAST_TALKED = {"today": 0, "week": 7, "month": 30, "months": 90}


class Song(BaseModel):
    song: short_text(80)
    artist: short_text(80)
    spotify: short_text(300, 0) = ""
    cover_url: short_text(500, 0) = ""   # picked from the search results
    song_link: short_text(500, 0) = ""
    why: short_text(200, 0) = ""


class NewPerson(Song):
    name: short_text(30)
    color: Color = "pink"
    last_talked: Literal["today", "week", "month", "months"] = "month"


class NewMemory(BaseModel):
    text: short_text(200)
    picture: Picture = "star"


class NewMemo(BaseModel):
    feeling: Feeling
    situation: short_text(300)


class MemoChange(BaseModel):
    text: short_text(1000) | None = None
    vote: Literal["yes", "no"] | None = None
    status: Literal["draft", "later", "sent"] | None = None


class SavedMemo(BaseModel):
    feeling: Feeling
    situation: short_text(300)
    ai_text: short_text(1000)
    text: short_text(1000)
    vote: Literal["yes", "no"] | None
    status: Literal["draft", "later", "sent"]


class SavedPerson(BaseModel):
    name: short_text(30)
    song: short_text(80)
    artist: short_text(80)
    spotify_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9]{22}$")] | None
    color: Color
    cover_url: str | None
    song_link: str | None
    why: short_text(200, 0)
    last_hey: AwareDatetime
    memories: Annotated[list[NewMemory], Field(max_length=20)]
    memos: Annotated[list[SavedMemo], Field(max_length=20)]


class Copy(BaseModel):
    people: Annotated[list[SavedPerson], Field(max_length=30)]


class Key(BaseModel):
    key: Annotated[str, StringConstraints(pattern=rf"^{KEY}$")]


def spotify_id(link: str) -> str | None:
    if not link:
        return None
    track = song.track_id(link)
    if not track:
        raise HTTPException(422, "That isn't a Spotify song link. "
                                 "In Spotify, use Share, then Copy Song Link.")
    return track


def find_cover(body: Song) -> tuple[str | None, str | None, str | None]:
    """Returns (spotify id, cover, link to play it)."""
    track = spotify_id(body.spotify)
    if track:
        return track, song.lookup(track)["cover_url"], None
    cover = song.safe_cover(body.cover_url)
    if cover:
        return None, cover, song.safe_link(body.song_link)
    # Nothing was picked, so use the top result, but only if the name matches.
    for match in (song.search(body.song, body.artist) or [])[:1]:
        if body.song.casefold() in match["title"].casefold():
            return None, match["cover_url"], match["song_link"]
    return None, None, None


# Routes --------------------------------------------------------------------

@app.get("/api/home")
def home(owner: Owner, request: Request):
    return {
        "new": request.state.new,
        "logos": {k: f"/static/logos/{f.name}" for k in LOGOS
                  for f in sorted((STATIC / "logos").glob(f"{k}.*"))
                  if f.suffix in (".svg", ".png")},
        "drive": storage.drive_name(),
        "demo": memo.demo_mode(),
        "temporary": (os.getenv("TEMPORARY_STORAGE", "").lower() == "true"
                      and not storage.uses_postgres()),
        "people": storage.list_people(owner),
        "later": storage.list_later(owner),
        "feelings": {k: {"label": v["label"], "hint": v["hint"]}
                     for k, v in memo.FEELINGS.items()},
    }


@app.post("/api/people", status_code=201)
def new_person(body: NewPerson, owner: Owner):
    if len(storage.list_people(owner)) >= 30:
        raise HTTPException(409, "Your drive is full. Delete a mixofile first.")
    last = datetime.now(timezone.utc) - timedelta(days=LAST_TALKED[body.last_talked])
    track, cover, link = find_cover(body)
    person_id = storage.add_person(owner, body.name, body.song, body.artist, track,
                                   body.color, cover, link, body.why, last.isoformat())
    return storage.get_person(owner, person_id)


@app.get("/api/people/{person_id}")
def one_person(person_id: int, owner: Owner):
    return found(storage.get_person(owner, person_id))


@app.patch("/api/people/{person_id}")
def change_song(person_id: int, body: Song, owner: Owner):
    found(storage.get_person(owner, person_id))
    track, cover, link = find_cover(body)
    storage.set_song(owner, person_id, body.song, body.artist, track, cover, link, body.why)
    return storage.get_person(owner, person_id)


@app.get("/api/songs")
def search_songs(title: short_text(80), artist: short_text(80)):
    """Covers to choose from, given a song and artist."""
    matches = song.search(title, artist)
    if matches is None:
        raise HTTPException(502, "Couldn't search for covers. Try again, or paste a Spotify link.")
    return matches


@app.get("/api/song")
def find_song(link: short_text(300)):
    """Lets the form show the real cover as soon as a link is pasted."""
    return song.lookup(spotify_id(link))


@app.delete("/api/people/{person_id}")
def remove_person(person_id: int, owner: Owner):
    found(storage.delete_person(owner, person_id))
    return {"ok": True}


@app.post("/api/people/{person_id}/hey")
def said_hey(person_id: int, owner: Owner):
    found(storage.mark_hey(owner, person_id))
    return {"ok": True}


@app.post("/api/people/{person_id}/memories", status_code=201)
def new_memory(person_id: int, body: NewMemory, owner: Owner):
    person = found(storage.get_person(owner, person_id))
    if len(person["memories"]) >= 20:
        raise HTTPException(409, "This mixofile is full. Delete a memory first.")
    storage.add_memory(person_id, body.text, body.picture)
    return storage.get_person(owner, person_id)


@app.delete("/api/memories/{memory_id}")
def remove_memory(memory_id: int, owner: Owner):
    found(storage.delete_memory(owner, memory_id))
    return {"ok": True}


@app.post("/api/people/{person_id}/memos", status_code=201)
def new_memo(person_id: int, body: NewMemo, owner: Owner):
    person = found(storage.get_person(owner, person_id))
    memories = person["memories"]
    if not memories and body.feeling != "song":
        raise HTTPException(409, "Add a memory first, so the memo has something real in it.")
    if not memo.demo_mode() and not storage.take_turn(
            owner, int(os.getenv("DAILY_LIMIT_PER_PERSON", "20")),
            int(os.getenv("DAILY_LIMIT_TOTAL", "200"))):
        raise HTTPException(429, "That's all the memos for today. Come back tomorrow!")
    # Demo memos are templates, so they have no style and teach nothing.
    style = None if memo.demo_mode() else learning.choose_style(
        storage.style_votes().get(body.feeling, {}))
    try:
        draft = memo.write_memo(
            person["name"], [m["text"] for m in memories], body.feeling, body.situation,
            liked=storage.style_examples(owner, "yes"),
            disliked=storage.style_examples(owner, "no"),
            style_rule=learning.STYLES[style][1] if style else "",
            song={"title": person["song"], "artist": person["artist"],
                  "why_it_is_their_song": person["why"]})
    except memo.MemoError as e:
        raise HTTPException(502, str(e)) from e
    memo_id = storage.add_memo(owner, person_id, body.feeling, body.situation, draft.memo,
                               style)
    return {"id": memo_id, "text": draft.memo, "needs_care": draft.needs_care,
            "used": [memories[n - 1]["id"] for n in dict.fromkeys(draft.used)]}


@app.patch("/api/memos/{memo_id}")
def change_memo(memo_id: int, body: MemoChange, owner: Owner):
    row = found(storage.update_memo(owner, memo_id, body.model_dump(exclude_none=True)))
    if body.status == "sent":
        storage.mark_hey(owner, row["person_id"])
    return {"ok": True}


@app.delete("/api/memos/{memo_id}")
def remove_memo(memo_id: int, owner: Owner):
    found(storage.delete_memo(owner, memo_id))
    return {"ok": True}


@app.get("/api/learning")
def what_it_learned():
    votes = storage.style_votes()
    return [{"feeling": f["label"],
             "styles": [{"label": label, "yes": votes.get(key, {}).get(s, (0, 0))[0],
                         "no": votes.get(key, {}).get(s, (0, 0))[1]}
                        for s, (label, _) in learning.STYLES.items()]}
            for key, f in memo.FEELINGS.items()]


@app.post("/api/sample", status_code=201)
def sample(owner: Owner):
    """Fill an empty drive with made-up people."""
    if storage.list_people(owner):
        raise HTTPException(409, "Your drive already has people in it.")
    for name, title, artist, track, why, color, days, memories in SAMPLE:
        last = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        person_id = storage.add_person(owner, name, title, artist, track, color,
                                       song.lookup(track)["cover_url"], None, why, last)
        for words, picture in memories:
            storage.add_memory(person_id, words, picture)
    return {"ok": True}


@app.get("/api/copy")
def get_copy(owner: Owner):
    return {"people": storage.backup(owner)}


@app.post("/api/copy", status_code=201)
def put_copy_back(body: Copy, owner: Owner):
    people = body.model_dump()["people"]
    for p in people:  # a copy could have been edited, so check its links again
        p["cover_url"] = song.safe_cover(p["cover_url"])
        p["song_link"] = song.safe_link(p["song_link"])
        p["last_hey"] = p["last_hey"].astimezone(timezone.utc).isoformat()
    return {"restored": storage.restore(owner, people)}


# The private link. The key is the owner id, so it must be treated like a password.

@app.get("/api/key")
def show_key(owner: Owner):
    return {"key": owner}


@app.post("/api/key")
def use_key(body: Key, owner: Owner, response: Response):
    if not storage.owner_exists(body.key):
        raise HTTPException(404, "That link doesn't open a drive. It may have been replaced.")
    set_owner(response, body.key)
    return {"ok": True}


@app.delete("/api/key")
def replace_key(owner: Owner, response: Response):
    new = secrets.token_urlsafe(32)
    storage.change_owner(owner, new)
    set_owner(response, new)
    return {"key": new}


@app.delete("/api/me")
def forget_me(owner: Owner, response: Response):
    storage.delete_everything(owner)
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Made-up people for the demo. Never put real friends in this file.
SAMPLE = [
    ("Mimi", "dorothea", "Taylor Swift", "670fUmXf4KQekzbEgaXyPA",
     "We played it the whole way home", "pink", 42, [
        ("We shared one earphone on bus 12", "bus"),
        ("We sang off-key at the school show", "mic"),
        ("She always saved me the last mango slice", "mango")]),
    ("Family", "The Best Day (Taylor's Version)", "Taylor Swift", "6ON9UuIq49xXY9GPmHIYRp",
     "It takes me back to our old childhood days", "yellow", 2, [
        ("We watched our old home videos together", "star"),
        ("We all blew out the candles on one birthday cake", "cake")]),
    ("Tara", "this is me trying", "Taylor Swift", "7cm50Lw03k6VvRauJtkyTj",
     "We both had it on repeat before exams", "purple", 7, [
        ("We studied in the library until it closed", "book")]),
    ("Jojo", "G.O.A.T.", "Diljit Dosanjh", "46QbY78ha62aiu6gBgC7lS",
     "He dances to it every single time", "green", 1, [
        ("He danced on a chair and it broke", "star")]),
]
