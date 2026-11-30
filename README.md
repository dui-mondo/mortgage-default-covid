# Mortgage Default Under COVID Stress (ongoing project)

> 🚧 **Work in progress.** The default analysis is done. Loss modeling is next (see [Roadmap](#roadmap)).

Which pre-COVID mortgages went bad once COVID hit, and how much was lost? This project uses Freddie Mac's loan-level Credit Risk Transfer data to model **probability of default under economic stress**, the first building block of the expected-loss estimate mortgage insurers price on:

```
Expected loss = Probability of default × Loss given default × Exposure
```

**Slides:** [methodology deck (PDF)](docs/methodology_deck.pdf), 13 slides walking through the data, method and findings in plain language.

## The Study

- **The loans:** about 169,000 mortgages where the buyer put down less than 20%, the kind that needs mortgage insurance.
- **The question:** when COVID hit, who stopped paying, and could a lender have seen it coming on the day the loan was made?
- **To consider:** in 2020 many borrowers got an approved payment pause (forbearance), but the data still marks them as late. Counting them as defaults would be wrong, so a default here means 3+ months behind *without* an approved pause. That cuts 7,810 "defaults" down to 902.
- **Findings so far:** a household's income cushion (a second borrower, less debt compared to income, a smaller loan) predicted COVID defaults about as well as credit score did. Which states struggled came down to local job losses, not house prices.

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
- [FHFA House Price Index](https://www.fhfa.gov/data/hpi) by 3-digit ZIP, mapped to states.
- [BLS state unemployment rates](https://www.bls.gov/lau/), monthly, 2018-2022 ([notes on the data](docs/bls_state_unemployment.md)).

## Method

**1. Data preparation (manual, one-time).** The monthly files are downloaded by hand from Clarity and unzipped with 7-Zip. [`load_lld.py`](load_lld.py) is run once to combine all 70 files into one table. Column reference: [`docs/loans_monthly.md`](docs/loans_monthly.md).

**2. Cohort.** Loans that were active and current in Feb 2020, watched for 12 months (Mar 2020 to Feb 2021).

**3. COVID-adjusted default.** Default = **90+ days late while not in an approved payment pause**.

| Outcome | Loans | Share |
|---|---:|---:|
| Paid normally | 124,660 | 91.4% |
| COVID relief (forbearance) | 10,864 | 8.0% |
| Defaulted | 902 | 0.66% |

**4. Day-one information only.** Every test and model uses only what an insurer knows when the loan is priced. The refreshed credit score is left out: it mostly reflects how well someone paid *before* COVID, so it partly restates the answer instead of explaining it. (It isn't time leakage: the value is from Feb 2020, before the outcome window.)

**5. How the analysis built up (in notebook order).**
- **Which traits matter? (Section 9)** A tree model trained on one deal and tested on the other.
- **Do the groups differ? (Section 10)** Classic significance tests comparing defaulters, late payers and forbearance borrowers with steady payers.
- **How strong is each trait, and where does risk jump? (Section 11)** The standard credit-risk toolkit insurers use: a strength score per trait, default rates by bucket, and two-trait risk grids.
- **What matters with everything held fixed? (Section 12)** One logistic regression with all traits at once, plus a check of whether credit score should stay in the model.
- **Does it hold up on later years? (Notebook 02)** Both models trained on 2020-21 defaults, then tested on loans still current in Feb 2021 (defaults Mar 2021 to Feb 2022) and Dec 2021 (defaults in 2022).

**Why Section 11 was added.** The significance tests in Section 10 were the first approach and stay in, since they're the only place that compares all three struggling groups. But with 136k loans almost any difference comes out "significant", so they can't say how *useful* a trait is. They also can't show where risk jumps or when two risks stack up. Section 11 fills those gaps.

Full reasoning, including what was tried and corrected along the way: [`docs/thought_process.md`](docs/thought_process.md).

## Findings so far

- **Income cushion matters as much as credit score.** Two borrowers instead of one nearly doubles the odds of paying (**1.89×**). Higher debt compared to income and bigger loans both lower them.
- **Credit score is the strongest single trait.** Default rates climb from **0.30%** for the best scores to **2.35%** for the lowest, with a sharp jump below 700.
- **Risks stack up.** Low credit score plus high debt, or plus a big loan, defaults about **20× more** than the safest borrowers.
- **Single borrowers hide in plain sight.** Alone they look only slightly riskier, because they tend to have better credit scores. At the same score, they default **1.3× to 2.2×** more.
- **Credit score earns its place.** Taking it out cuts the tree model's ability to find defaulters by about **30%** and hides the two-borrower effect.
- **States differed because of jobs, not house prices.** House prices rose **19% to 60%** almost everywhere and didn't line up with which states struggled. States with high unemployment through the COVID year had more relief and more defaults. Unemployment *before* COVID didn't predict which states would be hit.
- **Equity didn't matter in this period.** Down payment size made no difference, since rising prices left nearly everyone with equity.
- **The ranking holds on later years; the default level doesn't.** Tested on 2021-22 and 2022, the regression still ranks well (ROC-AUC **0.70-0.71**), and its riskiest fifth defaults **~8-9×** as often as its safest. But for Mar 2021 to Feb 2022 it predicted **0.63%** defaults vs **0.34%** actual, so the base rate needs re-anchoring before pricing. The tree model overfits (0.82 in training, 0.67-0.69 on later years).

## Limitations

- **Modest predictive power.** Tested on loans they never saw, the models rank a defaulter above a payer about **66% to 71%** of the time. Useful, but far from perfect. The later-year tests mostly follow the same borrowers a year or two on, not a new group of loans.
- **Sparse losses.** Freddie Mac's actual-loss field is empty for 2020-22, so loss is estimated from cost fields.
- **One stress event.** COVID was a job-loss shock with heavy government relief; a house-price crash may behave differently.
- **State comparisons are coarse.** 44 states is a small sample, and state house prices aren't weighted by loan count.

## Roadmap

- [x] Add state unemployment to test the job-loss explanation
- [x] Check whether credit score should stay in the model (it should)
- [x] Out-of-time validation: test on a later period the model never saw
- [ ] Loss-given-default model, then expected loss per loan

## Run it

```bash
# 1. Put the unzipped *_lld.txt files in data/raw/ (use 7-Zip: Windows' extractor shows them as empty)
pip install -r requirements.txt
python load_lld.py data/raw data/processed/loans_monthly.parquet
python pull_bls_unemployment.py   # optional: refresh the state unemployment data

# 2. Open notebooks/01_explore_data.ipynb and run all cells, then notebooks/02_out_of_time_validation.ipynb
```

Raw and processed loan data are not included in this repo. Download them from Freddie Mac Clarity.

## Repo layout

```
load_lld.py                       one-time script: combines the downloaded monthly files into one table
pull_bls_unemployment.py          pulls monthly state unemployment rates from BLS
notebooks/01_explore_data.ipynb   exploration, tests and models
notebooks/02_out_of_time_validation.ipynb   tests the models on later years
docs/methodology_deck.pdf         slides: data, method and findings
docs/thought_process.md           the reasoning behind each step
docs/bls_state_unemployment.md    notes on the unemployment data
docs/loans_monthly.md             column reference for the processed table
data/                             house prices, ZIP3 -> state map, state unemployment
```
