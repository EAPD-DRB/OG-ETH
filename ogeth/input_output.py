"""
The multi-industry overlay (ogeth_multi_industry_parameters.json): 7
industries and 7 consumption goods from the IFPRI 2022 SAM for Ethiopia,
brought to the rebased FY2024/25 national accounts, with the single-industry
model's level for everything economy-wide.

    python -m ogeth.input_output          # rewrites the packaged overlay

Steps (docs: calibration/multi_industry.md):

1. read the SAM, whose production structure is the 2010/11 benchmark;
2. set the electricity cells from utility revenue and the UN energy balance;
3. rebalance the SAM to the rebased FY2024/25 accounts (cross-entropy);
4. trace household demand for each good to value added by industry through
   the domestic Leontief inverse (io_matrix), with budget shares, taxes by
   good and the subsistence floor;
5. capital shares by industry on the single model's boundary, productivity
   Z that makes every industry's price one in the first year, and the goods
   units that keep the single model's preferences;
6. government consumption, infrastructure and capital goods by industry,
   import shares of final demand, the export mix (exports by item from the
   National Bank of Ethiopia) and the contracted electricity exports.
"""

import csv
import json
import os

import numpy as np
import pandas as pd

from ogeth.constants import CONS_DICT, PROD_DICT
from ogeth.macro_params import REBASED_GDP_USD_BN

__all__ = [
    "build",
    "rebalance",
    "electricity_targets",
    "capital_shares",
    "io_rows",
    "final_demand_and_trade",
    "national_accounts",
    "INDUSTRIES",
    "GOODS",
]

CUR_DIR = os.path.dirname(os.path.realpath(__file__))
DATA = os.path.join(CUR_DIR, "data")
SAM_PATH = os.path.join(DATA, "IFPRI_SAM_ETH_2022_SAM.csv")
BASE_JSON = os.path.join(CUR_DIR, "ogeth_default_parameters.json")
OVERLAY_JSON = os.path.join(CUR_DIR, "ogeth_multi_industry_parameters.json")

# ---------------------------------------------------------------- mappings
CROPS = [
    "amaiz",
    "arice",
    "aocer",
    "apuls",
    "aoils",
    "aroot",
    "avege",
    "asugr",
    "atoba",
    "acott",
    "afrui",
    "acoff",
    "aocrp",
]
LIVESTOCK = ["acatt", "apoul", "aoliv"]
MANU = [
    "afood",
    "abeve",
    "atext",
    "awood",
    "achem",
    "anmet",
    "ametl",
    "amach",
    "aoman",
]
# the rebased accounts' activity groups (MoNS 2026, Table 5)
NA_GROUPS = {
    "Crop": CROPS,
    "Animal production": LIVESTOCK,
    "Forestry and fishing": ["afore", "afish"],
    "Mining": ["amine"],
    "Manufacturing": MANU,
    "Electricity and water": ["aelec", "awatr"],
    "Construction": ["acons"],
    "Trade": ["atrad"],
    "Transport and storage": ["atran"],
    "Accommodation and food": ["ahotl"],
    "Telecom and information": ["acomm"],
    "Finance and insurance": ["afsrv"],
    "Real estate and business services": ["areal", "absrv"],
    "Public administration": ["apadm"],
    "Education": ["aeduc"],
    "Health": ["aheal"],
    "Other services": ["aosrv"],
}
# Model industries (OG-Core order, construction last; with capital goods
# from several industries, prices are measured so that a unit of capital
# costs one) and goods. Fuels are
# household forestry purchases (fuelwood, charcoal) plus PETROLEUM_SHARE of
# chemicals-and-petroleum purchases (kerosene, LPG, petrol; an assumption,
# range 0 to 0.5). The literal maps live in constants.py, where ogclews-link
# reads them.
INDUSTRIES = PROD_DICT
LAST_INDUSTRY = "Construction"
GOODS = CONS_DICT
PETROLEUM_SHARE = 0.25
# ILOSTAT ISIC Rev. 4 section of each SAM activity
ACT_SECTION = {
    **{x: "A" for x in INDUSTRIES["Agriculture"]},
    "amine": "B",
    **{x: "C" for x in MANU},
    "aelec": "D",
    "awatr": "E",
    "acons": "F",
    "atrad": "G",
    "atran": "H",
    "ahotl": "I",
    "acomm": "J",
    "afsrv": "K",
    "areal": "L",
    "absrv": ("M", "N"),  # business services span ISIC M and N
    "apadm": "O",
    "aeduc": "P",
    "aheal": "Q",
    "aosrv": "S",
}

