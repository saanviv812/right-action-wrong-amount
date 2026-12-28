"""The files for the page's "Try it yourself" part are up to date with the Python check."""

import json

from build_try_data import SITE, examples, rules


def test_the_page_has_the_same_rules_and_answers():
    assert json.loads((SITE / "src" / "rules.json").read_text(encoding="utf-8")) == rules()
    assert json.loads((SITE / "tests" / "answers.json").read_text(encoding="utf-8")) == json.loads(json.dumps(examples()))
