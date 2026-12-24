"""The sealed requests can be read only while the frozen files are unchanged."""

import json
import shutil

import pytest

import freeze


@pytest.fixture(autouse=True)
def benchmark(monkeypatch):
    monkeypatch.setattr(freeze, "benchmark_commit", lambda: "abc")


def copy_project(tmp_path):
    for name in freeze.current():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(freeze.ROOT / name, target)
    return tmp_path


def test_refuses_without_a_freeze(tmp_path) -> None:
    with pytest.raises(SystemExit, match="not frozen"):
        freeze.confirm_frozen(copy_project(tmp_path))


def test_accepts_same_files_and_names_a_changed_one(tmp_path, monkeypatch) -> None:
    root = copy_project(tmp_path)
    (root / "results" / "freeze.json").write_text(json.dumps({"tau2_bench": "abc", "files": freeze.current(root)}), encoding="utf-8")
    freeze.confirm_frozen(root)
    rules = root / "src" / "checks" / "recalculate.py"
    rules.write_text(rules.read_text(encoding="utf-8") + "\n# changed", encoding="utf-8")
    with pytest.raises(SystemExit, match="recalculate.py"):
        freeze.confirm_frozen(root)
    monkeypatch.setattr(freeze, "benchmark_commit", lambda: "abc changed")
    with pytest.raises(SystemExit, match="benchmark copy"):
        freeze.confirm_frozen(root)
