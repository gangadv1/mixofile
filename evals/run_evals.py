"""How often does the AI make things up, and do our prompt rules help?

Writes a memo for each case with two prompts:
    basic    one line in place of the main rules, as the comparison
    careful  the real rules used in the app
Both still get the short rules for the feeling, so this measures the main rules only.
A second AI call then lists every detail that isn't in the memories or situation.

Both prompts use the SAME model, so any difference comes from the prompt. The app
itself may switch to a backup model, but that would make this comparison unfair.

The checker is an AI too, so it makes mistakes. Count them yourself afterwards with
`python -m evals.count`, and report YOUR numbers, not the checker's.

Run from the project folder (2 AI calls per memo, 30 memos):
    python -m evals.run_evals
It saves after every memo. If you hit the daily limit, run it again tomorrow and it
carries on where it stopped.
"""
import csv
import hashlib
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google.genai import errors
from pydantic import BaseModel, Field

from app import memo

RESULTS = Path(__file__).parent / "results" / "results.csv"
CASES = Path(__file__).parent / "cases.json"
PROMPTS = {"basic": memo.BASIC_RULES, "careful": memo.RULES}
FIELDS = ["prompt", "name", "feeling", "situation", "song", "memories", "memo", "words",
          "ai_count", "ai_found", "your_count", "model", "version"]
DEFAULT_MODEL = "gemini-3.5-flash-lite"
PAUSE = 7      # seconds between calls, to stay under the per-minute limit
WAIT = 40      # seconds to wait when the model is busy
TRIES = 8


class Check(BaseModel):
    invented: list[str] = Field(description="Details stated as fact but not in the source")


CHECKER = """You compare a message with its source notes. List every specific detail the
message states as fact that the notes do not support: places, dates, events, shared
moments, or claims about what someone did or felt. Do not list greetings, questions,
wishes, offers, or plans. Return an empty list if everything is supported."""


class Stop(BaseException):
    """Ends the run. Not an Exception, so nothing swallows it by accident."""


def be_patient(call):
    """Wrap the AI call: slow down, wait when busy, stop at the daily limit."""
    def patient(*args):
        for attempt in range(TRIES):
            time.sleep(PAUSE)
            try:
                return call(*args)
            except errors.APIError as e:
                if e.code == 429 and "per day" in (e.message or ""):
                    raise Stop("That's today's free limit for this model.") from e
                if e.code != 429 and e.code < 500:
                    raise Stop(f"{e.code}: {e.message}") from e
                if attempt < TRIES - 1:
                    print(f"  busy, trying again in {WAIT} seconds")
                    time.sleep(WAIT)
        raise Stop("The model is still busy. Try again later.")
    return patient


def version(system: str) -> str:
    """Changes when the prompt changes, so old results are never mixed with new."""
    text = system + CHECKER + json.dumps(memo.FEELINGS, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def load(model: str) -> dict:
    if not RESULTS.exists():
        return {}
    with RESULTS.open(newline="", encoding="utf-8-sig") as f:
        return {(r["prompt"], r["name"], r["situation"]): r for r in csv.DictReader(f)
                if r.get("model") == model
                and r.get("version") == version(PROMPTS.get(r["prompt"], ""))}


def save(rows: dict) -> None:
    RESULTS.parent.mkdir(exist_ok=True)
    with RESULTS.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows.values())


def run_one(case: dict, prompt: str) -> dict:
    draft = memo.write_memo(**case, system=PROMPTS[prompt])
    source = json.dumps({"notes": case, "message": draft.memo}, ensure_ascii=False)
    found = Check.model_validate_json(memo.call_model(CHECKER, source, Check)).invented
    return {"prompt": prompt, "name": case["name"], "feeling": case["feeling"],
            "situation": case["situation"], "song": (case.get("song") or {}).get("title", ""),
            "memories": " | ".join(case["memories"]), "memo": draft.memo,
            "words": len(draft.memo.split()), "ai_count": len(found),
            "ai_found": " | ".join(found), "your_count": ""}


def summary(rows: dict, cases: list) -> None:
    # Compare only situations that both prompts have finished.
    both = [c for c in cases
            if all((p, c["name"], c["situation"]) in rows for p in PROMPTS)]
    print(f"\n{len(both)} of {len(cases)} situations finished with both prompts")
    for prompt in PROMPTS:
        done = [rows[prompt, c["name"], c["situation"]] for c in both]
        flagged = sum(int(r["ai_count"]) > 0 for r in done)
        line = f"  {prompt:8} AI checker flagged {flagged} of {len(done)} memos"
        yours = [r["your_count"].strip() for r in done]
        if done and all(y.isdigit() for y in yours):
            line += f", you flagged {sum(int(y) > 0 for y in yours)}"
        print(line)
    if any(not r["your_count"].strip().isdigit() for r in rows.values()):
        print("\nNow count them yourself: python -m evals.count")


def main() -> None:
    load_dotenv()
    if memo.demo_mode():
        raise SystemExit("Set GEMINI_API_KEY in .env first. Demo mode has nothing to test.")
    model = os.getenv("EVAL_MODEL") or DEFAULT_MODEL
    os.environ["GEMINI_MODEL"], memo.MODELS = model, []  # one model, no backups
    memo.call_model = be_patient(memo.call_model)

    cases = json.loads(CASES.read_text(encoding="utf-8"))
    rows = load(model)
    print(f"Using {model}. {len(rows)} of {len(cases) * 2} memos already done.")
    try:
        for case in cases:
            for prompt in PROMPTS:
                key = (prompt, case["name"], case["situation"])
                if key in rows:
                    continue
                try:
                    row = run_one(case, prompt)
                except (memo.MemoError, ValueError) as e:
                    print(f"{prompt:8} {case['name']:8} skipped: {str(e).splitlines()[0]}")
                    continue
                rows[key] = {**row, "model": model, "version": version(PROMPTS[prompt])}
                save(rows)
                print(f"{prompt:8} {case['name']:8} {row['ai_count']} made-up details")
    except Stop as e:
        print(f"\nStopped: {e}\nEverything so far is saved. Run this again later to carry on.")
    except KeyboardInterrupt:
        print("\nStopped. Everything so far is saved.")
    summary(rows, cases)


if __name__ == "__main__":
    main()
