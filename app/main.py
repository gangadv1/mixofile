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
from pydantic import BaseModel, StringConstraints

from . import learning, memo, storage

load_dotenv()
STATIC = Path(__file__).parent.parent / "static"
COOKIE = "mixofile_id"


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.init()
    yield


app = FastAPI(title="Mixofile", lifespan=lifespan)


# Who is asking? A random id in a cookie: no login, no email. ---------------

def set_owner(response: Response, value: str) -> None:
    response.set_cookie(COOKIE, value, max_age=60 * 60 * 24 * 365, httponly=True,
                        samesite="lax",
                        secure=os.getenv("SECURE_COOKIES", "").lower() == "true")


def get_owner(request: Request, response: Response) -> str:
    owner = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[\w-]{43}", owner):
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
Cover = Literal["dreamy", "rainy", "party", "sunny", "brave", "goofy"]
Picture = Literal["bus", "mic", "mango", "cake", "book", "star"]
Feeling = Literal["miss", "here", "sorry", "thanks", "smile"]
LAST_TALKED = {"today": 0, "week": 7, "month": 30, "months": 90}


class NewPerson(BaseModel):
    name: short_text(30)
    song: short_text(80)
    artist: short_text(80)
    spotify: short_text(300, 0) = ""
    color: Color = "pink"
    cover: Cover = "dreamy"
    last_talked: Literal["today", "week", "month", "months"] = "month"


class PersonChange(BaseModel):
    cover: Cover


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


def spotify_id(link: str) -> str | None:
    if not link:
        return None
    match = re.match(r"https://open\.spotify\.com/(?:intl-[a-z-]+/)?track/([A-Za-z0-9]{22})",
                     link)
    if not match:
        raise HTTPException(422, "That isn't a Spotify song link. "
                                 "In Spotify, use Share, then Copy Song Link.")
    return match.group(1)


# Routes --------------------------------------------------------------------

@app.get("/api/home")
def home(owner: Owner):
    return {
        "demo": memo.demo_mode(),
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
    person_id = storage.add_person(owner, body.name, body.song, body.artist,
                                   spotify_id(body.spotify), body.color, body.cover,
                                   last.isoformat())
    return storage.get_person(owner, person_id)


@app.get("/api/people/{person_id}")
def one_person(person_id: int, owner: Owner):
    return found(storage.get_person(owner, person_id))


@app.patch("/api/people/{person_id}")
def change_person(person_id: int, body: PersonChange, owner: Owner):
    found(storage.set_cover(owner, person_id, body.cover))
    return {"ok": True}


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
    if not memories:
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
            style_rule=learning.STYLES[style][1] if style else "")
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
    for name, song, artist, color, cover, days, memories in SAMPLE:
        last = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        person_id = storage.add_person(owner, name, song, artist, None, color, cover,
                                       last)
        for words, picture in memories:
            storage.add_memory(person_id, words, picture)
    return {"ok": True}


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
    ("Mimi", "dorothea", "Taylor Swift", "pink", "dreamy", 42, [
        ("We shared one earphone on bus 12", "bus"),
        ("We sang off-key at the school show", "mic"),
        ("She always saved me the last mango slice", "mango")]),
    ("Mum", "The Best Day", "Taylor Swift", "yellow", "sunny", 2, [
        ("She stayed up to help me finish my science project", "book"),
        ("She baked a lopsided cake for my birthday", "cake")]),
    ("Tara", "this is me trying", "Taylor Swift", "purple", "rainy", 7, [
        ("We studied in the library until it closed", "book")]),
    ("Jojo", "G.O.A.T.", "Diljit Dosanjh", "green", "party", 1, [
        ("He danced on a chair and it broke", "star")]),
]