# ---------------------------------------------------------------- settings
# Capital shares (inputs: rung 2 of the multi-industry skill's ladder):
# the self-employment addition to labour is capped at KAPPA of an activity's
# capital income; public administration, education and health take a 0.15
# capital share (before the level scale below); after it, no industry's
# private share is below GAMMA_FLOOR.
KAPPA = 0.9
GOV_SERVICE_CAPITAL = {"apadm": 0.15, "aeduc": 0.15, "aheal": 0.15}
GAMMA_FLOOR = 0.03
# The level of every industry's private capital share. capital_shares sets
# them so that their average at the table's value-added mix equals the single
# model's gamma (with gamma_g), the economy-wide share the data give. The
# scale stays one: where the model's own industry mix differs from the
# table's (construction is smaller because investment is below the rebased
# accounts; docs, Limits), that is a gap in investment, not a reason to
# change every industry's capital share.
GAMMA_LEVEL_SCALE = 1.0
# The multi-industry model's solved first year (official baseline run): GDP
# and industry prices, to set the contracted electricity exports at their
# share of base-year GDP in the model's units. Stale after any change here or
# in the single model: update from the baseline run's first year (TPI_vars Y
# and p_m at t = 0) and check the share.
MULTI_YEAR0_Y = 1.661635
MULTI_YEAR0_P_M = [
    1.0036,
    1.006939,
    1.006756,
    1.001403,
    1.003391,
    1.000907,
    0.995597,
]
# Productivity is first set at the single model's solved capital, labour
# and public stock, where it gives every industry the same price. The table
# describes the first year (FY2024/25), whose factor prices differ from the
# long run's (a higher return, a lower wage), so prices then differ by
# capital intensity. BASE_YEAR_Z_SCALE rescales each industry's Z by the
# multi-industry baseline's first-year price, repeated until every price is
# one in the first year: the table's value shares are then the model's
# quantity coefficients in the year they describe. Only relative
# productivity moves: the builder divides the scales by their geometric
# mean weighted by value added, so the economy's productivity level (the
# single model's Z) is unchanged; a level change would move the wage
# against the world return. Found by solving the baseline
# (examples/run_og_eth_multi_industry.py) and multiplying by the first-year
# p_m (TPI_vars p_m at t = 0) to the power 0.625, round by round: the
# prices respond 1.6 times the rescale (the wage moves with them), so a full
# step overshoots.
# Stale after any change here or in the single model.
BASE_YEAR_Z_SCALE = [
    0.906237,
    0.940985,
    1.089396,
    1.126118,
    0.90791,
    0.960735,
    1.06153,
]
# Dials tuned in the multi-industry model to the data targets the single
# model uses (ogeth/targets.py), since the industry structure moves the
# moments they set: the business tax adjustment and the consumption tax
# level, as scales on the single model's values, to their FY2024/25
# collections. Found by solving the baseline
# (examples/run_og_eth_multi_industry.py). zeta_K stays the single model's:
# tuned to the first-year foreign-owned share it would enlarge the outflow
# of foreign capital that follows (calibration/multi_industry.md, Limits).
MULTI_DIALS = {"cit_scale": 1.059, "tau_c_scale": 0.98}
# Value added share of the electricity industry's output (an assumption,
# range 0.4 to 0.8, for a hydro-based utility).
ELEC_VA_SHARE = 0.60
# The single model's solved steady state (the packaged JSON, solved by
# examples/run_og_eth.py): the units of K, L and Y, and the public stock, for
# Z; consumption C_i for the floor's share of spending.
SS_SINGLE = {
    "Y": 1.68092,
    "K": 3.79126,
    "L": 1.60729,
    "K_g": 0.425939,
    "C_i": 1.32154,
}

