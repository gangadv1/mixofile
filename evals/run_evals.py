"""How often does the AI make things up, and do our prompt rules help?

Writes a memo for each case with two prompts:
    basic    a one-line prompt, as the comparison
    careful  the real rules used in the app
A second AI call then lists every detail that isn't in the memories or situation.

The checker is an AI too, so it makes mistakes. Read results.csv yourself, fill in
the your_count column, and report YOUR numbers, not the checker's.

Run from the project folder (uses 4 AI calls per case):
    python -m evals.run_evals
"""
import csv
import json
import time
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

from app import memo

HERE = Path(__file__).parent
PAUSE = 6  # seconds between calls, to stay inside free-tier limits


class Check(BaseModel):
    invented: list[str] = Field(description="Details stated as fact but not in the source")


CHECKER = """You compare a message with its source notes. List every specific detail the
message states as fact that the notes do not support: places, dates, events, shared
moments, or claims about what someone did or felt. Do not list greetings, questions,
wishes, offers, or plans. Return an empty list if everything is supported."""


def main() -> None:
    load_dotenv()
    if memo.demo_mode():
        raise SystemExit("Set GEMINI_API_KEY in .env first. Demo mode has nothing to test.")
    rows = []
    for case in json.loads((HERE / "cases.json").read_text(encoding="utf-8")):
        for prompt, system in (("basic", memo.BASIC_RULES), ("careful", memo.RULES)):
            row = {"prompt": prompt, **case, "memories": " | ".join(case["memories"])}
            try:
                draft = memo.write_memo(**case, system=system)
                time.sleep(PAUSE)
                source = json.dumps({"notes": case, "message": draft.memo}, ensure_ascii=False)
                found = Check.model_validate_json(memo.call_model(CHECKER, source, Check))
                row |= {"memo": draft.memo, "words": len(draft.memo.split()),
                        "ai_count": len(found.invented),
                        "ai_found": " | ".join(found.invented), "error": ""}
            except Exception as e:  # keep going, and show failures in the results
                row |= {"error": f"{type(e).__name__}: {e}"}
            row["your_count"] = ""
            rows.append(row)
            print(f"{prompt:8} {case['name']:8} {row.get('ai_count', 'failed')}")
            time.sleep(PAUSE)

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    fields = ["prompt", "name", "feeling", "situation", "song", "memories", "memo", "words",
              "ai_count", "ai_found", "your_count", "error"]
    with (out / "results.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(rows)

    print("\nprompt    memos  with something invented")
    for prompt in ("basic", "careful"):
        done = [r for r in rows if r["prompt"] == prompt and not r["error"]]
        print(f"{prompt:8} {len(done):6}  {sum(r['ai_count'] > 0 for r in done)}")
    print(f"\nNow read {out / 'results.csv'} and fill in your_count yourself.")


if __name__ == "__main__":
    main()
