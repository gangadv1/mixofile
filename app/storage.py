"""Everything that touches the database. No ORM, just SQL.

Uses Postgres when DATABASE_URL is set (the live site) and a SQLite file otherwise
(your own computer). The same queries run on both.

Each person gets a random owner id (see main.py). Every query filters on it,
so one visitor can never read another visitor's memories.
"""
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache

SCHEMA = """
CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL,
    song TEXT NOT NULL, artist TEXT NOT NULL, spotify_id TEXT,
    color TEXT NOT NULL, cover_url TEXT, song_link TEXT,
    why TEXT NOT NULL DEFAULT '',
    last_hey TEXT, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    text TEXT NOT NULL, picture TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS memos (
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    feeling TEXT NOT NULL, situation TEXT NOT NULL,
    ai_text TEXT NOT NULL, text TEXT NOT NULL,
    style TEXT, vote TEXT, status TEXT NOT NULL DEFAULT 'draft', created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS style_votes (
    feeling TEXT NOT NULL, style TEXT NOT NULL,
    yes INTEGER NOT NULL DEFAULT 0, no INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (feeling, style));
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usage (
    day TEXT NOT NULL, owner TEXT NOT NULL, count INTEGER NOT NULL,
    PRIMARY KEY (day, owner));
CREATE INDEX IF NOT EXISTS people_owner ON people(owner);
CREATE INDEX IF NOT EXISTS memos_owner ON memos(owner);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def uses_postgres() -> bool:
    return bool(os.getenv("DATABASE_URL"))


class Database:
    """Hides the few differences between SQLite and Postgres."""
    def __init__(self, connection, postgres: bool):
        self.connection, self.postgres = connection, postgres

    def execute(self, sql: str, values=()):
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.connection.execute(sql, tuple(values))

    def insert(self, sql: str, values=()) -> int:
        """Insert one row and return its new id."""
        return self.execute(sql + " RETURNING id", values).fetchone()["id"]

    def lock(self) -> None:
        """Until this connection is done, nobody else gets past here."""
        self.execute("SELECT pg_advisory_xact_lock(1)" if self.postgres
                     else "BEGIN IMMEDIATE")


@lru_cache
def pool(url: str):
    """Connecting to Postgres is slow, so keep a few connections ready."""
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    return ConnectionPool(url, min_size=0, max_size=5, max_idle=120, open=True, timeout=20,
                          check=ConnectionPool.check_connection,
                          kwargs={"row_factory": dict_row, "prepare_threshold": None})


def close() -> None:
    if uses_postgres():
        pool(os.environ["DATABASE_URL"]).close()
        pool.cache_clear()


@contextmanager
def connect():
    # Both kinds save when the block ends, and undo everything if there's an error.
    if uses_postgres():
        with pool(os.environ["DATABASE_URL"]).connection() as connection:
            yield Database(connection, True)
        return
    connection = sqlite3.connect(os.getenv("DATABASE_PATH", "mixofile.db"))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield Database(connection, False)
    finally:
        connection.close()


def init() -> None:
    with connect() as db:
        db.lock()
        for statement in SCHEMA.split(";"):
            if statement.strip():
                if db.postgres:
                    statement = statement.replace(
                        "id INTEGER PRIMARY KEY",
                        "id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY")
                db.execute(statement)
        # A random name for this database. If it changes, the old data is gone.
        db.execute("INSERT INTO meta (key, value) VALUES ('drive', ?) ON CONFLICT DO NOTHING",
                   (secrets.token_hex(8),))
        if db.postgres:
            return
        # Add columns that databases made by the first version don't have.
        for table, column, kind in (
                ("people", "cover_url", "TEXT"),
                ("people", "song_link", "TEXT"),
                ("people", "why", "TEXT NOT NULL DEFAULT ''"),
                ("memos", "style", "TEXT")):
            if column not in [r["name"] for r in db.execute(f"PRAGMA table_info({table})")]:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")


def drive_name() -> str:
    with connect() as db:
        return db.execute("SELECT value FROM meta WHERE key = 'drive'").fetchone()["value"]


def without_owner(row) -> dict:
    """The owner id is a secret (it's the private link), so never send it with other data."""
    return {k: v for k, v in dict(row).items() if k != "owner"}


# People -----------------------------------------------------------------

def list_people(owner: str) -> list[dict]:
    with connect() as db:
        rows = db.execute(
            """SELECT p.*, (SELECT COUNT(*) FROM memories m WHERE m.person_id = p.id)
                      AS memory_count
               FROM people p WHERE owner = ? ORDER BY p.id""", (owner,))
        return [without_owner(r) for r in rows]


def get_person(owner: str, person_id: int) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM people WHERE id = ? AND owner = ?",
                         (person_id, owner)).fetchone()
        if row is None:
            return None
        memories = db.execute(
            "SELECT id, text, picture FROM memories WHERE person_id = ? ORDER BY id",
            (person_id,))
        return {**without_owner(row), "memories": [dict(m) for m in memories]}


