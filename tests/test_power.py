import numpy as np
import pytest

from power import sign_flip_p


@pytest.mark.parametrize("differences, expected", [
    ([0, 0, 0], 1.0),
    ([1, 1, 1, 1, 1], 2 / 32),
    ([1, 1, 1, 1, 1, 1], 2 / 64),
    ([2, 1], 2 / 4),
    ([2, -1], 1.0),
])
def test_sign_flip_matches_counting_by_hand(differences, expected) -> None:
    assert sign_flip_p(np.array(differences)) == pytest.approx(expected)
