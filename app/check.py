"""Checks the Gemini key and says what's wrong. Never prints the key.

    python -m app.check
"""
import logging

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
                                "We haven't talked in 6 weeks")
        print("It works! Gemini wrote:\n  " + draft.memo)
    except memo.MemoError as e:
        print("Not working:", e)
