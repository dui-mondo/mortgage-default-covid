# Analytical Notes: Credit-Risk Diagnostics, State Unemployment, and FICO Ablation

Notes on the questions, tests, corrections, and modeling decisions in `notebooks/01_explore_data.ipynb` for the Freddie Mac STACR COVID mortgage default study (`2019-HQA1` and `2019-HQA2`, 136,426 clean high-LTV loans, 902 COVID-adjusted defaults = 0.66% base rate).

---

## 0. Baseline Decisions

Before adding the credit-risk diagnostics, macro unemployment check, and FICO ablation, a few core rules were already set:

- **COVID-adjusted default target (Section 6):** Plain `90+ days late` flags 7,810 loans (5.72%) because approved forbearance still shows up as delinquency in 2020–21. Defining default as **90+ days late while not in forbearance** brings that down to 902 loans (0.66%).
- **Origination-only features (Sections 9–12):** Refreshed credit score (`upd_fico1`), current LTV (`eltv`), `fico_change`, and `equity_change` are excluded from all tests and models for two reasons:
  1. **Pricing consistency:** Mortgage insurers price at origination, so every section only uses what was known on day one.
  2. **Fair comparison:** Refreshed FICO mostly reflects pre-COVID payment consistency, so steady payers score high almost by definition and it partly restates the outcome. (This is not time leakage: `upd_fico1` is from Feb 2020, before the Mar 2020–Feb 2021 outcome window.)
- **No class balancing:** Both models train on the real 0.66% default rate so predicted probabilities stay calibrated for pricing. Class imbalance is evaluated with **PR-AUC** instead of resampling (logistic odds ratios are invariant to outcome-based sampling anyway).
- **Skipped:** Separate one-feature linear regressions per struggling group (`defaulted` vs `90+` vs `forbearance`) did not add anything beyond Sections 10 and 12.

### Open Questions After the Initial Pass

1. **Diagnostics:** Section 10 used Mann-Whitney U and chi-square with Bonferroni correction. Those work as a first pass, but are they enough for underwriting and pricing on 136k loans?
2. **State risk:** `state` ranked #2 in tree permutation importance (~23%), with NV, FL, CA, NY, and NJ well above the rest on relief and default, yet FHFA state house-price changes showed no correlation (Spearman ρ = −0.15 to 0.23, all n.s.). Did local job losses explain the gap?
3. **Origination FICO:** After dropping refreshed FICO, origination `fico` still led tree importance (~47%) and standalone IV (0.35). Does it add real lift beyond income/loan features, or is it redundant?

---

## 1. Credit-Risk Diagnostics (Section 11)

### Limits of Section 10 Alone