# ---------------------------------------------------------------- evidence
# Electricity utility results (news reports of company results; docs list
# the articles), FY2024/25 unless stated.
EEU_SALES = (43.9 + 45.4) / 2  # bn birr, EEU energy sales (two reports)
EEP_GENERATION = 29480.0  # GWh
EEP_EXPORT_SHARE = 0.07  # of generation, cross-border
EEP_USD_REVENUE = 338.7  # USD m: cross-border plus USD-paying data miners
EEU_SHARE_OF_DOMESTIC = 0.60  # EEU's share of energy consumed in Ethiopia
BIRR_PER_USD = 119.3  # NBE average FY2024/25
EXPORT_PRICE_USC = 6.5  # cross-border tariff, US cents/kWh (assumption)
MINER_PRICE_USC = 3.14  # data-mining tariff, US cents/kWh (assumption)
# Exports of goods and services by item, FY2024/25, USD m (National Bank of
# Ethiopia, Annual Report 2024/25: merchandise, Table 5.3; non-factor
# services, Table 5.7), with the table's goods each is sold as. An item that
# covers several goods is split in proportion to the goods' totals in the
# table: fruits and vegetables; live animals (cattle and other livestock);
# government services, which are purchases by embassies and international
# organisations (Table 5.7, note 2), as real estate, business services and
# hotels; other services, which are communication, insurance, financial and
# business services (note 3; construction services are left out, as the
# table's construction is almost all domestic building). Travel is visitors'
# spending, taken as hotels and restaurants. "Others" (merchandise) is spread
# over the goods no item names, in the table's export proportions.
# Electricity is set from the utility's figures (electricity_targets; NBE:
# 336.4).
NBE_EXPORTS = {
    "Coffee": (2665.1, "ccoff"),
    "Oilseeds": (332.7, "coils"),
    "Leather and leather products": (17.4, "ctext"),
    "Pulses": (273.7, "cpuls"),
    "Meat and meat products": (109.7, "cfood"),
    "Fruits and vegetables": (75.2, ("cvege", "cfrui")),
    "Textiles and textile products": (118.8, "ctext"),
    "Live animals": (112.9, ("ccatt", "coliv")),
    "Chat": (121.5, "cocrp"),
    "Gold": (3480.9, "cmine"),
    "Flowers": (489.7, "cocrp"),
    "Electricity": (336.4, "celec"),
    "Others": (213.1, None),
    "Transport": (6533.9, "ctran"),
    "Travel": (420.6, "chotl"),
    "Government services": (371.2, ("creal", "cbsrv", "chotl")),
    "Other services": (886.3, ("ccomm", "cfsrv", "cbsrv")),
}
# Exports of goods and services over rebased GDP of USD 201.42 bn.
EXPORTS_SHARE = (
    sum(v for v, _ in NBE_EXPORTS.values()) / 1e3 / REBASED_GDP_USD_BN
)


# ---------------------------------------------------------------- data
def national_accounts():
    """Rebased FY2024/25 accounts: GVA by activity group and the
    expenditure side, billions of birr."""
    gva = pd.read_csv(
        os.path.join(DATA, "mons_rebased_gva_by_activity_fy2024_25.csv"),
        comment="#",
        index_col="activity",
    )["fy2024_25_rebased"].to_dict()
    e = pd.read_csv(
        os.path.join(DATA, "mons_rebased_gdp_fy2024_25.csv"), comment="#"
    ).set_index("item")["fy2024_25_rebased"]
    na = {
        "gva": gva,
        "GVA": float(e["GVA at basic prices"]),
        "PFCE": float(e["Private final consumption expenditure"]),
        "GFCE": float(e["Government final consumption expenditure"]),
        "GCF": float(e["Gross capital formation"]),
        "NX": float(e["Resource balance"]),
    }
    na["GDP"] = na["PFCE"] + na["GFCE"] + na["GCF"] + na["NX"]
    # product taxes from the expenditure side, so the targets agree exactly
    na["product_taxes"] = na["GDP"] - na["GVA"]
    na["exports"] = EXPORTS_SHARE * na["GDP"]
    assert abs(sum(gva.values()) - na["GVA"]) < 0.1
    return na


def read_sam(path=SAM_PATH):
    """The SAM with total rows and columns dropped; rows equal columns."""
    raw = pd.read_csv(path, index_col=1, thousands=",").dropna(how="all")
    s = raw.drop(columns=raw.columns[0])
    s = s.apply(pd.to_numeric, errors="coerce").fillna(0.0)
    s = s.drop(index="total", errors="ignore").drop(
        columns="total", errors="ignore"
    )
    s = s.loc[[i for i in s.index if isinstance(i, str) and i.strip()]]
    assert list(s.index) == list(s.columns), "SAM rows and columns differ"
    return s


def accounts(s):
    """Activities, commodities, households and factors of the SAM."""
    a = [c for c in s.columns if c.startswith("a") and "c" + c[1:] in s]
    c = ["c" + x[1:] for x in a]
    h = [x for x in s.columns if x.startswith("hhd")]
    f = ["flab-n", "flab-p", "flab-s", "flnd", "fcap"]
    assert len(a) == 42 and len(h) == 10 and all(x in s.index for x in f)
    return a, c, h, f


def good_weights():
    """Share of each commodity's household purchases in each good."""
    w = {g: {c: 1.0 for c in cs} for g, cs in GOODS.items()}
    w["Fuels"]["cchem"] = PETROLEUM_SHARE
    w["Other non-durables"]["cchem"] = 1.0 - PETROLEUM_SHARE
    return w


