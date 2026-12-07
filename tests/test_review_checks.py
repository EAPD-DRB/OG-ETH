"""
Checks of the calibration helpers: the owners' return reported by the tuning
dashboard, the dashboard's valuation of goods, and the warm start's GDP and
extra unknowns.
"""

from types import SimpleNamespace

import numpy as np

from ogeth import targets, warm_start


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
    monkeypatch.setattr(warm_start.SS, "extra_unknowns", lambda p: [])
    monkeypatch.setattr(
        warm_start.SS,
        "SS_solver",
        lambda *a, **k: seen.setdefault("Y", a[6]),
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


def test_warm_start_carries_the_extra_unknowns(monkeypatch):
    """
    With government goods, capital goods or trade from several industries
    the steady state has extra unknowns (G, K_f, X): the warm start guesses
    them from the previous solution and hands the solved values to the
    steady-state solver.
    """
    sol = SimpleNamespace(
        success=True,
        x=np.array([0.05, 0.04, 1.0, 1.0, 2.0, 0.1, 0.3, 1.5, 0.2, 0.6]),
    )
    seen = {}

    def root(fun, guesses, **k):
        seen["guesses"] = list(guesses)
        return sol

    monkeypatch.setattr(warm_start.opt, "root", root)
    monkeypatch.setattr(warm_start.SS, "scatter_params", lambda p, c: None)
    monkeypatch.setattr(warm_start.SS, "extra_unknowns", lambda p: ["G", "X"])
    monkeypatch.setattr(
        warm_start.SS, "SS_solver", lambda *a, **k: seen.update(k)
    )
    p = SimpleNamespace(
        baseline=True,
        budget_balance=False,
        M=1,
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
        "G": 0.25,
        "X": 0.5,
        "b_sp1": None,
        "n": None,
    }
    warm_start.solve_ss_from(p, prev)
    assert seen["guesses"][-2:] == [0.25, 0.5]
    assert seen["G"] == 0.2 and seen["X"] == 0.6


def test_moments_value_goods_at_their_prices():
    """With several goods, consumption, government consumption and
    infrastructure enter the dashboard at their prices, so the expenditure
    shares add up to GDP (summing quantities overstated consumption)."""
    keys = (
        "iit_revenue business_tax_revenue wealth_tax_revenue "
        "payroll_tax_revenue agg_pension_outlays total_tax_revenue D D_ext "
        "D_f K_g TR K K_f B RM r r_p r_gov factor debt_service_ext"
    ).split()
    ss = {k: 0.0 for k in keys}
    ss.update(
        Y=10.0,
        cons_tax_revenue=0.0,
        C_i=np.array([4.0, 2.0]),
        p_i=np.array([0.5, 2.0]),
        G=1.0,
        p_g=1.5,
        I_g=1.0,
        p_Ig=0.5,
        I=2.0,
        K=1.0,
    )
    m = targets.ss_moments(ss)
    # consumption 4 x 0.5 + 2 x 2 = 6; G 1.5; I_g 0.5; I 2; NX 0
    assert np.isclose(m["C/Y purch."], 0.6)
    assert np.isclose(m["NX/Y"], 0.0)
    tpi = {k: np.atleast_1d(v)[None, ...] for k, v in ss.items()}
    m0 = targets.tpi_moments(tpi, 0)
    assert np.isclose(m0["C/Y purch."], 0.6)
    assert np.isclose(m0["(I+I_g)/Y"], 0.25)
