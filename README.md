# GCC sukuk vs conventional bonds: LSEG data pipeline

For our MGMT 4090 Huntsman capstone, we wanted to understand whether GCC sukuk trade at different yields from conventional bonds of the same economic obligor, and what drives that difference. We built a security-level dataset of USD-denominated sukuk and conventional bonds issued from 2010 onward (both active and matured), calculated yields at issuance, and pulled daily price and yield histories from LSEG. The pipeline constructs the dataset and produces a feasibility summary for our within-obligor "twin-curve" analysis. Our final matched sample covers 18 obligors, 68 sukuk and 50,332 matched sukuk-days.

We started with three Workspace Search Results exports (Sukuk.xlsx, Conv_1.xlsx = issued 2020-2026, Conv_2.xlsx = 2010-2019), rather than building the universe through ld.discovery.search. At the data collection stage, we use LSEG API calls to resolve missing RICs, check which optional TR fields are available, and pull historical data.

## What is in this repository

Code, tests, and the written results: reports (`*.md`), charts (`*.png`) and
summary-statistic tables under `data/USD/` and `data/market/oil_shocks_*.csv`.
**Raw LSEG data is not included**: daily bond prices and yields, the security
universe, sovereign CDS, Brent and the other market series, interbank rates,
and bond-level or issuer-month panels. LSEG's licence does not allow
republishing it. To regenerate everything, run the steps below with your own
LSEG login. The three universe inputs are Workspace "Search Results" exports
(`Sukuk.xlsx`, `Conv_1.xlsx`, `Conv_2.xlsx`), passed with
`--sukuk-file` / `--conv-file`.

## Setup (Windows, once)

The project lives in a short path on purpose: Windows long-path support is off
on this machine, and pip fails inside deeply nested folders.

```bash
git clone https://github.com/apatani31/gcc_sukuk_basis.git gcc_sukuk
cd gcc_sukuk
py -3.14 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

Credentials: copy `secrets.env.example` to `secrets.env` (gitignored) and fill it
in, or set the same names as environment variables (these take precedence).

| Session | Needs | Notes |
|---|---|---|
| `desktop` | `LSEG_APP_KEY` | Workspace must be running and signed in on this PC |
| `platform` | `LSEG_APP_KEY`, `LSEG_USERNAME`, `LSEG_PASSWORD` | RDP machine ID |

**Use `--session platform`.** Tested 2026-10-24: the Workspace web login
(email + password + app key) opens a platform session. A desktop session needs
the installed Workspace desktop app, and the browser version does not provide
the local API.

Credentials are passed to the library's session-definition API only. They are
never printed, and a log filter masks them if they ever reach a log line.

## Run steps

```bash
# 1. Session smoke test: one field for one ISIN plus 5 days of history, prints OK
.venv/Scripts/python check_session.py --session desktop

# 2. Unit tests (yield-at-issue maths, name matching)
.venv/Scripts/python -m pytest -q

# 3. Offline run: universe, yield at issue, summary (no LSEG calls)
.venv/Scripts/python run_all.py --skip-history --skip-enrich

# 4. Small live slice: one country, one issue year -> data/slice_USD_Qatar_2019/
.venv/Scripts/python run_all.py --session desktop --country Qatar --issue-year 2019

