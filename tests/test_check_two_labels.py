from check_two_labels import accuracy, choose, sheet


def test_choice_takes_raised_chats_and_failed_quiet_ones():
    chats = [{"run": "r", "task": f"t{n}", "try": 0, "solved": n % 2 == 0} for n in range(200)]
    raised = {("r", f"t{n}", 0) for n in range(10)}
    chosen = choose(chats, raised)
    assert sum(c["raised"] for c in chosen) == 10 and len(chosen) == 50
    assert not any(c["solved"] for c in chosen if not c["raised"])
    assert chosen == choose(chats, raised)


def test_sheet_does_not_tell_whether_the_chat_was_raised():
    text = sheet("c01", [["said", "Your card is closed."], ["did", "get_user"]])
    assert "raised" not in text and "Your card is closed." in text and "get_user" in text


def test_accuracy_uses_the_third_pass_only_for_ties():
    key = {n: {"raised": n in ("c1", "c2")} for n in ("c1", "c2", "c3", "c4")}
    a = {"c1": "yes", "c2": "yes", "c3": "no", "c4": "no"}
    b = {**a, "c2": "no"}
    found = accuracy(key, a, b, {"c2": "no"})
    assert (found["passes_agreed"], found["raised_and_right"], found["quiet_but_unfinished"]) == (3, 1, 0)