def check_mappings(a, c):
    """Every mapping is a partition of the SAM's codes."""
    for name, groups in (("groups", NA_GROUPS), ("industries", INDUSTRIES)):
        flat = [x for v in groups.values() for x in v]
        assert len(flat) == len(set(flat)) and set(flat) == set(a), name
    w = good_weights()
    for x in c:
        assert abs(sum(w[g].get(x, 0.0) for g in w) - 1) < 1e-12, x
    assert list(INDUSTRIES)[-1] == LAST_INDUSTRY


def ilostat():
    """Employment by ISIC section and status, thousands, 2021."""
    t = {}
    with open(
        os.path.join(DATA, "ilostat_employment_by_status_activity_2021.csv")
    ) as fh:
        for r in csv.DictReader(x for x in fh if not x.startswith("#")):
            t.setdefault(r["section"], {})[r["status"]] = float(r["thousands"])
    return t


def electricity_targets():
    """Electricity sales by user, FY2024/25, billions of birr: domestic use
    from EEP's generation net of exports and of losses and own use (UN
    balance, 2023), split by user class (UN balance, 2023) at EEU's average
    revenue per kWh; data mining and cross-border sales from EEP's USD
    revenue."""
    u = {}
    with open(
        os.path.join(DATA, "unsd_electricity_balance_2022_2023.csv")
    ) as fh:
        for r in csv.DictReader(x for x in fh if not x.startswith("#")):
            u.setdefault(r["transaction"], {})[int(r["year"])] = float(
                r["gwh"]
            )
    exports_gwh = EEP_GENERATION * EEP_EXPORT_SHARE
    loss = (u["101"][2023] + u["0927"][2023]) / u["01"][2023]
    domestic = (EEP_GENERATION - exports_gwh) * (1 - loss)
    exports_usd = exports_gwh * EXPORT_PRICE_USC / 100
    miner_usd = EEP_USD_REVENUE - exports_usd
    miner_gwh = miner_usd / (MINER_PRICE_USC / 100)
    rest = domestic - miner_gwh
    c23 = {k: u[k][2023] for k in ("1231", "121", "1235", "122")}
    gwh = {k: rest * v / sum(c23.values()) for k, v in c23.items()}
    price = EEU_SALES * 1e3 / (domestic * EEU_SHARE_OF_DOMESTIC)
    t = {
        "households": gwh["1231"] * price / 1e3,
        "industry": gwh["121"] * price / 1e3,
        "commerce_public_transport": (gwh["1235"] + gwh["122"]) * price / 1e3,
        "data_mining": miner_usd * BIRR_PER_USD / 1e3,
        "exports": exports_usd * BIRR_PER_USD / 1e3,
    }
    t["total"] = sum(t.values())
    return t


# ---------------------------------------------------------------- rebalance
def _cross_entropy(s0, fixed, cons, max_iter=200, tol=1e-9):
    """min sum x ln(x / x0) over the prior's positive cells subject to every
    account balancing and the linear constraints ``cons`` (list of
    ({(row, col): coef}, rhs)); fixed cells and negative prior cells are
    constants. Newton's method on the dual (Robinson, Cattaneo and El-Said
    2001)."""
    idx = list(s0.index)
    allfixed = dict(fixed)
    vals = s0.values
    for i, ri in enumerate(idx):
        for j, cj in enumerate(idx):
            if vals[i, j] < 0:
                allfixed[(ri, cj)] = vals[i, j]
    cells = [
        (ri, cj)
        for i, ri in enumerate(idx)
        for j, cj in enumerate(idx)
        if vals[i, j] > 0 and (ri, cj) not in allfixed
    ]
    pos = {cell: n for n, cell in enumerate(cells)}
    x0 = np.array([s0.loc[i, j] for i, j in cells])
    rows, rhs = [], []
    for k in idx[:-1]:  # account balance; the last is redundant
        coef = {}
        for j in idx:
            coef[(k, j)] = coef.get((k, j), 0) + 1
            coef[(j, k)] = coef.get((j, k), 0) - 1
        rows.append(coef)
        rhs.append(0.0)
    for coef, b in cons:
        rows.append(coef)
        rhs.append(b)
    A = np.zeros((len(rows), len(cells)))
    b = np.array(rhs, float)
    for r, coef in enumerate(rows):
        for cell, v in coef.items():
            if cell in pos:
                A[r, pos[cell]] += v
            elif cell in allfixed:
                b[r] -= v * allfixed[cell]
    lam = np.zeros(len(rows))

    def dual(lm):
        return x0 @ np.exp(np.clip(A.T @ lm, -50, 50)) - b @ lm

    for _ in range(max_iter):
        x = x0 * np.exp(np.clip(A.T @ lam, -50, 50))
        g = A @ x - b
        if np.abs(g).max() < tol:
            break
        H = (A * x) @ A.T + 1e-12 * np.eye(len(rows))
        step = np.linalg.lstsq(H, -g, rcond=None)[0]
        t, f0 = 1.0, dual(lam)
        while dual(lam + t * step) > f0 + 1e-4 * t * (g @ step) and t > 1e-10:
            t *= 0.5
        lam = lam + t * step
    x = x0 * np.exp(np.clip(A.T @ lam, -50, 50))
    out = s0.copy() * 0
    for (i, j), v in zip(cells, x):
        out.loc[i, j] = v
    for (i, j), v in allfixed.items():
        out.loc[i, j] = v
    return out, float(np.abs(A @ x - b).max())


