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
glue("tau_c_scale", f"{io.MULTI_DIALS['tau_c_scale']:.2f}", display=False)
glue("cit_scale", f"{io.MULTI_DIALS['cit_scale']:.3f}", display=False)
_merch = [k for k in io.NBE_EXPORTS if k not in ("Transport", "Travel", "Government services", "Other services")]
glue(
    "gold_share",
    f"{100 * io.NBE_EXPORTS['Gold'][0] / sum(io.NBE_EXPORTS[k][0] for k in _merch):.0f}",
    display=False,
)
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

The multi-industry version of OG-ETH has {glue:text}`M` industries and {glue:text}`I` consumption goods. It adds to the single-industry model only what differs by industry or good, in `ogeth_multi_industry_parameters.json`. Everything else (demographics, earnings, preferences, taxes, the fiscal and open-economy settings) is the single model's. The model's industries and consumption goods are described in the OG-Core documentation of [firms](https://pslmodels.github.io/OG-Core/content/theory/firms.html) and [households](https://pslmodels.github.io/OG-Core/content/theory/households.html). `examples/run_og_eth_multi_industry.py` loads both files. To rebuild the overlay from the data, run `python -m ogeth.input_output` (about a second); a test checks that the result matches the packaged file. The multi-industry model needs OG-Core changes that are open pull requests (tracked in PSLmodels/OG-Core#1308): government consumption, infrastructure and private capital goods bought from several industries (#1307, #1309), foreign trade by industry (#1310) and the firm block and starting guess that let the transition solve (#1306, #1299). The pinned OG-Core includes them.

## Industries and goods

**Industries:** Agriculture, Manufacturing (with mining), Electricity, Water, Trade and transport, Services, Construction. Electricity and water are separate so that prices from the CLEWs model reach them directly. Mining is part of manufacturing; its main product, gold, is Ethiopia's largest export, and it reaches the model through manufacturing's share of exports.

**Goods:** Food, Electricity, Fuels, Water, Other non-durables, Durables, Services.

Government consumption, public infrastructure and private capital goods are each bought from the industries that supply them, in the table's proportions, and the foreign balance is met by exports in the table's export mix. Construction is the last industry, as before; with capital goods bought from several industries, OG-Core measures prices so that a unit of capital costs one.

## Data

| File in `ogeth/data` | Source | Used for |
|---|---|---|
| `IFPRI_SAM_ETH_2022_SAM.csv` | IFPRI 2022 Social Accounting Matrix for Ethiopia ({cite}`IFPRI:2024`) | What each industry buys and sells, household spending, wages and profits |
| `mons_rebased_gva_by_activity_fy2024_25.csv`, `mons_rebased_gdp_fy2024_25.csv` | Ministry of National Strategy, rebased national accounts FY2024/25, Tables 4 and 5 ({cite}`MoNS:2026`) | Industry sizes and the split of GDP the table is adjusted to |
| `ilostat_employment_by_status_activity_2021.csv` | [ILOSTAT](https://rplumber.ilo.org/data/indicator/?id=EMP_TEMP_SEX_STE_ECO_NB_A&ref_area=ETH&format=.csv), Labour Force and Migration Survey 2021 | Self-employed per employee in each industry |
| `unsd_electricity_balance_2022_2023.csv` | [UN energy statistics](https://data.un.org/legacy/ws/rest/data/UNSD,DF_UNDATA_ENERGY,1.2/A.231.7000./?startPeriod=2010), electricity, 2022–2023 | Electricity use by households, industry and services |
| Figures in `ogeth/input_output.py` | Electricity utility results for FY2024/25 reported by [Capital Ethiopia](https://capitalethiopia.com/?p=81837), [The Reporter](https://www.thereporterethiopia.com/46475/) and [2merkato](https://www.2merkato.com/news/energy-and-mining/8577-ethiopian-electric-power-generates-over-birr-75-billion-in-revenue-for-2024/25-fiscal-year); exports by item from the [National Bank of Ethiopia, Annual Report 2024/25](https://nbe.gov.et/wp-content/uploads/2026/07/Annual-Report-2024-2025.pdf) (merchandise, Table 5.3; services, Table 5.7) | Electricity sales; exports by item |

The IFPRI table is built on Ethiopia's 2010/11 input structure and the old national accounts. It is therefore adjusted, as little as possible, to match the rebased FY2024/25 accounts: industry value added, consumption, investment, government spending and exports. Its electricity sales imply a price several times what the utility charges, so they are replaced with the utility and UN figures. The rebased accounts put electricity and water together at {glue:text}`ew_rebased` billion birr, far more than the utilities' sales support. The table therefore sets electricity's value added from those sales ({glue:text}`elec_va_bn` billion birr) and keeps water at its share in the IFPRI table ({glue:text}`water_va_bn` billion birr); the other industries share the difference in proportion to their rebased value added (about 2 percent more each). Exports by product are the National Bank's for FY2024/25, which differ from the table's: gold, {glue:text}`gold_share` percent of merchandise exports after the 2024 reforms, was almost absent from the table's exports, which sent mining's rebased growth to construction instead. Visitors' spending is taken as hotels and restaurants, other services exports as business services, and unlisted merchandise in the table's proportions.

## How each parameter is set

| Parameter | Symbol | What it is | How it is set |
|---|---|---|---|
| `alpha_c` | $\alpha_i$ | Share of each good in household spending | Household purchases plus own production, from the adjusted table |
| `io_matrix` | $\pi_{i,m}$ | How much of each industry's value added ends up in each good; three more rows for government consumption, public infrastructure and private capital goods | Traced through the adjusted table, with trade and transport margins going to that industry, and imports and product taxes taken out. The table has one investment column, so infrastructure and private capital share a row |
| `import_shares` | $s_k$ | Imported share of consumption, government consumption, infrastructure and private capital | Imports in each final demand, directly and in its domestic inputs, from the adjusted table |
| `export_shares` | $x_m$ | Each industry's share of the exports that balance the foreign accounts | Exports traced to value added by industry, without the contracted electricity sales |
| `fixed_exports` | $X^{fix}_{m}$ | Exports set by contract, outside the balance of payments | Electricity sold abroad and to data miners, traced to value added by industry, at its share of first-year GDP |
| `c_min` | $c_{min,i}$ | Subsistence floor | On food, costing the same as the single model's floor ({ref}`Chap_HouseholdCalib`) |
| `tau_c` | $\tau^c_{i,t}$ | Consumption tax by good | The table's differences between goods, around the single model's rate; their level is scaled (by {glue:text}`tau_c_scale`) so that collections match FY2024/25's |
| `adjustment_factor_for_cit_receipts` | | Business tax collections over the statutory rate | The single model's, scaled (by {glue:text}`cit_scale`) so that collections match FY2024/25's |
| `gamma` | $\gamma_m$ | Private capital's share of income by industry | The table's capital income, with the self-employed's income counted as labour as in the single model ({ref}`Chap_FirmCalib`), at a level that gives the whole economy the single model's {glue:text}`gamma_single` at the table's mix of industries |
| `gamma_g` | $\gamma_{g,m}$ | Public capital's share | The single model's value in every industry |
| `Z` | $Z_{m,t}$ | Productivity by industry | Set so that every industry's price is one in the first year, FY2024/25, the year the table describes; the economy's level is the single model's |

The table's rows are values in birr, while OG-Core reads them as quantities. The two agree only where every industry's price is one, so productivity is set to make prices one in FY2024/25. Set at the single model's long-run solution instead, it leaves first-year prices away from one: the first year's return to capital is higher and its wage lower than the long run's, so capital-intensive industries such as construction and the utilities come out dear, and the value of what they supply is overstated. Only relative productivity is set this way; the economy's level is the single model's, since in an open economy the level moves the wage against the world interest rate.

The `io_matrix` rows are scaled by a constant so that the single model's preference parameters (`chi_n`, `chi_b`) carry over unchanged. With identical industries, no public capital and one consumption tax rate, the multi-industry steady state then reproduces the single model's.

```{code-cell} ipython3
:tags: ["remove-input"]

rows = np.asarray(ov["io_matrix"])
io_m = pd.DataFrame(rows[: len(goods)] * k, index=goods, columns=ind)
io_m.insert(0, "budget share", al)
io_m.round(3)
```

```{code-cell} ipython3
:tags: ["remove-input"]

fd = pd.DataFrame(
    rows[len(goods) :],
    index=[
        "Government consumption",
        "Public infrastructure",
        "Private capital goods",
    ],
    columns=ind,
)
fd.loc["Exports (balancing)"] = ov["export_shares"]
fd.insert(
    0,
    "import share",
    ov["import_shares"][1:] + [np.nan],
)
fd.round(3).astype(object).where(fd.notna(), "")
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
- **Public infrastructure** uses the investment column's industry mix and import share, as the table has one investment column.
- **Contracted electricity exports** (cross-border sales and sales to data miners) are held at their first-year share of GDP in the model's units.

## Limits

- **Investment is below the rebased accounts and consumption above them.** Most of the gap is the single model's: households save less than the accounts show ({ref}`Chap_MacroCalib`). Construction, which supplies about half of investment, is correspondingly smaller than in the table.
- **Foreign capital flows out.** OG-Core sets foreign-owned capital at a share (`zeta_K`) of the gap between the capital firms would use at the world interest rate and what domestic savers own. With industries, that demand falls as investment, and with it construction, falls, while household wealth grows: foreign investment is negative in every year and foreign-owned capital turns negative within a few years (Ethiopians own capital abroad), while Ethiopia received net FDI inflows of USD 4.0 billion, 2.0 percent of GDP, in FY2024/25 (National Bank of Ethiopia, Annual Report 2024/25, Table 5.1). Matching the first-year foreign-owned share by raising `zeta_K` would enlarge the outflow, so it is left at the single model's value.
- **There is no real exchange rate.** Imports are perfect substitutes for domestic output, valued at domestic prices, and exports adjust in the table's mix to balance the foreign accounts.
- **The composition of each final demand is fixed over time** at the table's.
- **There is one wage for all industries,** so employment by industry follows labour income, not headcount.
