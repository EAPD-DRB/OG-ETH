"""
Tests of the multi-industry overlay (input_output.py).
"""

import json
from importlib.resources import files

import numpy as np
import pytest
from ogcore import firm
from ogcore.parameters import Specifications

from ogeth import input_output as io
from ogeth.calibrate import MULTI_INDUSTRY_KEYS


def _json(name):
    return json.loads(files("ogeth").joinpath(name).read_text())


@pytest.fixture(scope="module")
def built():
    return io.build(write=False)


@pytest.fixture(scope="module")
def specs():
    p = Specifications()
    for name in (
        "ogeth_default_parameters.json",
        "ogeth_multi_industry_parameters.json",
    ):
        p.update_specifications(_json(name))
    return p


def test_overlay_reproduces(built):
    """The packaged overlay is what the builder writes."""
    packaged = _json("ogeth_multi_industry_parameters.json")
    assert sorted(built) == sorted(packaged)
    for k in built:
        np.testing.assert_allclose(
            np.asarray(built[k], float),
            np.asarray(packaged[k], float),
            rtol=1e-12,
            atol=0,
            err_msg=k,
        )


def test_mappings_partition():
    """Every mapping covers each SAM code once; construction is last."""
    s = io.read_sam()
    a, c, _, _ = io.accounts(s)
    io.check_mappings(a, c)
    assert list(io.INDUSTRIES)[-1] == "Construction"


def test_overlay_holds_only_multi_industry_values(built):
    """Preferences, fiscal anchors and open-economy values stay in the
    base; the overlay holds the industry values and the tax dials tuned in
    the multi-industry model, exactly the keys Calibration leaves to it."""
    assert set(built) == set(MULTI_INDUSTRY_KEYS)


def test_goods_units(built):
    """The consumption-good rows of io_matrix sum to 1/k, with k the
    composite price's units constant, so chi_n and chi_b need no
    conversion; the rows for government consumption, infrastructure and
    private capital sum to one (their composites are priced from the
    industry prices)."""
    al = np.asarray(built["alpha_c"])
    k = np.prod(al ** (-al))
    io = np.asarray(built["io_matrix"])
    n_goods = built["I"]
    np.testing.assert_allclose(io[:n_goods].sum(axis=1), 1 / k, atol=1e-12)
    np.testing.assert_allclose(io[n_goods:].sum(axis=1), 1, atol=1e-12)
    np.testing.assert_allclose(sum(built["export_shares"]), 1, atol=1e-12)
    np.testing.assert_allclose(al.sum(), 1, atol=1e-12)


def test_floor_cost(built):
    """The floor (on food) costs what the single model's floor costs at
    base-year prices, taxes included (at the consumption tax level tuned in
    the multi-industry model)."""
    base = _json("ogeth_default_parameters.json")
    al = np.asarray(built["alpha_c"])
    k = np.prod(al ** (-al))
    tau_food = built["tau_c"][-1][0]
    multi = (1 + tau_food) * built["c_min"][0] / k  # goods priced 1/k
    scale = io.MULTI_DIALS["tau_c_scale"]
    single = (1 + scale * base["tau_c"][-1][0]) * base["c_min"][0]
    assert multi == pytest.approx(single, rel=1e-5)


def test_consumption_tax_mean(built):
    """Consumption-tax rates by good average the single model's rate times
    the level tuned in the multi-industry model."""
    base = _json("ogeth_default_parameters.json")
    s = io.rebalance(
        io.read_sam(), io.national_accounts(), io.electricity_targets()
    )
    a, c, h, _ = io.accounts(s)
    _, _, pretax = io.budget_and_taxes(s, a, c, h)
    w = pretax.values / pretax.sum()
    for row, single in zip(built["tau_c"], np.asarray(base["tau_c"])[:, 0]):
        assert np.dot(w, row) == pytest.approx(
            single * io.MULTI_DIALS["tau_c_scale"], abs=1e-5
        )


def test_equal_prices_at_single_solution(specs):
    """Z is in the single model's units with the public stock included: at
    the single model's capital, labour and public stock, shared across
    industries as the builder shares them, OG-Core's own production
    function gives each industry its intended output times its base-year
    scale, and industry prices times that scale, and returns, are then
    equal (checks the K_g term and the level, which a normalisation by the
    last industry would lose)."""
    base = _json("ogeth_default_parameters.json")
    S = io.SS_SINGLE
    g, gg = np.asarray(specs.gamma), np.asarray(specs.gamma_g)
    s = io.rebalance(
        io.read_sam(), io.national_accounts(), io.electricity_targets()
    )
    a, _, _, f = io.accounts(s)
    _, va = io.capital_shares(
        s,
        a,
        f,
        base["gamma"][0] + base["gamma_g"][0],
        base["gamma_g"][0] + io.GAMMA_FLOOR / io.GAMMA_LEVEL_SCALE,
    )
    v = (va / va.sum()).values
    K = S["K"] * g * v / (g * v).sum()
    lab = (1 - g - gg) * v
    L = S["L"] * lab / lab.sum()
    Y = np.array(
        [
            firm.get_Y(K[m], S["K_g"], L[m], specs, "SS", m)
            for m in range(specs.M)
        ]
    )
    scale = io._relative(io.BASE_YEAR_Z_SCALE, v)
    np.testing.assert_allclose(Y / (S["Y"] * v * scale), 1, rtol=1e-3)
    p_m = firm.get_pm(1.0, Y, L, specs, "SS")
    np.testing.assert_allclose(p_m * scale / (p_m * scale)[-1], 1, rtol=1e-3)
    r = np.array(
        [firm.get_r(Y[m], K[m], p_m, specs, "SS", m) for m in range(specs.M)]
    )
    np.testing.assert_allclose(r, r[-1], atol=1e-4)


def test_parameters_load(specs):
    """The packaged parameters and the overlay load together (the setup of
    examples/run_og_eth_multi_industry.py)."""
    assert not specs.errors
    assert specs.io_matrix.shape == (specs.I, specs.M)
    assert np.all(np.asarray(specs.Z) <= 5)
