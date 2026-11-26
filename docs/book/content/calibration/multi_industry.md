---
jupytext:
  formats: md:myst
  text_representation:
    extension: .md
    format_name: myst
kernelspec:
  display_name: Python 3
  language: python
  name: python3
---

(Chap_MultiIndustryCalib)=
# Multi-Industry Calibration

```{code-cell} ipython3
:tags: ["remove-cell"]

from importlib.resources import files
import json
import numpy as np
import pandas as pd
from myst_nb import glue
from ogeth import input_output as io

ov = json.loads(
    files("ogeth")
    .joinpath("ogeth_multi_industry_parameters.json")
    .read_text(encoding="utf-8")
)
base = json.loads(
    files("ogeth")
    .joinpath("ogeth_default_parameters.json")
    .read_text(encoding="utf-8")
)
ind = list(io.INDUSTRIES)
goods = list(io.GOODS)
al = np.asarray(ov["alpha_c"])
k = float(np.prod(al ** (-al)))
el = io.electricity_targets()
na = io.national_accounts()
glue("M", ov["M"], display=False)
glue("I", ov["I"], display=False)
glue("k_units", f"{k:.2f}", display=False)
glue("gamma_scale", f"{io.GAMMA_LEVEL_SCALE:.3f}", display=False)
glue("gamma_single", f"{base['gamma'][0]:.3f}", display=False)
glue("gamma_g", f"{base['gamma_g'][0]:.2f}", display=False)
glue("elec_total", f"{el['total']:.0f}", display=False)
glue("elec_hh", f"{el['households']:.0f}", display=False)
glue("elec_gdp", f"{100 * el['total'] / na['GDP']:.2f}", display=False)
glue("elec_va", f"{100 * io.ELEC_VA_SHARE:.0f}", display=False)
glue("petroleum", f"{100 * io.PETROLEUM_SHARE:.0f}", display=False)
glue("kappa", f"{io.KAPPA:.1f}", display=False)
glue("floor", f"{io.GAMMA_FLOOR:.2f}", display=False)
s_reb = io.rebalance(io.read_sam(), na, el)
a_, c_, h_, f_ = io.accounts(s_reb)
home = s_reb.loc[a_, h_].values.sum() / (
    s_reb.loc[c_, h_].values.sum() + s_reb.loc[a_, h_].values.sum()
)
glue("home_share", f"{100 * home:.0f}", display=False)
gov_private = (0.15 - base["gamma_g"][0]) * io.GAMMA_LEVEL_SCALE
glue("gov_total", f"{gov_private + base['gamma_g'][0]:.2f}", display=False)
```

The multi-industry version of OG-ETH has {glue:text}`M` industries and {glue:text}`I` consumption goods.  It is an overlay on the packaged single-industry parameters: `ogeth_multi_industry_parameters.json` holds only what differs (industries, goods, the consumption-to-industry matrix, budget shares, capital shares and productivity by industry, the subsistence floor and consumption taxes by good), and everything economy-wide (demographics, earnings, preferences, fiscal and open-economy settings, solver settings) comes from the single model.  `examples/run_og_eth_multi_industry.py` loads both.  `python -m ogeth.input_output` rebuilds the overlay from the data in `ogeth/data` in about a second; a test checks that it reproduces the packaged file.

## Industries and goods

Industries, in OG-Core's order: Agriculture (crops, livestock, forestry, fishing), Mining, Manufacturing, Electricity, Water (with sewerage and waste), Trade and transport, Services (including real estate, finance and public services), and Construction.  Electricity and water are their own industries and goods, so that prices from the CLEWs model reach producers and households directly.  Goods: Food, Electricity, Fuels, Water, Other non-durables, Durables, Services.  Fuels are households' forestry purchases (fuelwood and charcoal) and {glue:text}`petroleum`% of their purchases of chemicals and petroleum (kerosene, LPG and petrol; an assumption).

OG-Core's last industry is the numeraire and supplies all private and public investment, government consumption and the net foreign flows; remittances and aid reduce its required output.  Construction is last: it supplies most of Ethiopia's investment, and of the three last industries solved (construction, manufacturing, services) it left industry value added closest to the data.  The other industries produce consumption goods only.

## Data

The source is IFPRI's 2022 Social Accounting Matrix for Ethiopia (shipped in `ogeth/data`).  Its data paper (Table 9) shows that its production structure comes from the 2010/11 Ethiopia SAM, with totals from the 2015/16-base national accounts.  The rebasing of the national accounts to FY2024/25 changed the economy's composition (mining, transport, real estate) and raised investment from about a quarter to over a third of GDP, so the SAM is brought to the rebased FY2024/25 accounts (Ministry of National Strategy 2026, Tables 4 and 5) before use: a proportional update in which every activity keeps its input pattern, then the matrix closest to it in cross-entropy (Robinson, Cattaneo and El-Said 2001) that balances every account and meets value added for each of the 17 activity groups, taxes on products, private and government consumption, gross capital formation, exports and net exports.

