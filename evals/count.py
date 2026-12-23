"""Count made-up details yourself, one memo at a time. Uses no AI.

    python -m evals.count

The order is shuffled and it doesn't say which prompt wrote each memo, so you can't
favour one by accident. It saves after every answer, so you can stop and carry on.
"""
import json
import os
import random
import textwrap

from dotenv import load_dotenv

from . import run_evals as evals


def show(row: dict, case: dict) -> None:
    song = case.get("song") or {}
    print("What the AI was told")
    print("  To:       ", case["name"])
    print("  Situation:", case["situation"])
    for memory in case["memories"]:
        print("  Memory:   ", memory)
    if song:
        print(f"  Song:      {song['title']}, {song['artist']}")
        if song["why_it_is_their_song"]:
            print("  Why:      ", song["why_it_is_their_song"])
    print("\nWhat it wrote")
    print(textwrap.fill(row["memo"], 76, initial_indent="  ", subsequent_indent="  "))


def main() -> None:
    load_dotenv()
    model = os.getenv("EVAL_MODEL") or evals.DEFAULT_MODEL
    rows = evals.load(model)
    cases = json.loads(evals.CASES.read_text(encoding="utf-8"))
    by_key = {(c["name"], c["situation"]): c for c in cases}
    if not rows:
        raise SystemExit("No results yet. Run: python -m evals.run_evals")

    keys = sorted(rows)
    random.Random(1).shuffle(keys)
    todo = [k for k in keys if not rows[k]["your_count"].strip().isdigit()]
    print("How many details does each memo state as fact that the AI was never told?")
    print("Questions, plans and wishes don't count. Type a number, u to undo, q to stop.")
    i = 0
    while i < len(todo):
        key = todo[i]
        print(f"\n--- {len(keys) - len(todo) + i + 1} of {len(keys)} " + "-" * 50)
        show(rows[key], by_key[key[1:]])
        try:
            reply = input("\nMade-up details: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            reply = "q"
        if reply == "q":
            break
        if reply == "u":
            i = max(0, i - 1)
            rows[todo[i]]["your_count"] = ""
        elif reply.isdigit() and int(reply) < 20:
            rows[key]["your_count"] = reply
            i += 1
        else:
            print("Type a number such as 0, 1 or 2.")
        evals.save(rows)
    evals.summary(rows, cases)


if __name__ == "__main__":
    main()
