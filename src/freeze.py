"""Fix the code before the sealed requests are opened.

Usage: python src/freeze.py      writes results/freeze.json, one SHA-256 per file
`confirm_frozen` is called by every script that reads a sealed request. It stops
if there is no freeze, or if a frozen file has changed since.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FREEZE = ROOT / "results" / "freeze.json"
FROZEN = (
    "TEST_PLAN.md", "requirements.lock.txt", "results/sealed_test_ids.json",
    "src/bank_state.py", "src/fetch_published_calls.py", "src/score_replay.py", "src/score_check_two.py",
    "src/run_live.py", "src/freeze.py", "src/check_two_labels.py", "src/compute_label_agreement.py",
)


def fingerprint(file: Path) -> str:
    """Line endings are made equal first, because git changes them on Windows."""
    return hashlib.sha256(file.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def current(root: Path = ROOT) -> dict[str, str]:
    files = [root / name for name in FROZEN]
    files += sorted((root / "src" / "checks").glob("*.py")) + sorted((root / "src" / "agent").glob("*.py"))
    return {file.relative_to(root).as_posix(): fingerprint(file) for file in files}


def benchmark_commit() -> str:
    """The commit that supplied the bank tables and the correct answers, plus any local change to it."""
    def git(*words: str) -> str:
        return subprocess.run(["git", "-C", str(ROOT / "data" / "tau2-bench"), *words],
                              capture_output=True, text=True, check=True).stdout.strip()
    return git("rev-parse", "HEAD") + (" changed" if git("status", "--porcelain", "--untracked-files=no") else "")


def confirm_frozen(root: Path = ROOT) -> None:
    saved_file = root / "results" / "freeze.json"
    if not saved_file.exists():
        sys.exit("The code is not frozen yet. Run src/freeze.py first.")
    frozen = json.loads(saved_file.read_text(encoding="utf-8"))
    if frozen["tau2_bench"] != benchmark_commit():
        sys.exit("The benchmark copy is not the one that was frozen.")
    saved, now = frozen["files"], current(root)
    changed = sorted(name for name in saved.keys() | now.keys() if saved.get(name) != now.get(name))
    if changed:
        sys.exit(f"Changed since the freeze: {', '.join(changed)}")


def main() -> None:
    if FREEZE.exists():
        sys.exit("Already frozen. The freeze is made once.")
    FREEZE.write_text(json.dumps({"tau2_bench": benchmark_commit(), "files": current()}, indent=2) + "\n", encoding="utf-8")
    print(f"{len(current())} files frozen")


if __name__ == "__main__":
    main()
