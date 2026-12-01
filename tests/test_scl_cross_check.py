"""Run the OQ scenarios against the SCL source via sim/scl_interp.py (not a TIA Portal compile)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sim"))
import oq_scenarios  # noqa: E402
import scl_cross_check as x  # noqa: E402


def test_scl_defaults_match_python():
    assert x.check_defaults() == []


@pytest.mark.parametrize("scenario", oq_scenarios.ALL, ids=lambda f: f.__name__)
def test_oq_on_scl(scenario, monkeypatch):
    monkeypatch.setattr(oq_scenarios, "Controller", x.SclController)
    monkeypatch.setattr(oq_scenarios, "Plant", x.SclPlant)
    oq_id, desc, expected, actual, passed = scenario()
    assert passed, f"{oq_id} {desc}\n expected: {expected}\n actual:   {actual}"


def test_nominal_trace_matches_python():
    tr = x.compare_nominal_trace()
    assert tr["state_mismatch_scans"] == 0
    assert tr["max_temp_diff"] < 0.05 and tr["max_level_diff"] < 0.05


def test_full_batch_through_ob30():
    ob = x.run_ob30_batch()
    assert ob["batches"] == 1 and ob["alarm_word"] == 0
    assert ob["heater_viol"] == 0 and ob["agit_viol"] == 0
    assert 29.5 <= ob["hold_s"] <= 30.5 and 58.0 <= ob["peak_temp"] <= 64.0
