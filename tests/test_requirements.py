"""requirements.txt is for every system. It must keep the versions of the locked file."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pins(name: str) -> list[str]:
    lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
    return [line.split(";")[0].strip() for line in lines if line and not line.startswith("#")]


def test_same_versions_as_the_locked_file():
    assert pins("requirements.txt") == pins("requirements.lock.txt")
