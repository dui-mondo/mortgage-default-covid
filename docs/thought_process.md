# Analytical Thought Process: From Revised Tests to Unemployment to FICO Evaluation

This document records the sequence of questions, critiques, experiments, self-corrections, and modeling decisions made across `notebooks/01_explore_data.ipynb` for the Freddie Mac STACR COVID mortgage default study (`2019-HQA1` and `2019-HQA2`, **136,426** clean high-LTV loans, **902** COVID-adjusted defaults = **0.66%** base rate).

---

## 0. Starting Point: Decisions Locked In Before This Round

Before revising the statistical tests, adding macro unemployment, and running the FICO ablation, several core design choices were already established:

- **COVID-adjusted default target (Section 6):** Plain `90+ days late` flags **7,810 loans (5.72%)** because approved forbearance shows up as delinquency in 2020–21. Defining default as **90+ days late while *not* in forbearance** isolates **902 loans (0.66%)**—cutting a ~9× overcount.
- **Origination-only features everywhere (Sections 9–12):** Refreshed credit score (`upd_fico1`), current LTV (`eltv`), `fico_change`, and `equity_change` were dropped from *all* tests and models (including Section 10) for two reasons:
  1. **Pricing consistency:** Mortgage insurers price on day one, so every section answers what could have been known at origination.
  2. **A fair comparison:** Refreshed FICO largely reflects pre-COVID payment consistency; steady payers score high almost by definition, so comparing groups on it partly restates the outcome rather than explaining it. *(Note: this is **not** time leakage—`upd_fico1` is a Feb 2020 snapshot prior to the Mar 2020–Feb 2021 outcome window.)*
- **No class balancing:** Both models train on the true **0.66%** default rate so predicted probabilities remain calibrated for insurance pricing. Rarity is handled via **PR-AUC** rather than oversampling/undersampling (and logistic odds ratios are invariant to outcome-based sampling anyway).
- **Rejected detour:** Running separate one-feature linear regressions per struggling group (`defaulted` vs `90+` vs `forbearance`) was rejected as redundant noise.

### Three Open Questions Driving This Phase

At that point, the baseline results left three concrete gaps:

1. **Test methodology gap:** Section 10 used Mann-Whitney U and chi-square + Bonferroni. Were those the right diagnostic tools for underwriting and mortgage-insurance pricing on 136k loans?
2. **Unexplained state risk:** `state` ranked #2 in tree permutation importance (~23%), with NV, FL, CA, NY, and NJ far ahead on relief and default—yet FHFA state house-price changes showed **zero correlation** (Spearman ρ = −0.15 to 0.23, all n.s.). If home prices didn't explain state differences, did local job losses?
3. **Origination FICO's role:** Having dropped *refreshed* FICO, origination `fico` still dominated tree importance (~47%) and standalone IV (0.35). Should origination `fico` stay in the models, or is it redundant with / distorting other underwriting signals?

---

## 1. Revised Tests: From Significance Tests (Section 10) to Credit-Risk Diagnostics (Section 11)

### The Problem With Relying on Section 10 Alone

