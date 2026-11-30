# Mortgage Default Under COVID Stress (ongoing project)

> 🚧 **Work in progress.** The default analysis is done. Loss modeling and out-of-time validation are next (see [Roadmap](#roadmap)).

Which pre-COVID mortgages went bad once COVID hit, and how much was lost? This project uses Freddie Mac's loan-level Credit Risk Transfer data to model **probability of default under economic stress**, the first building block of the expected-loss estimate mortgage insurers price on:

```
Expected loss = Probability of default × Loss given default × Exposure
```


## The Study

- **The loans:** about 169,000 mortgages where the buyer put down less than 20%, the kind that needs mortgage insurance.
- **The question:** when COVID hit, who stopped paying, and could a lender have seen it coming on the day the loan was made?
- **To consider:** in 2020 many borrowers got an approved payment pause (forbearance), but the data still marks them as late. Counting them as defaults would be wrong, so a default here means 3+ months behind *without* an approved pause. That cuts 7,810 "defaults" down to 902.
- **Findings so far:** a household's income cushion (a second borrower, less debt compared to income, a smaller loan) predicted COVID defaults about as well as credit score did. House prices didn't matter much, because they rose almost everywhere.

## Data

Freddie Mac **STACR** reference pools, downloaded from [Clarity](https://claritydownload.fmapps.freddiemac.com/CRT) (account required; monthly loan-level files ending in `_lld.txt`).

| Filter | Choice | Why |
|---|---|---|
| Period | Feb 2020 to Dec 2022 | Feb 2020 is the pre-COVID baseline; most losses land in 2022 after moratoriums ended |
| Deals | 2019-HQA1, 2019-HQA2 | Loans originated 2018-19, active when COVID hit |
| Segment | High LTV (81-97%) | The loans that require private mortgage insurance |
| Offering | STACR only | ACIS covers overlapping pools and would duplicate loans |

Result: **5,909,750 loan-month rows, 168,850 loans, 35 months.** Completeness check: every monthly file lists every loan in its deal (86,883 for HQA1, 81,967 for HQA2). This caught one truncated download (315 loans missing), which was replaced.

Also used:
- [FHFA House Price Index](https://www.fhfa.gov/data/hpi) by 3-digit ZIP, plus a ZIP3-to-state map (both in `data/`).
- [BLS Local Area Unemployment Statistics (LAUS)](https://www.bls.gov/lau/) monthly state unemployment rates, seasonally adjusted (2018–2022, all 50 states + DC + PR, pulled from the BLS Public Data API v1 via [`pull_bls_unemployment.py`](pull_bls_unemployment.py) into `data/bls_state_unemployment.csv`).

## Method

**1. Data preparation (manual, one-time).** This is not an automated pipeline. The monthly files are downloaded by hand from Freddie Mac Clarity (one zip per deal per period) and unzipped with 7-Zip into `data/raw/`. The Python script [`load_lld.py`](load_lld.py) is then run once to combine all 70 monthly files into a single table: it names the columns (the files have no header), turns 999/9999 placeholder codes into missing values, removes duplicate rows, and estimates the loss on loans that ended badly. The notebook reads that combined table. Column reference: [`docs/loans_monthly.md`](docs/loans_monthly.md).

**2. Cohort.** Loans that were active and current in Feb 2020, watched for 12 months (Mar 2020 to Feb 2021). Paid-off loans are dropped so they don't count as false "never defaulted".

**3. COVID-adjusted default.** During 2020-21, borrowers in approved forbearance show up as delinquent. Default here = **90+ days late while not in forbearance**. Plain "90+ days late" flags 7,810 loans; the adjusted definition flags 902.

| Outcome | Loans | Share |
|---|---:|---:|
| Paid normally | 124,660 | 91.4% |
| COVID relief (forbearance) | 10,864 | 8.0% |
| Defaulted | 902 | 0.66% |

**4. Origination-only features.** Every test and model uses only what is known when the loan is priced. The refreshed credit score (`upd_fico1`) and current LTV are excluded from all of them, for two reasons:
- **Consistency:** an insurer prices at origination, so every section answers the same question: what could have been known on day one?
- **A fair comparison:** the refreshed score largely reflects how consistently a borrower paid *before* COVID. Steady payers score high almost by definition, so comparing groups on it partly restates the outcome instead of explaining it. (It isn't time leakage: the value is from Feb 2020, before the outcome window.)

**5. Four lenses (in notebook order).**
- **Permutation importance (Section 9):** gradient-boosted trees trained on HQA1, tested on HQA2, scored on PR-AUC because defaults are rare.
- **Significance tests (Section 10):** Mann-Whitney U (numeric) and chi-square (categorical), Bonferroni-corrected, with effect sizes. Compares all three struggling groups (defaulted, 90+ late, forbearance) against loans that paid normally.
- **Credit-risk diagnostics (Section 11):** the standard tools credit-risk teams use before building a scorecard. Weight of Evidence (WoE), Information Value (IV), observed default-rate curves with 95% Wilson confidence intervals, and 2D risk grids (`fico` × `dti`, `fico` × `orig_upb`, `fico` × borrower count).
- **Logistic regression (Section 12):** one multivariate model with all origination features at once, odds ratios per 1 standard deviation.

**Why Section 11 was added after the significance tests.** Section 10 was the first approach. It shows formal hypothesis testing and is the only place that compares forbearance borrowers with true defaulters, so it stays. But for pricing mortgage insurance on 136k loans it leaves three gaps:

1. **p-values shrink just because the sample is big.** With 136k loans, even tiny, useless differences come out "significant", so a p-value says little about how *useful* a feature is. Information Value grades predictive strength on a fixed scale (`<0.02` useless, `0.02-0.10` weak, `0.10-0.30` medium, `0.30-0.50` strong, `>0.50` check for leakage) that doesn't inflate with sample size.
2. **One rank statistic hides *where* risk jumps.** Mann-Whitney says "defaulters have lower FICO" but not that risk spikes below 700. Default-rate curves by bucket show cliffs, J-shapes and flat lines directly.
3. **One-feature tests can't show risks stacking up.** A borrower with low FICO *and* high DTI can be far riskier than either trait suggests alone. 2D grids show those danger corners.

WoE and IV are also what mortgage insurers and lenders use day to day, so Section 11 speaks the industry's language before the regression in Section 12.

## Findings so far

- **Income resilience is the strongest signal.** Two borrowers vs one: **OR 1.89**. Higher debt-to-income (**OR 0.77** per ~8 points) and larger loans (**OR 0.77** per ~$108k) lower the odds of paying.
- **Origination credit score is close behind:** **OR 1.77 per ~41 points**, the top feature in the tree model, and the only strong standalone predictor by Information Value (**IV 0.35**, followed by rate **0.17**, DTI **0.12**, and state **0.11**).
- **Risk isn't a straight line.** FICO has a cliff below 700 (default rate **0.30%** at 780+ up to **2.35%** under 660, about **8×**). Loan size is J-shaped: loans under $150k (**0.66%**) default more than $150-200k (**0.48%**), then risk climbs above $300k (**1.12%** at $400k+). DTI rises to **0.90%** at 41-45 and then flattens. LTV is flat (**IV 0.01**).
- **Risk compounds in 2D corners:** `fico` × `dti` spans **21×** (**0.13%** for 780+ / DTI ≤ 30 vs **2.71%** for <660 / DTI 37–42) and `fico` × `orig_upb` peaks at **3.92%** for <660 FICO with $300k–400k loans.
- **Why single borrowers look weak alone but lead the regression.** On its own, borrower count is weak (**IV 0.03**), because single borrowers are overrepresented among 780+ FICO loans, which hides their risk. Inside every FICO band, single borrowers default **1.3× to 2.2×** more (e.g. 740-779: **0.54%** vs **0.25%**). Once FICO is held fixed, as in the regression, two borrowers becomes the top odds ratio.
- **Rate carries extra risk.** At the same credit score, a higher original rate leans toward default (**OR 0.86** per 0.3 points).
- **Equity didn't matter in this period.** LTV, loan age, channel, property type, occupancy and purpose were not significant.
- **House prices don't explain state differences—local job losses do.** State house-price changes show no link to relief or default rates (Spearman rho -0.15 to 0.23, all n.s.; prices rose +19% to +60% through 2022). By contrast, **sustained COVID-year unemployment** (Mar 2020–Feb 2021 average, BLS LAUS) strongly tracks both **relief % (rho = 0.56, p < 0.001)** and **default % (rho = 0.56, p < 0.001)** across the 44 states with 300+ loans. Duration mattered more than a one-month spike (peak jump: rho = 0.44, p = 0.002 for default; rho = 0.17, n.s. for relief), and **pre-COVID unemployment (Feb 2020) did not predict** which states were hit (rho 0.18–0.24, n.s.).

## Limitations

- **Modest predictive power.** The tree model's held-out PR-AUC is 0.016 vs 0.007 for random guessing (about 2.3×), ROC-AUC 0.66. The regression's AUC of 0.72 is measured on its own training data.
- **Sparse losses.** Freddie Mac's actual-loss field is empty for 2020-22, so loss is estimated from cost fields.
- **One stress event.** COVID was an income shock with heavy government relief; a price crash may behave differently.
- **State-level house prices are unweighted** by loan count.

## Roadmap

- [x] Add state unemployment (BLS) to test the job-loss explanation — sustained COVID-year unemployment strongly tracks state relief and default rates (rho = 0.56, p < 0.001)
- [ ] Out-of-time validation: test on a later period the model never saw (train-on-HQA1 / test-on-HQA2 is already done in the tree model)
- [ ] Loss-given-default model, then expected loss per loan

## Run it

```bash
# 1. Put the unzipped *_lld.txt files in data/raw/ (use 7-Zip: Windows' extractor shows them as empty)
pip install -r requirements.txt
python load_lld.py data/raw data/processed/loans_monthly.parquet

# 2. Open notebooks/01_explore_data.ipynb and run all cells
```

Raw and processed loan data are not included in this repo. Download them from Freddie Mac Clarity.

## Repo layout

```
load_lld.py                       one-time script: combines the downloaded monthly files into one table
pull_bls_unemployment.py          pulls 2018-2022 monthly state unemployment rates from the BLS LAUS API
notebooks/01_explore_data.ipynb   exploration, tests and models
docs/loans_monthly.md             column reference for the processed table
data/                             house price index, ZIP3 -> state map, and BLS state unemployment rates
```
