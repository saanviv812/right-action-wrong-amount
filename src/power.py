"""How large must a gain be before the live test is likely to notice it?

Usage: python src/power.py      writes results/power.json
It plays the planned test many times on 20 made-up requests drawn from the
published pass rates of Qwen 3.8 Max, with a gain that is known, and counts how
often the exact two-sided sign-flip test gives p of 5% or less.
"""

import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
REQUESTS, ROUNDS, SEED = 20, 4000, 42
GAINS = (0.10, 0.20, 0.30, 0.40, 0.50)


def sign_flip_p(differences: np.ndarray) -> float:
    """Exact p for whole-number differences: every plus or minus pattern is counted."""
    sizes = np.abs(differences[differences != 0]).astype(int)
    ways = np.ones(1)
    for size in sizes:
        step = np.zeros(2 * size + 1)
        step[[0, -1]] = 0.5
        ways = np.convolve(ways, step)
    reached = np.abs(np.arange(len(ways)) - sizes.sum())
    return float(ways[reached >= abs(differences.sum())].sum())


def published_rates() -> np.ndarray:
    with (ROOT / "reference" / "published_scores.csv").open(encoding="utf-8") as file:
        rows = [r for r in csv.DictReader(file) if int(r["expected_actions"]) >= 4]
    return np.array([np.mean([int(r[f"Qwen 3.8 Max try {n}"]) for n in range(1, 5)]) for r in rows])


def power(rates: np.ndarray, gain: float, tries: int, dice: np.random.Generator) -> float:
    """The gain is spread over the tries that fail, so no rate goes above 100%."""
    better = rates + (1 - rates) * gain / (1 - rates.mean())
    found = 0
    for _ in range(ROUNDS):
        drawn = dice.choice(len(rates), REQUESTS, replace=False)
        difference = dice.binomial(tries, better[drawn].clip(0, 1)) - dice.binomial(tries, rates[drawn])
        found += sign_flip_p(difference) <= 0.05
    return found / ROUNDS


def main() -> None:
    rates, dice = published_rates(), np.random.default_rng(SEED)
    table = {f"tries {tries}": {f"{gain:.0%}": round(power(rates, gain, tries, dice), 3) for gain in GAINS}
             for tries in (1, 2)}
    report = {"requests": REQUESTS, "rounds": ROUNDS, "seed": SEED, "chance_of_noticing_the_gain": table}
    (ROOT / "results" / "power.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
