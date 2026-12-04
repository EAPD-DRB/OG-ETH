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

The multi-industry version of OG-ETH splits the economy into {glue:text}`M` industries and {glue:text}`I` consumption goods. It changes only what differs by industry or good. Demographics, preferences, debt, the income and payroll taxes and the open-economy settings are the single-industry model's.

- The values are in `ogeth_multi_industry_parameters.json`. `examples/run_og_eth_multi_industry.py` loads it after the single-industry file.
- `python -m ogeth.input_output` rebuilds it from the data (about a second); a test checks that the result matches the packaged file.
- It needs OG-Core changes that are still open pull requests (PSLmodels/OG-Core#1308): government consumption, public infrastructure and private capital goods bought from several industries, and trade by industry. The pinned OG-Core includes them.

OG-Core's documentation describes [firms](https://pslmodels.github.io/OG-Core/content/theory/firms.html) and [households](https://pslmodels.github.io/OG-Core/content/theory/households.html) with several industries and goods.

## Industries and goods

**Industries:** Agriculture, Manufacturing (with mining), Electricity, Water, Trade and transport, Services, Construction. Electricity and water are separate so that prices from the CLEWs energy model reach them directly. Construction is the last industry in OG-Core's order.

**Goods:** Food, Electricity, Fuels, Water, Other non-durables, Durables, Services.

Households buy goods; each good is made from several industries' output. Government consumption, public infrastructure and private capital goods are also bought from several industries, and exports come from several industries.

## Data

| File in `ogeth/data` | Source | Used for |
|---|---|---|
| `IFPRI_SAM_ETH_2022_SAM.csv` | IFPRI 2022 Social Accounting Matrix for Ethiopia ({cite}`IFPRI:2024`) | What each industry buys and sells, household spending, wages and profits |
| `mons_rebased_gva_by_activity_fy2024_25.csv`, `mons_rebased_gdp_fy2024_25.csv` | Ministry of National Strategy, rebased national accounts FY2024/25, Tables 4 and 5 ({cite}`MoNS:2026`) | Industry sizes and the split of GDP |
| `ilostat_employment_by_status_activity_2021.csv` | [ILOSTAT](https://rplumber.ilo.org/data/indicator/?id=EMP_TEMP_SEX_STE_ECO_NB_A&ref_area=ETH&format=.csv), Labour Force and Migration Survey 2021 | Self-employed per employee in each industry |
| `unsd_electricity_balance_2022_2023.csv` | [UN energy statistics](https://data.un.org/legacy/ws/rest/data/UNSD,DF_UNDATA_ENERGY,1.2/A.231.7000./?startPeriod=2010), electricity, 2022–2023 | Electricity use by households, industry and services |
| Figures in `ogeth/input_output.py` | Electricity utility results for FY2024/25 reported by [Capital Ethiopia](https://capitalethiopia.com/?p=81837), [The Reporter](https://www.thereporterethiopia.com/46475/) and [2merkato](https://www.2merkato.com/news/energy-and-mining/8577-ethiopian-electric-power-generates-over-birr-75-billion-in-revenue-for-2024/25-fiscal-year); [National Bank of Ethiopia, Annual Report 2024/25](https://nbe.gov.et/wp-content/uploads/2026/07/Annual-Report-2024-2025.pdf): exports by item (Tables 5.3 and 5.7) and electricity exported (Table 5.4) | Electricity sales; exports by item |

**Bringing the table to FY2024/25.** The IFPRI table describes how Ethiopia produced in 2010/11, on the old national accounts. It is adjusted as little as possible to the rebased FY2024/25 accounts: value added by industry, consumption, investment, government spending, exports and net exports.

- **Electricity.** The table's electricity sales imply a price several times what the utility charges, so electricity is set from the utilities' sales and the UN energy balance. The rebased accounts put electricity and water together at {glue:text}`ew_rebased` billion birr, far more than the utilities' sales support. Electricity's value added is therefore {glue:text}`elec_va_bn` billion birr, from those sales; water keeps its share in the IFPRI table ({glue:text}`water_va_bn` billion birr); the other industries share the difference (about 2 percent more each).
- **Exports** are the National Bank's figures by item. Gold, {glue:text}`gold_share` percent of merchandise exports after the 2024 reforms, was almost absent from the table's exports. An item that covers several goods is split in the table's proportions; the list is in `ogeth/input_output.py`. Electricity sold abroad and to data miners is set from the utility's figures; the 8,580 GWh they imply match the 8,570 GWh of electricity exports in the National Bank's Table 5.4.

## How each parameter is set

| Parameter | What it is | How it is set |
|---|---|---|
| `alpha_c` | Share of each good in household spending | Household purchases plus own production, from the adjusted table |
| `io_matrix` | How much of each industry's output goes into each good, and into government consumption, public infrastructure and private capital goods | Traced through the adjusted table, imports and product taxes taken out. The table has one investment column, so infrastructure and private capital share a row |
| `import_shares` | Imported share of consumption, government consumption, infrastructure and private capital | Imports in each, directly and through domestic inputs, from the adjusted table |
| `export_shares` | Each industry's share of exports | Exports traced to value added by industry, without the contracted electricity sales |
| `fixed_exports` | Electricity sold abroad and to data miners | At its share of first-year GDP |
| `c_min` | Subsistence floor | On food, costing the same as the single model's floor ({ref}`Chap_HouseholdCalib`) |
| `tau_c` | Consumption tax by good | The table's differences between goods, around the single model's rate, scaled (by {glue:text}`tau_c_scale`) so collections match FY2024/25 |
| `adjustment_factor_for_cit_receipts` | Business tax collections over the statutory rate | The single model's, scaled (by {glue:text}`cit_scale`) so collections match FY2024/25 |
| `gamma` | Private capital's share of income by industry | The table's capital income, counting the self-employed's income as labour as the single model does ({ref}`Chap_FirmCalib`); the shares average the single model's {glue:text}`gamma_single` over the table's industries |
| `gamma_g` | Public capital's share | The single model's, in every industry |
| `Z` | Productivity by industry | Set so that every industry's price is one in FY2024/25 (below) |

**Why prices are one in FY2024/25.** The table is in birr, while OG-Core reads its rows as quantities. The two agree only when every industry's price is one, so productivity by industry is set to make first-year prices one, as is usual for models built on a social accounting matrix. Only productivity across industries changes; the economy's average is the single model's.

The `io_matrix` rows are scaled by a constant so that the single model's preference parameters (`chi_n`, `chi_b`) carry over unchanged.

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

- **Fuels** are households' firewood and charcoal plus {glue:text}`petroleum`% of their chemicals and petroleum purchases (kerosene, LPG, petrol).
- **Electricity value added** is {glue:text}`elec_va`% of the industry's output, plausible for a hydro-based utility. The cross-border price (6.5 US cents per kWh) and the data-mining tariff (3.14) are assumptions.
- **The self-employed's income** counted as labour is at most {glue:text}`kappa` of each industry's capital income.
- **Public administration, education and health** have a capital share of 0.15, public capital included.
- **No industry's private capital share is below {glue:text}`floor`.**
- **Visitors' spending** (travel exports) is hotels and restaurants.
- **Contracted electricity exports** are held at their first-year share of GDP.

## Limits

- **Investment is below the rebased accounts and consumption above them.** Households save less than the accounts show ({ref}`Chap_MacroCalib`), and OG-Core has no place for firms' retained earnings. Construction, which supplies about half of investment, is smaller than in the table.
- **Foreign capital flows out.** OG-Core sets foreign-owned capital at a share (`zeta_K`) of the gap between the capital firms would use at the world interest rate and what domestic savers own. With less investment and construction that gap is smaller, and it closes as household wealth grows: foreign investment is negative in every year and foreign-owned capital turns negative within a few years, while Ethiopia received net FDI of USD 4.0 billion, 2.0 percent of GDP, in FY2024/25 (National Bank of Ethiopia, Annual Report 2024/25, Table 5.1). Raising `zeta_K` would enlarge the outflow, so it stays at the single model's value.
- **Adjusting the table to the export data moves other entries.** Gold exports come partly out of mining's sales to construction, and transport that is no longer exported goes to construction's inputs. Mining is one product in the table, gold and quarrying together.
- **Water's value added** is its share in the IFPRI table, about twice electricity's; it has not been checked against the water utilities' accounts.
- **There is no real exchange rate.** Imports are perfect substitutes for domestic goods, and exports in the table's mix balance the foreign accounts.
- **Each final demand's composition is fixed over time,** and **one wage** holds across industries, so employment by industry follows labour income, not headcount.
