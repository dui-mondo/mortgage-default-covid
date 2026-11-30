# bls_state_unemployment

| | |
|---|---|
| **Asset type** | Table (CSV) |
| **Path** | `data/bls_state_unemployment.csv` |
| **Source** | U.S. Bureau of Labor Statistics (BLS) Public Data API v1 — Local Area Unemployment Statistics (LAUS) |
| **Built by** | `pull_bls_unemployment.py` |
| **Size** | 3,120 rows · 8 columns · 52 jurisdictions (50 states + DC + PR) · 60 months |
| **Coverage** | Jan 2018 to Dec 2022 |
| **Tags** | `macro` `unemployment` `bls` `laus` `state-level` `covid` |

## Description

Monthly, **seasonally adjusted** state unemployment rates (%) pulled from BLS to test whether local job losses explain the cross-state differences in COVID mortgage relief and default rates (where FHFA house prices did not).

## Provenance & Lineage

```
BLS Public Data API v1 (https://api.bls.gov/publicAPI/v1/timeseries/data/)
  -> Series IDs: LASST{FIPS}0000000000003
       LA  = Local Area Unemployment Statistics
       S   = Seasonally adjusted (not U = unadjusted)
       ST  = Statewide (2-digit FIPS + 11 zeros)
       03  = Unemployment rate (%)
  -> 3 POST batches (25 + 25 + 2 series; API v1 limit = 25 series/request)
  -> pull_bls_unemployment.py
  -> data/bls_state_unemployment.csv
```

*(Note: BLS bulk flat file `download.bls.gov/pub/time.series/la/la.data.3.AllStatesS` returns an Akamai bot-block page to automated clients, so the official public JSON API is used instead.)*

## Filtering & Cleaning Applied

Every `unemp_rate` value is the raw monthly number published by BLS (no smoothing, weighting, or aggregation in the CSV):

1. **Year range (in API request):** `2018`–`2022` to match the pre-COVID HPI baseline and Freddie Mac loan-performance window.
2. **Monthly periods only:** Kept `M01`–`M12` (excludes any `M13` annual-average rows).
3. **No state filtering:** All 50 states + DC + PR are retained; loan-count cutoffs (e.g., `300+` clean loans in Section 4) are applied in the notebook.
4. **Missing values:** 0 missing across all 50 states + DC. BLS returned `"-"` (footnote `N: Not available`, household survey suspended during COVID lockdown) for **PR** in `2020-03-01` and `2020-04-01`; stored as blank so pandas reads them as `NaN`.
5. **Join keys added:** Mapped 2-digit FIPS to USPS `state` and `state_name`, and formatted `period` as `YYYY-MM-01` to match `loans_monthly.parquet`.

## Schema

| Column | Type | Meaning |
|---|---|---|
| `state` | string | 2-letter USPS code (`AL`..`WY`, `DC`, `PR`) |
| `state_name` | string | Full state/territory name |
| `fips` | string | 2-digit state FIPS code (`01`..`56`, `72`) |
| `series_id` | string | Exact BLS LAUS series ID (`LASST{FIPS}0000000000003`) |
| `period` | date (`YYYY-MM-01`) | Reporting month |
| `year` | int | Calendar year (`2018`–`2022`) |
| `month` | int | Calendar month (`1`–`12`) |
| `unemp_rate` | float | Seasonally adjusted unemployment rate (%) |

## Section 4 Findings (`notebooks/01_explore_data.ipynb`, run 2026-11-30)

Tested across the same **44 states with 300+ clean loans** as the FHFA house-price check:

| Unemployment metric (BLS LAUS, SA) | vs. Relief % (Spearman ρ, p) | vs. Default % (Spearman ρ, p) |
|---|---:|---:|
| **Pre-COVID** (`unemp_pre_covid`: Feb 2020 rate) | 0.18 (p = 0.245, n.s.) | 0.24 (p = 0.119, n.s.) |
| **Peak shock** (`unemp_peak_jump`: Mar 2020–Feb 2021 max − Feb 2020) | 0.17 (p = 0.265, n.s.) | **0.44 (p = 0.002)** |
| **COVID-year average** (`unemp_covid_avg`: Mar 2020–Feb 2021 mean) | **0.56 (p < 0.001)** | **0.56 (p < 0.001)** |

### Key takeaways
- **Local job losses explain the state gap where house prices did not.** Sustained COVID-year unemployment correlates strongly with both relief % and default % (ρ = 0.56, p < 0.001), whereas state house-price changes showed no significant relationship (ρ −0.15 to 0.23, all n.s.).
- **The spike size tracked defaults only; the COVID-year average tracked both.** Michigan shows the split: one of the biggest jumps (**+18.9 pp**, auto shutdown) and a high average (**10.5%**), with above-median default (**0.80%** vs 0.55% median across the 44 states) but only middling relief (**7.1%** vs 6.3%). Nevada had both the biggest jump (**+26.1 pp**) and the highest average (**14.4%**) and leads on relief (15.2%) and default (1.39%). CA, NY, NJ and FL (averages **8.5% to 10.9%**) also top relief (11% to 13%).
- **Pre-COVID unemployment didn't predict who got hit.** Feb 2020 rates were not significant (ρ 0.18–0.24, n.s.; FL entered at 3.0% and still led relief at 13.1%).
- **Pricing / stress-testing takeaway:** Confirms COVID mortgage stress was an **income/job-loss shock**, not an equity shock. Because pre-crisis state unemployment did not foresee which states were hit, state concentration belongs in **macro stress-testing scenarios** rather than baseline origination pricing alone.

## Ready-to-Paste Slide Copy (for methodology deck)

> **Slide title:** Why did states differ? Local job losses, not home prices
>
> **Bullets:**
> - **House prices didn't explain it:** prices rose +19% to +60% through 2022 across states; rank correlations with relief and default were weak and not significant (ρ −0.15 to 0.23, 44 states).
> - **Sustained COVID-year unemployment did:** states with higher average unemployment from Mar 2020–Feb 2021 (BLS LAUS) had markedly higher **relief % (ρ = 0.56, p < 0.001)** and **default % (ρ = 0.56, p < 0.001)**.
> - **The spike tracked defaults, not relief:** the size of the first jump lined up with defaults only (ρ = 0.44). Michigan had one of the biggest jumps and above-average defaults, but only average relief. Nevada had both the biggest jump and the highest average, and led on both.
> - **Pre-COVID unemployment didn't foresee it:** Feb 2020 state rates weren't significant (ρ 0.18–0.24, n.s.).
>
> **How to say it (speaker notes):**
> "Earlier we saw that state was one of our top signals, but house prices couldn't explain why—prices went up almost everywhere. So I pulled monthly state unemployment from the BLS to test the job-loss story. That clicked immediately: states with higher average unemployment across the COVID year had significantly more forbearance and more defaults—a 0.56 rank correlation on both. What's interesting for an insurer is that *pre-COVID* unemployment in February 2020 didn't predict which states got hit, and the size of the first spike only lined up with defaults, not relief. Michigan had one of the biggest jumps and above-average defaults, but only average relief; the states that stayed high all year, like Nevada, California, New York, New Jersey and Florida, led on relief. That confirms COVID was an income shock, and tells you state risk belongs in macro stress-testing scenarios rather than just baseline unemployment at origination."
