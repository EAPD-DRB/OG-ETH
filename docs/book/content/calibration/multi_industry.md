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
# Calibration of Multi-Industry Parameters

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
glue("M", ov["M"], display=False)
glue("I", ov["I"], display=False)
glue("gamma_scale", f"{io.GAMMA_LEVEL_SCALE:.3f}", display=False)
glue("gamma_single", f"{base['gamma'][0]:.3f}", display=False)
glue("elec_va", f"{100 * io.ELEC_VA_SHARE:.0f}", display=False)
glue("petroleum", f"{100 * io.PETROLEUM_SHARE:.0f}", display=False)
glue("kappa", f"{io.KAPPA:.1f}", display=False)
glue("floor", f"{io.GAMMA_FLOOR:.2f}", display=False)
# value added of electricity and water in the adjusted table, and the
# economy's capital share at the table's industry mix
na = io.national_accounts()
sam = io.rebalance(io.read_sam(), na, io.electricity_targets())
a_, c_, h_, f_ = io.accounts(sam)
va_act = sam.loc[list(f_), :].sum()
glue("ew_rebased", f"{na['gva']['Electricity and water']:.0f}", display=False)
glue("elec_va_bn", f"{va_act['aelec']:.0f}", display=False)
glue("water_va_bn", f"{va_act['awatr']:.0f}", display=False)
_, va_ind = io.capital_shares(
    sam,
    a_,
    f_,
    base["gamma"][0] + base["gamma_g"][0],
    base["gamma_g"][0] + io.GAMMA_FLOOR / io.GAMMA_LEVEL_SCALE,
)
w_ind = (va_ind / va_ind.sum()).values
glue(
    "gamma_table_mix",
    f"{float(np.dot(ov['gamma'], w_ind)):.3f}",
    display=False,
)
```

The multi-industry version of OG-ETH has {glue:text}`M` industries and {glue:text}`I` consumption goods. It adds to the single-industry model only what differs by industry or good, in `ogeth_multi_industry_parameters.json`. Everything else (demographics, earnings, preferences, taxes, the fiscal and open-economy settings) is the single model's. The model's industries and consumption goods are described in the OG-Core documentation of [firms](https://pslmodels.github.io/OG-Core/content/theory/firms.html) and [households](https://pslmodels.github.io/OG-Core/content/theory/households.html). `examples/run_og_eth_multi_industry.py` loads both files. To rebuild the overlay from the data, run `python -m ogeth.input_output` (about a second); a test checks that the result matches the packaged file. The multi-industry transition needs PSLmodels/OG-Core#1299, which the pinned OG-Core includes.

## Industries and goods

**Industries:** Agriculture, Manufacturing (with mining), Electricity, Water, Trade and transport, Services, Construction. Electricity and water are separate so that prices from the CLEWs model reach them directly. Mining is part of manufacturing: its main product is gold for export, and the model has no export demand.

**Goods:** Food, Electricity, Fuels, Water, Other non-durables, Durables, Services.

Construction is the last industry. In OG-Core the last industry supplies all investment and government consumption, and construction supplies most of Ethiopia's investment. Of the three industries tried in that position (construction, manufacturing, services), it gave the industry sizes closest to the data.

## Data

| File in `ogeth/data` | Source | Used for |
|---|---|---|
| `IFPRI_SAM_ETH_2022_SAM.csv` | IFPRI 2022 Social Accounting Matrix for Ethiopia ({cite}`IFPRI:2024`) | What each industry buys and sells, household spending, wages and profits |
| `mons_rebased_gva_by_activity_fy2024_25.csv`, `mons_rebased_gdp_fy2024_25.csv` | Ministry of National Strategy, rebased national accounts FY2024/25, Tables 4 and 5 ({cite}`MoNS:2026`) | Industry sizes and the split of GDP the table is adjusted to |
| `ilostat_employment_by_status_activity_2021.csv` | [ILOSTAT](https://rplumber.ilo.org/data/indicator/?id=EMP_TEMP_SEX_STE_ECO_NB_A&ref_area=ETH&format=.csv), Labour Force and Migration Survey 2021 | Self-employed per employee in each industry |
| `unsd_electricity_balance_2022_2023.csv` | [UN energy statistics](https://data.un.org/legacy/ws/rest/data/UNSD,DF_UNDATA_ENERGY,1.2/A.231.7000./?startPeriod=2010), electricity, 2022–2023 | Electricity use by households, industry and services |
| Figures in `ogeth/input_output.py` | Electricity utility results for FY2024/25 reported by [Capital Ethiopia](https://capitalethiopia.com/?p=81837), [The Reporter](https://www.thereporterethiopia.com/46475/) and [2merkato](https://www.2merkato.com/news/energy-and-mining/8577-ethiopian-electric-power-generates-over-birr-75-billion-in-revenue-for-2024/25-fiscal-year); exports from the [National Bank of Ethiopia](https://nbe.gov.et/nbe_news/nbe-marks-the-one%e2%80%91year-anniversary-of-ethiopias-historic-macro-reforms/) | Electricity sales and exports |

The IFPRI table is built on Ethiopia's 2010/11 input structure and the old national accounts. It is therefore adjusted, as little as possible, to match the rebased FY2024/25 accounts: industry value added, consumption, investment, government spending and exports. Its electricity sales imply a price several times what the utility charges, so they are replaced with the utility and UN figures. The rebased accounts put electricity and water together at {glue:text}`ew_rebased` billion birr, far more than the utilities' sales support. The table therefore sets electricity's value added from those sales ({glue:text}`elec_va_bn` billion birr) and keeps water at its share in the IFPRI table ({glue:text}`water_va_bn` billion birr); the other industries share the difference in proportion to their rebased value added (about 2 percent more each).

## How each parameter is set

| Parameter | Symbol | What it is | How it is set |
|---|---|---|---|
| `alpha_c` | $\alpha_i$ | Share of each good in household spending | Household purchases plus own production, from the adjusted table |
| `io_matrix` | $\pi_{i,m}$ | How much of each industry's value added ends up in each good | Traced through the adjusted table, with trade and transport margins going to that industry, and imports and product taxes taken out |
| `c_min` | $c_{min,i}$ | Subsistence floor | On food, costing the same as the single model's floor ({ref}`Chap_HouseholdCalib`) |
| `tau_c` | $\tau^c_{i,t}$ | Consumption tax by good | The table's differences between goods, around the single model's rate, so that the average equals that rate |
| `gamma` | $\gamma_m$ | Private capital's share of income by industry | The table's capital income, with the self-employed's income counted as labour as in the single model ({ref}`Chap_FirmCalib`), then scaled (by {glue:text}`gamma_scale`) so that the whole economy's share, at the model's own solved mix of industries, matches the single model's {glue:text}`gamma_single` (at the table's mix it is {glue:text}`gamma_table_mix`) |
| `gamma_g` | $\gamma_{g,m}$ | Public capital's share | The single model's value in every industry |
| `Z` | $Z_{m,t}$ | Productivity by industry | Set so that, at the single model's solution, each industry produces its value added and all industries have the same price |

The `io_matrix` rows are scaled by a constant so that the single model's preference parameters (`chi_n`, `chi_b`) carry over unchanged. With identical industries, no public capital and one consumption tax rate, the multi-industry steady state then reproduces the single model's.

```{code-cell} ipython3
:tags: ["remove-input"]

