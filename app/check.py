"""Checks the Gemini key and says what's wrong. Never prints the key.

    python -m app.check
    python -m app.check "how is uni?"      (try your own situation)
"""
import logging
import sys

from dotenv import load_dotenv

from . import memo

if __name__ == "__main__":
    load_dotenv()
    logging.basicConfig(format="  %(message)s")
    if memo.demo_mode():
        raise SystemExit("No key found. Add GEMINI_API_KEY to .env.")
    print("Asking Gemini for one memo...")
    try:
        draft = memo.write_memo("Mimi", ["We shared one earphone on the bus"], "miss",
                                " ".join(sys.argv[1:]) or "We haven't talked in 6 weeks")
        print("It works! Gemini wrote:\n  " + draft.memo)
    except memo.MemoError as e:
        print("Not working:", e)
