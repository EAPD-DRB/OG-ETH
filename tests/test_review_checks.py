"""
Checks of the calibration helpers: the demographic data window, the owners'
return reported by the tuning dashboard, and the warm start's GDP.
"""

from types import SimpleNamespace

import numpy as np
import pytest

from ogeth import calibrate, targets, warm_start


def test_demographic_window_too_long_for_short_time_path():
    """
    A time path too short for the UN data window raises an error that
    names the latest usable final year.
    """
    p = SimpleNamespace(E=20, S=80, T=100, start_year=2025)
    with pytest.raises(ValueError, match="final_data_year <= 2072"):
        calibrate.demographic_params(p)


def test_owners_return_from_solved_portfolio():
    """
    The dashboard's owners' return is the capital return in the solved
    portfolio, r_p = (r_gov D + r_K K) / (D + K).
    """
    r_K, r_gov, K, D = 0.07, 0.03, 4.0, 1.0
    r_p = (r_gov * D + r_K * K) / (D + K)
    assert np.isclose(targets.owners_return(r_p, r_gov, K, D), r_K)


def test_warm_start_passes_solved_gdp_under_balanced_budget(monkeypatch):
    """
    Under a balanced budget the warm start hands the root finder's GDP to
    the steady-state solver, not the transfer rule's.
    """
    M = 1
    sol = SimpleNamespace(
        success=True,
        x=np.array([0.05, 0.04, 1.0, 1.0, 2.0, 0.1, 0.3, 1.5]),
    )
    seen = {}
    monkeypatch.setattr(warm_start.opt, "root", lambda *a, **k: sol)
    monkeypatch.setattr(warm_start.SS, "scatter_params", lambda p, c: None)
    monkeypatch.setattr(
        warm_start.SS,
        "SS_solver",
        lambda *a: seen.setdefault("Y", a[6]),
    )
    p = SimpleNamespace(
        baseline=True,
        budget_balance=True,
        M=M,
        alpha_T=np.array([0.5]),
        SS_root_method="hybr",
        mindist_SS=1e-9,
    )
    prev = {
        "BQ": [0.1],
        "r_p": 0.05,
        "r": 0.04,
        "w": 1.0,
        "p_m": [1.0],
        "Y": 2.0,
        "TR": 0.3,
        "factor": 1.5,
        "b_sp1": None,
        "n": None,
    }
    warm_start.solve_ss_from(p, prev)
    assert seen["Y"] == 2.0
