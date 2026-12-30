from four_tries import count


def test_right_once_and_right_every_time():
    groups = [[True] * 4, [False] * 4, [True, False, True, True], [False, True, False, False]]
    assert count(groups) == {"groups": 4, "right_on_the_first_try": 2, "right_at_least_once": 3, "right_every_time": 1}