def _export_cells(s0, c, total):
    """Exports by commodity: NBE_EXPORTS without electricity, scaled to
    total; an item on several goods split by their totals in s0; "others"
    spread over the goods with exports in s0 that no item names, in s0's
    proportions."""
    items = {k: v for k, v in NBE_EXPORTS.items() if v[1] != "celec"}
    usd = sum(v for v, _ in items.values())
    cells = {}
    for v, code in items.values():
        if code is None:
            continue
        codes = [code] if isinstance(code, str) else list(code)
        size = s0.loc[codes].sum(axis=1)
        for x in codes:
            share = size[x] / size.sum()
            cells[x] = cells.get(x, 0.0) + v / usd * total * share
    named = set(cells)
    goods = [x for x in c[: list(c).index("celec")] if x not in named]
    rest = s0.loc[goods, "row"].clip(lower=0)
    others = items["Others"][0] / usd * total
    for code, v in (rest / rest.sum() * others).items():
        cells[code] = cells.get(code, 0.0) + v
    return {(code, "row"): v for code, v in cells.items()}


def rebalance(s, na, el):
    """The SAM brought to the rebased FY2024/25 accounts. Value added by
    activity group from the rebased accounts, except electricity and water:
    electricity from the utility evidence (at ELEC_VA_SHARE of its output)
    and water at its SAM share of GVA, the other groups sharing the rest in
    their rebased proportions. A proportional update (each activity keeps
    its input pattern) is the prior of a cross-entropy rebalancing to the
    expenditure totals, exports and the electricity cells."""
    a, c, h, f = accounts(s)
    gdp_sam = (
        s.loc[f, a].values.sum() + s.loc[["mtax", "stax"], c].values.sum()
    )
    s0 = s * (na["GDP"] / gdp_sam)
    va = s.loc[f, a].sum()
    water_va = va["awatr"] / va.sum() * na["GVA"]
    others = {
        g: v for g, v in na["gva"].items() if g != "Electricity and water"
    }
    k = (na["GVA"] - water_va - ELEC_VA_SHARE * el["total"]) / sum(
        others.values()
    )
    targets = {g: v * k for g, v in others.items()}
    targets["Water"] = water_va
    groups = {
        g: v for g, v in NA_GROUPS.items() if g != "Electricity and water"
    }
    groups["Water"] = ["awatr"]
    # proportional prior
    va0 = s0.loc[f, a].sum()
    for g, codes in groups.items():
        kk = targets[g] / va0[codes].sum()
        for x in codes:
            s0[x] *= kk
            s0.loc[x] *= kk
    for col, tot in (("gov", na["GFCE"]), ("s-i", na["GCF"])):
        s0.loc[c, col] *= tot / s0.loc[c, col].sum()
    hh = s0.loc[c, h].values.sum() + s0.loc[a, h].values.sum()
    s0.loc[c, h] *= na["PFCE"] / hh
    s0.loc[a, h] *= na["PFCE"] / hh
    # electricity cells: each user class from the evidence, spread within the
    # class as in the table; USD-paid sales are exports
    ind_codes = ["amine"] + MANU + ["acons"]
    svc_codes = [x for x in a if x not in ind_codes]
    fixed = {}
    for codes, tot in (
        (h, el["households"]),
        (ind_codes, el["industry"]),
        (svc_codes, el["commerce_public_transport"]),
    ):
        row = s0.loc["celec", codes]
        for kx, v in (row / row.sum() * tot).items():
            fixed[("celec", kx)] = v
    fixed[("celec", "row")] = el["exports"] + el["data_mining"]
    # exports by commodity from the NBE's FY2024/25 figures, the rest of
    # the national accounts' total after electricity in their proportions
    fixed.update(_export_cells(s0, c, na["exports"] - fixed[("celec", "row")]))
    cons = [
        ({(fa, x): 1 for fa in f for x in codes}, targets[g])
        for g, codes in groups.items()
    ]
    coef = {(fa, "aelec"): 1 for fa in f}
    for i in s.index:
        if s.loc[i, "aelec"] != 0:
            coef[(i, "aelec")] = coef.get((i, "aelec"), 0) - ELEC_VA_SHARE
    cons.append((coef, 0.0))
    cons.append(
        ({(t, x): 1 for t in ("mtax", "stax") for x in c}, na["product_taxes"])
    )
    cons.append(({(x, "row"): 1 for x in c}, na["exports"]))
    cons.append(
        (
            {
                **{(x, y): 1 for x in c for y in h},
                **{(x, y): 1 for x in a for y in h},
            },
            na["PFCE"],
        )
    )
    cons.append(({(x, "gov"): 1 for x in c}, na["GFCE"]))
    cons.append(({(x, "s-i"): 1 for x in c}, na["GCF"]))
    cons.append(
        (
            {**{(x, "row"): 1 for x in c}, **{("row", x): -1 for x in c}},
            na["NX"],
        )
    )
    out, resid = _cross_entropy(s0, fixed, cons)
    assert resid < 1e-6, resid
    return out


