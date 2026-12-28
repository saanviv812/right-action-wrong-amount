"""How long the check takes for one payment.

Usage: python src/measure_check.py
Runs both versions of the check on every payment in the saved open chats and writes results/check_speed.json.
The bank's records are already in memory, so reading them from a real database is not included.
"""

import json
import platform
import statistics
import time
from pathlib import Path

from bank_state import load_open_tasks, starting_tables
from checks.recalculate import check_amount
from v2.amounts import ID_FIELD, check_payment

ROOT = Path(__file__).resolve().parent.parent
ROUNDS = 5


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def speed(check, payments: list) -> dict:
    times = []
    for _ in range(ROUNDS):
        for payment in payments:
            start = time.perf_counter()
            check(*payment)
            times.append((time.perf_counter() - start) * 1000)
    return {"average_ms": round(statistics.mean(times), 3), "median_ms": round(statistics.median(times), 3),
            "p95_ms": round(percentile(times, 0.95), 3)}


def main() -> None:
    bank = {t["id"]: starting_tables(t) for t in load_open_tasks()}
    payments = [(call["tool"], call["args"], bank[chat["task"]])
                for file in sorted((ROOT / "data" / "replay" / "open").glob("*.json"))
                for chat in json.loads(file.read_text(encoding="utf-8"))
                for call in chat["calls"] if call["tool"] in ID_FIELD]
    report = {"payments": len(payments), "rounds": ROUNDS,
              "version_1": speed(check_amount, payments), "version_2": speed(check_payment, payments),
              "model_calls": 0, "machine": f"{platform.system()} laptop, Python {platform.python_version()}"}
    (ROOT / "results" / "check_speed.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
