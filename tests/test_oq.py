import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sim"))
import oq_scenarios  # noqa: E402


@pytest.mark.parametrize("scenario", oq_scenarios.ALL, ids=lambda f: f.__name__)
def test_oq(scenario):
    oq_id, desc, expected, actual, passed = scenario()
    assert passed, f"{oq_id} {desc}\n expected: {expected}\n actual:   {actual}"
