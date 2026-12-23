"""The part that learns from everyone: a multi-armed bandit.

For each feeling the app can write in several styles. It doesn't know which one
people like, so it tries them and counts votes ("That's me" / "Not really").

Thompson sampling decides which style to try next. Each style's true success rate
is unknown, so we describe our belief with a Beta(1 + yes, 1 + no) curve, draw one
random number from each curve, and use the style with the highest draw.
  - Few votes:  the curves are wide, so every style still gets tried.
  - Many votes: the curves narrow, and the best style wins most of the time.

Only the counts are shared between users. Nobody's words or memories are.
"""
import random

STYLES = {
    "short": ("Short and simple", "Keep it to two or three short, plain sentences."),
    "warm": ("Warm and sincere", "Say plainly that you thought of them or miss them. "
                                  "One warm line is enough."),
    "playful": ("Light and playful", "Keep the tone light, with a gentle touch of humour "
                                     "where it suits the situation."),
}


def choose_style(votes: dict[str, tuple[int, int]], rng=random) -> str:
    """votes maps a style to (yes, no). Styles without votes count as (0, 0)."""
    def draw(style):
        yes, no = votes.get(style, (0, 0))
        return rng.betavariate(1 + yes, 1 + no)
    return max(STYLES, key=draw)