# ---------------------------------------------------------------- inputs
def _trace(s, a, c):
    """Domestic Leontief inverse at basic prices: margins go to trade and
    transport, product taxes leave, imports leave in proportion to supply."""
    X = s[a].sum().values
    D = np.array([s.loc[x, "c" + x[1:]] for x in a])
    M = s.loc["row", c].values
    T = s[c].sum().values
    sig = np.where(D + M > 0, D / (D + M), 0)
    b = np.where(T > 0, (D + M) / T, 0)
    g = np.where(T > 0, s.loc["trc", c].values / T, 0)
    msh = s.loc[c, "trc"].values / s.loc[c, "trc"].sum()

    def to_basic(d):
        return d * b + msh * (d * g).sum()

    U = s.loc[c, a].values
    Ub = np.column_stack([to_basic(U[:, j]) for j in range(len(a))])
    A = sig[:, None] * Ub / X[None, :]
    return X, sig, to_basic, np.linalg.inv(np.eye(len(a)) - A)


def by_industry(series):
    return pd.Series(
        {m: series[codes].sum() for m, codes in INDUSTRIES.items()}
    )


def io_rows(s, a, c, h, f):
    """Value added by industry per unit of each good (rows sum to 1)."""
    X, sig, to_basic, L = _trace(s, a, c)
    v = s.loc[f, a].sum().values / X
    mk = s.loc[c, h].sum(axis=1).values
    home = s.loc[a, h].sum(axis=1).values  # home consumption by activity
    w = good_weights()
    rows = {}
    for g in GOODS:
        wc = np.array([w[g].get(x, 0.0) for x in c])
        va = pd.Series(
            v * (L @ (to_basic(mk * wc) * sig + home * wc)), index=a
        )
        rows[g] = by_industry(va)
    io = pd.DataFrame(rows).T
    return io.div(io.sum(axis=1), axis=0)


def budget_and_taxes(s, a, c, h):
    """Budget shares at purchasers' prices (home consumption included) and
    the product-tax rate on each good's household purchases."""
    mk = s.loc[c, h].sum(axis=1)
    home = pd.Series(s.loc[a, h].sum(axis=1).values, index=c)
    T = s[c].sum()
    tax = s.loc[["mtax", "stax"], c].sum()
    rate = tax / (T - tax)
    hh_tax = mk * rate / (1 + rate)
    w = good_weights()
    spend, taxes = {}, {}
    for g in GOODS:
        wc = pd.Series({x: w[g].get(x, 0.0) for x in c})
        spend[g] = ((mk + home) * wc).sum()
        taxes[g] = (hh_tax * wc).sum()
    spend, taxes = pd.Series(spend), pd.Series(taxes)
    pretax = spend - taxes
    return spend / spend.sum(), taxes / pretax, pretax