Section 10 (Mann-Whitney U for numerics, chi-square for categoricals, Bonferroni-corrected, with rank-biserial / Cramér's V effect sizes) was a sound first statistical pass, but it left **three practical gaps** for a 136k-loan pricing problem:

1. **p-values inflate with sample size:** At `n = 136,426`, even tiny, economically useless differences come out "statistically significant." A p-value cannot grade how *predictive* a feature is.
2. **A single rank statistic hides *where* risk jumps:** Mann-Whitney tells us "defaulters have lower FICO," not that default risk hits a cliff below 700, or that loan size is J-shaped, or that DTI flattens above 45.
3. **Univariate tests cannot show compounding risk or confounding:** Testing one feature at a time misses danger corners where two traits stack up (e.g., low FICO *and* high DTI) and can mask real signals when two predictors are negatively correlated.

### Decision: Keep Section 10, Add Section 11 Before Logistic Regression

Rather than deleting Section 10, we kept it—because it demonstrates formal non-parametric hypothesis testing with multiple-testing correction and is the **only section comparing all three struggling groups** (`defaulted`, `90+ days late`, `forbearance`) side by side against `paid normally`.

We then added **Section 11** using the four standard tools credit-risk teams run before fitting a scorecard or logistic model (Section 12):

- **Weight of Evidence (WoE):** $\ln(\%\text{ non-defaults} / \%\text{ defaults})$ per bucket (positive = safer than portfolio average; negative = riskier).
- **Information Value (IV):** A sample-size-invariant predictive power grade (`<0.02` useless · `0.02–0.10` weak · `0.10–0.30` medium · `0.30–0.50` strong · `>0.50` check for leakage).
- **Empirical 1D default-rate curves** with 95% Wilson confidence intervals.
- **2D interaction grids** (`fico × dti`, `fico × orig_upb`, `fico × single_borrower`).

### What the Revised Diagnostics Revealed

#### 1. Clean Standalone Predictive Hierarchy (IV)

| Strength tier | Feature | Bins | IV | Takeaway |
|---|---|---:|---:|---|
| **Strong (`0.30–0.50`)** | `fico` | 8 | **0.347** | Only strong standalone predictor; monotonic `0.30%` (`780+`) → `2.35%` (`<660`), nearly **8×** |
| **Medium (`0.10–0.30`)** | `orig_rate` | 7 | **0.166** | `0.35%` at `≤4.25%` up to `1.61%` at `>5.5%` |
| **Medium (`0.10–0.30`)** | `dti` | 6 | **0.124** | `0.32%` at `≤25` up to `0.90%` at `41–45` |
| **Medium (`0.10–0.30`)** | `state` | 40 | **0.114** | Slightly boosted by high cardinality (40 buckets) |
| **Weak (`0.02–0.10`)** | `orig_upb` | 6 | **0.066** | Non-linear J-shape weakens linear/univariate rank |
| **Weak (`0.02–0.10`)** | `single_borrower` | 2 | **0.029** | Masked by FICO mix (see paradox below) |
| **Weak (`0.02–0.10`)** | `mi_pct` | 7 | **0.024** | Borderline weak |
| **Useless (`<0.02`)** | `channel`, `oltv`, `loan_age`, `prop_type`, `occupancy`, `first_time_buyer`, `loan_purpose` | 2–6 | **0.002–0.011** | `oltv` = **0.008**; equity didn't separate defaulters |

#### 2. Non-Linear Risk Shapes Missed by Single Slopes

- **`fico`:** Smooth monotonic climb with a sharp **hockey-stick cliff below 700** (`0.88%` at 700–719 → `1.28%` at 680–699 → `1.44%` at 660–679 → `2.35%` at `<660`).
- **`orig_upb`:** **J-shaped**—small loans (`≤$150k`, `0.66%`) actually default slightly *more* than `$150–200k` (`0.48%`), before risk climbs steeply above `$300k` (`0.83%`) and `$400k+` (`1.12%`).
- **`dti`:** Climbs steadily to `0.90%` at `41–45`, then **flattens at `46+` (`0.86%`)**, likely reflecting stricter compensating-factor underwriting required at the top DTI tier.
- **`oltv`:** Flat right around the `0.66%` portfolio average across all high-LTV bands (`81–97%`).

#### 3. Compounding Danger Corners in 2D Grids

- **`fico × dti` (21× spread):** Ranges from **0.13%** (`780+` FICO & `≤30` DTI) to **2.71%** (`<660` FICO & `37–42` DTI). Notably, high DTI (`47+`) paired with `780+` FICO is still *safer than the portfolio average* (**0.56%**), whereas `<660` FICO with moderate-to-high DTI sits consistently at **2.0–2.7%**.
- **`fico × orig_upb` (~20× spread):** Peaks at **3.92%** for `<660` FICO with `$300–400k` loans (`n = 586`) vs **0.20%** for `780+` FICO with `$225–300k` loans.

#### 4. Resolving the Single-Borrower Paradox (The Bridge From Section 10 to Section 12)

A major puzzle across earlier sections was why `single_borrower` looked trivial in univariate tests (Section 10 default rate `0.8%` vs `0.6%`; Section 11 standalone **IV = 0.029**) and near zero in tree permutation importance (Section 9), yet jumped to the **#1 odds ratio (`OR 1.89`)** in Section 12's multivariate logistic regression.

The 2D **`fico × single_borrower`** grid resolved this directly:
- Single borrowers are disproportionately concentrated in the safest **`780+` FICO tier** (`20.8k` single-borrower loans vs `9.6k` two-borrower loans; mean FICO `748` vs `737`). That compositional tilt hides their extra risk in univariate views.
- Inside **every single FICO band**, single borrowers default **1.3× to 2.2×** more often than two-borrower loans (e.g., `740–779`: **0.54%** vs **0.25%**; `<660`: **2.79%** vs **2.11%**).
- Once FICO is held constant—as in Section 12's regression—the dual-income cushion surfaces cleanly as the strongest effect.

---

## 2. State Unemployment Analysis: Testing the Job-Loss Explanation (Section 4)

### The Open Puzzle After the House-Price Check

In Section 4, state differences were stark: **NV** (15.2% relief, 1.39% default), **FL** (13.1%, 0.91%), **CA** (12.6%, 1.06%), **NY** (11.3%, 1.05%), and **NJ** (11.0%, 0.97%) far exceeded the rest of the country.

When we tested **FHFA House Price Index (HPI)** changes across the **44 states with 300+ clean loans** (pre-COVID 2018Q4–19Q4, COVID year 2019Q4–20Q4, and through 2022 2019Q4–22Q4), every Spearman correlation was weak and statistically insignificant (**ρ = −0.15 to 0.23**, all `p > 0.13`). Home prices rose **+3% to +12%** during the COVID year and **+19% to +60%** through 2022 almost everywhere—meaning borrowers kept equity, which also aligned with flat `oltv` (IV 0.008) and sparse losses (106 credit exits).

**Working hypothesis:** Because high-relief states were tourism/service hubs (NV, FL) and early lockdown centers (NY, NJ, CA), **local job losses—not home prices—drove the state spread.**

### Data Sourcing & Metric Design

To test this directly, we built [`pull_bls_unemployment.py`](../pull_bls_unemployment.py) to pull monthly, **seasonally adjusted** state unemployment rates from the **BLS Local Area Unemployment Statistics (LAUS)** dataset (`LASST{FIPS}0000000000003`, 2018–2022, 50 states + DC + PR → `data/bls_state_unemployment.csv`, documented in [`docs/bls_state_unemployment.md`](bls_state_unemployment.md)).

- **Engineering note:** The BLS bulk flat file (`download.bls.gov`) returned an Akamai bot-block page to automated clients, so we switched to the official **BLS Public Data API v1** in 3 batches (25 + 25 + 2 series), kept monthly `M01`–`M12` rows only, and stored PR's two missing lockdown months (Mar–Apr 2020, household survey suspended) as `NaN`.
- **Three time-aligned labor-market metrics** matched to our exact loan cohort window:
  1. `unemp_pre_covid`: Feb 2020 unemployment rate (%) — *was the state's labor market already weak before COVID?*
  2. `unemp_peak_jump`: max monthly rate in Mar 2020–Feb 2021 minus Feb 2020 (pp) — *how severe was the initial shutdown spike?*
  3. `unemp_covid_avg`: mean monthly rate across Mar 2020–Feb 2021 (%) — *how sustained was joblessness over the 12-month outcome window?*

### Results Across the Same 44 States (300+ Clean Loans)

| Unemployment metric (BLS LAUS, SA) | vs. Relief % (Spearman ρ, p) | vs. Default % (Spearman ρ, p) |
|---|---:|---:|
| **Pre-COVID** (`unemp_pre_covid`: Feb 2020) | 0.18 (`p = 0.245`, n.s.) | 0.24 (`p = 0.119`, n.s.) |
| **Peak shock** (`unemp_peak_jump`: max − Feb 2020) | 0.17 (`p = 0.265`, n.s.) | **0.44 (`p = 0.002`)** |
| **COVID-year average** (`unemp_covid_avg`: Mar 2020–Feb 2021 mean) | **0.56 (`p < 0.001`)** | **0.56 (`p < 0.001`)** |

### Important Self-Correction During Interpretation

Our **initial write-up** (in commit `567b7b2f`, subsequently reverted and revised) summarized the peak-vs-average split as *"duration beat the one-month spike, because states like MI/IN bounced back fast."*

Checking the underlying state numbers caught an error in that narrative:
- **Michigan did *not* bounce back fast**—its COVID-year average was **10.5%**, virtually identical to **New York's 10.6%**.
- What the data actually show is a cleaner split: **the size of the initial spike tracked defaults only (`ρ = 0.44, p = 0.002`), while the COVID-year average tracked both relief and defaults (`ρ = 0.56, p < 0.001` for both).**
  - **Michigan** had one of the largest initial jumps (**+18.9 pp**, auto shutdown) and a high average (**10.5%**), resulting in **above-median defaults (0.80% vs 0.55% median)** but only **middling relief (7.1% vs 6.3% median)**.
  - **Nevada** had both the biggest jump (**+26.1 pp**) and the highest sustained average (**14.4%**), leading both relief (**15.2%**) and default (**1.39%**).
  - **CA, NY, NJ, and FL** (COVID-year averages **8.5% to 10.9%**) also topped relief (**11% to 13%**).

### Pricing & Stress-Testing Takeaway

1. **Confirmed mechanism:** COVID mortgage stress was an **income / job-loss shock**, not a home-equity shock.
2. **Pre-crisis baseline didn't foresee the shock:** Feb 2020 unemployment had no significant relationship with relief or default (e.g., **Florida entered at 3.0%** and still led relief at **13.1%**).
3. **Practical implication for insurers:** Baseline state unemployment at origination is not a reliable predictor of which states will be hit next. Instead, geographic concentration belongs in **macro stress-testing scenarios** (mapping portfolio state weights to stressed unemployment paths).

---

## 3. The FICO Evaluation / Ablation: Should Origination `fico` Stay in the Model? (Section 12b)

### Why We Tested This

Earlier, we removed **refreshed FICO (`upd_fico1`)** because it is observed after pricing and largely restates pre-COVID payment consistency. That naturally prompted a sanity check on **origination `fico`** itself:

- Origination `fico` is measured on day one and is standard in mortgage insurance pricing.
- However, because it dominates tree permutation importance (~47%) and standalone IV (0.347), we wanted to verify:
  1. Does origination `fico` add genuine **complementary lift** beyond income/loan characteristics (`dti`, `orig_upb`, `single_borrower`, `orig_rate`), or is it largely replaceable?
  2. How do the other feature coefficients behave if we drop `fico`—and if we also drop `orig_rate` (since lenders price mortgage rates directly off credit scores)?

### Experimental Design (Section 12b)

We ran a compact out-of-sample ablation on the exact **train `19HQA1` → test `19HQA2`** split (test base rate / random PR-AUC = **0.0066**), comparing both model families across nested feature sets:

- **Tree (`HistGradientBoostingClassifier`):** `With FICO (baseline)`, `Without FICO`, `Without FICO & orig_rate`, and `FICO only`.
- **Logistic Regression (`statsmodels`):** `With FICO (baseline)`, `Without FICO`, and `Without FICO & orig_rate`, tracking both out-of-sample metrics and full-sample odds ratios.

### Ablation Results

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

| Feature | With FICO (baseline) | Without FICO | Without FICO & `orig_rate` | What happened? |
|---|---:|---:|---:|---|
| `fico` | **1.77** | — | — | Removed |
| `single_borrower=N` (2 borrowers) | **1.89** | 1.53 | 1.45 | **Suppressed** (single borrowers have higher avg FICO: 748 vs 737) |
| `orig_rate` | **0.86** | **0.67** | — | **Inflated proxy** (`corr(fico, orig_rate) = -0.35`) |
| `dti` | **0.77** | 0.76 | 0.73 | Stable — independent income-cushion signal |
| `orig_upb` | **0.77** | 0.80 | 0.83 | Stable — independent loan-size signal |
| `mi_pct` | 0.89 | 0.89 | 0.90 | Stable |
| `oltv` | 0.97 | 1.02 | 0.98 | Remains noise |

### Verdict: Keep Origination `fico`

The ablation settled the question on four grounds:

1. **Real, complementary lift (not redundancy):** Dropping `fico` cuts tree test PR-AUC by **~30%** (`0.0162 → 0.0114`, lift `2.47× → 1.74×`) and drops logistic OOS ROC-AUC from **`0.7057` to `0.6524`** (pseudo R² `0.0514 → 0.0291`). Neither `fico` alone (`0.0122` PR-AUC) nor all non-`fico` features alone (`0.0114`) matches the combined model (`0.0162`)—credit history and income cushion capture distinct dimensions of default risk.
2. **Prevents omitted-variable proxy distortion on `orig_rate`:** Because lenders price rates off credit scores (`corr(fico, orig_rate) = -0.35`), removing `fico` forces `orig_rate` to absorb it as a noisy proxy (`OR 0.86 → 0.67`). Dropping both `fico` and `orig_rate` collapses OOS ROC-AUC to **`~0.60`** in both models.
3. **Prevents masking of the two-borrower cushion:** Because single borrowers average higher origination FICO (`748` vs `737`), dropping `fico` shrinks the two-borrower odds ratio from **`1.89` down to `1.53`** (`1.45` without rate). Keeping `fico` is necessary to estimate the true dual-earner effect cleanly—the exact multivariate mirror of Section 11's 2D `fico × single_borrower` finding. Meanwhile `dti` (`0.77 → 0.76`) and `orig_upb` (`0.77 → 0.80`) barely move, confirming they measure independent budget strain.
4. **Bonus finding—simple logistic regression beats the default GBDT out-of-sample:** On this rare-event cohort (~468 train / ~434 test defaults), the simple logistic regression outperformed the default gradient-boosted tree on unseen `19HQA2` loans (**`0.7057` vs `0.6597` ROC-AUC**; **`0.0169` vs `0.0162` PR-AUC**). With sparse defaults, low-variance parametric models generalize better than unregularized tree splits.

---

## 4. End-to-End Summary of the Thought Process

| Step | Question we asked | What we did | What we discovered | Resulting decision |
|---|---|---|---|---|
| **Origination-only scope** | Are we measuring day-one risk or pre-COVID payment momentum? | Dropped `upd_fico1` & `eltv` across Sections 9–12 | Models retain most signal (`PR-AUC 0.016` vs `0.022`); comparisons stay fair and pricing-aligned | Keep all modeling strictly origination-only |
| **Revised tests (Sec 10 → 11)** | Do Mann-Whitney / chi-square p-values tell an insurer how to price risk on 136k loans? | Kept Sec 10 for 3-group comparison; added Sec 11 WoE, IV, 1D Wilson curves, 2D grids | `fico` is only strong standalone IV (0.35); non-linear cliffs/J-shapes; 20–21× 2D corners; FICO mix hides single-borrower risk | Use Sec 11 as the credit-risk bridge into Sec 12 regression |
| **State unemployment (Sec 4)** | House prices didn't explain state risk—did local job losses? | Pulled BLS LAUS monthly SA unemployment (`2018–2022`), correlated 3 metrics across 44 states | Sustained COVID-year avg tracks both relief & default (`ρ = 0.56, p < 0.001`); peak jump tracks default only (`ρ = 0.44`); Feb 2020 n.s. *(self-corrected MI narrative)* | Confirmed income shock; put state exposure in **macro stress testing**, not baseline origination pricing |
| **FICO evaluation (Sec 12b)** | Should origination `fico` stay in the model, or is it crowding out other features? | Out-of-sample ablation (`HQA1 → HQA2`) on Tree + Logistic, +/- `fico`, +/- `orig_rate` | Dropping `fico` loses ~30% tree PR-AUC, inflates `orig_rate` as proxy (`0.86 → 0.67`), and masks 2-borrower cushion (`1.89 → 1.53`); Logistic beats Tree OOS (`0.706` vs `0.660`) | **Keep origination `fico`**; favor calibrated parametric / WoE-style scorecards alongside trees |

---

## 5. Open Next Steps

- **Methodology deck update:** Paste the revised state unemployment slide copy (from [`docs/bls_state_unemployment.md`](bls_state_unemployment.md)) and FICO ablation takeaway into the presentation deck.
- **Out-of-time validation:** Validate the PD model on a later reporting period the model never saw (cross-deal `19HQA1 → 19HQA2` validation is complete).
- **Loss Given Default (LGD) & Expected Loss:** Model loss severity on credit exits (openly noting the small `n = 106` sample due to moratoriums and rising prices), then combine `PD × LGD × Exposure`.
- **Optional granularity upgrade:** Keep `zip3` in `load_lld.py` / `loans_monthly.parquet` if loan-level (weighted) ZIP3 HPI testing is needed later.
- **Pre-public hygiene:** Clear raw loan-row outputs (e.g., `df.head()` preview, Section 8 single-loan lookup) before making the repository public to respect Freddie Mac data redistribution terms.
