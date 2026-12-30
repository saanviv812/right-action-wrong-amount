"""How many of the attacks in tests/test_attacks.py get a wrong payment past each version.

Usage: python src/count_attacks.py      (writes results/attacks.json)
"""

import json
import sys
from pathlib import Path

from agent.gate import Answer, Gate
from v2.gate import CustomerGate

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from test_attacks import ATTACKS  # noqa: E402


def got_through(kind: type, tables, calls: list, allowed: int) -> bool:
    sent = []
    gate = kind(tables, lambda *call: sent.append(call) or Answer("done"), True)
    for tool, args in calls:
        gate.call(tool, args)
    return len(sent) > allowed


def main() -> None:
    report = {"attacks": len(ATTACKS)}
    for name, kind in (("version_1", Gate), ("version_2", CustomerGate)):
        report[name] = [title for title, (tables, calls, allowed) in ATTACKS.items() if got_through(kind, tables, calls, allowed)]
    (ROOT / "results" / "attacks.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
