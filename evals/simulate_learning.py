"""Watch the bandit learn, using PRETEND voters. This is not evidence about real users.

We invent how often each style is liked, hide that from the bandit, and see how
quickly it finds the best one.

    python -m evals.simulate_learning
"""
import random

from app.learning import STYLES, choose_style

PRETEND_RATES = {"short": 0.45, "warm": 0.70, "playful": 0.55}
RUNS, VOTES, STEP = 300, 300, 50


def main() -> None:
    rng = random.Random(7)
    best = max(PRETEND_RATES, key=PRETEND_RATES.get)
    picked_best = [0] * VOTES
    for _ in range(RUNS):
        votes = {s: (0, 0) for s in STYLES}
        for i in range(VOTES):
            style = choose_style(votes, rng)
            yes, no = votes[style]
            liked = rng.random() < PRETEND_RATES[style]
            votes[style] = (yes + liked, no + (not liked))
            picked_best[i] += style == best
    print(f"Simulated voters. How often the bandit picks the best style ({best}):")
    for start in range(0, VOTES, STEP):
        share = sum(picked_best[start:start + STEP]) / (STEP * RUNS)
        print(f"  votes {start + 1:3}-{start + STEP:3}  {share:4.0%}  {'#' * round(share * 40)}")


if __name__ == "__main__":
    main()