The SAM's electricity sales, over the UN energy balance's final consumption of the same year, imply a price several times the average revenue per kWh in the electricity utility's own sales, and the SAM records no power exports.  They are replaced with sales by user from utility results and the UN energy balance: {glue:text}`elec_total` billion birr in FY2024/25 ({glue:text}`elec_gdp`% of GDP), of which households {glue:text}`elec_hh` billion; sales paid in dollars (cross-border and to data miners) are exports.  The electricity industry's value added is set at {glue:text}`elec_va`% of its output, an assumption for a hydro-based utility (the SAM's 10% reflects inputs booked to finance and machinery).  The rebased accounts' electricity-and-water total is not used: it is several times what the utilities sell, and the rest of value added is shared in the rebased proportions.

## Consumption goods and industries

Each row of `io_matrix` is the value added, by industry, contained in a good, traced through the domestic Leontief inverse at basic prices: trade and transport margins go to that industry, product taxes are removed (they become the consumption taxes), imports leave in proportion to supply at every round, and households' own production ({glue:text}`home_share`% of their consumption in the rebalanced table, almost all food) is demand on the producing activity.  Budget shares are household purchases including home consumption, at purchasers' prices.

```{code-cell} ipython3
:tags: ["remove-input"]

io_m = pd.DataFrame(np.asarray(ov["io_matrix"]) * k, index=goods, columns=ind)
io_m.insert(0, "budget share", al)
io_m.round(3)
```

Goods are measured in units of 1/{glue:text}`k_units` of each bundle: the packaged rows sum to 1/{glue:text}`k_units` (the table shows them times {glue:text}`k_units`), and the floor quantity is multiplied by the same constant.  OG-Core's composite consumption price contains the constant $\prod_i \alpha_i^{-\alpha_i}$; in these units it cancels, so the single model's labour and bequest weights (`chi_n`, `chi_b`) apply unchanged.  With identical industries, no public capital and one consumption tax rate, the multi-industry steady state reproduces the single model's (with the same settings) to rounding; converting `chi_n` instead pushes many ages past OG-Core's cap and misses by about 2% in output.

The subsistence floor sits on food and costs what the single model's floor costs (an energy-sufficient diet, {ref}`Chap_HouseholdCalib`); budget shares above the floor are the marginal shares.  Consumption taxes by good keep the SAM's differences in points around the single model's effective rate, so their spending-weighted mean is that rate in every year.

```{code-cell} ipython3
:tags: ["remove-input"]

pd.DataFrame(
    {"floor (bundle units)": np.asarray(ov["c_min"]) / k,
     "consumption tax, last year": ov["tau_c"][-1]},
    index=goods,
).round(4)
```

## Capital shares and productivity

The single model counts as labour income all work, land and own-account income ({ref}`Chap_FirmCalib`); the industry shares use the same boundary industry by industry.  Each activity's labour is the SAM's labour and land plus the self-employed's income, estimated from the ratio of self-employed to employees in its ISIC section (ILOSTAT, Labour Force and Migration Survey 2021) and capped at {glue:text}`kappa` of the activity's capital income; crops are left as the SAM books them (it imputes family labour there); public administration, education and health take a capital share of 0.15 before the level scale below ({glue:text}`gov_total` after it).  Every industry carries public capital's share of {glue:text}`gamma_g`, and no industry's private share is below {glue:text}`floor` after the scale (agriculture, mining and trade and transport are held there).

OG-Core gives every industry one wage and one return, and puts all investment and government consumption on construction, so the solved model's industry mix differs from the table's.  The level of every industry's private capital share is therefore scaled (by {glue:text}`gamma_scale`) so that the economy's capital share at the model's own solved mix equals the single model's {glue:text}`gamma_single`; at the table's mix it would be lower.  Productivity `Z` is each industry's value added over its capital, labour and the public stock it uses, in the single model's units, so that at the single model's solution every industry's price and return are equal.

```{code-cell} ipython3
:tags: ["remove-input"]

pd.DataFrame(
    {"gamma": ov["gamma"], "gamma_g": ov["gamma_g"], "Z": ov["Z"][0]},
    index=ind,
).round(3)
```

## What the model cannot represent

- **One supplier of investment and government consumption.**  Construction produces all of both, so in the first years, when Ethiopia invests over a third of GDP, it holds far more of value added and employment than in the data, and the economy draws more foreign capital than the investment position shows.  OG-Core changes that let several industries supply these demands are under development (OG-Core issues #1192 and #975).
- **No exports.**  OG-Core has no export demand, so industries that sell mostly abroad (gold mining, coffee) are undersized.
- **One wage.**  Employment by industry follows labour income, not headcounts: an industry whose workers earn less per head (farming) has fewer model workers than survey workers.
- **The transition does not run on the OG-Core build this repository pins.**  OG-Core's first guess of the transition's wage and return applies the last industry's factor shares to the whole economy; with construction last it starts far off and the first iterations diverge.  A fix (the guess from the last industry's own output, labour and capital) is needed in the pinned build; until then `examples/run_og_eth_multi_industry.py` solves the steady state and fails in the transition.