Section 10 (Mann-Whitney U for numerics, chi-square for categoricals, Bonferroni-corrected, with rank-biserial and Cramér's V effect sizes) left three gaps at `n = 136,426`:

1. **p-values saturate with large N:** Almost any tiny difference comes out statistically significant, so p-values do not measure how useful a feature is for pricing.
2. **Single rank stats hide non-linearities:** Mann-Whitney shows that defaulters have lower FICO on average, not that risk jumps sharply below 700, that loan size is J-shaped, or that DTI flattens past 45.
3. **Univariate tests miss interactions and confounding:** Looking at one variable at a time hides danger zones where two risks stack up (like low FICO + high DTI) and can mask signals when features correlate negatively.

### Approach: Keep Section 10, Add Section 11

Section 10 stays in because it is the only section that compares all three struggling groups (`defaulted`, `90+ days late`, `forbearance`) side by side against `paid normally`.

Section 11 adds the standard pre-scorecard checks before the logistic regression in Section 12:

- **Weight of Evidence (WoE):** $\ln(\%\text{ non-defaults} / \%\text{ defaults})$ per bucket (positive = safer than average; negative = riskier).
- **Information Value (IV):** Sample-size-invariant predictive power (`<0.02` useless, `0.02–0.10` weak, `0.10–0.30` medium, `0.30–0.50` strong, `>0.50` check for leakage).
- **1D default-rate curves** with 95% Wilson confidence intervals.
- **2D interaction grids** (`fico × dti`, `fico × orig_upb`, `fico × single_borrower`).

### Findings

#### 1. Standalone Predictive Power (IV)

| Strength tier | Feature | Bins | IV | Takeaway |
|---|---|---:|---:|---|
| **Strong (`0.30–0.50`)** | `fico` | 8 | **0.347** | Only strong standalone predictor; monotonic `0.30%` (`780+`) → `2.35%` (`<660`), nearly **8×** |
| **Medium (`0.10–0.30`)** | `orig_rate` | 7 | **0.166** | `0.35%` at `≤4.25%` up to `1.61%` at `>5.5%` |
| **Medium (`0.10–0.30`)** | `dti` | 6 | **0.124** | `0.32%` at `≤25` up to `0.90%` at `41–45` |
| **Medium (`0.10–0.30`)** | `state` | 40 | **0.114** | Slightly inflated by high cardinality (40 buckets) |
| **Weak (`0.02–0.10`)** | `orig_upb` | 6 | **0.066** | Non-linear J-shape weakens linear/univariate rank |
| **Weak (`0.02–0.10`)** | `single_borrower` | 2 | **0.029** | Masked by FICO mix (see below) |
| **Weak (`0.02–0.10`)** | `mi_pct` | 7 | **0.024** | Borderline weak |
| **Useless (`<0.02`)** | `channel`, `oltv`, `loan_age`, `prop_type`, `occupancy`, `first_time_buyer`, `loan_purpose` | 2–6 | **0.002–0.011** | `oltv` = **0.008**; equity did not separate defaulters |

#### 2. Non-Linear Shapes

- **`fico`:** Monotonic rise with a steep drop-off below 700 (`0.88%` at 700–719 → `1.28%` at 680–699 → `1.44%` at 660–679 → `2.35%` at `<660`).
- **`orig_upb`:** J-shaped. Small loans (`≤$150k`, `0.66%`) default slightly more than `$150–200k` (`0.48%`), before risk climbs above `$300k` (`0.83%`) and `$400k+` (`1.12%`).
- **`dti`:** Rises to `0.90%` at `41–45`, then flattens at `46+` (`0.86%`), likely due to stricter compensating-factor underwriting at the top DTI tier.
- **`oltv`:** Flat around the `0.66%` portfolio average across all high-LTV bands (`81–97%`).

#### 3. 2D Risk Grids

- **`fico × dti` (21× spread):** Ranges from **0.13%** (`780+` FICO & `≤30` DTI) to **2.71%** (`<660` FICO & `37–42` DTI). High DTI (`47+`) paired with `780+` FICO is still below the portfolio average (**0.56%**), while `<660` FICO with moderate-to-high DTI sits at **2.0–2.7%**.
- **`fico × orig_upb` (~20× spread):** Peaks at **3.92%** for `<660` FICO with `$300–400k` loans (`n = 586`) vs **0.20%** for `780+` FICO with `$225–300k` loans.

#### 4. Why `single_borrower` Jumped From Weak Univariate to #1 Odds Ratio

Earlier sections had an odd mismatch: `single_borrower` looked minor in univariate tests (Section 10 default rate `0.8%` vs `0.6%`; Section 11 IV = **0.029**) and near zero in tree permutation importance (Section 9), yet had the largest odds ratio (**OR 1.89** for two borrowers) in Section 12's logistic regression.

The 2D **`fico × single_borrower`** grid explains why:
- Single borrowers are heavily concentrated in the safest `780+` FICO bucket (`20.8k` single-borrower loans vs `9.6k` two-borrower loans; mean FICO `748` vs `737`), which hides their extra risk in univariate splits.
- Inside every FICO band, single borrowers default **1.3× to 2.2×** more often than two-borrower loans (e.g., `740–779`: **0.54%** vs **0.25%**; `<660`: **2.79%** vs **2.11%**).
- Once FICO is held fixed in Section 12, the dual-income cushion comes through cleanly.

---

## 2. State Unemployment Analysis (Section 4)

### Why Look Beyond House Prices

In Section 4, state rates varied widely: **NV** (15.2% relief, 1.39% default), **FL** (13.1%, 0.91%), **CA** (12.6%, 1.06%), **NY** (11.3%, 1.05%), and **NJ** (11.0%, 0.97%) stood far above the median.

FHFA House Price Index (HPI) changes across the **44 states with 300+ clean loans** (2018Q4–19Q4, 2019Q4–20Q4, and 2019Q4–22Q4) showed no significant relationship (**ρ = −0.15 to 0.23**, all `p > 0.13`). Home prices rose **+3% to +12%** during the COVID year and **+19% to +60%** through 2022 almost everywhere, matching the flat `oltv` result (IV 0.008) and sparse credit exits (106 loans).

Since the hardest-hit states were tourism/service economies (NV, FL) and early lockdown centers (NY, NJ, CA), the next hypothesis was local job losses.

### Data & Metrics

[`pull_bls_unemployment.py`](../pull_bls_unemployment.py) pulls monthly, **seasonally adjusted** state unemployment rates from the **BLS Local Area Unemployment Statistics (LAUS)** API (`LASST{FIPS}0000000000003`, 2018–2022, 50 states + DC + PR → `data/bls_state_unemployment.csv`, documented in [`docs/bls_state_unemployment.md`](bls_state_unemployment.md)).

- **Data note:** The BLS bulk flat file (`download.bls.gov`) returns an Akamai bot-block page to automated requests, so the script uses the official BLS Public Data API v1 in 3 batches (25 + 25 + 2 series), keeps monthly `M01`–`M12` rows only, and stores PR's two missing lockdown months (Mar–Apr 2020) as `NaN`.
- **Three metrics aligned to the loan window:**
  1. `unemp_pre_covid`: Feb 2020 unemployment rate (%) — pre-crisis labor market baseline.
  2. `unemp_peak_jump`: max monthly rate in Mar 2020–Feb 2021 minus Feb 2020 (pp) — size of the initial shutdown spike.
  3. `unemp_covid_avg`: mean monthly rate across Mar 2020–Feb 2021 (%) — sustained joblessness over the 12-month outcome window.

### Results Across the 44 States (300+ Clean Loans)

| Unemployment metric (BLS LAUS, SA) | vs. Relief % (Spearman ρ, p) | vs. Default % (Spearman ρ, p) |
|---|---:|---:|
| **Pre-COVID** (`unemp_pre_covid`: Feb 2020) | 0.18 (`p = 0.245`, n.s.) | 0.24 (`p = 0.119`, n.s.) |
| **Peak shock** (`unemp_peak_jump`: max − Feb 2020) | 0.17 (`p = 0.265`, n.s.) | **0.44 (`p = 0.002`)** |
| **COVID-year average** (`unemp_covid_avg`: Mar 2020–Feb 2021 mean) | **0.56 (`p < 0.001`)** | **0.56 (`p < 0.001`)** |

### Correction to the Initial Interpretation

An earlier draft summarized the peak-vs-average split as "duration beat the one-month spike because states like MI/IN bounced back fast."

Checking the raw state numbers showed that was wrong:
- **Michigan did not bounce back fast.** Its COVID-year average was **10.5%**, right next to **New York's 10.6%**.
- The actual pattern is simpler: **the size of the initial spike tracked defaults only (`ρ = 0.44, p = 0.002`), while the COVID-year average tracked both relief and defaults (`ρ = 0.56, p < 0.001` for both).**
  - **Michigan** had one of the largest initial jumps (**+18.9 pp**, auto shutdown) and a high average (**10.5%**), with above-median defaults (**0.80%** vs 0.55% median) but middling relief (**7.1%** vs 6.3% median).
  - **Nevada** had both the biggest jump (**+26.1 pp**) and the highest sustained average (**14.4%**), leading both relief (**15.2%**) and default (**1.39%**).
  - **CA, NY, NJ, and FL** (averages **8.5% to 10.9%**) also topped relief (**11% to 13%**).

### Takeaway

1. COVID mortgage stress was an **income / job-loss shock**, not a home-equity shock.
2. Pre-crisis state unemployment (Feb 2020) did not predict which states got hit (e.g., **Florida entered at 3.0%** and still led relief at **13.1%**).
3. Geographic exposure belongs in **macro stress-testing scenarios** rather than baseline origination pricing based on pre-crisis state unemployment.

---

## 3. Origination FICO Ablation (Section 12b)

### Motivation

After dropping refreshed FICO (`upd_fico1`), origination `fico` still drove ~47% of tree permutation importance and 0.347 IV. Two checks were worth running:

1. Does origination `fico` add real out-of-sample lift beyond income/loan traits (`dti`, `orig_upb`, `single_borrower`, `orig_rate`)?
2. How do the other coefficients shift if `fico` is removed, and if `orig_rate` (which lenders price off credit score) is also removed?

### Setup

Out-of-sample ablation on the **train `19HQA1` → test `19HQA2`** split (test base rate / random PR-AUC = **0.0066**):

- **Tree (`HistGradientBoostingClassifier`):** `With FICO (baseline)`, `Without FICO`, `Without FICO & orig_rate`, `FICO only`.
- **Logistic Regression (`statsmodels`):** `With FICO (baseline)`, `Without FICO`, `Without FICO & orig_rate`, tracking both OOS metrics and full-sample odds ratios.

### Results

#### Out-of-Sample Performance (`train 19HQA1 → test 19HQA2`)

| Model | Feature set | OOS PR-AUC | Lift vs. random | OOS ROC-AUC | Pseudo R² |
|---|---|---:|---:|---:|---:|
| **Tree (HGB)** | With FICO (baseline) | **0.0162** | **2.47×** | **0.6597** | — |
| **Tree (HGB)** | Without FICO | 0.0114 | 1.74× | 0.6333 | — |
| **Tree (HGB)** | Without FICO & `orig_rate` | 0.0092 | 1.39× | 0.5966 | — |
| **Tree (HGB)** | FICO only | 0.0122 | 1.85× | 0.6293 | — |
| **Logistic** | With FICO (baseline) | **0.0169** | **2.58×** | **0.7057** | **0.0514** |
| **Logistic** | Without FICO | 0.0128 | 1.94× | 0.6524 | 0.0291 |
| **Logistic** | Without FICO & `orig_rate` | 0.0096 | 1.46× | 0.6028 | 0.0159 |

#### Logistic Odds Ratio Shifts (`>1` safer / more likely to pay; `<1` riskier)

| Feature | With FICO (baseline) | Without FICO | Without FICO & `orig_rate` | Effect |
|---|---:|---:|---:|---|
| `fico` | **1.77** | — | — | Removed |
| `single_borrower=N` (2 borrowers) | **1.89** | 1.53 | 1.45 | Suppressed (single borrowers have higher avg FICO: 748 vs 737) |
| `orig_rate` | **0.86** | **0.67** | — | Absorbs FICO as a proxy (`corr(fico, orig_rate) = -0.35`) |
| `dti` | **0.77** | 0.76 | 0.73 | Stable |
| `orig_upb` | **0.77** | 0.80 | 0.83 | Stable |
| `mi_pct` | 0.89 | 0.89 | 0.90 | Stable |
| `oltv` | 0.97 | 1.02 | 0.98 | Remains noise |

### Decision: Keep Origination `fico`

1. **Complementary lift:** Dropping `fico` cuts tree test PR-AUC by ~30% (`0.0162 → 0.0114`, lift `2.47× → 1.74×`) and drops logistic OOS ROC-AUC from **0.7057** to **0.6524** (pseudo R² `0.0514 → 0.0291`). Neither `fico` alone (`0.0122`) nor non-`fico` features alone (`0.0114`) matches the combined model (`0.0162`).
2. **Avoids proxy distortion on `orig_rate`:** Since rates are priced off credit score (`corr = -0.35`), removing `fico` forces `orig_rate` to act as a noisy stand-in (`OR 0.86 → 0.67`). Dropping both collapses OOS ROC-AUC to ~0.60 in both models.
3. **Preserves the two-borrower estimate:** Because single borrowers average higher origination FICO (`748` vs `737`), dropping `fico` shrinks the two-borrower OR from **1.89** to **1.53** (`1.45` without rate). Meanwhile `dti` (`0.77 → 0.76`) and `orig_upb` (`0.77 → 0.80`) stay stable.
4. **Logistic beats default GBDT out-of-sample:** On this rare-event split (~468 train / ~434 test defaults), logistic regression beat the default tree on unseen `19HQA2` loans (**0.7057 vs 0.6597 ROC-AUC**; **0.0169 vs 0.0162 PR-AUC**), showing that low-variance parametric models generalize well when defaults are sparse.

---

## 4. Summary Table

| Step | Question | What was done | Key finding | Decision |
|---|---|---|---|---|
| **Origination-only scope** | Day-one risk or pre-COVID payment momentum? | Dropped `upd_fico1` & `eltv` across Sections 9–12 | Models retain most signal (`PR-AUC 0.016` vs `0.022`); fair, pricing-aligned comparison | Keep all modeling strictly origination-only |
| **Diagnostics (Sec 10 → 11)** | Are Mann-Whitney / chi-square p-values enough on 136k loans? | Kept Sec 10 for 3-group view; added Sec 11 WoE, IV, 1D Wilson curves, 2D grids | `fico` is only strong standalone IV (0.35); non-linear cliffs/J-shapes; 20–21× 2D corners; FICO mix hides single-borrower risk | Use Sec 11 as the credit-risk bridge into Sec 12 |
| **State unemployment (Sec 4)** | House prices didn't explain state risk; did local job losses? | Pulled BLS LAUS monthly SA unemployment (`2018–2022`), tested 3 metrics across 44 states | COVID-year avg tracks both relief & default (`ρ = 0.56, p < 0.001`); peak jump tracks default only (`ρ = 0.44`); Feb 2020 n.s. | Put state exposure in **macro stress testing**, not baseline origination pricing |
| **FICO ablation (Sec 12b)** | Should origination `fico` stay in the models? | OOS ablation (`HQA1 → HQA2`) on Tree + Logistic, +/- `fico`, +/- `orig_rate` | Dropping `fico` loses ~30% tree PR-AUC, inflates `orig_rate` (`0.86 → 0.67`), and masks 2-borrower cushion (`1.89 → 1.53`); Logistic beats Tree OOS (`0.706` vs `0.660`) | **Keep origination `fico`**; use calibrated parametric / WoE models alongside trees |

---

## 5. Next Steps

- **Out-of-time validation:** Test the PD model on a later reporting period (cross-deal `19HQA1 → 19HQA2` validation is complete).
- **Loss Given Default (LGD) & Expected Loss:** Model loss severity on credit exits (noting the small `n = 106` sample), then combine `PD × LGD × Exposure`.
- **Optional granularity upgrade:** Keep `zip3` in `load_lld.py` / `loans_monthly.parquet` for loan-level ZIP3 HPI checks.
- **Pre-public hygiene:** Clear raw loan-row outputs (e.g., `df.head()` preview, Section 8 single-loan lookup) before making the repo public to respect Freddie Mac data redistribution terms.