# 5. Full job -> data/USD/
.venv/Scripts/python run_all.py --session desktop
```

Flags: `--session desktop|platform`, `--currency USD` (also AED, SAR, QAR, KWD,
BHD, OMR, provided the exports contain those issues), `--start 2010-01-01`,
`--sukuk-only`, `--skip-history`, `--skip-enrich`, `--force`, `--country X`
(repeatable), `--issue-year YYYY`, `--limit N` (cap on instruments priced),
`--all-lines` (price both RegS and 144A lines), `--sukuk-file` / `--conv-file`
(repeatable; defaults are in `~/Downloads`).

**Resume / idempotency:** each stage skips if its output exists. History is
written per instrument to `history/_parts/` with a `_manifest.csv`, so an
interrupted pull continues where it stopped. Use `--force` to rebuild
everything (needed after changing the input files or filters).

## Outputs (`data/USD/`, or `data/slice_.../`)

| File | Contents |
|---|---|
| `gcc_universe_sukuk.parquet`, `gcc_universe_conventional.parquet`, `gcc_universe_all.csv` | Universe with `is_sukuk`, `instrument_class`, `is_primary_line`, `parent_name`, yield-at-issue columns |
| `data_dictionary.csv` | Every column, its source header, fill rate; requested fields missing from the export marked `unavailable` |
| `field_probe.csv` | Which candidate TR fields your entitlement accepted |
| `timeseries/issue_year=YYYY/` | Tidy long table: `date, isin, ric, field, value` (+ `instrument_id`, `is_sukuk`) |
| `coverage_report.csv` | First/last date, n_obs, % of business days populated, `flag_lt_20_obs` |
| `benchmarks.parquet` | Sovereign benchmark curves, once `BENCHMARK_RICS` is filled in `src/config.py` |
| `summary.md` | Feasibility summary |
| `logs/*.log` | Timestamped run logs |

## Twin-curve analysis (offline, after the history pull)

```bash
.venv/Scripts/python run_twin.py
```

Compares each sukuk's daily mid yield with the same issuer's conventional
curve, linearly interpolated at the sukuk's remaining maturity. Where no two
conventional bonds bracket it, the nearest one within 1 year is used, shifted
along the US Treasury curve (`data/market/ust_curve.parquet`). That rule is
validated against interpolation in `twin_matching_validation.csv`. Emirates is
excluded because of its amortizing aircraft sukuk. It writes
`data/USD/analysis/twin_results.md` plus CSVs, `twin_basis_obs.parquet` and two
charts. Method and caveats are documented in the report. Filters and tunables
live in `TWIN` in `src/config.py`. `--min-amount 0` re-runs with small issues
included.

**Sign and terminology** (used in every report):

- **Basis** = sukuk yield minus the issuer's conventional yield at the same
  maturity, in bp. A **negative basis** means the sukuk yields less, so it
  trades **rich** to the issuer's curve (a higher price).
- The effect is the **sukuk premium**: a price premium, equivalently a yield
  gap. A more negative basis is a larger premium ("sukuk trade richer"), and
  "the premium widens / narrows" means the basis moves further below zero /
  back toward zero.
- **Cheap** means a high yield (a low price), never a low-yield bond. From the
  issuer's side, a sukuk premium is a **lower funding cost** or **lower
  coupon**.
- The **new-issue premium (NIP)** is measured in yield: positive means the new
  bond came cheap to the curve (the ordinary concession); a negative sukuk NIP
  means the sukuk **priced through the curve**.

## Oil shock definition

```bash
.venv/Scripts/python run_shocks.py --session platform   # refresh Brent/S&P/VIX/UST/DXY, then detect
.venv/Scripts/python run_shocks.py --z 2.5               # sensitivity variants reuse the saved data
```

A shock is a day when Brent front-month's log return, after removing the part
explained by that day's S&P 500 move (rolling 250-day beta), is at least 3
standard deviations of its own previous 250 days, and the raw Brent move is
at least 5%. Up and down moves are
selected separately, keeping the largest move and then others at least 20
trading days apart. Shocks with an opposite-sign shock inside their window are
flagged. Output: `data/market/oil_shocks_z3_min5pct_h1.csv`. Parameters: `SHOCK` in
`src/config.py`.

## Oil-shock event study

```bash
.venv/Scripts/python run_event_study.py
```

Tracks the twin-curve basis, the sukuk leg and the matched conventional leg
from 5 business days before to 20 after each shock. Every change is measured
against each bond's own pre-shock level, and each shock counts once. It adds
a volatility-matched placebo (median), clean-window, excluding-2020 and
multi-shock-episode checks, and the sukuk-on-conventional pass-through after
shocks compared with normal days. Output: `data/USD/analysis/event_study/event_study.md`.

## Credit stress and the sukuk premium

```bash
.venv/Scripts/python run_credit.py --session platform   # pull sovereign CDS, then analyse
.venv/Scripts/python run_credit.py                       # reuse data/market/sovereign_cds.parquet
```

Builds an issuer-month panel of the twin-curve basis and regresses it on the
issuer's government 5y CDS (an outside credit measure), with a sukuk-minus-
conventional bid-ask control. It reports within-issuer (fixed effects) and
cross-issuer results plus a leave-one-government-out check. CDS codes and the
issuer-to-government map are `CDS_RICS` and `ISSUER_SOVEREIGN` in
`src/config.py`. Output: `data/USD/analysis/credit/credit_results.md`.

## Drivers: funding, supply and a common factor

```bash
.venv/Scripts/python run_drivers.py --session platform   # refresh 3m interbank fixings, then analyse
.venv/Scripts/python run_drivers.py                       # reuse data/market/interbank_3m.parquet
```

Adds local interbank spreads (3-month fixing minus the 3-month US bill;
codes in `INTERBANK_RICS`) and USD sukuk issuance by country to the
issuer-month panel. It runs issuer fixed-effects regressions, then a PCA on the
balanced issuer-by-month basis panel and regresses the first factor on GCC-wide
drivers, in levels and in monthly changes. Output:
`data/USD/analysis/drivers/drivers_results.md`.

## Mechanism, inference, oil through credit, policy, data quality, synthesis

Run after the stages above (all offline except the one-off Kuwait CDS pull):

```bash
.venv/Scripts/python run_mechanism.py                    # structure, tenor, captive demand, threshold, wild bootstrap
.venv/Scripts/python run_oil_credit.py                   # oil shocks -> CDS event study, implied basis effect
.venv/Scripts/python run_policy.py --session platform    # coupon savings, counterfactual (pulls Kuwait CDS once)
.venv/Scripts/python run_data_quality.py                 # staleness, lead-lag, reversal, primary-market premium
.venv/Scripts/python run_credit.py                       # credit report with case studies and wild bootstrap
.venv/Scripts/python run_synthesis.py                    # headline numbers, main specifications, key charts
```

Inference with few clusters uses a restricted wild cluster bootstrap (Webb
weights, `src/inference.py`). Start with `data/USD/analysis/synthesis.md`.

## Final paper (Overleaf)

The MGMT 4090 final paper is `paper/main.tex`. Its six figures are drawn by

```bash
.venv/Scripts/python run_paper_figures.py                # reads stage CSVs, writes data/USD/analysis/paper_figures/*.pdf
```

which reads only the CSV outputs of the stages above (`twin_issuer_stats.csv`,
`credit/credit_panel_issuer_month.csv`, `data_quality/dq_new_issue_premium_groups.csv`,
`mechanism/mechanism_rating_status_monthly.csv`, `event_study/event_paths_*.csv`) and
writes PDFs that `paper/main.tex` includes straight from
`data/USD/analysis/paper_figures/`. Figure B1 is a schematic with illustrative values.
If `pdflatex` and TeX Gyre Pagella are installed the figure text is typeset in the
paper's font; otherwise matplotlib's serif font is used. Rerun it after any stage
that changes those CSVs, then commit the PDFs so Overleaf picks them up.

The paper is split into pieces that can be edited or reused on their own:

- `paper/main.tex`: the text, which pulls in everything below with `\input`
- `paper/tables/*.tex`: one file per table (sample summary, recommendations, savings, appendix tables A.1 to H.1)
- `paper/figures/*.tex`: one file per figure environment (caption and label); the charts themselves are the PDFs in `data/USD/analysis/paper_figures/`
- `paper/references.bib`: the reference list, formatted in APA 7th edition by `biblatex-apa`; compile with `biber` (Overleaf does this automatically)

In Overleaf, link the project to this GitHub repository and set the main document to
`paper/main.tex`. `\graphicspath{{../}{./}}` lets the figure paths resolve whether
LaTeX runs from `paper/` or from the repository root.

## Primary-market check: the new-issue premium

`run_data_quality.py` (section d, `new_issue_premia` in `src/data_quality.py`)
tests whether the sukuk premium exists in actual transactions, not only in
secondary quotes. For each new fixed-rate bond of a twin issuer:

```
NIP (bp) = 10,000 x [ yield at issue - issuer's conventional curve at the new bond's maturity, read on day d ]
d = last trading day at least 5 business days before the issue date (searching up to 10 further business days back)
```

The curve uses the same matching rules as `twin.py` (interpolation, or the
US Treasury-adjusted nearest bond within 1 year) and only conventional bonds
already trading on day d, so a new conventional bond is compared with the
issuer's *other* conventional bonds. Measuring new conventional bonds the same
way nets out the ordinary concession every new deal pays. Deals more than 300bp
off the curve (for example 1% official placements) are flagged off-market and
excluded.

**Why 5 business days before the issue date.** The export's issue date is the
settlement date. USD Eurobonds and sukuk are priced (books closed, final yield
set) several business days before they settle, typically around a week. The
benchmark has to be the curve *before* the deal is priced, for three reasons:

1. **The deal moves the issuer's own curve.** Once a mandate is announced and
   books open, the issuer's outstanding bonds often reprice (they cheapen to make
   room for the new supply, then retrace). A curve read on the settlement date
   already contains that reaction, which would shrink the measured premium.
2. **The new bond must not be in its own benchmark.** After pricing, the new
   bond (or when-issued quotes for it) can start appearing in the price data.
   Reading the curve on or after the pricing date risks comparing the bond with
   itself.
3. **The yield at issue is fixed at pricing, not settlement.** It is computed
   from coupon and issue price, which are set on the pricing day, so the
   comparison curve should be from the same moment or just before it.

Five business days is a practical stand-in for "before pricing", because the
export has no pricing or announcement date. It is a compromise: earlier is
cleaner (no deal effect) but lets unrelated market moves accumulate between the
curve date and pricing; later is closer in time but risks catching the deal.

**Which deals count as weak credit.** The comparison of interest is weak-credit
sukuk against weak-credit conventional deals and against other issuers' sukuk.
"Weak credit" is decided deal by deal, at the deal's **reference date**: the
curve date d above, used as a proxy for the pricing date. Each issuer takes its
government's rating (`ISSUER_GOVERNMENT` in `src/ratings.py`: BAPCO and Bahrain;
Oman Electricity Transmission and Oman; Aramco, PIF, SNB, BSF and KSA; DP World,
ICD, DAE and Dubai, whose rows are the DEWA proxy; FAB, Mamoura and Abu Dhabi).
Only rating rows dated on or before the reference date are used; each agency's
last rating is carried forward. Three rules (`PRIMARY_MARKET` in
`src/config.py`):

| Rule | Weak credit when |
|---|---|
| **MAIN** (reported first; fixed after the legacy-list primary results and the rating-based secondary gaps had been seen, so not pre-registered) | at least two of S&P, Moody's and Fitch rate the government below BBB-/Baa3; where only two agencies rate it, both must; where only one, that one decides |
| Robustness A | the lowest available rating is below BBB-/Baa3 |
| Robustness B | the credit spread on the reference date is above 150bp: the government's 5y CDS where it exists, otherwise (Sharjah) the issuer's conventional curve yield at the deal's maturity minus the US Treasury yield at that maturity |

The report also shows MAIN with Bahrain (government and BAPCO) excluded, and a
**Legacy** row using the old fixed list (Bahrain, Oman, BAPCO, Sharjah for the
whole sample), kept only for comparison together with a count of the deals that
change classification. The fixed list was dropped because it ignored rating
changes: Oman regained investment grade in 2024-2025 (its October 2025 sukuk is
investment grade under MAIN), Sharjah is never below investment grade at two
agencies (Fitch does not rate it), and Oman Electricity Transmission was left
out. The multilateral Arab Energy Fund has no government rating, so the rating
rules leave its deals unclassified. The weak-credit rows of the staleness,
lead-lag and reversal tables in the same report use MAIN at the issuer-month
level.

**Do unmatched deals differ?** Many new deals have no usable curve, so they have
no NIP. Section e of `data_quality_results.md` checks whether that could bias the
result. It classifies all deals by the MAIN rule (for unmatched deals, on the issue
date minus 5 business days), reports match rates by credit, bond type, year, tenor
and issuer, and regresses each deal's spread over the US Treasury curve at its tenor
on `sukuk + sukuk:subIG + C(obligor) + C(issue_year) + tenor + tenor^2` for all,
matched and unmatched deals. This check is cruder than the NIP, because it does not
control for where a bond sits on its issuer's curve, so it is a consistency check,
not a second estimate.

**Caveats.** If a deal settled more than 5 business days after pricing, or was
pre-marketed (mandate and investor calls) well before pricing, the curve may
already reflect it. Yields at issue are computed (30/360, settlement on the
issue date), not taken from deal documents. Checking a sample of deals against
their announced pricing date and reoffer yield has not been done. Other leads (2,
10 and 20 business days) are in `robustness_results.md`, section e.

## How far the sub-IG result reaches

```
.venv\Scripts\python run_structure_check.py --session platform
.venv\Scripts\python run_robustness.py
```

`run_structure_check.py` makes LSEG calls and stores bond-level flags locally
(gitignored); `run_robustness.py` makes none and writes
`data/USD/analysis/robustness/robustness_results.md` with summary tables only.

**Amortisation.** A sukuk that amortises has a shorter average life than its final
maturity, so matching it on final maturity on an upward-sloping curve would make it
look rich, most of all for weak credits. Yields here are to final maturity, so this
had to be ruled out. Two tests are used: LSEG's `IsSinkable` flag from the Search API
(the `TR.Fi` structure fields are denied on this login) and LSEG modified duration
against a bullet bond of the same coupon and maturity. The excluded Emirates airline
sukuk are the positive control. No prospectus was read for this check, and duration
only covers live bonds, so matured sukuk rest on the flag.

**Few governments.** Only Bahrain and Oman are ever sub-IG under MAIN, so the report
gives leave-one-government-out estimates and an exact permutation test over all pairs
of governments. With seven governments that test cannot give a p below 1 in 21. Read
the wild bootstrap p-values for the level gap with that limit in mind. The result
describes these two governments and does not by itself show that sub-IG status is
the cause; Sharjah has a premium without the rating.

**Ratings check.** The dates that change a government's status were compared with
public reports (November 2026): Bahrain's 2016 cuts, Oman's 2017-2019 cuts and
2024-2025 upgrades, and Moody's 2022 cut of Sharjah, with S&P's BBB- for Sharjah
reported through May 2024. All agree to the month, so no status changes. Sources differ
by a day on Oman's Moody's and Fitch upgrades and on Sharjah's Moody's cut, and one
gives 1 August rather than 28 June 2016 for Bahrain's Fitch cut, which does not
affect Bahrain's status because S&P and Moody's had already moved. These were press
and finance-ministry reports, not agency archives. Other rating rows were not rechecked.

## Design decisions and data caveats

- **Scope.** About 75% of conventional rows are CDs and commercial paper. They
  stay in `gcc_universe_all.csv` (`instrument_class = money_market`) but are
  excluded from yields, history and the comparison.
- **Unique key.** CP/CD programmes reuse ISINs across issues, so
  `instrument_id` = ISIN + issue date (+ maturity if still ambiguous).
- **RegS/144A twins.** The same bond often appears as an XS and a US ISIN.
  `bond_key` groups them; `is_primary_line` picks one (XS line with a RIC first).
  Counts and history use primary lines.
- **Issuer matching.** Ultimate parent is not in the export. `parent_name`
  is Sukuk Obligor for sukuk, otherwise Borrower, otherwise Issuer, normalized
  for case, legal suffixes and word order.
- **Possible mislabels.** 12 conventional-file lines are issued by sukuk
  vehicles (e.g. Sharjah Sukuk Programme, QIB Sukuk) but tagged Note/Bond with no
  Islamic flag. They are flagged `possible_sukuk_mislabel` and excluded from the
  comparison until checked by hand.
- **Sovereign check.** "Direct" means a sukuk whose obligor is the government,
  or a conventional bond issued in the government's own name. Guaranteed or
  borrower-linked issues (e.g. Waha Aerospace for Abu Dhabi) are listed separately.
- **Yield at issue.** No LSEG yield-at-issue or day-count field is in the
  export. Computed for plain fixed and zero-coupon bonds, **assuming 30/360**,
  settlement on the issue date, and compounding at the coupon frequency.
  Floating, resettable, step, perpetual and missing-price cases are flagged.
  If `field_probe.csv` finds a working TR field, LSEG values take precedence
  (`yield_at_issue_source = lseg`).
- **Price sources.** Many matured bonds have no Preferred RIC in the export.
  For each bond, history tries the export RIC, then `<ISIN>=TE` (Tradeweb), then
  the `convert_symbols` RIC, and keeps the source with the most days (one source
  per bond, recorded as `price_ric` in `coverage_report.csv`). On this
  entitlement, `=TE` has full issue-to-maturity history for matured bonds, the
  `=` and `=RRPS` RICs are not permissioned, and single-dealer quotes (`=BCLQ`,
  `=MFID`, `=TBLS`) return "no permission". Composite RIC depth varies: some
  only start in 2022.
- **Ultimate parent.** `TR.UltimateParent` works (`ultimate_parent_lseg`), but
  it rolls state-owned issuers up to the government (QNB shows as State of
  Qatar). Twin matching therefore keeps the obligor/borrower name.
- **TR fields for yield at issue and day count:** the candidate names tried
  so far do not exist (`field_probe.csv`). Add confirmed names from the Data
  Item Browser to `ENRICH_FIELD_CANDIDATES` in `src/config.py`.
- **History fields** (`BID`, `ASK`, `MID_PRICE`, `B_YLD_1`, `A_YLD_1`,
  `MID_YLD_1`) are probed on one RIC first. Missing ones are dropped with a log
  warning. When `MID_PRICE` is absent, `mid_price_derived = (bid + ask) / 2`.
- **Rate limits.** Calls are spaced 0.25 s apart, retried with exponential
  backoff on transient errors (not on invalid-instrument errors), and failed
  chunks or instruments get one final retry pass.
- **Sovereign ratings are time-varying and hand-compiled.** LSEG's
  rating-history fields (`TR.IssuerRating`, `TR.GR.Rating`) are not entitled
  on this login, so `data/market/sovereign_ratings.csv` (government, agency,
  date, rating, source) was compiled by hand from public sources named in its
  `source` column. It is gitignored: rating histories are third-party data.
  An obligor-month is **sub-investment grade if at least two of S&P, Moody's
  and Fitch rate the government below BBB-/Baa3**. `NR` means the agency does
  not rate the government, so it does not count. A rating action applies from
  the month after its date; a rating dated the 1st of a month (the rating in
  force at the sample start) applies that month. State companies take their
  owner's rating (`src/ratings.py`, `ISSUER_GOVERNMENT`); the multilateral
  Arab Energy Fund has no government rating and is left out of the rating rule.
  Consequences worth knowing: Bahrain is sub-IG from April 2016; Oman is
  sub-IG from January 2019 until Moody's upgrade (investment grade at two
  agencies from August 2025); **Sharjah counts as investment grade
  throughout**, because Fitch does not rate it and only Moody's (Ba1) of the
  two remaining agencies is below the line (S&P BBB-).
  This rule is the **lead specification** for the sub-IG level gap and slope in
  `credit_results.md`, `mechanism_results.md` (section 8) and `synthesis.md`.
  Export-date snapshot ratings, which count Sharjah as sub-IG, are kept only as
  a comparison. Sharjah's premium looks like the sub-IG group's and predates
  Moody's 2022 cut, so the reports describe the premium as concentrated in
  sub-IG credits, not exclusive to them.
- **Dubai's rating is proxied by DEWA.** The Government of Dubai is not rated
  by S&P, Moody's or Fitch, so it would otherwise drop out of the rating rule.
  Its rows in `sovereign_ratings.csv` are the ratings of the Dubai Electricity
  & Water Authority (DEWA), marked `DEWA proxy` in the `source` column. On
  this proxy Dubai is investment grade in every month (S&P BBB+ then BBB;
  Moody's Baa2 then A3). The rating-based results are also reported with Dubai
  excluded (`mechanism_results.md`, section 8).
  - *Why DEWA rather than DP World.* Both are fully or majority state-owned
    and both are used by credit analysts to read Dubai's credit, but they
    measure different things. DEWA is a wholly government-owned utility that
    functions much like a department of the state, with the government as its
    ultimate backstop, so its rating tracks the emirate's **direct sovereign
    risk**. DP World is a global commercial ports and logistics business, so
    its rating reflects Dubai's broader **economic and commercial leverage**
    and its own business risk. The rule needs the government's own credit
    standing, which makes DEWA the cleaner proxy. DEWA is also not one of the
    twin issuers, whereas DP World is, so using DP World would classify DP
    World's bonds by DP World's own rating.
  - *Why not the UAE federal rating.* The federal government is a different,
    stronger credit (little debt, effectively backed by Abu Dhabi) and does
    not guarantee Dubai's debt. Dubai's 5y CDS ranged 44-338bp over the
    sample, against 27-164bp for Abu Dhabi.