io_m = pd.DataFrame(np.asarray(ov["io_matrix"]) * k, index=goods, columns=ind)
io_m.insert(0, "budget share", al)
io_m.round(3)
```

```{code-cell} ipython3
:tags: ["remove-input"]

pd.DataFrame(
    {"gamma": ov["gamma"], "gamma_g": ov["gamma_g"], "Z": ov["Z"][0]},
    index=ind,
).round(3)
```

## Assumptions

Each is a setting at the top of `ogeth/input_output.py`, to be replaced when better data arrive.

- **Fuels** are households' purchases of firewood and charcoal plus {glue:text}`petroleum`% of their purchases of chemicals and petroleum (kerosene, LPG, petrol). Household survey spending by fuel would replace this.
- **Electricity value added** is {glue:text}`elec_va`% of the industry's output, which is plausible for a hydro-based utility. The utilities' audited accounts would replace this.
- **The self-employed's income** counted as labour is capped at {glue:text}`kappa` of each industry's capital income.
- **Public administration, education and health** have a capital share of 0.15 before scaling.
- **No industry's private capital share is below {glue:text}`floor`.**

## Limits

- **Construction supplies all investment and government consumption.** In the first years, when Ethiopia invests over a third of GDP, construction is much larger than in the data. OG-Core changes that let several industries supply these are in progress (PSLmodels/OG-Core#1192 for government spending, issue #975 for investment).
- **There is no export demand,** so exports such as gold (in manufacturing) and coffee (in agriculture) are missing and those industries are too small.
- **There is one wage for all industries,** so employment by industry follows labour income, not headcount.