def capital_shares(s, a, f, total_share, floor_total):
    """Capital share by industry on the single model's boundary: labour is
    the table's labour, land, and the self-employed's income (the ratio of
    self-employed to employees in the activity's section times labour,
    scaled by one factor and capped at KAPPA of capital income); crops are
    left as the table books them (it imputes family labour); government
    services take a set share; an industry below floor_total is held there.
    The factor makes the value-added-weighted share equal total_share."""
    st = ilostat()
    ratio = {}
    for x, sec in ACT_SECTION.items():
        secs = sec if isinstance(sec, tuple) else (sec,)
        ratio[x] = sum(st[z]["SLF"] for z in secs) / sum(
            st[z]["EES"] for z in secs
        )
    lab = s.loc[["flab-n", "flab-p", "flab-s"], a].sum()
    cap = s.loc["fcap", a]
    va = lab + s.loc["flnd", a] + cap
    target = total_share * va.sum()
    fixed = {x: GOV_SERVICE_CAPITAL[x] * va[x] for x in GOV_SERVICE_CAPITAL}
    floored = set()

    def cap_after(rho):
        add = pd.Series(
            {
                x: 0.0
                if x in CROPS or x in fixed
                else min(rho * lab[x] * ratio[x], KAPPA * cap[x])
                for x in a
            }
        )
        out = cap - add
        for x, v in fixed.items():
            out[x] = v
        for m in floored:
            codes = INDUSTRIES[m]
            out[codes] = (
                cap[codes] * floor_total * va[codes].sum() / cap[codes].sum()
            )
        return out

    for _ in range(20):
        lo, hi = 0.0, 1e3
        if cap_after(hi).sum() > target:
            raise ValueError("capital share target not reachable")
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if cap_after(mid).sum() > target else (lo, mid)
        capm = cap_after(0.5 * (lo + hi))
        new = {
            m
            for m, codes in INDUSTRIES.items()
            if capm[codes].sum() / va[codes].sum() < floor_total - 1e-12
        }
        if new <= floored:
            break
        floored |= new
    return by_industry(capm) / by_industry(va), by_industry(va)


def final_demand_and_trade(s, a, c, h, f):
    """Rows for government consumption and investment, import content of
    final demand, the composition of the balancing exports and the fixed
    (contracted) exports, from the SAM traced like io_rows.

    Each final-demand column is traced to domestic value added by
    industry and to imports (direct, and in domestic intermediate inputs),
    both at basic prices. The SAM has one investment column (s-i), used
    for both public infrastructure and private capital. Electricity sold
    abroad and to data miners (the celec cell of the rest-of-world column)
    is set by contracts, not by the foreign balance: it is taken out of
    the balancing exports and returned as fixed exports, as value added by
    industry and a share of GDP.

    Args:
        s (pandas DataFrame): the rebalanced SAM
        a, c, h, f (lists): activity, commodity, household and factor
            accounts (``accounts``)

    Returns:
        tuple: ``(rows, imports, export_shares, fixed_va_share)``: value
        added by industry per unit of government consumption ("gov") and
        investment ("s-i"); imports over value added plus imports for
        households ("hh"), government and investment; the balancing
        exports' value added by industry, summing to one; and the fixed
        exports' value added by industry over GDP
    """
    X, sig, to_basic, L = _trace(s, a, c)
    v = s.loc[f, a].sum().values / X
    U = s.loc[c, a].values
    Ub = np.column_stack([to_basic(U[:, j]) for j in range(len(a))])
    zero = np.zeros(len(a))

    def trace(d, home=zero):
        x = L @ (to_basic(d) * sig + home)
        va = by_industry(pd.Series(v * x, index=a))
        m = ((1 - sig) * to_basic(d)).sum() + (
            (1 - sig)[:, None] * Ub / X[None, :] @ x
        ).sum()
        return va, m

    gdp = s.loc[f, a].sum().sum()
    hh, m_hh = trace(
        s.loc[c, h].sum(axis=1).values.astype(float),
        s.loc[a, h].sum(axis=1).values.astype(float),
    )
    gov, m_gov = trace(s.loc[c, "gov"].values.astype(float))
    si, m_si = trace(s.loc[c, "s-i"].values.astype(float))
    exports = s.loc[c, "row"].values.astype(float)
    contracted = np.zeros_like(exports)
    i_el = list(c).index("celec")
    contracted[i_el] = exports[i_el]
    bal, _ = trace(exports - contracted)
    fix, _ = trace(contracted)
    rows = {"gov": gov / gov.sum(), "s-i": si / si.sum()}
    imports = {
        "hh": m_hh / (hh.sum() + m_hh),
        "gov": m_gov / (gov.sum() + m_gov),
        "s-i": m_si / (si.sum() + m_si),
    }
    return rows, imports, bal / bal.sum(), fix / gdp


def _round_to_one(values, digits=6):
    """Round, putting the rounding error on the last entry so the sum is
    one."""
    out = np.round(np.asarray(values, dtype=float), digits)
    out[-1] += 1 - out.sum()
    return [float(x) for x in out]


def _relative(scale, weights):
    """Scales divided by their geometric mean with the given weights."""
    x = np.asarray(scale, dtype=float)
    w = np.asarray(weights, dtype=float)
    return x / np.exp((w * np.log(x)).sum() / w.sum())


