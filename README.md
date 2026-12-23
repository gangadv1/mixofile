# Mixofile

**This song reminded me of you: send someone their song, with the right words.**

Hearing a song and thinking of someone is a good reason to text them, but finding the words can be hard. In Mixofile, each person gets a folder with their song and your memories. It helps you write a short message, then you send it yourself with the song attached.

![Home screen with a smiling cassette and a folder for each person](docs/home.png)
![An open mixofile with memory cards and a memo](docs/mixofile.png)

## Why I made it

The idea started with my own playlist, where every song belongs to a person or a moment. I built this after finishing Google's Introduction to Generative AI course, to use what I learned on an everyday problem.

## How it works

```
song + memories + feeling + situation
        |
        v
prompt rules  +  memos you said sounded like you
        |
        v
Gemini  ->  checks (valid? real memory?)  ->  you edit  ->  you send
                                                 |
                          your vote and edits help the next memo
                          everyone's votes help choose the style
```

| Idea from the course | Where it is |
|---|---|
| Prompt design | `app/memo.py`: shared rules, plus different rules for each feeling |
| Grounding | The prompt allows only the memories you saved |
| Hallucination | The app shows which memory was used, and `evals/` measures made-up details |
| Few-shot prompting | Memos you liked become style examples for the next one |
| Responsible AI | It never sends anything, avoids guilt-tripping, and says when a message isn't enough |

## How it learns

There are two kinds of machine learning here, and they do different jobs.

1. **Gemini, already trained by Google, writes the memos.** This project doesn't train or change it.
2. **A small bandit in `app/learning.py` learns from votes.** For each feeling it tries three styles (short, warm, playful) and uses Thompson sampling to pick the ones people like more often. It starts knowing nothing and learns from everyone who uses the site.

On top of that, your own liked and edited memos are shown to Gemini as examples, so it sounds more like you. Those stay yours: only vote counts are shared between users.

To watch the bandit learn with pretend voters, run `python -m evals.simulate_learning`.

## Album covers

Type a song and artist, and Mixofile finds the real cover using Apple's public music search. You can paste a Spotify link instead. This project stores only the link, not the picture. Each cover is shown whole and unedited, with a link to play the song. All artwork belongs to its owners.

**Built with:** Python, FastAPI, SQLite, Gemini, and plain HTML, CSS and JavaScript.

## Run it

You need Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

Open http://localhost:8000. Without an API key it runs in **demo mode**, which uses templates instead of AI.

To turn the AI on, copy `.env.example` to `.env`, add a key from [Google AI Studio](https://aistudio.google.com), and restart. Never commit `.env`. If memos don't work, run `python -m app.check` to find out why.

## Test it

```bash
python -m pytest           # the app itself, no key needed
python -m evals.run_evals  # the AI's writing, needs a key
```

The evals write memos for 14 made-up cases using a one-line prompt and the app's real prompt, then look for invented details in both. The checker is also an AI, so the results need reading by a person.

**Results:** not run yet.

## Put it online

Any host that runs Python works. Use:

- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Environment: `GEMINI_API_KEY`, and `SECURE_COOKIES=true`

SQLite is a file, so on hosts with temporary storage the data disappears on restart. Use a persistent disk, and point `DATABASE_PATH` at it.

## Privacy and limits

- No accounts. A random cookie links a drive to one browser, so clearing cookies loses it.
- Memories are stored unencrypted on the server, so whoever runs it can read them.
- To write a memo, the nickname, song, memories, what you typed, and up to six earlier memos go to Google's Gemini. Google may use free-tier data to improve its products.
- "Delete everything" removes your people, memories and memos from this app's database. Anonymous vote counts stay.
- The AI can still get things wrong. Always read a memo before sending it.

## Next

- Voice memos: ramble for 30 seconds and get a message that sounds like you
- A private link your friend can open to see the cassette and play the song
- More languages

---

The people in the demo are made up.