def add_person(owner, name, song, artist, spotify_id, color, cover_url,
               song_link, why, last_hey) -> int:
    with connect() as db:
        return db.insert(
            """INSERT INTO people (owner, name, song, artist, spotify_id, color,
                                   cover_url, song_link, why, last_hey, created)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (owner, name, song, artist, spotify_id, color, cover_url, song_link,
             why, last_hey, now()))


def delete_person(owner: str, person_id: int) -> bool:
    with connect() as db:
        return db.execute("DELETE FROM people WHERE id = ? AND owner = ?",
                          (person_id, owner)).rowcount > 0


def set_song(owner: str, person_id: int, song, artist, spotify_id, cover_url,
             song_link, why) -> bool:
    with connect() as db:
        return db.execute(
            """UPDATE people SET song = ?, artist = ?, spotify_id = ?, cover_url = ?,
                   song_link = ?, why = ?
               WHERE id = ? AND owner = ?""",
            (song, artist, spotify_id, cover_url, song_link, why, person_id, owner)).rowcount > 0


def mark_hey(owner: str, person_id: int) -> bool:
    with connect() as db:
        return db.execute("UPDATE people SET last_hey = ? WHERE id = ? AND owner = ?",
                          (now(), person_id, owner)).rowcount > 0


# Memories ---------------------------------------------------------------

def add_memory(person_id: int, text: str, picture: str) -> int:
    with connect() as db:
        return db.insert(
            "INSERT INTO memories (person_id, text, picture) VALUES (?,?,?)",
            (person_id, text, picture))


def delete_memory(owner: str, memory_id: int) -> bool:
    with connect() as db:
        return db.execute(
            """DELETE FROM memories WHERE id = ? AND person_id IN
               (SELECT id FROM people WHERE owner = ?)""",
            (memory_id, owner)).rowcount > 0


# Memos ------------------------------------------------------------------

def add_memo(owner, person_id, feeling, situation, text, style=None) -> int:
    with connect() as db:
        return db.insert(
            """INSERT INTO memos (owner, person_id, feeling, situation, ai_text,
                                  text, style, created) VALUES (?,?,?,?,?,?,?,?)""",
            (owner, person_id, feeling, situation, text, text, style, now()))


def update_memo(owner: str, memo_id: int, changes: dict) -> dict | None:
    allowed = {k: v for k, v in changes.items() if k in ("text", "vote", "status")}
    with connect() as db:
        db.lock()
        old = db.execute("SELECT * FROM memos WHERE id = ? AND owner = ?",
                         (memo_id, owner)).fetchone()
        if old and old["style"] and "vote" in allowed and allowed["vote"] != old["vote"]:
            count_vote(db, old["feeling"], old["style"], old["vote"], allowed["vote"])
        if allowed:
            columns = ", ".join(f"{k} = ?" for k in allowed)
            db.execute(f"UPDATE memos SET {columns} WHERE id = ? AND owner = ?",
                       (*allowed.values(), memo_id, owner))
        row = db.execute("SELECT * FROM memos WHERE id = ? AND owner = ?",
                         (memo_id, owner)).fetchone()
        return dict(row) if row else None


def list_later(owner: str) -> list[dict]:
    with connect() as db:
        rows = db.execute(
            """SELECT m.id, m.text, m.feeling, m.person_id, p.name,
                      p.song, p.artist, p.spotify_id, p.song_link
               FROM memos m JOIN people p ON p.id = m.person_id
               WHERE m.owner = ? AND m.status = 'later' ORDER BY m.id DESC""", (owner,))
        return [dict(r) for r in rows]


def delete_memo(owner: str, memo_id: int) -> bool:
    with connect() as db:
        return db.execute("DELETE FROM memos WHERE id = ? AND owner = ?",
                          (memo_id, owner)).rowcount > 0


def style_examples(owner: str, vote: str, limit: int = 3) -> list[str]:
    """The feedback loop: recent memos this user liked ('yes') or not ('no').

    For liked memos we use the user's edited text, for the others the AI's text.
    """
    column = "text" if vote == "yes" else "ai_text"
    with connect() as db:
        rows = db.execute(
            f"SELECT {column} AS t FROM memos WHERE owner = ? AND vote = ? "
            "ORDER BY id DESC LIMIT ?", (owner, vote, limit))
        return [r["t"] for r in rows]


# Learning from everyone: counts only, no text and no owner ---------------

def count_vote(db, feeling, style, old: str | None, new: str) -> None:
    """Add a vote. If someone changes their mind, take the old one back."""
    db.execute("INSERT INTO style_votes (feeling, style) VALUES (?, ?) "
               "ON CONFLICT DO NOTHING",
               (feeling, style))
    for vote, change in ((old, -1), (new, 1)):
        if vote in ("yes", "no"):
            db.execute(f"UPDATE style_votes SET {vote} = {vote} + ? "
                       "WHERE feeling = ? AND style = ?", (change, feeling, style))


def style_votes() -> dict[str, dict[str, tuple[int, int]]]:
    votes: dict = {}
    with connect() as db:
        for r in db.execute("SELECT * FROM style_votes"):
            votes.setdefault(r["feeling"], {})[r["style"]] = (r["yes"], r["no"])
    return votes


# Backup: the browser keeps a copy, in case the server loses its data --------

PERSON = ("name", "song", "artist", "spotify_id", "color", "cover_url", "song_link",
          "why", "last_hey")
MEMO = ("feeling", "situation", "ai_text", "text", "vote", "status")


def backup(owner: str) -> list[dict]:
    people = []
    with connect() as db:
        for p in db.execute("SELECT * FROM people WHERE owner = ? ORDER BY id", (owner,)):
            memories = db.execute(
                "SELECT text, picture FROM memories WHERE person_id = ? ORDER BY id", (p["id"],))
            # Only memos that still matter: waiting to be sent, or voted on.
            memos = db.execute(
                """SELECT * FROM memos WHERE person_id = ?
                   AND (status = 'later' OR vote IS NOT NULL) ORDER BY id DESC LIMIT 20""",
                (p["id"],))
            people.append({**{k: p[k] for k in PERSON},
                           "memories": [dict(m) for m in memories],
                           "memos": [{k: m[k] for k in MEMO} for m in memos][::-1]})
    return people


def restore(owner: str, people: list[dict]) -> bool:
    """Fill an empty drive from a backup. Does nothing if it already has people."""
    with connect() as db:
        db.lock()
        if db.execute("SELECT 1 FROM people WHERE owner = ?", (owner,)).fetchone():
            return False
        for p in people:
            person_id = db.insert(
                f"INSERT INTO people (owner, created, {', '.join(PERSON)}) "
                f"VALUES (?, ?, {', '.join('?' * len(PERSON))})",
                (owner, now(), *(p[k] for k in PERSON)))
            for m in p["memories"]:
                db.execute("INSERT INTO memories (person_id, text, picture) VALUES (?,?,?)",
                           (person_id, m["text"], m["picture"]))
            for m in p["memos"]:
                db.execute(
                    f"INSERT INTO memos (owner, person_id, created, {', '.join(MEMO)}) "
                    f"VALUES (?, ?, ?, {', '.join('?' * len(MEMO))})",
                    (owner, person_id, now(), *(m[k] for k in MEMO)))
        return True


# Limits and deletion ----------------------------------------------------

def take_turn(owner: str, per_person: int, total: int) -> bool:
    """Count one AI call. Returns False when today's limit is reached."""
    day = now()[:10]
    with connect() as db:
        db.lock()
        mine = db.execute("SELECT count FROM usage WHERE day = ? AND owner = ?",
                          (day, owner)).fetchone()
        everyone = db.execute("SELECT COALESCE(SUM(count), 0) AS n FROM usage "
                              "WHERE day = ?", (day,)).fetchone()["n"]
        if (mine and mine["count"] >= per_person) or everyone >= total:
            return False
        db.execute("""INSERT INTO usage VALUES (?, ?, 1)
                      ON CONFLICT(day, owner) DO UPDATE SET count = usage.count + 1""",
                   (day, owner))
        return True


def owner_exists(owner: str) -> bool:
    with connect() as db:
        return db.execute("SELECT 1 AS found FROM people WHERE owner = ? LIMIT 1",
                          (owner,)).fetchone() is not None


def change_owner(old: str, new: str) -> None:
    """Give a drive a new key, so the old private link stops working."""
    with connect() as db:
        for table in ("people", "memos", "usage"):
            db.execute(f"UPDATE {table} SET owner = ? WHERE owner = ?", (new, old))


def delete_everything(owner: str) -> None:
    with connect() as db:
        db.execute("DELETE FROM people WHERE owner = ?", (owner,))