def build(write=True):
    """Build the overlay; write it to the package if ``write``."""
    base = json.load(open(BASE_JSON))
    na = national_accounts()
    s = rebalance(read_sam(), na, electricity_targets())
    a, c, h, f = accounts(s)
    check_mappings(a, c)
    gamma_single, gamma_g = base["gamma"][0], base["gamma_g"][0]
    tau_path = np.array(base["tau_c"])[:, 0] * MULTI_DIALS["tau_c_scale"]
    # io_matrix and budget shares
    io = io_rows(s, a, c, h, f)
    wshare, tau_rel, pretax = budget_and_taxes(s, a, c, h)
    # taxes by good: the table's differences in points around the single
    # model's rate, spending-weighted mean equal to it in every year
    tau_mean = (tau_rel * pretax).sum() / pretax.sum()
    tau_c = [[float(t + r - tau_mean) for r in tau_rel] for t in tau_path]
    # the floor on food, the same cost as the single model's
    floor_share = base["c_min"][0] / SS_SINGLE["C_i"]
    alpha = wshare / (1 - floor_share)
    alpha["Food"] = (wshare["Food"] - floor_share) / (1 - floor_share)
    c_min = pd.Series(0.0, index=list(GOODS))
    c_min["Food"] = base["c_min"][0] * (1 + tau_path[-1]) / (1 + tau_c[-1][0])
    # capital shares and productivity
    total, va = capital_shares(
        s,
        a,
        f,
        gamma_single + gamma_g,
        gamma_g + GAMMA_FLOOR / GAMMA_LEVEL_SCALE,
    )
    # the level scale; the floor was set so that it holds after it
    gamma = (total - gamma_g) * GAMMA_LEVEL_SCALE
    v = va / va.sum()
    Y = SS_SINGLE["Y"] * v
    K = SS_SINGLE["K"] * gamma * v / (gamma * v).sum()
    lab = (1 - gamma - gamma_g) * v
    L = SS_SINGLE["L"] * lab / lab.sum()
    Z = (
        Y
        / (K**gamma * L ** (1 - gamma - gamma_g) * SS_SINGLE["K_g"] ** gamma_g)
        * _relative(BASE_YEAR_Z_SCALE, v)
    )
    # rounding, then goods units: each good's unit is 1/k of its bundle, so
    # the composite price carries no units constant and chi_n, chi_b stay
    # the single model's (io_matrix rows sum to 1/k, the floor times k)
    io_r = io.round(6).values.copy()
    io_r[:, -1] += 1 - io_r.sum(axis=1)
    al = alpha.round(6).values.copy()
    al[-1] += 1 - al.sum()
    k_units = float(np.prod(al ** (-al)))
    # government consumption, infrastructure and private capital bought
    # from the industries that supply them (one investment column, used for
    # both), import content of final demand, and exports: the balancing
    # exports' composition and the contracted electricity sales, held at
    # their base-year share of GDP in the model's units (TEST BRANCH: a
    # constant row for the solvability test; the policy path comes with
    # the recalibration)
    rows, imp, x_bal, fix_share = final_demand_and_trade(s, a, c, h, f)
    extra_rows = [
        _round_to_one(rows["gov"].values),
        _round_to_one(rows["s-i"].values),
        _round_to_one(rows["s-i"].values),
    ]
    overlay = {
        "M": len(INDUSTRIES),
        "I": len(GOODS),
        "alpha_c": [float(x) for x in al],
        "io_matrix": [[float(x) / k_units for x in row] for row in io_r]
        + extra_rows,
        "import_shares": [
            round(float(imp[k]), 6) for k in ("hh", "gov", "s-i", "s-i")
        ],
        "export_shares": _round_to_one(x_bal.values),
        "fixed_exports": [
            [
                round(float(x) * MULTI_YEAR0_Y / pm, 8)
                for x, pm in zip(fix_share.values, MULTI_YEAR0_P_M)
            ]
        ],
        "gamma": [round(float(x), 5) for x in gamma.values],
        "gamma_g": [gamma_g] * len(INDUSTRIES),
        "epsilon": [1.0] * len(INDUSTRIES),
        "Z": [[round(float(x), 5) for x in Z.values]],
        "c_min": [round(float(x), 6) * k_units for x in c_min.values],
        "tau_c": [[round(x, 6) for x in row] for row in tau_c],
        "adjustment_factor_for_cit_receipts": [
            float(x) * MULTI_DIALS["cit_scale"]
            for x in base["adjustment_factor_for_cit_receipts"]
        ],
    }
    if write:
        with open(OVERLAY_JSON, "w") as fh:
            json.dump(overlay, fh, indent=1)
    return overlay


if __name__ == "__main__":
    build()
