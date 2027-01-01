# Assumptions register

> From 20 Nov 2026 the rule book numbers every rule. Sections written before then cite rules by their old letters (B, D, F, G, I, J, L, N, O, P and the retired A, C, E, H, K, M); Appendix A of `RULEBOOK.md` maps each to its number.


Every judgement QuFin's data and scorecard rest on, with what has and has not been checked
against the producer (rule 12 in `RULEBOOK.md`). Audit of 6 Nov 2026. Add a row
whenever a judgement is added; a judgement without a row is a defect.

**Status:** *Verified* = read at the producer or its aggregator this audit. *Convention* = standard
analyst practice with no producer statement. *Design choice* = QuFin's own modelling choice, not a
fact; unvalidated until the backtest gate (Blueprint, Phase 3). *Unverified* = could not be checked.

## 1. Scored series: sign, transform, units and adjustment

`polarity` +1 = higher reading means a stronger pillar, -1 = weaker. Units and seasonal
adjustment are FRED's own metadata for the series; the sign is **verified** only where the
producer's notes say what a higher reading means, otherwise it is **convention**.

| Series | Name | Pillar sign | Transform | Units (FRED) | SA | Sign basis |
|---|---|---|---|---|---|---|
| GDPC1 | GDP – Real Gross Domestic Product | +1 | yoy | Billions of Chained 2017 Dollars | SAAR | FRED notes read; definition confirmed |
| INDPRO | Industrial Production | +1 | yoy | Index 2017=100 | SA | FRED notes read; definition confirmed |
| RRSFS | Real Retail Sales | +1 | yoy | Millions of 1982-84 CPI Adjusted Dollars | SA | FRED notes read; definition confirmed |
| W875RX1 | Real Personal Income excl. Transfers | +1 | yoy | Billions of Chained 2017 Dollars | SAAR | FRED notes read; definition confirmed |
| PERMIT | Building Permits | +1 | yoy | Thousands of Units | SAAR | FRED notes read; definition confirmed |
| HSN1F | New Home Sales | +1 | yoy | Thousands | SAAR | no producer notes: convention |
| PCEC96 | PCE – Real Personal Consumption Expenditures | +1 | yoy | Billions of Chained 2017 Dollars | SAAR | FRED notes read; definition confirmed |
| NOCDFSA066MSFRBPHI | Philadelphia Fed New Orders Index | +1 | level | Index | SA | FRED notes read; definition confirmed |
| WEI | WEI – Weekly Economic Index | +1 | level | Index | NSA | FRED notes read; definition confirmed |
| CPIAUCSL | CPI – Consumer Price Index | +1 | yoy | Index 1982-1984=100 | SA | FRED notes read; definition confirmed |
| CPILFESL | Core CPI – Consumer Price Index ex Food and Energy | +1 | yoy | Index 1982-1984=100 | SA | FRED notes read; definition confirmed |
| PCEPILFE | Core PCE – PCE Price Index ex Food and Energy | +1 | yoy | Index 2017=100 | SA | FRED notes read; definition confirmed |
| CUSR0000SAS | Services CPI – Consumer Price Index, Services | +1 | yoy | Index 1982-1984=100 | SA | no producer notes: convention |
| T10YIE | 10-Year Breakeven Inflation Rate | +1 | level | Percent | NSA | FRED notes read; definition confirmed |
| GASREGW | Retail Gasoline Price | +1 | yoy | Dollars per Gallon | NSA | FRED notes read; definition confirmed |
| PPIFIS | PPI – Producer Price Index | +1 | yoy | Index Nov 2009=100 | SA | no producer notes: convention |
| UNRATE | Unemployment Rate | -1 | level | Percent | SA | FRED notes read; definition confirmed |
| PAYEMS | NFP – Nonfarm Payrolls | +1 | yoy | Thousands of Persons | SA | FRED notes read; definition confirmed |
| ICSA | Initial Jobless Claims | -1 | level | Number | SA | FRED notes read; definition confirmed |
| AWHMAN | Average Weekly Hours, Manufacturing | +1 | level | Hours | SA | FRED notes read; definition confirmed |
| UEMPMEAN | Average Duration of Unemployment | -1 | level | Weeks | SA | no producer notes: convention |
| CCSA | Continuing Jobless Claims | -1 | level | Number | SA | FRED notes read; definition confirmed |
| TEMPHELPS | Temporary Help Services Employment | +1 | yoy | Thousands of Persons | SA | no producer notes: convention |
| JTSJOL | JOLTS Job Openings | +1 | yoy | Level in Thousands | SA | FRED notes read; definition confirmed |
| JTSQUR | JOLTS Quits Rate | +1 | level | Rate | SA | no producer notes: convention |
| FEDFUNDS | Policy Interest Rate | +1 | level | Percent | NSA | FRED notes read; definition confirmed |
| DGS2 | 2-Year Government Bond Yield | +1 | level | Percent | NSA | FRED notes read; definition confirmed |
| DFII10 | 10-Year Real Yield (TIPS) | +1 | level | Percent | NSA | FRED notes read; definition confirmed |
| T10Y3M | Yield Curve (10-Year minus 3-Month) | -1 | level | Percent | NSA | FRED notes read; definition confirmed |
| M2SL | Broad Money Supply (M2, M3) | -1 | yoy | Billions of Dollars | SA | FRED notes read; definition confirmed |
| WALCL | Central Bank Balance Sheet | -1 | yoy | Millions of U.S. Dollars | NSA | FRED notes read; definition confirmed |
| UMCSENT | Michigan Consumer Sentiment Index | +1 | level | Index 1966:Q1=100 | NSA | FRED notes read; definition confirmed |
| NFCI | NFCI – Chicago Fed National Financial Conditions Index | -1 | level | Index | NSA | producer states: positive = tighter than average |
| BAA10Y | Baa Corporate Bond Spread | -1 | level | Percent | NSA | FRED notes read; definition confirmed |
| STLFSI4 | STLFSI – St. Louis Fed Financial Stress Index | -1 | level | Index | NSA | FRED notes read; definition confirmed |

Checked by script against stored metadata: no percent change is taken of a rate or diffusion
index; no growth series is scored in nominal terms (rule 10); every `yoy` series is a quantity or
price index. Found: initial and continuing claims (`ICSA`, `CCSA`) were scored as levels; since 6 Nov 2026 they
are scored on their percent change over a year, as rule 22 requires. The WEI is not seasonally
adjusted at the source but is scored as published (it is scaled to GDP growth).

## 2. Modelling choices (not facts)

| Choice | Where | Status |
|---|---|---|
| Hot inflation counts as *strength* in the Inflation pillar, tight policy as strength in Policy: each pillar "supports the currency" | `scorecard_catalog.py` | Design choice: true when markets price hikes, wrong in stagflation. Unvalidated; stated in the methodology as an assumption |
| Every indicator has equal importance (1.0) | `ScoreSpec.importance` | **Known defect** (rule 21): replacement mechanism proposed in `private/scorecard-methodology.md`, awaiting QuFin approval |
| Scored against the series' own 10-year history, clipped at +-3, flipped where higher is weaker | `scorecard.py` | Design choice |
| Each indicator is level plus 3-month momentum, averaged equally (`MOMENTUM_WEIGHT` 0.5) | `scorecard.py` | Design choice; bias gate only proves no look-ahead bias |
| Timeliness weight halves every 60 days of delay | `freshness.py` | Design choice |
| Currencies, 2y and real yields, credit spreads, M2, commodity prices lead the cycle; central-bank rates, fiscal series and inventories lag | `cycle_classification.py` | Convention, reason per series in the file; arguable either way |
| Sign of quits, new home sales and temporary-help employment (higher = stronger) | `scorecard_catalog.py` | Convention: FRED carries no notes for them |

## 3. Business-cycle tags

The Conference Board classifies its own composite-index components. **Its component lists could not
be read from conference-board.org: the site blocks automated access and your own browser too (6 Nov
2026).** The lists below come from a search summary and the catalog's own header, so every
"Conference Board" basis is *unverified* until someone opens the Technical Notes PDF.

| Series | Name | Cycle | Basis |
|---|---|---|---|
| AWHMAN | Average Weekly Hours, Manufacturing | leading | Conference Board component (list unverified) |
| ICSA | Initial Jobless Claims | leading | Conference Board component (list unverified) |
| ACOGNO | Consumer Goods Orders | leading | Conference Board component (list unverified) |
| NEWORDER | Core Capital Goods Orders | leading | Conference Board component (list unverified) |
| NOCDFSA066MSFRBPHI | Philadelphia Fed New Orders Index | leading | Proxy for a Conference Board component: stands in for ISM new orders (licensed) |
| GACDISA066MSFRBNY | Empire State Manufacturing Index | leading | QuFin convention (not a Conference Board component) |
| BACTSAMFRBDAL | Dallas Fed Manufacturing Index | leading | QuFin convention (not a Conference Board component) |
| PERMIT | Building Permits | leading | Conference Board component (list unverified) |
| HOUST | Housing Starts | leading | QuFin convention (not a Conference Board component) |
| OECD_CCI_CHE, _SWE, _DNK, _CZE, _HUN, _KOR | CCI – Consumer Confidence (OECD, amplitude adjusted) | leading | OECD convention: published with its composite leading indicators; household expectations precede spending. Verified live and gap-free at the OECD, one series per request, 7 Nov 2026 (latest Aug 2026 for CH, Sep 2026 for the rest) |
| HSN1F | New Home Sales | leading | QuFin convention (not a Conference Board component) |
| TEMPHELPS | Temporary Help Services Employment | leading | QuFin convention (not a Conference Board component) |
| JTSJOL | JOLTS Job Openings | leading | QuFin convention (not a Conference Board component) |
| JTSQUR | JOLTS Quits Rate | leading | QuFin convention (not a Conference Board component) |
| T10YFF | 10-Year Yield minus Policy Rate | leading | Conference Board component (list unverified) |
| T10Y3M | Yield Curve (10-Year minus 3-Month) | leading | QuFin convention (not a Conference Board component) |
| NFCI | NFCI – Chicago Fed National Financial Conditions Index | leading | Proxy for a Conference Board component: stands in for the Leading Credit Index |
| STLFSI4 | STLFSI – St. Louis Fed Financial Stress Index | leading | QuFin convention (not a Conference Board component) |
| UMCSENT | Michigan Consumer Sentiment Index | leading | Proxy for a Conference Board component: stands in for average consumer expectations |
| GDPC1 | GDP – Real Gross Domestic Product | coincident | QuFin convention (not a Conference Board component) |
| WEI | WEI – Weekly Economic Index | coincident | QuFin convention (not a Conference Board component) |
| INDPRO | Industrial Production | coincident | Conference Board component (list unverified) |
| RRSFS | Real Retail Sales | coincident | Proxy for a Conference Board component: stands in for manufacturing and trade sales |
| W875RX1 | Real Personal Income excl. Transfers | coincident | Conference Board component (list unverified) |
| PCEC96 | PCE – Real Personal Consumption Expenditures | coincident | QuFin convention (not a Conference Board component) |
| PI | Personal Income | coincident | QuFin convention (not a Conference Board component) |
| PAYEMS | NFP – Nonfarm Payrolls | coincident | Conference Board component (list unverified) |
| UEMPMEAN | Average Duration of Unemployment | lagging | Conference Board component (list unverified) |
| UNRATE | Unemployment Rate | lagging | QuFin convention (not a Conference Board component) |
| CCSA | Continuing Jobless Claims | lagging | QuFin convention (not a Conference Board component) |
| ISRATIO | Inventories-to-Sales Ratio | lagging | Conference Board component (list unverified) |
| ULCMFG | ULC – Unit Labor Costs | lagging | Proxy for a Conference Board component: Conference Board uses nonfarm business; this is the manufacturing sector |
| CUSR0000SAS | Services CPI – Consumer Price Index, Services | lagging | Conference Board component (list unverified) |
| CPILFESL | Core CPI – Consumer Price Index ex Food and Energy | lagging | QuFin convention (not a Conference Board component) |
| BUSLOANS | C&I Loans – Commercial and Industrial Loans | lagging | Conference Board component (list unverified) |
| TOTALSL | Consumer Credit | lagging | Proxy for a Conference Board component: Conference Board uses installment credit to personal income; this is the level |
| CPIAUCSL | CPI – Consumer Price Index | lagging | QuFin convention (not a Conference Board component) |

The other 45 series are QuFin convention with a one-line reason each in
`app/data/cycle_classification.py`.

## 4. Source attributes set by hand

**EIA weekly petroleum series** (WCESTUS1, W_EPC0_SAX_YCUOK_MBBL, WCSSTUS1, WCRFPUS2, WPULEUS3, WGTSTUS1, WDISTUS1, WCRIMUS2, WCREXUS2, WRPUPUS2, WGFUPUS2, WDIUPUS2): QuFin labels all twelve *Not Seasonally Adjusted*.
EIA never marks any of them seasonally adjusted, but it also never states that they are not, so
the label is an **inference** (status: *unverified*). Units were checked on EIA's series pages.
EIA revises weekly figures only if substantive, in the next release (WPSR Appendix B), which is
why QuFin stores a changed value as a new vintage from the day it sees it.

EIA's definition of *product supplied*: Approximately represents consumption of petroleum products; 'implied' demand from disappearance out of the primary supply chain (WPSR Appendix B). Source: https://www.eia.gov/dnav/pet/TblDefs/pet_cons_wpsup_tbldef2.asp (also https://www.eia.gov/petroleum/supply/weekly/pdf/appendixb.pdf)
So the demand series labelled *Product Supplied* are implied demand, not measured sales.

Also set by hand and not independently checked: the Treasury series are labelled not seasonally
adjusted; ECB adjustment flags come from the series key (N or Y), which is the ECB's own code.

## 4a. Unit kind and currency (rule 23)

Every series records a unit kind and an ISO currency. **Derived:** read by `classify`
(`app/domain/units.py`) from the units the source itself states (FRED `units`, ECB UNIT and
UNIT_MULT, OECD measure, EIA and Treasury field definitions), at every ingest and in migration
0009's backfill. **Declared:** the reviewed table `app/data/series_units.py`, one row per catalog
series, first derived and then checked. The release check marks a series "review" when the two
disagree; a test fails on a missing or `unknown` declaration. On 7 Nov 2026 all 110 catalog series
derived to a known kind, matching their declarations.

| Judgement | Status | Basis |
|---|---|---|
| An unqualified "Dollars" is USD only for a US series; for any other country it is unknown | Design choice | The units text does not name the currency; never guessed |
| FRED "Rate" (JOLTS quits) is a percent rate | Verified | FRED notes: the quits rate is quits as a percent of employment |
| "Percentage change" (ECB HICP annual rate) is a percent rate | Verified | ECB UNIT; the series is published as a change (rule 13) |
| "Percent of GDP" is a ratio, not a rate | Design choice | A share of a denominator; compares only with other % of GDP |
| An FX rate "A to One B" is a price per unit in currency A | Verified | FRED H.10 units; e.g. CAD per USD for DEXCAUS |
| USD conversion uses only the 19 catalogued FRED H.10 rates: EUR, GBP, JPY, CAD, AUD, CHF and NZD, and since 26 Dec 2026 SEK, NOK, DKK, CNY, INR, MXN, BRL, ZAR, KRW, HKD, SGD and MYR | Verified | The seven majors and the list in `app/data/fx_ids.py`; each is declared in the macro catalog |
| Inverse quotes are inverted per observation before averaging; monthly/quarterly flows are summed in native currency before applying the display-period average FX rate; stocks use the period-end rate | Design choice | Rule 23 and `app/domain/currency.py`; preserves the chosen aggregation order and avoids averaging an inverse quote incorrectly |
| Catalog currencies without one of those FX pairs are not converted or fetched implicitly; they return no converted points and are logged as Rule 37 gaps | Unverified | No eligible USD rate is catalogued for AED, ARS, BRL, CLP, CNY, COP, CZK, DKK, HUF, INR, MKD, MXN, MYR, NOK, PLN, SAR, SEK, SGD, TRY or ZAR; candidate sources have not yet been checked |
| Barrels, barrels per day, hours and weeks are `other` (physical or time units) | Design choice | The seven unit kinds have no physical-quantity kind |
| Same scale needs the same kind, currency and scale-free unit: real (chained or CPI-adjusted) dollars never beside nominal, $/barrel never beside $/gallon | Design choice | `comparable()`; rescaling millions to billions is allowed |
| An index shares a scale only with the same stated base; a plain "Index" (diffusion, standardised) never does | Design choice | Rebase or standardise first (rule 23 b, d) |
| A count shares a scale only when the units say what is counted ("Persons", "Units"); "Number" or "Thousands" never does | Design choice | Claims, home sales and job openings are not one quantity |

## 4b. Official reserves (P1-21)

| Judgement | Status | Basis |
|---|---|---|
| Reserves excluding gold (IMF RXF11_REVS) rather than total reserves, so gold price swings do not read as reserve changes | Design choice | Standard IFS "total reserves minus gold" |
| FRED's copies (TRESEG..M052N) are used where live: 12 economies, with ALFRED vintages; the IMF API only for the 9 FRED lacks | Verified | FRED API, 7 Nov 2026 (rule 17); no economy loaded twice |
| IMF values are in units of the currency; the SCALE attribute ("Millions") is a display hint and nothing is rescaled | Verified | UK July to September 2026: the IMF API value equals FRED's (millions) times one million exactly |
| FRED's unqualified "Dollars" is US dollars | Verified | FRED names every other currency ("Domestic Currency", "Canadian Dollars"); the IMF's UNIT for these series is USD |
| Left out: China (last June 2026) and Hong Kong (last February 2024) as behind schedule; the US (not a gauge of the dollar); the euro area (members report separately) | Verified | FRED and IMF API, 7 Nov 2026 |
| Reserves are coincident | Convention | They move with current balance-of-payments flows and central bank intervention |
| IMF release dates: the last weekday of the second month after each month | Design choice | No published dates; latest month on 7 Nov 2026 was September for most economies, August for the rest (rule 9: err late) |
| Name "Foreign Exchange Reserves" | Verified | Trading Economics page title; FRED's "Reserves Excluding Gold" in the official title |

## 4c. Employment Cost Index (BLS)

| Judgement | Status | Basis |
|---|---|---|
| The Employment Cost Index (total compensation, civilian workers, SA, index Dec 2005=100) comes from FRED as `ECIALLCIV` only | Verified | FRED page, 12 Nov 2026: Seasonally Adjusted, Quarterly, Index Dec 2005=100; ingest loaded 149 vintage rows to 2026 Q3. BLS id `CIS1010000000000I` (BLS API v2: 2026 Q3 = 178.574) was removed as a duplicate (Rule H). The earlier note "not on FRED" (7 Nov 2026) was wrong |
| JOLTS job openings come from FRED (`JTSJOL`) only | Verified | The BLS series `JTS000000000000000JOL` carried the same values as `JTSJOL`; `check-data` flagged the duplicate (rule 16) and the BLS copy was removed |
| ECI release dates: 125 days after the first day of the quarter | Design choice | The API serves no release dates; BLS releases ECI near the end of the month after the quarter (about 90 to 120 days after the quarter's first day); 125 days errs late (rule 9) |
| ECI is a lagging indicator | Convention | Wages and benefits follow price inflation with a lag |
| Name "ECI – Employment Cost Index" | Unverified | Not checked against FRED, Trading Economics or the Forex Factory calendar as rule 18 asks |

## 4d. BIS series (P1-22)

| Judgement | Status | Basis |
|---|---|---|
| Policy rates (`WS_CBPOL`, monthly) are the rate at the end of the month | Verified | BIS series title "Monthly - End of period"; the series notes state the instrument for each bank (for Japan, the target for the uncollateralised overnight call rate) |
| Effective exchange rates (`WS_EER`) are monthly averages, broad basket of 64 economies, 2020=100, nominal and real | Verified | BIS attributes COLLECTION "Average of observations through period", TITLE_TS "Broad (64 economies)", UNIT_MEASURE "Index, 2020 = 100"; the load fails if the units text changes |
| BIS effective exchange rates are the same series FRED republishes (RBGBBIS, NBGBBIS, RBXMBIS) | Verified | UK July 2026: FRED 112.04 and BIS 112.24 (real), 111.75 and 111.74 (nominal); euro area 102.55 and 102.53. The small differences are BIS revisions since FRED's last update |
| FRED's BIS copies are stale, so the BIS API is read directly (non-US only, rule 17) | Verified | FRED to July 2026 and the BIS API to September 2026 on 12 Nov 2026; FRED's UK credit-to-GDP ends 2025 Q4, BIS 2026 Q1 |
| The US is left out: FRED carries the dollar indexes and credit with vintages; the euro area is left out of policy rates (ECB deposit rate stored, rule 16); Russia is left out (BIS has had no Russian official data since 28 Feb 2022; coverage list undecided); Singapore and the UAE have no BIS policy rate, the UAE no credit series | Verified | BIS API, 12 Nov 2026; BIS legal page |
| Credit-to-GDP ratio is private non-financial sector credit from all lenders, as percent of GDP; the gap is actual minus trend, in the same units | Unverified | The API's dimension labels say so (TC_BORROWERS "Private non-financial sector", TC_LENDERS "All sectors", CG_DTYPE A and C) but states no unit attribute. FRED's break-adjusted copy differs by about 1% for the UK (132.6 against 131.3 in 2025 Q4): close, not the same variant |
| The credit-to-GDP trend uses a one-sided (backward-looking) HP filter, so the gap is not rewritten by later data | Verified | BIS credit gap statistics page (data.bis.org/topics/CREDIT_GAPS, 12 Nov 2026); revisions of the underlying credit data still become new vintages |
| Dimensions: policy rates and credit in "policy", effective exchange rates in "external" | Design choice | None is scored; revisit when the scorecard moves to eight pillars (ADR 0005) |
| Cycle: policy rates and credit ratio lagging; effective exchange rates and the credit gap leading | Convention | `app/data/cycle_classification.py` gives the reasons; the gap's lead is the BIS's finding for financial stress, not for output |
| Change kinds: rates and credit measures in points, effective exchange rates in percent | Design choice | Rule 22: rates and ratios in points; indexes that stay positive in percent |
| Japan's policy rate has no value for April 2001 to February 2006 and May 2013 to August 2016; nothing else may be missing | Verified | BIS notes "from 4 Apr 2013 to 20 Sep 2016: no policy rate"; the 2001 to 2006 gap is the BIS's own (no values published), reason not stated. Any other gap fails the load (`KNOWN_GAPS`) |
| Release dates: last weekday of the following month (monthly), of the sixth month after the quarter (credit) | Design choice | No dates in the API; the BIS release calendar (2023 onwards) is never earlier than the rule, which is tested against all 73 listed dates (rule 9: err late) |
| Request volume stays well inside any sensible limit; we identify ourselves and stop when refused | Design choice | The BIS publishes no numeric rate limit (terms: it "may limit access"). One run is 5 requests, 1 s apart, with a QuFin `User-Agent`; 429 and 5xx retry with the server's `Retry-After`; a 403 or 429 that outlasts the retries stops the rest of the run. Runs must stay scheduled at most daily |
| BIS licence: free use if cited, not misleading, no extra charge to users, no advice | Verified | https://data.bis.org/help/legal, 12 Nov 2026; recorded in the catalog `licence_note` and `docs/licence-register.md` |
| Names "NEER" and "REER" | Unverified | Standard acronyms and FRED's titles (`docs/indicator-names.md`); Trading Economics and Forex Factory not checked as rule 18 asks |

## 4e. Supplier limits (rule 28)

| Judgement | Status | Basis |
|---|---|---|
| The gaps between requests (`min_interval`) keep every connector below its supplier's stated limit | Verified for BLS, EIA, BIS terms; **Unverified** for FRED, OECD, ECB, IMF, Treasury, CFTC | Table in `docs/data-connections.md` section 2b: FRED, Treasury and CFTC state no number, OECD and ECB pages could not be read on 12 Nov 2026 |
| A 403 or 429 means "stop for this run" | Design choice | Rule 28; a one-off 403 on a single series therefore also stops the rest of that run, which is the safer failure |
| Treasury page size 10,000 and CFTC page size 5,000 are accepted by the suppliers | Unverified | Both load today; neither supplier's page states a maximum |

## 4f. Canonical taxonomy and calendar (ADR 0007)

| Judgement | Status | Basis |
|---|---|---|
| Each series' pillar: its concept's override, else its old dimension (listed in `app/data/taxonomy.py`) | Design choice | Surveys, consumption, financial conditions, the dollar and the employment cost index were filed under the wrong dimension; the overrides move them. Not scored |
| A vintage dated D is known from D+1 (UTC) when a timestamp is asked for | Design choice | Vintages carry dates, not times; a timestamp on D could precede the release (rule 9: err late) |
| The euro area is coded `EMU` | Design choice | ISO has no code for it; the IMF and OECD treat it as an aggregate |
| G7, G20 and GCC flags | Verified, G20 per the G20 website | G20 follows the state participants shown on g20.org on 12 Nov 2026 (owner's screenshot): Argentina, Australia, Brazil, Canada, China, France, Germany, India, Indonesia, Italy, Japan, Mexico, **Poland**, Russia, Saudi Arabia, South Korea, Türkiye, the United Kingdom and the United States. **South Africa is not shown and Poland is**, so the flags follow the site; the EU Council's Nov 2025 summit pages still list South Africa as a member, so this is the current participant list (2026 presidency), not a change in the founding membership. The screenshot was cropped below the United States, so the EU and African Union entries were not seen and the euro-area flag is kept from the Council pages. G7 and GCC memberships are stable public facts |
| The emerging-market flag is "not an IMF advanced economy" | Verified | IMF World Economic Outlook, April 2026, Statistical Appendix, Table B lists the advanced economies (Korea, Czech Republic, Singapore, Hong Kong SAR, Denmark, Sweden, Switzerland, New Zealand, Norway, Australia, the G7 and the euro area among them); every other economy is emerging or developing by the IMF's own definition. Hungary, Poland, China, India, Mexico, Brazil, Türkiye, South Africa, Argentina, Indonesia, Russia and the Gulf states are therefore flagged emerging. The IMF says its classification "is not based on strict criteria" and changes over time: re-read it each April and October |
| Currency per country | Verified | ISO 4217 list one, published 17 Sep 2026 by SIX (the maintenance agency) |
| Central bank per country | Verified for 31 of 34 | The BIS member central banks page (bis.org/about/member_cb.htm, read 12 Nov 2026) gives the official name; Germany, France and Italy show their national central banks (Eurosystem members), the euro area shows the ECB. Qatar Central Bank, Central Bank of Bahrain and Central Bank of Oman are not BIS members: their names come from secondary sources (a central-bank directory and the Arab Monetary Fund governors list), not their own sites |
| OECD amplitude adjustment (`AA`) and working-day adjustment (`SWDA`) keep their own codes | Design choice | They are not plain seasonal adjustment |
| The first print is the calendar's "actual" | Design choice | A later revision is a vintage, not the release figure a consensus is compared with |
| Daily series are left out of the calendar | Design choice | Rates and prices are not scheduled releases |
| Calendar release dates are the stored first-publication dates; scheduled ones are the publisher's days (`app/data/official_dates.py`, supplier calendars), else an estimate from the usual lag | Design choice | Rule 9. An estimate is labelled as one, never carries a time of day and is moved from a weekend to the Monday |
| Release days read by hand for the BLS, the Census Bureau, the Federal Reserve G.17 (2027) and Statistics Canada (4 to 15 January 2027) | Verified | Each publisher's own schedule page, read 31 Dec 2026; the pages are named in `app/data/official_dates.py`. The FRED M3 survey series is dated by the advance report, which gives the figure first |
| Consensus and surprise | Not available | Trading Economics and Forex Factory consensus is proprietary and may not be scraped (rule 28); needs a licensed feed |
| The surprise score is standardised by the spread of that series' own past surprises, from at least 8 | Design choice | Needs consensus history; empty otherwise |

## 4g. Publishers and comparable scales (ADR 0007)

| Judgement | Status | Basis |
|---|---|---|
| `source_name` keeps the producer's wording; `publisher` is the one canonical organisation | Design choice | The same organisation was stored under spellings that differ by a qualifier or punctuation (the IMF, the OECD, the Treasury, the Federal Reserve Board); counts, filters and licence lookups by publisher would split. Aliases are in `app/data/publishers.py` |
| One concept across countries is by design, even where the national series differ (rules 18 and 19) | Rule | A concept is the indicator, not one national series: consumer prices are "CPI" in every country, consumer confidence is "CCI" |
| Five concepts mix scales as stored: consumer prices and core consumer prices (US index level against the euro area's annual rate), consumer confidence (Michigan 1966:Q1=100 against the OECD's long-term average = 100), the leading index (the US series' unit text omits the OECD base) and money supply (dollars against euro) | Verified | Read from the stored units of every series; declared with the basis countries are compared on in `COMPARED_AS` (`app/data/indicator_concepts.py`) |
| The US leading index is the same OECD amplitude-adjusted indicator as the other countries' | Verified | FRED's title for `USALOLITOAASTSAM` says "Amplitude Adjusted"; only its unit text omits the base |
| A concept that mixes scales and is not declared fails `check-data` | Design choice | A country added later with a different scale (the World Bank and central-bank batches, P1-23 and P1-24) cannot pass unnoticed (rule 23) |
| The by-indicator view must compare on the declared basis, never on the stored values of a concept with `sameScale: false` | Design choice | `/v1/macro/indicators` returns `sameScale`, `scaleNote` and `comparedAs` for each indicator |

## 4h. Country comparison: consumer prices and unemployment (P1-23)

| Judgement | Status | Basis |
|---|---|---|
| Countries are compared on year-on-year change (prices) and on the unemployment rate, never on index levels or head counts | Design choice | `app/domain/comparison.py`; `/v1/macro/compare/{concept}`. A concept without a basis in `BASES` is refused (404) |
| The US price index is converted to its year-on-year change from the seasonally adjusted index (`CPIAUCSL`); the others are published as annual rates | Verified | The IMF's own US figure for Sept 2026 is 3.74%; the conversion gives 3.72%. The 0.02-point gap is seasonal adjustment (the IMF series is not seasonally adjusted) |
| IMF consumer prices are each country's national all-items CPI as its statistics office publishes it, not a harmonised index | Verified (dataflow key), not compared with national releases | Key `<ISO3>.CPI._T.YOY_PCH_PA_PT.M`. Definitions differ at the margin (housing, baskets); euro area members' HICP is not used, so Germany's figure is the national CPI |
| OECD unemployment is the ILO definition, ages 15 and over, both sexes, seasonally adjusted | Verified | Key `<ISO3>.UNE_LF_M.PT_LF_SUB._Z.Y._T.Y_GE15._Z.M`; Germany Sept 2026: 4.1% |
| Coverage: 29 countries for prices, 15 for unemployment; the rest are listed on the page as not compared yet | Verified 12 Nov 2026 | New Zealand (quarterly CPI, IMF answers 400), Qatar and the UAE (latest 2025) and Kuwait (June 2026, overdue) are out for prices; the UK (July 2026, overdue) and the 17 countries the OECD does not publish monthly are out for unemployment. Nothing is filled with annual or estimated figures (rule 1) |
| Australia's monthly CPI has 17 months of history | Verified | Monthly CPI began in late 2024; shorter than the 10 years a z-score needs, so it cannot be scored yet |
| The US unemployment change over 12 months is empty for October 2026 | Verified | October 2025 has no value: the BLS did not publish it |
| Request limits of the IMF CPI dataflow and the OECD labour-force flow | Not verified | No limit is published for either; the connectors pace themselves (IMF 1 s, OECD 3 s) and stop on a 403 or 429 (rule 28) |
| Release dates of both flows are derived, erring late | Design choice | Neither API serves release dates (rule 9) |
| FRED's copies of these series were not compared with the direct feeds | Not verified | Rule 17 applies to the US; the other countries are read directly as for the BIS |

## 5. Known mismatches between a series and its textbook definition

- Unit labour costs (`ULCMFG`) is the manufacturing sector; the Conference Board uses nonfarm business.
- Consumer credit (`TOTALSL`) is the level; the Conference Board uses installment credit to personal income.
- Consumer sentiment (`UMCSENT`) is not the Conference Board's consumer expectations.
- The Philadelphia Fed new-orders index and the NFCI stand in for licensed or unavailable components.
- Richmond and Kansas City regional surveys are not on FRED (gap, not loaded).

## 6. Not covered by this audit

- The one-line plain-English explanations of each concept were written by QuFin and not compared line by line with a producer's text.
- Which pillar each series feeds and its importance beyond the sign (see section 2).
- Non-US series beyond the euro area, the BIS, OECD indices, reserves, consumer prices and unemployment: audit each when added.
- Licence status of every source (`docs/licence-register.md` tracks it; several are still *to confirm*).

All five pillars count equally in the overall score (weighted only by confidence): interim, same status as the indicator weights.

## 4i. Comparison studio: frequency harmonisation and PoC (Rules D-G)

| Judgement | Status | Basis |
|---|---|---|
| Compared series are shown at the lowest frequency they share; nothing is up-sampled | Rule D | `app/domain/harmonize.py`, `tests/test_harmonize.py` |
| Down-sampling: stocks and levels at period end, rates, ratios and indexes as the period average, flows as the period sum | Judgement | By unit kind; flows are the listed concepts `FLOW_CONCEPTS` (jobless claims, trade balance, budget balance, interest expense, current account). Seasonally adjusted annual rate series (housing starts, retail sales) are averaged, because summing a monthly annual rate is wrong. The rule applied is returned on every series |
| An unfinished period (a month with three of four weeks) is dropped, never shown as a full period | Judgement | `aggregate` checks that every monthly or quarterly member is present and that the last weekly or daily observation falls within a week (four days for daily) of the period's end |
| PoC is the change from the previous display period (week, month, quarter, half-year or year, per the chosen frequency); a rate or spread changes in points; a series published as a change is shown as published; a zero or negative base gives no percent change | Rules 13, 22, E | `poc()`; basis-point output is not offered, points are shown as `pp` |
| `SA` is a source adjustment text starting "Seasonally"; `NSA` is "Not Seasonally"; anything else (OECD amplitude adjusted) is `OTHER` and never called seasonally adjusted | Rule B | `adjustment_tag` |
| `last_vintage` is the release date of the latest published value of any period, not a revision count | Rule C | Taken from the stored vintages |
| Actual values of different unit kinds are returned with a notice rather than refused | Judgement | Uses the rule 23 unit check |
| The 10-country cap is enforced by the API for countries and for series in an overlay | Rule F | `MAX_COUNTRIES` |


## 4j. Coverage-gap sprints: Germany, France, Italy, Kuwait, Qatar, the UK, housing (13 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The v3 workbook's FRED industrial production (`*PROINDMISMEI`) and core CPI (`*CPICORMINMEI`) are not loaded | Verified | FRED to March 2024 and March 2025 (June 2021 for Japan core): the OECD MEI copies are frozen. Another source is needed (OECD SDMX flows were not probed) |
| UK real GDP `CLVMNACSCAB1GQUK` is not loaded | Verified | FRED marks it DISCONTINUED (last 2020 Q3); the ONS `ABMI` (chained volume level, SA) replaces it. The workbook's `IHYQ` (quarter-on-quarter growth) is derived exactly from `ABMI`, so it is not stored as well (rule 16) |
| UK unemployment from the ONS (`MGSX`, 16 and over, SA, three-month window dated by its last month), not FRED or the OECD | Verified | FRED `LRHUTTTTGBM156S` is SA with vintages but ended June 2026 (updated 15 Oct 2026) and the OECD copy was overdue on 12 Nov 2026; the ONS has July 2026 and the release check passes it |
| UK core CPI is the ONS 12-month rate excluding energy, food, alcohol and tobacco (`DKO8`) | Verified | Series title read from the ONS; published as a change, so never changed again (rule 13) |
| ONS values have no vintages, so each period is dated by a late-erring rule (`ons_calendar.py`) | Unverified | Exact ONS release dates per past period were not read; a UK backtest is conservative, not exact |
| Real GDP of Germany, France, Italy, Japan, Canada is from FRED (`CLVMNACSCAB1GQ{DE,FR,IT}`, `JPNRGDPEXP`, `NGDPRSAXDCCAQ`), SA with vintages | Verified | FRED metadata, 13 Nov 2026; each in its own currency, so compared as growth (`COMPARED_AS`); the US series is an annual-rate level |
| Goods trade balance of Germany, France, Italy, Japan and Canada is a new concept, `merchandise_trade_balance`, in US dollars | Verified | FRED `XTNTVA01{DE,FR,IT,JP,CA}M667S` are goods only (OECD, exchange-rate converted); the US `BOPGSTB` is goods and services, so it is a different concept and not compared with these. The UK series `XTNTVA01GBM667S` was loaded and then removed: it fell overdue on 13 Nov 2026 (FRED posts the OECD's UK figures every second month); replaced by the ONS series `ONS_BOKI` (section 4l) |
| Germany, France and Italy get no policy rate | Verified | The BIS has none for them (the ECB rate, stored for the euro area, applies); effective exchange rates, credit and credit gap are loaded per country |
| Kuwait has a BIS policy rate and IMF reserves; Qatar has IMF reserves only | Verified | BIS policy rate to October 2026 for Kuwait, none for Qatar; IMF reserves to September (Kuwait) and August 2026 (Qatar). Their CPI stays out: Kuwait to June 2026 (overdue), Qatar to August 2025 |
| Residential property prices: BIS nominal index (2010 = 100), 25 economies; the HOUSING pillar is stored and shown, not scored; cycle "leading" (rate-sensitive) | Judgement | Pillar and cycle are QuFin's classification (`cycle_classification.py`). Japan left out: 2025 Q4 against 2026 Q2 for all others, failed the release check. Russia left out (BIS stopped receiving its official data) |
| The US property price index is read from the BIS, not FRED | Verified | FRED's copy `QUSN628BIS` (NSA, with vintages) ended 2026 Q1 while the BIS had 2026 Q2 (13 Nov 2026) |
| Rule I: every series starts in 1990 (extended to the 297 earlier series on 13 Nov 2026) | Verified | Each source was reloaded from 1990-01-01; a series starts later only where its source does (for example FRED GDP 1991 for Germany and 1994 for Japan, the BIS policy rate for the Czech Republic and China, Australian CPI). The BIS has no Japanese policy rate for March 1999 to July 2000, added to the known gaps |
| Not loaded for want of a source: unemployment for Brazil, South Africa, China, India, Saudi Arabia, Singapore; trade balance for Australia and Korea; industrial production and core CPI for the G7 | Gap | No keyless monthly source found; needs a decision on national sources |

## 4k. Rules J to N: where the code stands (13 Nov 2026)

The rules are adopted; the code does not meet them yet. Each line says what is true today.

| Rule | Status today | Gap |
|---|---|---|
| J: 85 countries, 169 indicators | **87 countries in the taxonomy** (85 plus Chile and Colombia); 83 have stored series; 621 series | The 169-indicator taxonomy is not in the catalog; no automatic cross-country sweep exists (the new countries were filled by hand-chosen IMF, World Bank, Eurostat and FRED series); the 50 new countries' attributes are unverified |
| K: highest frequency first | Partly: ECB policy rate daily, US claims weekly. BIS policy rates and effective exchange rates are monthly for countries whose central banks publish daily | No audit of every series against the highest frequency its source offers; no hourly series |
| L: release time and retry ladder | `HttpSource` retries 3 times (2, 4, 8 seconds), honours `Retry-After`, stops after a 403 or 429 (rule 28) | No jitter and no 15 second to 1 hour ladder; no per-series `next_release_at` column (`macro_status` derives it); no scheduler |
| M: FRED first, authentic fallbacks | In force for the US and UK (ONS). Industrial production and core CPI for the G7 are not loaded | Eurostat SDMX, World Bank and the national portals (StatCan, ABS, e-Stat, KOSIS, INEGI, CBRT, GASTAT, Stats SA, NBS) have no connector |
| N: QuFin Doctor | **Built:** `doctor [--fix] [--quick]` checks orphaned vintages, non-finite values, vintage date order and overlap, SA/NSA tags and canonical codes, duplicate country-indicator pairs, stale and missing series, frozen or overdue series, and the 85-country taxonomy; one summary line after every ingest | Not yet run in continuous integration; quarantine of a frozen series is a recommendation (take it out of the catalog), not an automatic step |
| O: three-tier cascade | Tiers 1 and 2 are in use; **tier 3 registry exists** (`country_sources.py`, 23 portals plus ECB, UNECE, WTO) and three national portals are connected: the UK ONS, the Brazilian central bank and SingStat; `doctor --gaps` lists every unpopulated pair with its tier 3 portal | Terms of every portal but the ONS are unread; no other national connector; the 2 countries without data (Isle of Man, Liechtenstein) and the pairs left out for want of a source (Korea trade balance, G7 unemployment for Brazil, South Africa, China, India, Saudi Arabia, Singapore) are not yet listed with the tiers checked |


## 4l. 85-country expansion, doctor, Eurostat and World Bank (13 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The 50 added countries' currency, central bank and emerging-market flag | **Unverified** | Written from general knowledge, not read at each central bank or the IMF (WEO Table B). Bulgaria is entered as euro (adopted 1 Jan 2026); Kosovo uses ISO-like code XKX (the World Bank's) and XK; North Macedonia's name follows the official name, the workbook says "Macedonia"; Andorra, Faroe Islands, Isle of Man, Liechtenstein, Monaco have no central bank of their own and say so; their `em` flag is false by default |
| Every one of the 85 countries has data | **Not met: 2 countries** | Liechtenstein has no current series from the IMF or the World Bank (its only World Bank figure is a 2015 GDP) and the Isle of Man has real GDP to 2023 only, which fails the release check: both need a national source. The other 83 have live series |
| IMF monthly CPI and reserves for the new economies | Verified | Probed live 13 Nov 2026, one series per request; those not current were left out: CPI for Cambodia (April 2026), Cameroon (February 2026), Serbia (December 2025), Malta (loaded, failed the release check); reserves for Bosnia (March 2025), Cameroon and Congo (December 2024), Montenegro (December 2025), Venezuela (June 2018), Iran (none). The IMF has no series for Andorra, Faroe Islands, Isle of Man, Kosovo, Liechtenstein, Monaco and North Korea |
| Spain's reserves come from FRED (`TRESEGESM052N`), not the IMF | Verified | FRED carries it to September 2026 (rule 17); no other new economy has a FRED reserves series |
| Real GDP growth is not stored beside real GDP | Judgement | Rule 16: growth is derived exactly from the level; the comparison studio computes the year-on-year change |
| World Bank consumer prices and reserves are not taken | Judgement | The IMF has monthly CPI for most (rule K) and a second copy would be a duplicate (rule 16); the World Bank's total reserves include gold, the IMF series does not |
| World Bank unemployment is an annual modelled ILO estimate | Judgement | Used only where no monthly series exists; for the 19 EU members Eurostat's monthly series replaced it (rule K) |
| World Bank values are dated 31 December of the following year | Unverified | The World Bank gives no release date per value; a rule that is never early, so a backtest is conservative |
| UK goods trade balance is the ONS `BOKI` (£ millions, SA, to September 2026) | Verified | Series title read at the ONS; released 12 Nov 2026; replaces the FRED mirror that went overdue; compared against the dollar series by standardising (`COMPARED_AS`) |
| Industrial production and core CPI for the euro area, Germany, France, Italy are from Eurostat | Verified | Production to September 2026 from 1990; core HICP (dataset `prc_hicp_minr`, annual rate) to October 2026 from 1997; the old dataset `prc_hicp_midx` ends in December 2025 and FRED's mirrors are frozen. The euro area core HICP is already stored from the ECB, so Eurostat supplies Germany, France and Italy only (rule 16) |
| Industrial production for the euro area uses the 21-member aggregate (`EA21`) | Judgement | Bulgaria joined on 1 Jan 2026; Eurostat's `EA21` is the current composition, back-cast; the ECB's HICP series stored for the euro area is `U2` (changing composition) |
| Australia's goods trade balance is FRED `XTNTVA01AUM667S`; Korea's is not loaded | Verified | FRED to August 2026 for Australia; `XTNTVA01KRM667S` stopped in December 2024 |
| Japanese policy rate has no value for March 1999 to July 2000 | Verified | The BIS API (13 Nov 2026); added to the known gaps |
| The Eurostat API was announced unavailable on Friday 13 November 14:00 to 23:00 | Noted | If a Eurostat load failed on that day, rerun it |


## 4m. Tier 3 registry, national-portal series and fail-fast log (13 Nov 2026)

Each probe was one attempt (no retry loops). Tiers checked are named for every miss (Rule O).

| Judgement | Status | Basis |
|---|---|---|
| `app/data/country_sources.py` registers the 23 national portals and the ECB, UNECE and WTO | Done | Written from general knowledge on 13 Nov 2026, no browsing. Its `terms_checked` date is set only for the ONS, whose terms were read (the brief asked for 2026-11-13 on all entries: not done, because no other terms were read); `endpoint_verified` is set for the ONS, the BCB and SingStat, which were called live |
| Free-key portals and their `.env` names | Listed | `QUFIN_INSEE_API_KEY`, `QUFIN_BDF_API_KEY`, `QUFIN_DESTATIS_API_KEY`, `QUFIN_ESTAT_APP_ID`, `QUFIN_INEGI_TOKEN`, `QUFIN_BANXICO_TOKEN`, `QUFIN_KOSIS_API_KEY`, `QUFIN_ECOS_API_KEY`, `QUFIN_EVDS_API_KEY`, `QUFIN_MAS_API_KEY`, `QUFIN_STATSNZ_API_KEY`, `QUFIN_BCCH_API_KEY`, `QUFIN_WTO_API_KEY`; the US keys `QUFIN_BLS_API_KEY`, `QUFIN_BEA_API_KEY` and `QUFIN_FRED_API_KEY` exist. The names are QuFin's own; the registration pages were not looked up |
| South Africa quarterly unemployment from FRED `LRUNTTTTZAQ156S` | Verified | SA, 2000 Q3 to 2026 Q2, updated 15 Oct 2026; monthly does not exist (tiers 1 checked) |
| Brazil unemployment (BCB SGS 24369) and goods trade balance (22707) | Verified | Both to September 2026. 24369 starts in 2012: windows before it answer 404 "Value(s) not found", handled as empty. Neither is seasonally adjusted. FRED has no Brazilian unemployment; the OECD has no monthly series (tiers 1 and 2 checked on 13 Nov 2026) |
| Singapore unemployment from SingStat table M182342, series 1 | Verified | Called "Total Unemployment Rate, (SA)" in the table, not "Overall" as in the brief; quarterly, 1992 1Q to 2026 3Q. Terms read 24 Dec 2026 |
| Eurostat monthly unemployment (`une_rt_m`, SA, total, percent of labour force) for 19 EU members | Verified | Replaces the World Bank's annual figure for Austria, Belgium, Bulgaria, Croatia, Cyprus, Estonia, Finland, Greece (Eurostat code EL), Ireland, Latvia, Lithuania, Luxembourg, Malta, the Netherlands, Portugal, Romania, Slovakia, Slovenia and Spain (rule K, rule M); the 19 World Bank series were removed |
| Bulgaria and Malta monthly unemployment from Eurostat | Resolved 15 Nov 2026 | Both loads answered HTTP 307 on 13 Nov 2026, the day Eurostat announced a maintenance window (14:00 to 23:00); not retried then (fail fast). On 14 Nov both endpoints answered 200 with no redirect and both series loaded (321 months, to September 2026). Their World Bank annual unemployment was removed. `base.py` still does not follow redirects, on purpose: a followed redirect can carry an API key to another host and skips the pacing and refusal checks |
| Switzerland monthly unemployment | Not available | OECD answered 404 on 13 Nov 2026 (tier 2). Tier 1 (FRED) not probed; tier 3 (Swiss Federal Statistical Office) registered, terms unread |
| Chile and Colombia are in the taxonomy (87 countries) | Done | Added at the owner's request beyond the 85-country list; currency, central bank and emerging-market flag unverified like the other 50. The policy rates come from the BIS (`BIS_CBPOL_CL` to October 2026, from 1997; `BIS_CBPOL_CO` from 1995) and monthly unemployment from the OECD (Chile to August 2026 from 1990, Colombia to September 2026 from 2007). Their CPI was not asked for and is not loaded |

## 4n. BIS: thirteen further measures (17 Nov 2026)

One request per measure, paced at one second, no refusal. Each key, area list, unit and release lag
was read live first: see `docs/bis-probe-2026-11-17.md`.

| Judgement | Status | Basis |
|---|---|---|
| Use the keyed API for every flow, no bulk reader | Decided | A keyed request is under 1 MB even for the two debt flows whose bulk files are 62.6 and 147 MB; the connector already pages by measure, keeps the raw response and stops on 403 or 429. A reader would add a second ingestion path for no series |
| 385 series added, from 1990 or the BIS's first period | Verified | Household credit 41 economies, government credit 28, debt service ratios 29 / 16 / 16, US-dollar credit to non-banks 11, central bank total assets 45, international debt securities 68, debt securities issued by government 42, non-financial corporations 38 and financial corporations 41, commercial property 7, consumer prices 3. `check-data` after loading: all 385 on schedule |
| Credit to the non-financial sector (total) and to non-financial corporations are not stored | Judgement | Total = private (stored as the credit-to-GDP ratio) + government; corporations = private - households. Both are exactly derivable (rule 16), recorded in `REDUNDANT`. The identities hold only if the credit-gap flow and `WS_TC` share a valuation basis, which was not compared |
| Debt service ratios: private, household and corporate are three indicators | Judgement | A ratio of sums is not a sum of ratios, so none is derivable from the others |
| Central bank total assets are the quarterly series, not monthly | Deviation | The monthly series loaded first and 33 of 48 were marked overdue on 17 Nov: the BIS releases months in March, June, September and December batches, and the release check expects a monthly series monthly. Widening the grace period is not allowed (rule 2), so the quarterly series, which has the BIS's own cadence and reaches 2026 Q2, replaced it. Rule K (highest frequency) is not met for these |
| Central bank total assets join `central_bank_balance_sheet` | Done | Same concept as the Fed's `WALCL` (rule 19), compared as year-on-year change because the amounts are in different currencies (`COMPARED_AS`). The euro area's own ECB balance sheet was not checked for a duplicate |
| International debt securities and debt service ratio units are not published by the BIS | Unverified | No unit attribute in the response. Millions of US dollars (US total 3,104,204 = $3.1 trillion) and percent of income follow the BIS's descriptions; a changed unit would not be caught by the load |
| Commercial property: one series per economy, mixed property types and coverage | Judgement | Seven economies (Germany, Spain, Indonesia's big cities, the Netherlands' offices, Saudi Arabia's retail, Slovenia's and Turkey's offices and retail). Compared as year-on-year change (`COMPARED_AS`). Japan ends two quarters early, Greece is half-yearly, Poland and Portugal annual |
| The United States is left to FRED for every new measure | Resolved for commercial property, otherwise open | Rule 17 was replaced by rule P on 18 Nov 2026: FRED is not preferred for being FRED. US commercial property now comes from the BIS (section 4s). A US debt service ratio and total credit remain unmeasured |
| Consumer prices only for economies no other source covers | Done | New Zealand, Malta and Serbia (monthly, year-on-year, from 1990 or 2007). The IMF came first (rule 16): Chile (442 months) and Colombia (441) loaded from it the same day. Kuwait's BIS series ends in June 2026 and was marked overdue, so it is out. Not in the BIS: Andorra, Cambodia, Cameroon, the Faroe Islands, the Isle of Man, Kosovo, Liechtenstein, Monaco, North Korea, Qatar; the UAE ends in December 2025 |
| Economies with a gap or a stale series are left out | Done | International debt securities: Oman, Congo, Kuwait, Kenya, Liechtenstein, Cambodia, Nigeria (missing quarters), Moldova (ends 2002), Iran (ends 2009). Corporate debt securities: Lithuania, Latvia. Central bank assets: Israel, Indonesia, South Korea (a quarter late), Kuwait (missing quarters) |
| CPMI payments and FMIs | Not requested | Annual, eight tables, not a market indicator; the owner declined it |
| Release dates are derived from the BIS calendar dataflow | Verified | `BIS_REL_CAL`, with dates into 2027, gave the lags used; two new rules in `bis_calendar.py` (`cbta_release`, `cpi_release`), tested |
| Eight older series and two oil series went overdue on 17 Nov | Open | The IMF reserves for Austria, Brunei, Ghana and Uzbekistan, the IMF consumer prices for India, Moldova and Portugal and ONS UK unemployment had no new release; the two FRED oil series (`DCOILWTICO`, `DCOILBRENTEU`) were a few days late and loaded on a refresh the same day |

## 4o. Coverage matrix generated from the database (17 Nov 2026)

`uv run python -m app.cli coverage-matrix --out FILE` replaces the hand-made seed CSV
(`coverage_matrix_seed.csv`, 15 Nov 2026). The seed matched the database exactly on that day (629 of
629 held cells) but could not be used to decide what to ingest next.

| Judgement | Status | Basis |
|---|---|---|
| A gap is only counted where the indicator can exist for the country | Done | Each indicator has a scope from the catalog: `global` (declared for two or more countries), `country_specific` (one country: US jobless claims, JOLTS, Empire State), `commodity` (EIA weekly petroleum supply and demand), `market` (currency pairs, WTI, Brent, Henry Hub). 46 + 12 + 10 of the 99 indicators are not global; their cells for other countries are `NOT_APPLICABLE`. The seed marked 5,712 of its 6,851 gaps (83%) as gaps that are not |
| Coverage is held over global indicators only | Done | 940 usable of 2,697 cells (35%) on 17 Nov 2026, against 8% of the whole grid |
| Source, frequency, first and last period, pillar are per cell, read from the stored series | Done | The seed copied one value to every cell of a concept (Albania's unemployment read "bcb, eurostat, fred, oecd, ons, singstat, worldbank" and "Annual, Monthly, Quarterly"; it is World Bank, annual). Rule K needs the real frequency per cell |
| `OVERDUE` and `NOT_LOADED` are separate from `GAP` | Done | Eight stored series are past their release (usable = false, rule 3); a series declared in the catalog and not stored is `NOT_LOADED` (none on 17 Nov). Both carry the tier 3 portal as `GAP` does |
| `TARGET` is called `HAVE` | Done | The seed's `TARGET` meant "already held", which reads as "to acquire" |
| All 87 taxonomy countries and all declared indicators | Done | The seed had 85 countries (no Isle of Man, Liechtenstein) and lacked the 11 BIS indicators added on 17 Nov |
| "Global" means two or more countries, `doctor --gaps` means eight or more | Open | The doctor's `WIDELY_HELD = 8` hides money supply (2 countries), industrial production (5), core consumer prices (6) and commercial property (7), the four largest real gaps in the matrix. A test checks every pair the doctor lists is a `GAP` or `NOT_LOADED` here; the doctor's threshold was not changed |
| Derived-not-stored indicators and removed series have no status | Open | The matrix reads the database and catalog only; a `DERIVED` or `REMOVED` status would need the reasons kept as data, not in this register |

## 4p. Portugal consumer prices moved from the IMF to FRED (18 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| Seven IMF series were overdue because the IMF had no newer data, not because of the schedule | Verified | Stored data and the live IMF API both ended in July 2026 for IMF reserves of Austria, Brunei, Ghana, Uzbekistan and IMF consumer prices of India, Moldova, Portugal. Peers were current: 29 of 47 reserves series at September and 8 at October; 44 of 70 consumer price series at September and 12 at October. For the four reserves countries the IMF's own SDR series ran to October while the country-reported reserves and gold stopped at July: the countries had not reported |
| The IMF release dates are derived, not published | Judgement | `imf_calendar.py`: the last weekday of the second month after the period; the freshness check adds a 31-day step, the median derived lag (90 days) and 14 days of grace. Typical economies arrive faster (4 to 7 weeks), so the rule is late for them, as rule 9 asks; the seven series are 80 days or more behind it |
| Portugal consumer prices come from FRED `CP0000PTM086NEST` (Eurostat HICP, all items, index 2025 = 100) | Done | Monthly to September 2026, updated by FRED on 16 Oct 2026; loaded from 1990. FRED first (rule H), one source per pair (rule M): `IMF_CPI_PRT` was removed. It is the harmonised index, not Portugal's national CPI. The OECD copies of the national CPI on FRED (`PRTCPIALLMINMEI`) ended in April 2025 |
| India and Moldova consumer prices, and the four reserves series, stay overdue | Open | No fresher keyless source was found (FRED's OECD copies of India's CPI ended in March 2025). They return when the IMF receives the countries' data, or when a national portal is chosen (tier 3 terms unread). Grace periods were not widened (rule 2) |
| US commercial property (open since 17 Nov) | Resolved 19 Nov 2026 | Measured against FRED's `COMREPUSQ159N`: the BIS is earlier (section 4s) |

## 4q. Rulebook compliance: variants, duplicate pre-filter, retry ladder, source history (18 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The IMF and BIS consumer price series are each country's own national CPI, not Eurostat's HICP | Verified for Europe, unverified elsewhere | `series_variants.py` labels all `IMF_CPI_*` and `BIS_CPI_*` series "National CPI". The IMF's CPI dataset holds national indexes (its series attributes do not name the index). On 19 Nov 2026 the last 12 stored months of the year-on-year rate were compared with Eurostat's HICP for the 34 stored IMF and BIS series Eurostat also covers: 33 differ from the HICP by 0.11 to 2.26 points (Germany 0.17, France 0.38, Sweden 2.18, Luxembourg 2.26), so they are not the HICP; Türkiye matches within 0.05 (Eurostat's Turkish figures come from the national office, so it is the same index). The 38 series outside Europe could not be compared this way, so the national basket and treatment of housing are not checked (rule 10). The US, euro area, Portugal, Eurostat core and ONS core series are labelled from the producers' own descriptions |
| The duplicate pre-filter finds every pair the full comparison finds | Design choice, tested | It keeps pairs that share the ratio between consecutive periods (same data, any unit) or the same value in the same period (different period grids). Two series on different period grids that differ only by a unit factor are not matched by either fingerprint, so they are not compared; a series with too few usable fingerprints (mostly zero or empty) is compared with every other series. Seeded random tests compare the filter with the full comparison |
| A refresh waits up to 81 minutes for a failing feed | Design choice | The ladder (15 s, 60 s, 5 min, 15 min, 1 h, each varied by up to 20%) runs after the other sources, so a failing feed never delays them; it is capped by the run budget (90% of `refresh_run_timeout_seconds`, now 4 hours). Only timeouts, network errors and 5xx are retried; a 403 or 429 stops the supplier for the run (rule 28) |
| Retired series stay in the database | Design choice | They are kept read-only for as-of reads before a change (rule 16), at the cost of storage. They are hidden from every list of served series and exempt from the duplicate check only against their own pair's later series |
| A provisional source decision counts as a source decision | Design choice | It serves, is scored, changes the catalog version and is preserved like any other (rule 20) |
| Source decisions so far | Done for Portugal, otherwise open | `source-decision --baseline` records Portugal consumer prices (FRED copy of Eurostat HICP, provisional, from 18 Nov 2026); the IMF series it replaced was deleted, so there is nothing to retire. No other pair has a decision, so each is served by its catalog series. Eurostat HICP for Europe will be the first real change |
| Scores are computed on request, and each distinct live score shown is kept | Done | `score_snapshots` (migration 0015) keeps what a user sees with the mechanism hidden (scores, confidence, pending releases) with both versions; the recipe is never stored. A change to the score for the same date is kept beside the earlier one |

## 4r. Consumer prices of 36 economies move from the IMF, BIS and FRED to Eurostat's HICP (19 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| Eurostat is the earliest eligible source for these economies | Judgement, provisional | Probed on 19 Nov 2026: Eurostat held October 2026 (dataset updated 18 Nov, 11:00 CET) while the series serving the pair stopped at September (August for Iceland, North Macedonia, Malta, Romania). A release cycle has not yet been measured, so each decision is provisional (rule 38) and is confirmed or reversed after the December release |
| Six economies level with Eurostat went to it by the native tie-break | Judgement, provisional | Albania, Belgium, Switzerland, Estonia, Luxembourg and Slovenia: the IMF also had October at the 19 Nov 2026 probe, so the two tied on latest period and frequency, and the real release times of the IMF are unknown (its dates are derived). The tie goes to the more native source (rule 38, Part 0): Eurostat for a European economy, which also keeps the bloc on one source. Re-measured after the December release like the others |
| Eurostat does not serve Bosnia, Moldova, Ukraine | Verified | The API answered that the selection held more than one series for `BA`, `MD`, `UA`; they keep the IMF series |
| Kosovo is a new pair | Done | Eurostat is the only source found; provisional |
| The measure changes from each country's national CPI to the HICP | Judgement | On 19 Nov 2026 the IMF and BIS series differed from the HICP by 0.11 to 2.26 points (section 4q). The HICP excludes owner-occupiers' imputed rents (ECOICOP 04.2) and counts spending in the territory by residents and non-residents. The variant is "HICP, all items"; a comparison with a national CPI shows a notice (rules 10, 18, 23). Scorecards are unaffected: only the US is scored |
| Eurostat's candidate-economy figures may be less comparable | Judgement | Eurostat says it has not fully evaluated Montenegro, North Macedonia, Serbia, Türkiye and Kosovo against the HICP rules; their variant says so |
| History is shorter for some economies | Open, owner's decision | Eurostat's HICP starts in 1997 or later, the series it replaces in 1990 for 28 of the economies. The longest losses: Iceland 1990 to 2016, Norway 1990 to 2001, Switzerland 1990 to 2005, Serbia 1994 to 2006, Albania 2008 to 2016, Malta and most euro economies 1990 to 1997. The earlier history stays in the retired series and is read as of dates before the switch (rule 16); charts of today's series start later. Rule 38 does not weigh history depth, rule 33 wants it: no splicing from a second source is allowed |
| The final figure replaces the flash as a new vintage | Verified in the store | `record_latest` dates a period by its first read (never later than the derived date) and closes the old value when a revision arrives, so flash and final are separate vintages. The flag `e` itself is not stored per observation (open) |
| The derived release date is late for Eurostat | Judgement | `hicp_release` is the last weekday of the month after; the real final is 15 to 18 days after the month (Eurostat metadata, read 19 Nov 2026). A first read earlier than the derived date is used instead, so freshness is judged on the real first read |
| Reuse terms of the HICP dataset | Unverified | The copyright page returned 404 on 19 Nov 2026. The general notice read on 13 Nov 2026 allows commercial reuse with attribution for EU, EFTA and candidate data; no dataset-specific terms were found |
| Retired series are protected from pruning | Done | The doctor and the FRED job's prune keep the 35 predecessors (`PREDECESSORS`), because their history is read as of dates before the switch |
| Order of a switch: decisions first, then the load | Design choice | A retired series gives up its canonical code (the unique index allows one live series per country and indicator), which the new series takes. Run `source-decision --baseline`, then `ingest-eurostat`, in every database. The refresh plan only covers stored series, so the new series must be loaded once by hand |

## 4s. US commercial property prices from the BIS, not FRED (19 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The BIS is earlier than FRED for US commercial property | Verified, provisional | Probed 19 Nov 2026. BIS `WS_CPP` US (whole country, all commercial properties, not seasonally adjusted, price index 2010 = 100): quarterly to 2026 Q2, from 1945 Q4. FRED `COMREPUSQ159N`: quarterly, to 2026 Q1, from 2005, last updated 1 Oct 2026. FRED's own first-seen dates show it receives the data in batches (Q4 2024 and Q1 2025 on 2 Sep 2025, Q2 2025 on 8 Dec 2025, then Q3 2025 to Q1 2026 all on 1 Oct 2026), 184 days or more after the quarter; the BIS had Q2 within 142 days |
| The two are different measures | Judgement | The BIS series is an index level built from CoStar's repeat-sales index since 1996 and appraisal-based series before (source: the Federal Reserve's Financial Accounts, series `FL075035503`). FRED's is the IMF's financial soundness indicator, "Commercial real estate prices", as a percent change from a year ago, and carries the IMF's copyright notice ("reprinted with permission"). Both are quarterly; the series is compared as year-on-year change (`COMPARED_AS`) |
| Frequency is equal, so earliest decides | Verified | Both are quarterly. No tie, so the native tie-break (rule 38, Part 0) is not used |
| The BIS licence allows QuFin's use | Verified | The licence register row for the BIS (attribution, no endorsement, no charge): availability of the series is "All users". The underlying CoStar data is third-party, and the BIS publishes it openly; its own terms for that data were not read separately |
| No vintages | Judgement | The BIS API serves current values only; QuFin records each value as first seen and a revision as a new vintage (rule 6) |
| Recorded as a provisional decision | Done | `source-decision --baseline` records `BIS_CPP_US` for the pair (US, commercial property prices) from 19 Nov 2026; there is no predecessor series, because FRED's was never stored. It is re-measured after the next quarterly release (rule 38) |
| Code that still said FRED first | Done | `NON_FRED_ALLOWED` now records the rule 38 reason for `BIS_CPP_US`; the tests that kept the US out of the BIS accept commercial property and residential property (`BIS_SPP_US`), as measured |

## 4t. The FRED-first checks retired (19 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The code no longer requires US series to come from FRED | Done | `NON_FRED_ALLOWED` became `SOURCE_REASONS`, a record of why a source was chosen, and the two tests that failed any unlisted non-FRED US series are replaced by consistency tests (each reason names a real series, and a BIS series for the US must say why). The wording of old rules 17, H and M in code and docs now points to rule 38 or rule 16 |
| US sources chosen under the retired rule 17 are not re-measured | Open | FRED is still the source of most US series, the Employment Cost Index, FRED's copies of IMF reserves and a few European series (real GDP and trade balance of five economies, and others). They were chosen because FRED was first, not because they were measured earliest. Rule 38 says to re-measure them at least once a quarter; none has been |
| A general check that a native source was considered cannot be written yet | Gap | A test of "every series not from its native source has a reason" would flag 450 European series today: BIS 299, World Bank 80, OECD 34, IMF 28, FRED 9. Most have no Eurostat candidate at all (credit, property prices, annual indicators), so the BIS or the World Bank is the only source. Telling those from real misses needs a table of the candidates that publish each pair (rule 37); it does not exist, so the check stays a record |
| The refresh order still starts with FRED | Design choice | `SOURCE_COMMAND` runs FRED first because most series come from it. It is a run order, not a source preference |


## 4u. Staging, slice 1: timing the IMF against Eurostat's HICP (20 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The 32 IMF consumer price series are staged again so December can be timed on both sides | Design choice | The 36 Eurostat decisions of 19 Nov are provisional until a release cycle is measured (rule 38). The IMF series that served them are retired and read-only, so they cannot be refreshed; each is loaded as `CAND_IMF_CPI_<area>`, a `staged` series, from 1990 |
| A staged series never holds the canonical code, is never served and never compared | Done | `lifecycle` is `staged`; `MacroStore.list_series()` leaves it out, the API answers 404 for it, the scorecard and the duplicate check do not read it, and its canonical code is empty because one live series per country and indicator holds the code |
| The day a period was first read is kept apart from the vintage date | Design choice | `record_latest` dates a period by the earlier of its derived release date and the day it was seen, which understates the lag of a late source. `candidate_sightings` keeps the day itself. Periods present at the first load are `bootstrap`: published before QuFin looked, so they say nothing about timing |
| The refresh loads staged candidates once a day and never fails on them | Design choice | A step `ingest-staged` is planned only when staged series are stored and none was loaded today (rule 28); a failure is reported as `overdue`, not `failed` (rule 2) |
| Candidates exist only for the pairs under provisional decision | Open | The BIS and FRED candidates (Malta and Serbia consumer prices, US commercial property), and every other pair, follow with the candidate table of slice 4 |
| Nothing measures the lag yet | Open | The sightings are kept from the first refresh; slice 2 turns them into a lag per candidate and compares it with the series that serves the pair |

## 4v. Staging, slice 2: how the lag is measured (20 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The lag is the days from the end of the period to the day QuFin first read it | Design choice | Rule 38 (a). The day QuFin first read a value is an upper bound of the day the source published it, because QuFin looks once a day; both sides are measured the same way, so the bias is shared |
| Only periods published after the candidate was first loaded are compared | Design choice | Periods present at the first load are `bootstrap`: nobody knows who published them first |
| A source that has not shown a period yet is later, and is counted | Design choice | If the other side first read the period on or before the day this one was last loaded and this one had nothing, its lag is at least the days since the period ended. The table marks such a lag with a `+`. Without it a silent source would never lose |
| One published period is enough to judge, and every verdict stays provisional | Judgement | Rule 38 says "at least one release cycle" (`MIN_RELEASES`). With one period the median is that period; the decision stays provisional and is re-measured each cycle |
| The verdict compares periods won, the action compares median lags | Design choice | `measure-candidates` shows who was earlier in more periods and runs `choose()` on the median lags and the latest periods: a tie goes to the more native source. It records nothing |
| First real reading, 20 Nov 2026 | Open | Eurostat's October was first read 18 days after the month. The IMF had not shown October for most of the 32 pairs, so each is at least 21 days (a bound); the verdict is "served earlier, confirm" until the IMF publishes and a real lag replaces the bound |

## 4w. Staging, slice 3: from a measurement to a decision (20 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| A lower bound is not a measurement | Design choice | `decide-sources` acts only when at least one period was read on both sides. While the candidate has published nothing the verdict is shown and the action is `wait`; on 20 Nov 2026 all 32 pairs wait |
| Only a confirmation is recorded by a command | Design choice | A replacement changes the source of a pair, which needs a catalog entry: a reviewed pull request that the owner merges and a row here (rules 26 and 38). `--apply` therefore confirms provisional decisions and never replaces one |
| A confirmation holds for one database until it is written in the code | Open | `decide-sources --apply` changes the decision in the database it runs on. A fresh database is built from `app/data/source_baseline.py`, so the owner sets `status` there to make it permanent |
| A winner takes a new series id | Design choice | The series that served the pair before keeps its id, retired, so its history stays readable as of earlier dates; the winner is added to the catalog under an unused id and `promote-candidate` copies the staged values, vintages and first-read days into it in one transaction |
| The staged copy is removed after the move | Design choice | It never served or scored anything, so no as-of read refers to it; keeping it beside the new series would store the same data twice (rule 16) |
| Which pairs are confirmed | Superseded | By section 4x: the Eurostat pairs are confirmed by rule 38's *Bloc aggregator first*, without a measurement |

## 4x. Bloc aggregator first (20 Nov 2026, v3.5)

| Judgement | Status | Basis |
|---|---|---|
| Eurostat serves any pair it publishes for its economies, however early another source is | Owner decision (rule 26 review pending) | Comparability across the bloc (rule 23) outweighs a few days of freshness. The lateness is priced into every score like any source's (S2). The United States and every other economy keep the measures |
| Eurostat's economies are the EU27, the euro area, IS, NO, CH, LI and AL, BA, GE, MD, ME, MK, RS, TR, UA, XK | Design choice | `EUROSTAT_ECONOMIES` in `app/domain/source_selection.py`. Whether Eurostat publishes a given indicator for one of them is checked by the probe, not assumed |
| An outage splices nothing | Design choice | The pair is unusable (rule 3) and drops out of scores (S2). The other candidates are staged and timed after one release cycle past the grace period, and the owner may approve a change (rules 6, 16 and 20 forbid splicing definitions) |
| The 32 staged IMF series are removed | Design choice | Nothing is measured for those pairs, so staged copies would only be stored. `prune-staged --yes` removes them after a backup; they never served or scored anything |
| The 36 Eurostat HICP decisions are confirmed | Design choice | `app/data/source_baseline.py`; `source-decision --baseline` raises a database's provisional ones. The US commercial property decision stays provisional |

## 4y. Staging, slice 4a: FRED's copy against the BIS for US commercial property (20 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| One candidate is registered | Design choice | `CAND_FRED_CPP_US` (FRED `COMREPUSQ159N`, quarterly) is timed against `BIS_CPP_US`, the only pair still decided by measurement. Other pairs and the discovery job (rule 34) come in slice 4b |
| A FRED candidate is dated by its own vintages | Design choice | The first vintage that carried a period is its release date; the value stored is the latest vintage. First-read days (`candidate_sightings`) are still the day QuFin saw the period |
| Quarterly lags count from the end of the quarter | Design choice | `Candidate.months` (3 here) goes to `read_period`, so both lags are measured from the quarter's end and are comparable |
| The first measurement is preliminary | Open | One period was read on both sides on 20 Nov 2026 (BIS 142 days, FRED at least 144): too few to confirm. `decide-sources` waits until the verdict rests on a release cycle |

## 4z. US series chosen under the retired rule 17 are re-measured against the BLS (21 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| Eleven US series FRED serves are timed against the BLS | Design choice | The BLS is their original producer: payrolls, unemployment rate, average weeks unemployed, manufacturing hours, CPI (all items, core, services), PPI final demand, job openings, quits rate and the Employment Cost Index. Each BLS series id was fetched live on 21 Nov 2026. Other FRED series have other original producers (DOL, BEA, the Federal Reserve) with no connector yet, so they wait for slice 4b |
| A BLS candidate is described like the series it is timed against | Design choice | The BLS API returns current values and no vintages; title, units, frequency, adjustment, dimension and cycle come from the stored FRED series. The first-read day of a period is the day it first appears |
| A tie goes to the BLS if the lags are level | Per rule 38 | The original producer outranks the bloc aggregator (FRED) in the tie-break (Part 0). Changing a source is a reviewed pull request and `promote-candidate`, never a command |
| No source decision exists for these pairs yet | Open | `decide-sources` reports "not what serves it" until a baseline decision records FRED as serving each pair. `measure-candidates` is unaffected and shows the lags |
| The measurement needs a release cycle | Open | All 11 were staged on 21 Nov 2026 and have published nothing since. The FRED series are timed from their own vintages; the BLS from the day each period first appears |

## 5a. Discovery probe, report first (21 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The probe stores nothing | Design choice | It reports what each source publishes against what QuFin holds. Staging and serving stay decisions for a reviewed pull request (rules 26, 34, 38) |
| Three indicators, two sources | Design choice | Industrial production, core consumer prices and money supply, against the OECD (one wildcard request answers for every economy) and Eurostat (one request per economy it serves). The keys were checked live on 21 Nov 2026. Other sources and indicators are added as probes in `app/data/probes.py` |
| Eurostat's answer wins for its economies | Per rule 38 | For an economy Eurostat serves, a Eurostat series would serve the pair whatever the OECD shows (Bloc aggregator first) |
| A series is current if its latest period is within 150 days | Design choice | A recent window of eight months is read; this is a screen for the report, not the release check of rule 2 |
| First report, 21 Nov 2026 | Result | Eurostat publishes 33 core CPI and 30 industrial production series QuFin lacks. The OECD adds industrial production for GB, CA, IN, MX, BR and CL, core CPI for AU, and money supply for 10 economies (GB, JP, CA, AU, NO, HU, ZA, KR, IS, CO). Eurostat could not be read for Iceland and Kosovo (the selection holds more than one series). OECD series for 24 other economies are behind schedule and are not counted |
| Eurostat has no money supply | Open | Euro area money comes from the ECB (already held); other Eurostat economies need their central banks or the IMF |

## 5b. Gap candidates staged from the probe's findings (21 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| 80 series are staged | Result | From the 21 Nov 2026 probe: Eurostat core consumer prices for 33 economies and industrial production for 30; OECD industrial production for GB, CA, IN, MX, BR and CL, core consumer prices for AU, and broad money for GB, JP, CA, AU, NO, HU, ZA, KR, IS and CO. Each series loaded live on 21 Nov 2026 (to 440 months for most) |
| Staged is not served | Per rule 34 | No gap candidate is served, scored or compared, and coverage stayed at 944 of 2,697 cells. A reviewed pull request that verifies licence, definition and release schedule promotes one (rules 26 and 34) |
| A gap candidate has nothing to time | Design choice | `serves` is empty, so `measure-candidates` and `decide-sources` skip it. For an economy Eurostat serves, Eurostat wins by rule 38 (Bloc aggregator first); no measurement decides it |
| A gap candidate describes itself | Design choice | Title, units, adjustment, dimension and cycle are written in `app/data/candidates.py`. The dimension and cycle of money supply (`policy`, `leading`) and of the OECD series are my classification and need the owner's review before promotion (rule S5-style review of cycle) |
| Only current economies were staged | Design choice | The probe's `current` flag (latest period within 150 days). OECD series that are behind schedule (24 economies) and Eurostat's Iceland and Kosovo industrial production (the selection holds more than one series) are not staged |
| The daily refresh loads them | Open | `ingest-staged` now has 92 candidates, about 4 minutes a day at the suppliers' own pace (Eurostat 2 s, OECD 3 s per series). If that crowds the run, split the staging step from the refresh |

## 5c. Probe extended to BIS and the OECD; its findings staged (22 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| The probe now covers 21 more indicators | Result | 18 BIS measures (one wildcard request each) and OECD leading index, business confidence, consumer sentiment and unemployment, in `app/data/probes.py`. Commercial property prices (a key per economy) and the IMF (licence open) are not probed |
| A quarter counts as current within 345 days | Design choice | A BIS quarter is dated at its start and published about a quarter and a half later; 150 days would mark every quarterly series behind. A screen for the report, not the release check of rule 2 |
| 145 series are staged | Result | BIS: 135 (effective exchange rates 31 + 31, credit to GDP 17 and its gap 17, policy rate 8, international debt securities 9, central bank balance sheet 4, property prices 5, other debt and credit measures 12). OECD: leading index for CN, business confidence for BR, ZA, ID, IL, CO, consumer confidence for IN, ZA, ID, IL. Each loaded live on 22 Nov 2026 |
| Eurostat's economies are left out where Eurostat also publishes | Per rule 38 | Residential property prices, business and consumer confidence and unemployment are not staged for an economy Eurostat serves (23 property-price, 5 business-confidence, 2 consumer-confidence economies). They wait for a Eurostat probe of those indicators, which is not built |
| Staged is not served | Per rule 34 | Coverage stayed at 944 of 2,697 cells and the live series at 1,018. A reviewed pull request verifies licence, definition and release schedule before one is served (rules 7, 26, 34) |
| BIS limits | Open | The BIS says to cite it, and its terms limit property-price sub-series (see the licence register); the BIS commercial property series stay unstaged. `BisClient` keeps its 1 s interval and stops after a 403 or 429 |
| Classification of the OECD series | Open | Dimension and cycle copy the served OECD series (`growth`/`leading`, `sentiment`/`leading`); the owner reviews them before promotion |
| The daily refresh loads 237 candidates | Open | Several more minutes a day at the suppliers' own pace (not timed). Split the staging step from the refresh if it crowds the run |

## 5d. Eligibility, batch A: 98 BIS series on six served measures (22 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| 98 BIS series become served series | Per rule 34 | Policy rate 7 (ID, IS, IL, MK, MY, RO, RS), nominal and real effective exchange rate 29 each, credit to GDP and its gap 15 each, residential property prices 3 (IL, MY, CO). They are added to the area lists in `app/data/bis_ids.py` (`BATCH_A`), so the catalog, the taxonomy and `ingest-bis` take them from there |
| The measures were already verified | Basis | Key, units, adjustment, cycle and release rule were verified when the measure was added (12 and 17 Nov 2026); batch A only adds economies to them. Each series was staged and loaded over its full history on 22 Nov 2026 with no missing period and the latest period in line with the economies already served (2026-10 monthly, 2026-01 and 2026-04 quarterly) |
| Licence (rule 7) | Open | The BIS terms were read on 12 Nov 2026 and cover these series. The BIS marks some property-price sub-series as proprietary or third-party; the owner confirms before the three new property-price series are relied on commercially |
| The BIS is the only candidate, so it serves from the start | Per rule 38 | Eurostat does not publish effective exchange rates, credit ratios or policy rates, and no other candidate has a current feed for these pairs. Each pair gets a provisional decision dated 22 Nov 2026 (`app/data/source_baseline.py`) until a release cycle is measured |
| Residential property prices of Eurostat's economies are not served | Per rule 38 | 23 economies wait for a Eurostat probe of that indicator |
| 37 staged BIS series are held back | Open | Russia (10): the BIS stopped receiving official data in Feb 2022 and coverage-universe.md marks it undecided. United States (13): FRED may also serve those pairs, so rule 38 times the two first. Missing periods (10): Kuwait, Oman, Kenya, Liechtenstein, Cambodia, Nigeria and the Congo on international debt securities or central bank assets, Latvia and Lithuania on corporate debt securities. A quarter behind (4): Chile's property prices and central bank assets of South Korea, Indonesia and Israel. They stay staged, and the registry keeps them |
| The staged copies of the 98 are pruned | Design choice | Once served, a candidate has done its job. `prune-staged --yes` removes the 98 staged copies (after a backup); their first-read days are lost, since `promote-candidate` handles only candidates that replace a series |
| Scorecard effect | Open | A new series reaches a score only if its indicator is in the private recipe. The owner checks which of these six indicators the recipe uses (rule 20). Past scores keep the catalog version they were computed with |

## 5e. Eligibility, batch B: Eurostat core HICP and production, and OECD survey series (22 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| 72 series become served series | Per rule 34 | Eurostat core HICP for 33 economies and industrial production for 29, and the OECD's leading indicator for China, business confidence for Brazil, South Africa, Indonesia, Israel and Colombia, consumer confidence for India, South Africa, Indonesia and Israel. They are declared in `BATCH_B_CORE` and `BATCH_B_IP` (`gap_ids.py`) and `_OECD_BATCH_B` (`macro_catalog.py`), so the catalog, units, concepts and the existing ingestion take them |
| The measures were already verified | Basis | Eurostat's `prc_hicp_minr` (core) and `sts_inpr_m` (production) are the datasets and filters of the series served for Germany, France, Italy and the euro area since 13 Nov 2026; the OECD keys are the ones of the served survey series. Each new series was staged and loaded over its full history on 22 Nov 2026: no missing month, latest month 2026-10 (core) and 2026-09 (production and OECD surveys) in line with the rest |
| Eurostat's economies are served by Eurostat | Per rule 38 | Eurostat publishes the indicator for them, so each pair has a confirmed decision, "Bloc aggregator first", dated 22 Nov 2026 (`app/data/source_baseline.py`). The OECD pairs are provisional until a release cycle is measured |
| Candidate economies carry a definition notice | Per rules 10 and 23 | Core HICP of Albania, Montenegro, North Macedonia, Serbia, Turkey and Kosovo is marked "candidate economy: comparability not fully evaluated" (`app/data/series_variants.py`), as their headline HICP already is |
| Belgium's production stays staged | Open | Its latest month is 2026-08, a month behind the other 29; it is not served until it catches up (rule 3) |
| 17 OECD series are not in this batch | Open | Industrial production for GB, CA, IN, MX, BR, CL, core CPI for AU and broad money for ten economies stay staged: the OECD loader reads only the leading-indicator, confidence and unemployment flows. They need a generic OECD loader and, for money supply, your classification of dimension and cycle (`policy`, `leading` are my proposal) |
| Licence (rule 7) | Open | Eurostat's reuse decision (CC BY 4.0) and the OECD terms are in the licence register and cover these series; some Eurostat third-party sub-series are restricted. The OECD builds some survey data from licensed sources (the US ones are left out for that reason): the owner confirms the six new economies are not affected |
| The staged copies are pruned | Design choice | `prune-staged --yes` removes the 72 staged copies; their first-read days are lost |
| Scorecard effect | Open | Core CPI, industrial production, leading index and confidence feed a score only if the private recipe uses them (rule 20) |

## 5f. Findings staged: trade balance, current account and real GDP (22 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| 96 series are registered as candidates | Result | From the 21 Nov 2026 probe: Eurostat real GDP for 8 economies, current account for 11 and trade balance for 24; OECD real GDP for 5, current account for 12, goods balance for 19 and goods-and-services balance for 17. Each is for an economy QuFin holds nothing for |
| 52 OECD candidates loaded as staged | Result | Real GDP (5: BRA, COL, EA, NZL, SAU), current account (12: ARG, BRA, CHL, CHN, EA, GBR, IDN, IND, JPN, SAU, USA, ZAF), goods trade balance (18: ARG, CHE, CHL, CHN, EA, IDN, IND, ISL, ISR, KOR, MEX, NOR, NZL, RUS, SAU, TUR, USA, ZAF), money supply (10: AUS, CAN, COL, GBR, HUN, ISL, JPN, KOR, NOR, ZAF), industrial production (6: BRA, CAN, CHL, GBR, IND, MEX), core CPI (1: AUS). Loaded live on 22 Nov 2026 |
| 18 OECD candidates not loaded | Open | The OECD answered 429 after about 70 requests in a row and `OecdClient` stopped for the run (rule 28): Colombia goods trade balance plus all 17 goods-and-services balances (`CAND_OECD_TRADE_COL`, `CAND_OECD_TRADEGS_*`). They load after the hourly limit resets, with `ingest-staged --only <id>` |
| Eligibility — OECD real GDP (5), OECD current account (12) | Open | Rule 7 not met: OECD terms are "to confirm" for commercial display and national survey producers' terms are unverified (`docs/licence-register.md`); data-connections doc says OECD terms "Not verified (pages could not be read on 12 Nov 2026)". Rule 28 met: connector pauses between requests and stops on 429 (`app/connectors/base.py`, `app/jobs/ingest_oecd.py`). Only rule 28 has evidence; rule 7 terms not yet read. |
| Eligibility — OECD money supply (10), industrial production (6), core CPI (1) | Not eligible | The OECD loader reads only leading-indicator, confidence and unemployment data; it does not load money supply, industrial production or core CPI. Money supply also needs dimension and cycle classification (rule 23). |
| Currency and frequency — trade balance (OECD goods 18; Eurostat 24) | Owner decision, 24 Nov 2026 | Eurostat merchandise balance is monthly in millions of euros; OECD goods balance is quarterly in exchange-rate-converted millions of US dollars (`USD_EXC`, USD pass-through under rule 23). Rule 38 decides new pairs from the latest eligible probe; there is no served series against which to run the usual release-lag measurement |
| Stage-before-serving — trade balance | Owner decision, 24 Nov 2026 | Every responding candidate is staged before serving, including Eurostat-bloc pairs. Eurostat still has exclusive priority whenever eligible and publishing; its release lag is not compared in normal operation. The v3.7 Rule 38 amendment is committed; serving still requires the reviewed eligibility PR |
| Eurostat dataset metadata — trade balance | Partially verified, 25 Nov 2026 | The [official API response](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/ei_eteu27_2020_m?freq=M&unit=MIO-EUR-SA&stk_flow=BAL_RT&partner=WORLD&indic=ET-T&geo=AT) identifies monthly EU27 goods trade, source `ESTAT`, `BAL_RT` balance, total goods, world partner, and million-euro seasonally and working-day-adjusted values. The [ESMS metadata](https://ec.europa.eu/eurostat/cache/metadata/en/ei_et_esms.htm) says trade values are FOB for exports and CIF for imports, and describes working-day correction and seasonal adjustment. The [13 Nov release](https://ec.europa.eu/eurostat/web/products-euro-indicators/w/6-13112026-bp) reports euro-area exports of EUR 272.7bn, imports of EUR 283.0bn and a balance of -EUR 10.3bn, confirming exports minus imports. ESMS says monthly aggregate data are supplied within 40 days and first EU/euro-area balances appear around 46 days; the candidate dataset update on 13 Nov included September data (44 days after month-end). Its release calendar derives a later due date, conservatively. Source/agency metadata names Eurostat; no series-level reuse restriction surfaced. The applicability of the general notice's third-party exception is addressed by the owner decision in the eligibility row below |
| Staged state — trade balance | Verified in local store, 25 Nov 2026 | All 24 Eurostat candidates are staged (297 monthly periods each, 2002-01 to 2026-09); 18 OECD goods candidates are staged (82-147 quarterly periods each, latest 2026-Q2 or Q3). All reads are bootstrap sightings, so no post-stage release-lag evidence exists. The registered Colombia OECD goods candidate is not staged. The 18 local OECD staged rows' units and scale were refreshed to millions of exchange-rate-converted USD (1,000,000) on 24 Nov; on 25 Nov the 24 Eurostat rows' adjustment label was corrected to "Seasonally and Working Day Adjusted". Both metadata corrections were backed up; observations and sightings were not changed |
| Eligibility — Eurostat merchandise balance (24) | Owner accepted terms, 25 Nov 2026; PR review pending | Definition, sign, units, adjustment and release timing are supported by the official metadata and release bulletin above; the keyless API is accessible. The owner accepts commercial reuse with attribution for this EU-only set under the general notice; no dataset-specific third-party restriction surfaced. The 24 series are declared in `BATCH_E_TRADE` with external/lagging tags for the reviewed eligibility PR. Staged data remains unpromoted until that PR is reviewed and merged |
| Eligibility — OECD goods balance (18) | Open | OECD terms permit commercial reuse with attribution unless the metadata names third-party owners or restrictions. The public BOP dataflow structure is accessible, but it does not establish per-series ownership or reuse limits. The Argentina Data Explorer selection (`ARG.WXD.G.B.T.Q.USD_EXC.N`) identifies INDEC as the dissemination agency; its displayed source field gives only the quarterly frequency and shows no recommended-use limitation. This is not sufficient to clear Argentina or the other 17 staged economies. No ownership/reuse check is claimed; keep all 18 staged |
| OECD BOP dataflow status | Open | The official `DSD_BOP@DF_BOP` structure ([OECD SDMX API](https://sdmx.oecd.org/public/rest/v1/dataflow/OECD.SDD.TPS/DSD_BOP@DF_BOP/1.1?references=all)) is marked final and describes BPM6 quarterly data in millions of US dollars or national currency, but also has `NonProductionDataflow=true`. The official material checked here does not define that annotation. Confirm its meaning with OECD before treating this dataflow as production-eligible |
| Eligibility — Eurostat real GDP (8) and current account (11) | Done in batch C | Declared in the catalog with confirmed decisions (section 5g). Eurostat's reuse decision (CC BY 4.0) is in the licence register; its trade balance (24) stays open with the currency and frequency decision |
| Eurostat's economies stay with Eurostat | Per rule 38 | The goods-and-services balance of 12 of its economies (EA, DE, FR, IT, CH, NO, SE, DK, CZ, HU, PL, TR) is not staged: Eurostat publishes it in its balance of payments and has not been probed for it |
| Release dates | Design choice | Quarterly series are dated by a rule that errs late (rule 9): the last weekday of the third month after the quarter for Eurostat, the 15th of the fourth month for the OECD (`eurostat_calendar.py`, `oecd_calendar.py`) |
| Classification | Open | Dimension and cycle (`growth`/`coincident` for GDP, `external`/`lagging` for the balances) copy the series already served; the owner reviews them before promotion |

## 5g. Eligibility, batch C: Eurostat real GDP and current account (22 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| 19 series become served series | Per rule 34 | Real GDP for Switzerland, Norway, Sweden, Denmark, Czechia, Hungary, Poland and Turkey (8, `namq_10_gdp`) and the current account for Germany, France, Italy, Switzerland, Norway, Sweden, Denmark, Czechia, Hungary, Poland and Turkey (11, `ei_bpm6ca_q`). Declared in `gap_ids.py` (`BATCH_C_GDP`, `BATCH_C_CA`), so the catalog, units, concepts and cycles take them; `ingest-eurostat` loads them |
| Definitions | Basis | Real GDP is chain linked volumes (2020) in national currency, seasonally and calendar adjusted (the unit kind is an amount in the economy's currency, as the series already served); the current account is the balance with the rest of the world as a percent of GDP. Each series was staged with these exact keys and loaded over its full history with no missing quarter |
| Eurostat serves its economies | Per rule 38 | Each pair has a confirmed decision, "Bloc aggregator first", dated 22 Nov 2026 (`app/data/source_baseline.py`). Eurostat's reuse decision (CC BY 4.0, read 13 Nov 2026) covers EU, EFTA and candidate economies |
| The OECD's 17 series are not served | Open | Real GDP for the Euro Area, New Zealand, Brazil, Saudi Arabia and Colombia, and the current account for the US, Euro Area, UK, Japan, China, India, Brazil, South Africa, Argentina, Indonesia, Saudi Arabia and Chile. Rule 7 is not met: the licence register says *to confirm* and the OECD's terms page refused an automated read (HTTP 403) on 22 Nov 2026; QuFin does not work around that (rule 28). The owner confirms the terms (CC BY 4.0 and any third-party carve-outs for national accounts and balance of payments data); then `OECD_FLOW_SERIES = _OECD_FLOW_READY` in `gap_ids.py` and the decisions are added. The loader (`ingest-oecd`, quarterly check, release rule) is ready and the series stay staged Superseded by section 5h (terms read, series served). |
| Quarterly handling | Design choice | A quarter is dated at its first month; release dates err late (rule 9): the last weekday of the third month after the quarter for Eurostat, the 15th of the fourth month for the OECD. The ingestion checks no quarter is missing |
| The staged copies are pruned | Design choice | `prune-staged --yes` removes the 19 staged copies; their first-read days are lost (`promote-candidate` handles only candidates that replace a series). Accepted by the owner |
| Scorecard effect | Open | Real GDP and the current account feed a score only if the private recipe uses them (rule 20) |

## 5h. Eligibility, batch D: the OECD's real GDP and current account (22 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| 17 OECD series became served series | Per rule 34 | Real GDP (Euro Area, New Zealand, Brazil, Saudi Arabia, Colombia) and the current account as a percent of GDP (US, Euro Area, UK, Japan, China, India, Brazil, South Africa, Argentina, Indonesia, Saudi Arabia, Chile): `OECD_FLOW_SERIES` in `gap_ids.py`, so the catalog, units, concepts and cycles took them; `ingest-oecd` loaded them quarterly. Each was staged with these keys and loaded over its full history with no missing quarter; each pair had a provisional decision dated 22 Nov 2026 (rule 38). The Euro Area GDP entry is now the predecessor to Eurostat under section 5k |
| Licence (rule 7): met | Per the OECD's terms | The owner supplied the OECD's terms and conditions (last updated 1 July 2024; the page refused an automated read, HTTP 403, and QuFin did not work around that, rule 28). Section 3: Data may be extracted, copied, adapted, distributed and shared "for any purpose, even for commercial use", with credit, except where the dataset's metadata names third-party owners or further restrictions. The metadata of the two dataflows (`DSD_NAMAIN1@DF_QNA_EXPENDITURE_NATIO_CURR`, `DSD_BOP@DF_BOP`) read through the OECD's API carries no third-party or licence notice |
| Attribution | Per the OECD's terms | "OECD (year), (dataset name), (data source) DOI or URL (accessed on (date))", and the same acknowledgement in any sub-licence QuFin grants. Series record the source name `OECD (from national sources)` and the dataset (`release_name`) |
| Open | Open | The API section of the terms was empty in the copy supplied, so the OECD's API limits are known only from observation (HTTP 429 after about 70 requests in a row; the terms say the OECD may change query limits). The Data Explorer's "source" tab, which names the national source of each dataset, was not read: if a dataset shows a third-party owner, that series is withdrawn |
| Eligibility of money supply, industrial production and core CPI of the OECD (17) | Not eligible | Still no loader (`ingest-oecd` reads leading-indicator, confidence, unemployment, real GDP and current-account flows only) and no classification of dimension and cycle for money supply |
| The staged copies are pruned | Design choice | `prune-staged --yes` removes the 17 staged copies; their first-read days are lost. Accepted by the owner |

## 5i. Eurostat residential house-price index eligibility (25-26 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| 20 residential property-price gaps are eligible for Eurostat | Result | Euro Area (EA21), Austria, Belgium, Bulgaria, Cyprus, Estonia, Spain, Finland, Croatia, Ireland, Iceland, Lithuania, Luxembourg, Latvia, Malta, the Netherlands, Portugal, Romania, Slovenia and Slovakia. These are added to the live catalog by the eligibility PR; the 39 other residential-property gaps are not addressed by this batch |
| Series definition | Verified | Eurostat quarterly dataset `prc_hpi_q`, filtered to `freq=Q`, `purchase=TOTAL`, `unit=I15_Q` and one `geo` per request. The [official EA21 API response](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hpi_q?freq=Q&purchase=TOTAL&unit=I15_Q&geo=EA21&sinceTimePeriod=2026-Q2) identifies the Euro-area HPI level (2015=100) for Q2 2026 |
| Staged data quality | Verified in local store | All 20 candidates were loaded as `staged`, each with a complete quarterly history beginning between 2005 Q1 and 2010 Q1 and running through 2026 Q2. No missing quarter was found within any available history. The staging run does not change served coverage; after the eligibility PR merges, run `ingest-eurostat` to populate the live series and retire stale staged copies |
| Release dating | Derived; calibrated against release calendar | Eurostat's HPI release-calendar event identifies Q2 2026 as published on 1 Oct 2026; the Statistics Explained article says the next update is planned for January 2027. The earlier shared rule dated Q2 as 30 Sep (before release). HPI now uses the 15th day of the fourth month after quarter-end, a conservative buffer against the observed 1 Oct release (15 Oct for Q2); its due-date grace period provides further tolerance for delayed releases |
| Dataset-specific rights | Reviewed; eligible under general policy | The [Eurostat copyright notice](https://ec.europa.eu/eurostat/web/main/help/copyright-notice), checked 25 Nov 2026, authorises commercial reuse of statistical data with source acknowledgement unless data are identified as third-party-owned, an individual notice states conditions, or the geography is outside EU/EFTA/candidate coverage. The HPI API response identifies `SOURCE_INSTITUTIONS` as Eurostat and exposes no ownership/licence restriction annotation; all 20 staged geographies (EA21 and 19 EU/EFTA economies) are within the geographic scope. Cite Eurostat and dataset DOI `10.2908/PRC_HPI_Q` with access date. The [HPI metadata](https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Housing_price_statistics_-_house_price_index) describes the household-purchased residential HPI and its scope |
| Owner acceptance and eligibility | Owner accepted 25 Nov 2026; eligibility PR prepared 26 Nov | The owner accepts commercial reuse with Eurostat attribution and the dataset DOI/access date. The eligibility PR adds live catalog declarations and confirmed source decisions under Rule 34, including units, adjustment, frequency, housing dimension, leading-cycle rationale, source attribution and the HPI release rule. Production serving begins only after merge and successful ingestion/checks |

## 5j. Japan residential house-price source check (25 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| An official monthly residential HPI source exists | Verified | Japan's Ministry of Land, Infrastructure, Transport and Tourism (MLIT) publishes a residential property price index based on transaction prices, with national, regional and metropolitan-area series. The [MLIT source page](https://www.mlit.go.jp/totikensangyo/totikensangyo_tk5_000085.html) provides the latest residential-index workbook |
| Current observations are not available | Blocked | The latest release listed is December 2025 / 2025 Q4, published 31 Mar 2026. MLIT says the planned releases for January-June 2026 and July 2026 / 2026 Q2 are delayed because of a calculation-program defect. Do not stage this as a current Japan series until MLIT resumes publication; recheck the source then |

## 5k. Euro Area unemployment and GDP candidate sources (29 Nov 2026)

| Judgement | Status | Basis |
|---|---|---|
| Eurostat unemployment candidate | Verified and staged | `une_rt_m`, `freq=M`, `s_adj=SA`, `age=TOTAL`, `unit=PC_ACT`, `sex=T`, `geo=EA21`; 321 observations from Jan 2000 through Sep 2026, latest 6.5%. The discovery probe omitted EA21 from its geography map, so its absence result was not reliable. |
| OECD unemployment comparison | Verified and staged once | OECD flow `DSD_LFS@DF_IALFS_UNE_M`, exact key `EA.UNE_LF_M.PT_LF_SUB._Z.Y._T.Y_GE15._Z.M`; 435 non-null observations from Jul 1990 through Sep 2026, latest 6.5%. It is not retained for recurring staging because Eurostat has bloc priority. |
| Eurostat real GDP candidate | Verified and staged | `namq_10_gdp`, `freq=Q`, `unit=CLV20_MNAC`, `s_adj=SCA`, `na_item=B1GQ`, `geo=EA21`; 127 observations from 1995 Q1 through 2026 Q3. Eurostat is selected under bloc priority; the existing OECD series remains live in the local database until the reviewed source change is applied. |
| Rights and attribution | Owner accepted 29 Nov 2026 | The owner accepts commercial reuse of the Eurostat EA21 unemployment and GDP data under the general Eurostat reuse policy, with acknowledgement. The JSON-stat API response contains no dataset-specific ownership or licence annotation; third-party exceptions in the general policy still apply. Cite Eurostat, dataset name/code, and access date (no dataset DOI was verified). |
| Eligibility/source change | Prepared locally; review required | `ESTAT_UNE_EA21` and `ESTAT_GDP_EA21` are declared with confirmed Eurostat decisions; OECD GDP is recorded as the GDP predecessor. The OECD unemployment comparison is no longer registered for recurring staging. The staged rows remain in the local database and are not served. Apply the baseline and run `ingest-eurostat` only after the eligibility change is reviewed and merged; no live source decision or served-data change has been applied here. |

## 5l. Correction to batch C: Turkey's current account and the decision text (1 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| Turkey's current account is held back | Correction | Batch C (section 5g) served 19 Eurostat series. `ESTAT_CA_TR` stopped at 2026 Q1 while the other economies had Q2, and the release check marked it overdue (60 days on 1 Dec 2026): the staging screen (a quarter counts as current within 345 days) let it through. It is a staged candidate again (`CAND_ESTAT_CA_TR`) until Eurostat publishes its Q2; batch C serves 18 series. Rule 3 keeps an overdue pair out of every score meanwhile |
| The decision text no longer names a quarter | Correction | The 18 decisions said "its latest quarter was 2026-Q2" for every series; seven real GDP series were at 2026 Q3 and Norway's and Turkey's at Q2. They now say the series was current when staged and loaded on 22 Nov 2026, and that the release check keeps watching it. A database that already holds the old text keeps it: `source-decision --baseline` does not rewrite a decision it finds |
| Lesson for the staging screen | Design choice | Compare each quarterly series with the latest quarter of its peers, not only with a fixed window, before staging or serving it (as was done for the BIS in batch A) |
| Local database | Open | `ESTAT_CA_TR` is still live in the database that served batch C: `prune-stale --yes` removes it once this change is merged (it backs up first), and its source decision then names a series the catalog no longer lists |

## 5m. Findings staged: Eurostat's business and consumer surveys (1 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| 45 series are staged | Result | From the 30 Nov 2026 probe: the European Commission's harmonised surveys in Eurostat (`ei_bssi_m_r2`, monthly, seasonally adjusted balances), the industrial confidence indicator as business confidence for 22 economies (AL, AT, BE, BG, CY, EE, ES, FI, GR, HR, IE, LT, LU, LV, ME, MK, NL, PT, RO, RS, SI, SK) and the consumer confidence indicator for 23 (the same plus MT). Each loaded live on 1 Dec 2026 (45 of 45) and is staged, never served. Coverage is unchanged at 44% |
| Not staged | Result | Malta's business series (a month behind, last April 2026, rule 3). Switzerland, Iceland, Norway and Kosovo: Eurostat holds no data for them in this dataset (the client had called it "more than one series"; an empty selection now reads "no data") |
| Eurostat serves its economies | Per rule 38 | Staged for economies Eurostat serves; the OECD's series for the others are unchanged |
| Definition differs from the OECD's | Open | The survey balances (percentage points) are not the OECD's amplitude-adjusted index (long-term average 100), and the industrial confidence indicator covers manufacturing only; the concept notice says so before one is served beside the other (rules 10 and 23) |
| Licence (rule 7) | Open | Eurostat's reuse decision (CC BY 4.0) is in the licence register, but these surveys are produced by the Commission's DG ECFIN and distributed through Eurostat: the owner confirms their terms before the eligibility PR |
| Release dates | Design choice | A month is dated by the last weekday of that month, as the Commission publishes its surveys at month end (rule 9, errs late) |
| The daily refresh loads them | Open | `ingest-staged` now holds more candidates; split the staging step from the refresh if it crowds the run |

## 5n. The euro area's policy rate, read by its members (1 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| A euro member's policy rate is the ECB's | Owner's decision | The members' central banks set no rate of their own: the ECB Governing Council sets one for the euro area, and the deposit facility rate is the steering rate (the ECB's key interest rates page). Each member reads the rate stored for the euro area (`FM.D.U2.EUR.4F.KR.DFR.LEV`) |
| It is an alias, not 21 stored copies | Per rule 16 | Identical series fail the duplicate check, and a series derivable exactly from a stored one is not stored. `app/data/aliases.py` names each alias (`ALIAS_POLICY_<ISO2>`); `MacroStore` lists one only when asked (`list_series(aliases=True)`) and resolves it for `as_of`, `revisions`, `get_series`, `last_period` and `lifecycle_of`. Ingestion, the release check, the duplicate check and the doctor never see an alias. The read paths ask: the macro, studio and taxonomy routes and the coverage matrix. No rule book text changed: a read-time alias is a derived series under rule 16 |
| Start at the adoption date | Design choice | A member reads the rate from 1 January of the year it adopted the euro: 1999 (AT, BE, DE, ES, FI, FR, IE, IT, LU, NL, PT), GR 2001, SI 2007, CY and MT 2008, SK 2009, EE 2011, LV 2014, LT 2015, HR 2023, BG 2026. Reading the ECB rate for an earlier year would state a rate the country did not have |
| Pre-adoption national rates are not stored | Open | The BIS holds a policy rate for few of these economies (`app/data/bis_ids.py`), so the history of a late joiner is short (Bulgaria 11 months) and Rule S1's observation floor keeps it out of a score until it is long enough. Loading each national central bank's old rate is a separate piece of work if the owner wants it |
| Source, freshness and unit | Basis | An alias is as fresh and as usable as its target, with the target's unit declaration and cycle; it has no canonical code of its own (the pair is read, not stored). Coverage: 21 more cells of the policy rate, from 1,192 to 1,213 of 2,697 (44% to 45%) |
| No score effect today | Open | Only the United States is scored; the alias appears in the country and comparison views and the coverage matrix. If the recipe uses the policy rate for a euro member later, it reads the same alias (rule 20) |
| A member with a rate of its own keeps it | Per rule 16 | A country has one series per concept: a member that gains a stored policy rate must be removed from `EURO_ADOPTION` (a test fails when a euro member holds a policy rate besides its alias) |

## 5o. Findings staged: euro-area analogues of the US scorecard's indicators (1 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| 11 euro-area series are staged | Result | From the 30 Nov 2026 probe, loaded live on 1 Dec 2026 (11 of 11) and staged, never served. Eurostat (`EA21`): total employment (quarterly), retail trade volume, household consumption (quarterly), producer prices, HICP services, consumer confidence, industrial confidence. ECB (`U2`): the AAA government bond yield at 2 years, 10 years and 3 months, and the CISS stress indicator. Coverage is unchanged (1,213 of 2,697 cells) |
| Each is the analogue of a US indicator | Basis | Payrolls, real retail sales, real consumer spending, producer prices, services prices, consumer sentiment, the manufacturing survey, the 2-year yield, the 10y-3m curve and the financial-conditions and stress indices. The 10y-3m spread is derived from its two legs, so only the legs are stored (rule 16); the CISS stands for both US stress indices |
| Not staged | Result | The job vacancy rate (it stops at Oct 2025, rule 3) and building permits (Eurostat holds no euro-area series for the filter used) |
| The concept of a staged series is the US indicator's | Open | Staging uses the US concept key so the probe's finding is traceable. The neutral concepts that let one scoring rule serve both economies (an employment concept for payrolls and euro-area employment, and so on) are decided in the eligibility pull request, with the owner's review of the equivalence table. Serving a euro-area series under a US-only concept would also make that concept a cross-country one and add 85 gap cells per concept to the coverage matrix |
| Licence (rule 7) | Open | Eurostat's reuse decision covers its data; the confidence surveys are produced by the Commission's DG ECFIN (section 5m). The ECB's terms for the yield curve and CISS are to be read and recorded before the eligibility pull request |
| Release dates | Design choice | Daily ECB series are dated the next business day (`daily_release`), employment like the other quarterly Eurostat series, retail trade and producer prices like the HICP (errs late, rule 9) |
| Which yield feeds the yield gap | Open | The ECB's AAA curve is staged. Germany's 2-year yield is the alternative the owner may prefer |

## 5p. Eligibility, batch H: seven euro-area analogues of the US scorecard's indicators (2 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| Seven Eurostat series become served series | Per rule 34 | Euro-area employment (quarterly), retail trade volume, household consumption (quarterly), industrial producer prices, HICP services, and the European Commission's consumer and industrial confidence balances: `ESTAT_EA_*` in `gap_ids.py`, so the catalog, units, concepts, pillars and cycles take them; `ingest-eurostat` loads them. Each was staged and loaded over its full history on 1 Dec 2026 (section 5o) |
| The owner approved the equivalence table | Owner's decision | On 2 Dec 2026 the owner accepted every row of the draft (ten new matches and eight existing ones) and a separate scoring key: display concepts, the coverage matrix and the US scores stay as they are, and the scoring key that lets one rule serve a US series and its euro-area counterpart is its own change |
| New display concepts | Design choice | Employment, Retail Trade Volume, Household Consumption, Industrial Producer Prices and HICP Services are new, held by the euro area only, so they add no gap cells; the two surveys join the existing global concepts Consumer Confidence and Business Confidence, whose declared basis now names the Commission's balances |
| Licence (rule 7) | Met | Eurostat's reuse decision (CC BY 4.0, licence register). The Commission's surveys: its legal notice licenses EU-owned content under CC BY 4.0, with credit and changes indicated, and the survey pages add no restriction (read 2 Dec 2026) |
| The ECB's four series stay staged | Open | The 2-, 10- and 3-month yields and CISS wait for the owner's reading of the ECB's terms (rule 7). The owner chose the ECB's AAA curve over Germany's 2-year yield for the yield gap (the two differed by 3.6 basis points on average in 2026, from -20 to +8.5) |
| Unit text of the surveys | Correction | "Balance of opinions (percentage points)" read as an unknown unit; it is now "Index, balance of opinions (percentage points)", so the release check reads it as an index |
| Staged copies | Design choice | `prune-staged --yes` removes the seven staged copies once the series are loaded; their first-read days are lost, as accepted before |

## 5q. Eligibility, batch I: the ECB's AAA yield curve and CISS (2 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| Four ECB series become served series | Per rule 34 | The AAA euro-area government bond yield at 2 years, 10 years and 3 months (`YC.*`) and the Composite Indicator of Systemic Stress (`CISS.*`), daily, from `app/data/macro_catalog.py` and `app/jobs/ingest_ecb.py`. Each was staged and loaded over its full history on 1 Dec 2026 (section 5o); the staged copies are pruned after loading |
| Licence (rule 7) | Met | The ECB copyright page and the ESCB statistics reuse terms, read on 2 Dec 2026 from the text the owner supplied and from an independent read: commercial reuse is permitted; cite "Source: ECB statistics"; do not modify the statistics, and state any change; tell buyers of a paid product that the data are free on the ECB's site; third-party data are excluded and these four are the ECB's own. The Data Portal's own page could not be opened (HTTP 503), so these two documents are the terms relied on |
| Obligations the licence creates | Open | (1) Show "Source: ECB statistics" with the series (the catalog's source name is "European Central Bank"). (2) State derived figures: z-scores, momentum and the 10y-3m spread are QuFin's own calculation, not the ECB's. (3) A paid plan must carry the notice that the information is available free of charge from the ECB's website: a product and legal task for the owner, outside the code |
| The yield choice | Owner's decision | The ECB's AAA curve, not Germany's 2-year yield (2026 difference: mean -3.6 basis points, range -20 to +8.5). The ECB's par yield, 3.023 against 3.025 spot on 30 Nov 2026, differs from the spot rate by almost nothing at two years, so the spot curve is used |
| The 2-year yield is the US indicator's concept | Rule 18 | Its concept is "2-Year Government Bond Yield", the same as the US one, so the euro area's series shares it. That makes the 2-year yield a cross-country indicator: 32 global indicators instead of 31 and 2,784 cells instead of 2,697 (2 held, 85 empty). The two legs and CISS are new concepts held by the euro area only |
| The ECB's CISS unit | Correction | The ECB gives the unit as "Pure number", which read as unknown; it is now read as an index, so the release check does not flag it |
| Provisional decisions | Per rule 38 | The ECB is the only candidate with a current feed for each of the four, so each is served from the start and provisional until a release cycle is measured |

## 5r. Correction to batch H: the business-confidence basis (2 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| Batch H flagged 23 series for review | Correction | The Commission's industrial confidence balance joined the global concept Business Confidence, whose other series are the OECD's index (long-term average = 100). A concept that mixes scales and has no declared basis fails the release check for every series in it (rule 23), so on ingestion all 22 OECD business-confidence series and the new one read as not usable. The batch declared the basis for consumer confidence and missed this one |
| The basis is now declared | Fixed | `COMPARED_AS` names business confidence as standardised against each series' own history, as for consumer confidence. A regression test builds both surveys' series and fails without the declaration |
| Lesson | Design choice | A series that joins an existing concept is checked against the release check before the pull request, not after loading: run `check-data` on the branch with the series loaded |
| Result of loading batches H and I on 2 Dec 2026 | Result | 11 series loaded and 11 provisional or confirmed decisions recorded; live series 1,279; the release check passes 1,287 of 1,294 series; the seven unusable ones are the IMF's five stalled series, OECD business confidence for Australia and OECD consumer confidence for Switzerland. Coverage 1,218 of 2,784 cells (44%; 32 global indicators) |

## 5s. Eligibility, batch J: the Commission's surveys for 23 more economies (3 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| 45 staged series are served: industrial confidence (22) and consumer confidence (23) | Eligibility | Albania, Austria, Belgium, Bulgaria, Cyprus, Estonia, Spain, Finland, Greece, Croatia, Ireland, Lithuania, Luxembourg, Latvia, Montenegro, North Macedonia, Malta (consumer only), Netherlands, Portugal, Romania, Serbia, Slovenia, Slovakia. Each was staged, loaded over its full history and current to November 2026 |
| Source | Rule 38 | Eurostat distributes the European Commission's survey; no other source holds these pairs, so each decision is confirmed (bloc aggregator first) |
| Licence | Rule 7 | DG ECFIN notice, CC BY 4.0, read 2 Dec 2026 (see the licence register); attribution is kept |
| Basis and unit | Rule 23 | Balances of opinion (percentage points), standardised against each series' own history, as declared for the concept in batch H; unit read as an index |
| Staged copies | Rule 16 | The 45 candidates are no longer registered; their staged copies are pruned after the merge |
| Checked before the PR | Lesson of 5r | The 45 series were loaded into a copy of the database and `check-data` passed all 45 (latest month 2026-11, release due 2026-12-31) |

## 5t. The scheduled refresh and its back-off (4 Dec 2026)

| Judgement | Status | Basis |
|---|---|---|
| Why data went a week without a refresh | Finding | The refresh ran as a thread inside the API server and only the admin button started it. The run of 26 Nov stopped when the server stopped (the Treasury step stayed "running" until the run was marked interrupted the next morning), and no scheduler existed. The euro-area policy rate went overdue, and with it 21 member aliases, so coverage fell from 43.8% to 43% |
| The refresh also runs from the command line | Design choice | `refresh` runs outside the server, so a restart does not interrupt it; the lock file and the running-run check keep two ticks from overlapping |
| A 15-minute tick asks only for due series, with a wait per series | Design choice | The calendars hold dates, so a due series stays due all day until it is published. Without a record of when it was asked, a 15-minute tick would ask every time, against rule 28. From the first ask: every 15 minutes for 2 hours, hourly until 6 hours, every 3 hours after; once a day when overdue; never for discontinued or review series. A new period resets it. The button and `--force` ignore the wait |
| A tick with nothing due writes nothing | Design choice | No run is recorded, so the panel's history shows only real work, and an overdue series stays a finished run, not a failure (rule 2) |
| A refusing supplier stays blocked | Design choice | Rule book v3.10: a 403 blocks at once, a 429 that outlasts the ladder blocks, and the block lasts until the owner clears it with `clear-block`. Direct `ingest-*` commands and the staged load refuse a blocked supplier; the `discover` probe (rule 34) skips a blocked supplier too |
| Published change scored once | Design choice | Rule book v3.10 (S1): a series the source publishes as a change is scored on the z-score of that change, with no momentum term. Only the US weekly economic index is scored this way today; scorecard version 2026.12.1, S7 gate passed 5 Dec 2026 |
| IMF finds staged (5 Dec 2026) | Finding | 17 pairs no source served, staged and never served: unemployment Russia (monthly) and New Zealand (quarterly); real GDP, seasonally adjusted, Australia, India, Mexico, South Africa, South Korea, Argentina, Indonesia, Chile; policy rate Qatar, Armenia, Azerbaijan, Belarus, Moldova, Ghana; consumer prices Kuwait (latest month July 2026). All 17 loaded; none is served until the IMF has answered on commercial reuse (`docs/licence-register.md`) and a reviewed eligibility pull request follows (rule 34) |
| IMF code meanings | Finding | Read from the IMF's own data messages (rule 12): in the national accounts `PRICE_TYPE` Q is constant prices and V current prices (the opposite of the letters' usual sense); `MFS166_RT_PT_A_PT` is "Monetary policy-related, Rate, Percent per annum"; labour `U` with `PT` is the unemployment rate in percent |
| IMF quarterly release dates | Derived | The IMF serves no release dates and each economy reports on its own timetable: a quarter is dated the last weekday of the third month after it ends, erring late (rule 9) |
| Release times of day for the remaining sources | Open | The calendars give dates. Polling close to the official hour needs each source's published release time (for example the statistical agencies' schedules), recorded in the calendar modules. Where QuFin reads an aggregator (FRED), the aggregator's own delay applies (rule 4); an agency's own feed can be a fast lane stored as a vintage of the same series (rule 17) |
| Release moments, stored in UTC | Design choice | `fact_economic_calendar.release_at` holds the moment in UTC with the publisher's zone and where the hour came from; the API converts to the user's IANA zone (`tz`), so a user in Germany or Quebec sees their own clock and daylight saving follows the zone database |
| Recorded hours | Derived; read from the publisher | Clock time per publisher release, in `app/data/release_clocks.py`, each read on 8 Dec 2026 from the publisher's own schedule page: BLS 08:30 ET (employment report, CPI, PPI, ECI, productivity) and 10:00 ET (job openings); BEA 08:30 ET (GDP, personal income and outlays); Census 08:30 ET (new residential construction) and 10:00 ET (new residential sales, the full factory orders report); weekly claims 08:30 ET; Federal Reserve G.17 09:15 ET and H.4.1 16:30 ET; ECB monetary developments 10:00 CET. Earlier: EIA weekly report Wednesday 10:30 ET and the Thursday 12:00 ET exceptions (read 4 Dec 2026); Treasury monthly datasets 3 pm ET (5 Nov 2026). Added 9 Dec 2026 (leads from a saved third-party calendar page, each confirmed at the publisher; the page itself is not a source): Fed G.19 15:00 ET, Census trade 08:30 ET, NY Fed Empire State 08:30 ET, ONS consumer prices and labour market 07:00 UK, Eurostat first releases 11:00 CET (HICP, labour market, national accounts, trade in goods, short-term business statistics). Not recorded, for want of a verified time: other ONS bulletins (09:30 unless market-sensitive), Eurostat balance of payments and house prices, Census inventories, Philadelphia Fed, Michigan, BIS, OECD, IMF, Fed H.6 |
| BLS calendar | Finding | The BLS iCal file answers automated requests with "Access Denied", so it is not fetched (rule 28). The hours above come from the BLS schedule pages read once, not from the iCal file; the BLS dates are still derived from the usual lag until another way is agreed |
| Release dates from the supplier | Derived; read from the supplier | `fetch-release-dates` (once a day with the refresh) stores the dates a supplier publishes in `published_release_dates`, and the calendar uses the first one after a series' last release instead of the lag estimate. FRED: every release's dates through its release-dates endpoint (FRED takes the future ones from the agencies' calendars; it lists them only as far as the agency has published, about one release ahead, and it also lists extra releases such as the Fed's annual revision of industrial production, which has a different hour). Eurostat: its own euro indicators iCal feed, read on 9 Dec 2026; the titles mapped to our releases are in `app/data/published_calendars.py`, and the feed holds no industrial production, unemployment, retail or trade release. Anything not fetched keeps the estimate, labelled as derived |
| Clock times for reports not yet held | Derived; read from the publisher | `app/data/release_clock_reports.py` keeps the hour of 78 key reports (US, euro area, Germany, France, Italy, Switzerland, UK, Canada, Japan, China, Australia, New Zealand) for when a series is added (rule 37). Each row names the publisher page it was read from on 9 Dec 2026; a third-party calendar page was the lead only. Some rest on a general rule the publisher states for all its releases (Destatis 08:00, Eurostat 11:00 CET, Stats NZ 10:45, Statistics Canada 08:30) and a few on a search extract of the publisher page (ifo 10:30, Sentix, Istat, S&P Global flash PMIs): they are re-read when the series is added. Hours differing from the third-party lead: ZEW 11:05 (not 11:00), ifo 10:30 (not 10:00), ECB policy statement 14:45 (the rate decision is 14:15), Melbourne Institute leading index 11:00 (not 10:30), RCM/TIPP 10:00 (not 10:02). Not recorded because no hour is published or the site refuses automated requests (rule 28): NFIB, University of Michigan, Challenger, S&P Global national and final PMIs, French industrial production and trade, Istat trade, Swiss PMI, RBA decision, China customs, BusinessNZ, Rightmove, Nationwide, RICS, BRC |
| Hour on a derived date | Design choice | A recorded clock is stamped on the derived day too, and the calendar's time source says "date derived from the usual lag"; the hour is the publisher's, the day an estimate that errs late (rule 9). A published date replaces it where the publisher's schedule is read (EIA, Treasury) |
| Bloc releases | Design choice | `GET /v1/macro/calendar/releases` groups events of one publisher, one report and one moment into one row: a `bloc` when it covers several countries (a statistical office publishing every member together), otherwise a `release` holding the indicators of one report |
| Clock times drift | Open | A publisher can change a release hour (the ONS is reviewing its release times; the CFTC moved the Commitments of Traders to twice a week from 16 December 2026, now in `cot_calendar.py` from its own schedule through 2027: the next year's days must be added before then); each clock is re-read at the quarterly source check (rule 38) |
| Ask pattern around a release | Design choice | Nothing before the moment; every 2 minutes for 30 minutes after; then the 15-minute, hourly and 3-hourly tiers. A series with no recorded hour keeps the tiers only |
| FRED lag | Open | A FRED series appears after the agency publishes it; the lag has not been measured, so a series from FRED may be loaded later than its release moment |
| Third-party economic calendars | Decision | Not used as a source: their schedules and values are their own content (rules 4, 7 and 28). QuFin takes release schedules from the publishers themselves |
| BEA release dates | Decision | BEA's own release-date file (`apps.bea.gov/API/signup/release_dates.json`, no key) is read daily and joined with FRED's dates for GDP, Personal Income and Outlays, trade and international transactions, reaching to Dec 2027. Only entries at 08:30 New York count; companion releases at other hours are left out. The API Terms of Service (2013 PDF) ask for the notice "This product uses the Bureau of Economic Analysis (BEA) Data API but is not endorsed or certified by BEA" wherever BEA API data is shown; no data is fetched from the API yet, so it is not yet needed |
| BEA international accounts | Decision | Twelve US series come from the BEA Data API: nine from the international transactions (quarterly, seasonally adjusted, millions of dollars, not annualised) and three end-of-quarter investment positions. The headline balances stay on FRED. Quarters are dated by a late rule (the last weekday of the sixth month from the quarter start); the calendar shows BEA's own dates. The annual tables are not built |
| Census economic indicators | Decision | Twenty-two US series come from the Census EITS API, from 1992. The API does not describe its codes, so each was identified by matching its latest value with the FRED series that republishes it (for example advance retail category 44X72 is RSAFS and 44000 is RSXFS, the reverse of what the code suggests). Durable goods orders are the advance estimate (first print), which FRED later revises. Periods are dated by a late rule; the calendar shows the Bureau's own dates read from its schedule pages, with the hour (08:30 or 10:00 New York) from the same pages |
| Balance of payments by economy | Decision | The BEA's US components (services, primary-income, secondary-income and capital-account balances; exports and imports of goods and services; the investment position) have the same concepts for 35 EU, EFTA and candidate economies from Eurostat's `bop_c6_q` and `bop_iip6_q` (quarterly, millions of euro, not seasonally adjusted). Probed 9 Dec 2026: current to 2026 Q2 for these economies. **Fresher is better:** Eurostat's monthly table `bop_c6_m` runs a quarter ahead (to Aug or Sep 2026), so the eight balance and flow concepts are served monthly (`ESTAT_BOPM_`) for the 24 economies where it is fresher (Spain for income and capital only) and quarterly (`ESTAT_BOP_`) for the rest and for the investment position, which has no monthly table; no economy has two series for one concept. Croatia, Montenegro and North Macedonia's monthly figures stop in June, no fresher than their quarters. Left out: Bosnia and Moldova (not covered by the licence), Turkey (a quarter behind) and Malta's capital account (none after 2023). The US goods balance uses the existing goods trade balance concept; the BEA's is on a balance-of-payments basis, Eurostat's monthly series on a customs basis |
| Retail trade volume by economy | Decision | Eurostat `sts_trtu_m` (volume of sales, retail trade, seasonally and calendar adjusted, 2021=100) for the 34 economies HICP_GEO lists, extending the euro area series. Probed 9 Dec 2026: current to Sep or Oct 2026. Iceland and Kosovo have none. The US retail series (BEA/Census) is nominal dollars and stays a separate concept |
| Balance of payments beyond Europe | Decision | The same eight concepts as Eurostat's (services, primary-income, secondary-income and capital-account balances; exports and imports of goods and services) for 19 economies Eurostat does not cover, from the OECD's quarterly balance-of-payments flow (`DSD_BOP@DF_BOP`, US dollars at exchange rates, not seasonally adjusted, debits shown positive). Probed 9 Dec 2026: current to 2026 Q2 or Q3. Turkey's income and capital-account series stop in 2026 Q1 and are not served (147 series); Colombia and Mexico publish no capital account; Costa Rica is not in the taxonomy. The investment position is not in this flow, so it stays Eurostat and BEA only. Loaded in chunks of 50 requests 25 minutes apart because the OECD answered HTTP 429 after about 70 requests in a row (rule 28) |
| Labour cost index (employment cost index) for 29 European economies | Decision | Eurostat `lc_lci_r2_q`: total hourly labour cost (compensation of employees plus taxes minus subsidies), industry, construction and services, seasonally and calendar adjusted, index 2020=100; probed 12 Dec 2026, current to 2026 Q2; staged only. The US Employment Cost Index excludes taxes less subsidies and has a different base, so levels are not comparable and only changes are. Released about 75 days after the quarter (Eurostat metadata, read 12 Dec 2026); dated by `quarterly_release`, which errs late. Belgium and Turkey have no series for this scope; the euro area is held back. |
| Current account (% of GDP) for Canada, Australia, Colombia | Decision | Same OECD flow, measure and adjustment as the twelve OECD_CA_ series served since 22 Nov 2026; the 12 Dec 2026 probe found these three current to 2026 Q1 and held by no source. Left out: Turkey (Eurostat holds its staged candidate) and New Zealand, Mexico and Korea (the OECD's latest quarter is 2025 Q4, overdue). |
| ONS and BIS release calendars | Decision | The ONS publishes its calendar as an iCalendar file (`/calendar/releasecalendar`, UTC start, status Confirmed, Provisional or Postponed; read 10 Dec 2026, Open Government Licence). Only Confirmed events of our four releases count, and the "time series" companions are left out. The BIS publishes an RSS feed (`data.bis.org/feed.xml`, 10:00 GMT, "no later than"); its revisions are left out and the 12 statistics map to our BIS release names. Each is one request a day inside the daily release-date fetch. The ECB's statistical calendar page answered HTTP 404 on 10 Dec 2026 and no feed was found, so ECB releases keep their estimated dates until one is |
| BIS series for the United States (13 measures) | Decision | Promoted from staged on 14 Dec 2026: nominal and real effective exchange rates, credit to GDP and its gap, household and government credit to GDP, debt service ratios (private, household, corporate), international debt securities, and government, corporate and financial debt securities. The coverage matrix showed each pair as a gap, so no catalog series serves it and the BIS is the only registered candidate (decision provisional until a release cycle is measured, rule 38). Each staged key was checked equal to the measure's key for the US; full history loaded; staged copies removed so no value is stored twice. Latest: effective exchange rates October 2026, quarterly series 2026 Q2 (international debt securities Q3). |
| US official reserves except gold, from the Treasury's weekly position | Decision | `TREAS_RESERVES_XGOLD` (15 Dec 2026): the Treasury publishes the U.S. International Reserve Position each week as an HTML page only (no API or file), from 6 Apr 2012. Reserves except gold = official reserve assets minus gold; gold is held at its statutory book value ($11,041 million), so the difference is exactly the foreign currency, IMF reserve position and SDR components, the same definition as the IMF series for other economies (rule 10). Treasury's robots.txt allows all paths and no page states terms; the licence is the register's standard for US government work (public domain), not a statement found on the page. Pages are read once a week after the first load (rule 28); a page that cannot be parsed stops the load. Release: the Wednesday after the week, from the pages' last-modified dates, erring late (rule 9). |
| UK industrial production and retail sales volume from the ONS | Decision | `ONS_K222` (Index of Production, production industries B-E, chained volume, seasonally adjusted) and `ONS_J5EK` (retail sales volume, all retailers including automotive fuel, seasonally adjusted), both monthly and current to October 2026 on 15 Dec 2026. The ONS is the original producer under the Open Government Licence; the OECD copy of production stopped at August 2026, so its staged UK candidate was removed (rule 38). Retail includes automotive fuel, which Eurostat's euro area series excludes: recorded in the title as the variant (rule 18). Release dates: production with monthly GDP, retail about three and a half weeks after the month, both erring late (rule 9). |
| UK trade balance (goods and services) from the ONS | Decision | `ONS_IKBJ` (total trade in goods and services, worldwide balance, balance of payments basis, current prices, seasonally adjusted), monthly from January 1997 to October 2026 (read 16 Dec 2026). It is the ONS's own monthly total, so the quarterly OECD candidate a quarter behind was removed (rule 38). Change kind: points of its own unit, since a balance crosses zero (rule 22). |
| UK money supply (M4) from the Bank of England | Decision | `BOE_LPMAUYN`: M4, monetary financial institutions' sterling M4 liabilities to the private sector, amounts outstanding, seasonally adjusted, in millions of pounds; monthly from 1990, current to October 2026 on 16 Dec 2026. The Bank is the original producer, so the staged OECD candidate was removed (rule 38). M4 is the UK's own broad money measure (the concept's other members are M2 and M3): the variant is in the series title (rule 18). A code recorded earlier in the connector's notes (LPMVWYR, "M4") is sterling notes and coin, not M4; the right code was checked by reading its title in the Database. Dated the last weekday of the month after the period, erring late (rule 9). |
| UK international investment position from the ONS | Decision | `ONS_HBQC` (net), `ONS_HBQA` (total assets) and `ONS_HBQB` (total liabilities): the UK international investment position, quarterly from 1990, not seasonally adjusted (a stock), to 2026 Q2 on 16 Dec 2026; the Q3 release is due 22 Dec 2026. Read from the ONS time series pages. Consistency check: assets less liabilities equals the net position (15,265,296 - 15,462,066 = -196,770, 2026 Q2). Net crosses zero, so its change is in points of its own unit; assets and liabilities are positive levels (rule 22). The ONS adjustment is stored as published (the ingest no longer labels every ONS series seasonally adjusted). Dated like the quarterly accounts, erring late (rule 9). |
| UK 2-year gilt yield from the Bank of England spreadsheets | Decision | `BOE_GLC_NOM_2Y`: the 24-month point of the government liability (gilt) nominal spot curve, daily, read from the Bank's yield-curve zip files (the archive by HTTP range requests, plus the current-month file), loaded from 1990 (the file starts 1979); latest curve 14 Dec 2026 at 4.55 per cent. The Database holds only the 5, 10 and 20 year points. Same concept as the US and euro-area 2-year yields (rule 18); change in points (rule 22). Dated the business day after the curve, erring late (rule 9). **Series break:** curves from 18 Dec 2026 use LSEG and Tullett Prebon data instead of Bloomberg and Tradeweb (methodology unchanged; the Bank states 0.5 to 2 basis points average difference); publication pauses 21 Dec 2026 to 3 Jan 2027 and then backfills. |
| US-dollar credit to non-banks only where the BIS publishes it | Decision | The BIS global liquidity dataset (WS_GLI) has series for twelve borrowing economies only (AR, BR, CL, CN, ID, IN, MX, MY, RU, SA, TR, ZA); queries for the UK and Japan return no data (checked 16 Dec 2026). The coverage matrix and the doctor therefore treat every other economy as not applicable rather than a gap (`PUBLISHED_FOR`). |
| Euro area balance of payments and investment position from the ECB | Decision | Thirteen `BPS.*` series from the ECB Data API (dataset BPS; BP6, BOP and ESB are discontinued), read 16 Dec 2026: goods balance, exports and imports; services balance, exports and imports; primary and secondary income balances (all monthly, seasonally adjusted, from 2013, the ECB's adjusted history); goods and services balance and capital account balance (monthly, not adjusted, the ECB publishes no adjusted series; capital account from 1999); the international investment position net, assets and liabilities (quarterly, from 1999 Q1). Euro area = the 21-member fixed composition (area code I10, Bulgaria from 2026); the 20-member series (I9) stop at 2025-12, so history is the 21-member area back-cast by the ECB. Millions of euro. Net = assets less liabilities (2026 Q2: 43,679,194 - 41,734,610 = 1,944,583). Monthly data dated the 20th two months on (September on 20 Nov); position dated the 22nd, three months after its quarter. |
| Euro area reserves excluding gold: derived from the Eurosystem's two series | Decision | `RAS.XGOLD.USD` = total reserve assets less gold, both millions of US dollars from the ECB reserves dataset (RAS), monthly from 2013 to 2026-11 (the ECB publishes no ex-gold total). Nov 2026: 1,858,526 - 1,267,021 = 591,505, which equals foreign currency reserves 349,417 + SDR holdings 205,337 + IMF reserve position 36,751. Same concept as the IMF's total reserves excluding gold for other economies. Dated the 10th of the next month, erring late. The only derived series in the catalog; it is built at ingest from two published series of the same dataset and month. |
| Euro area debt securities from the BIS | Decision | Government, corporate and financial debt securities (`BIS_DSSGOV_U2`, `BIS_DSSNFC_U2`, `BIS_DSSFIN_U2`, euro area changing composition, USD, from 1989) and international debt securities (`BIS_IDS_4U`), from the BIS datasets that already serve other economies; the ECB's own securities dataset (CSEC) was not used because the BIS series match the definition of the other economies' (rule 10). BIS area codes U2 and 4U both map to the euro area. |
| Euro area debt service ratios not applicable | Decision | The BIS publishes the debt service ratios by country only, with no euro area aggregate (queries for XM and 4U return no data, 16 Dec 2026), and no other producer compiles one. Marked not applicable in the coverage matrix and the doctor (`NOT_PUBLISHED_FOR`). |
| Euro area commercial property prices and composite leading indicator left as gaps | Decision | The ECB's euro area commercial property indicator (RESC, 19 members) stops at 2025 Q4, almost a year behind, so it would be flagged overdue at once; the BIS commercial property dataset has no euro area series. The OECD composite leading indicator has no euro area aggregate (only G4E, the four large European economies, which is a different set), and the Commission's sentiment indicator is a different concept (rule 10). Checked 16 Dec 2026. |
| Japan 2-year yield from the Ministry of Finance | Decision | `MOF_JGB_2Y`: the 2-year point of the Ministry's JGB benchmark interest-rate table, daily, loaded from 1990 (the file starts 1974) to 14 Dec 2026 (1.8 per cent), from the history file and the current-month file. Same concept as the US, euro area and UK 2-year yields (rule 18); change in points (rule 22). Dated the next business day; Japanese holidays are not tracked, so a day after a holiday errs late (rule 9). |
| Japan international investment position and trade balance from the Ministry of Finance | Decision | `MOF_IIP_NET`, `MOF_IIP_ASSETS`, `MOF_IIP_LIAB`: the Ministry's quarterly estimate workbook (`qiipm6.xls`, old Excel format, read with the project's own .xls reader), billions of yen, unadjusted stocks, end of March 2015 to end of September 2026 (47 quarters; assets less liabilities equals net in each). The file starts at the 2014 switch to BPM6; older quarters are only at the Bank of Japan (not used until 25 Dec 2026, when 2014 was joined). Dated the 10th of the third month after the quarter. `MOF_BOP_TRADE_SA`: goods and services balance, seasonally adjusted, monthly from January 1996 to October 2026 (100 million yen), from the Ministry's balance of payments table 6s-a-2 (Shift-JIS CSV); the newest months are preliminary and revised; dated the 12th of the second month after, erring late. Net position and balance are changed in points of their own unit; assets and liabilities in percent (rule 22). |
| Japan core consumer prices from e-Stat | Decision | `ESTAT_CPI_CORE_JP`: the Statistics Bureau's 2025-base Consumer Price Index (e-Stat table 0004052037, which holds the linked history from 1970), all Japan, item "all items, less fresh food and energy", change over the year, monthly from January 1990 to October 2026 (2.2 per cent). Chosen as the nearest Japanese definition of core (food and energy out, as the US series; the Bank of Japan's usual "core" removes fresh food only). Published rate, as the UK and euro area series (rule 22: change in points). Dated the 24th of the next month or the next business day; the Bureau publishes about the third Friday, so this errs late (rule 9). |
| Japan industrial production and retail trade volume from the OECD | Decision | `OECD_IP_JPN` (production volume, industry excluding construction) and `OECD_RETAIL_JPN` (retail trade, volume of turnover): both from the OECD short-term statistics flow `DF_INDSERV` (version 4.3), seasonally adjusted, 2015=100, monthly, loaded from 1990 (the OECD holds 1955) to October and September 2026. They republish the Ministry of Economy, Trade and Industry's indices; METI answered 403 to the project's downloader (robots.txt and a workbook, 16 Dec 2026) and was not asked again (rule 28), so the producer's own values were not compared (rule 12): to do if METI grants access. The dataflow metadata names no third-party owner but carries the `NonProductionDataflow` flag, as the balance-of-payments flow does (open question, licence register). The OECD's retail volume is turnover deflated by the OECD; the concept note says each country's index has its own base. |
| Japan property price indices from MLIT | Decision | `MLIT_RPPI_JP` (residential, monthly, April 2008 to August 2026) and `MLIT_CPPI_JP` (commercial, quarterly, Q2 2008 to Q2 2026): the Ministry's Real Estate Price Index, national, not seasonally adjusted, 2010=100, from the "latest data" Excel files linked on its index page (file names change each release, so the page is read first and each workbook is checked by sheet and header text). The official index starts in 2008. The BIS carries a longer Japan residential series (to 2025 Q4) but it stops a year back, so it is not used. The Ministry delayed releases in 2026 and published May to August (and Q1 and Q2) together on 11 Dec 2026; those periods are dated 11 Dec. Normal release: month-end of the second month after (rolled off weekends, late-erring). Until the Ministry catches up, the residential series shows overdue (rule 3), which is accurate. |
| Japan money supply | Superseded on 31 Dec 2026 (last section) | Held back: the OECD's Japan broad money (`CAND_OECD_MONEY_JPN`) is the Bank of Japan's series, and the Bank's notice excludes commercial reproduction without its permission, whatever channel the data comes through. Waits for the owner's decision on a permission request (licence register). |
| One concept per idea: euro-area-only keys merged into the US ones (rule 18), 16 Dec 2026 | Decision | The coverage matrix counted a concept only for the countries holding it, so eight euro-area keys showed as not applicable for the US. Three were the same idea as a US concept and now share its key: HICP services into `services_prices` (US CPI services), the ECB's composite indicator of systemic stress into `financial_stress` (St. Louis Fed index; different scales, compared as standardised values), and household consumption into `real_consumer_spending` (US real PCE; euro in euro chained to 2020, US monthly in 2017 dollars). The concepts `hicp_services`, `systemic_stress` and `household_consumption` no longer exist. Each merge is declared in `COMPARED_AS`. |
| US industrial producer prices (`PPIIDC`) and civilian employment (`CE16OV`) | Decision | `PPIIDC` (BLS producer price index by commodity, industrial commodities, 1982=100, not seasonally adjusted, loaded from 1990) is the closest US match to Eurostat's `sts_inpp_m` (total industry, home and export sales, mining to utilities; this entry said "domestic market" until 25 Dec 2026, also not seasonally adjusted, so no adjustment mismatch); it excludes farm products, processed foods and feeds, which Eurostat's industry scope also leaves out, but it includes energy fuels. The final-demand index (`PPIFIS`) stays as `producer_prices`. `CE16OV` (civilian employment, persons, household survey, thousands) is the US series nearest the euro area's employed persons; payrolls (`PAYEMS`) count jobs in an establishment survey and stay as `nonfarm_payrolls`. |
| US 10-year and 3-month government yields | Decision | Not stored (rule 16): the 10-year yield is the real yield (`DFII10`) plus the breakeven (`T10YIE`), and the 3-month yield is that less the stored `T10Y3M` spread. The concepts `yield_10y` and `yield_3m` hold the euro area only, so the matrix shows the US as not applicable; the US is covered by derivation. 10-year and 3-month yields of other economies (UK, Japan and the rest) are unbuilt gaps the matrix does not yet show, because no second economy holds the concept. |
| Coverage matrix scope: universal ideas and derived pairs, 16 Dec 2026 | Decision | An indicator held by one country was that country's own, so no other country was shown as missing it: about 66 US-only indicators hid their gaps elsewhere. Twenty-four of them are now "universal ideas" (`UNIVERSAL_IDEAS` in `coverage_matrix.py`): ones every statistics office or treasury publishes in some form (housing starts, building permits, job openings, unit labour costs, producer prices, government debt and interest, budget balance, current account, consumer credit, personal income, 10-year and 3-month yields and others). The regional Fed surveys, weekly claims, weekly economic index, vacancy rates, construction spending detail and the rest stay the US's own. The US 10-year and 3-month yields are held by derivation (`DERIVED_FROM`; rule 16). `real_retail_sales` (US real retail and food services sales, CPI-deflated) is merged into `retail_trade_volume`, the idea its own probe already named it for. The 24 are a judgement; remove any from the set and it stops counting as a gap. |
| Collect broadly; compare on what is available and common, 17 Dec 2026 | Owner decision | All 24 `UNIVERSAL_IDEAS` stay, including the six weakest (auto dealer sales, factory orders, government interest expense, real personal income excluding transfers, unemployment duration, unit labour costs, wholesale sales): the project collects every series each country publishes for them, even where definitions differ from the US's. Each country's gaps therefore count against the full list. The comparison studio will let the user pick which countries have a comparable indicator, and the scorecard will be built on the "available and common" indicators only (those a set of countries all hold under a comparable definition), never on the full list. Definitions that differ between countries are declared in `COMPARED_AS` (rule 23). |
| China, 17 Dec 2026: four series from the OECD | Decision | Loaded from the OECD's short-term statistics with fully specified keys: business confidence (`OECD_BCI_CHN`, amplitude adjusted, long-term average 100, monthly to Oct 2026) and consumer confidence (`OECD_CCI_CHN`, to Sep 2026), broad money M2 (`OECD_M3_CHN`, yuan, not seasonally adjusted, monthly to Oct 2026; republishes the People's Bank of China) and the 10-year government bond yield (`OECD_IRLT_CHN`, monthly to Oct 2026). Same open licence question as Japan: the dataflows carry the `NonProductionDataflow` flag and name no third-party owner. Not loaded: the OECD's China 3-month rate (`IR3TIB`) is an interbank rate, not a government yield, so it fails rule 10 for `yield_3m` and is left as a gap. The OECD has no China industrial production total (only construction), no quarterly GDP and no labour series. |
| China's own statistics office (NBS), 17 Dec 2026: terms accepted, database blocked | Open | The owner accepted the NBS Terms of Service as written (credit line, content unaltered). The database API (`data.stats.gov.cn`, `easyquery.htm`, English and Chinese paths) answered both test requests with 403 from the site's firewall (`reason: UrlACL`), so under rule 28 nothing more was sent and no workaround was tried. The English press-release pages on `www.stats.gov.cn` answer (200), but each gives only the latest month or year-on-year figures in prose and tables, with no history, so they cannot fill a series from its start. A connector needs either NBS's agreement to automated access or another route to the tables. |
| Canada, 17 Dec 2026: thirteen series from Statistics Canada | Decision | Loaded from the Web Data Service by vector id, full history, each point's scale checked against the declared one: housing starts (CMHC, SAAR), industrial production (monthly GDP, chained 2017 dollars), unemployment duration, employment, unit labour cost (business sector, 2017=100), M2 (gross), merchandise trade balance, current account, corporate profits (before tax), central government budgetary balance, industrial product price index (2020=100, not seasonally adjusted, as Eurostat's and BLS's), wholesale sales and job vacancies. Release dates follow the `releaseTime` Statistics Canada stamps on each point, dated late (rule 9). Definitions that differ from the US or euro area series are declared in `COMPARED_AS` (US unit labour cost is manufacturing and Canada's the business sector; corporate profits are before tax; the budget balance is the central government only). The OECD candidates for Canadian industrial production and money are retired: Statistics Canada is the original producer (rule 38). Not yet built: retail sales (the current table starts only in 2017), building permits (2018), core CPI, personal income, consumption, yields (Bank of Canada). |
| Canada yields from the Bank of Canada, 17 Dec 2026 | Decision | Daily Government of Canada benchmark bond yields, 2-year and 10-year, and the 3-month treasury bill mid-market yield, from the Valet API (full history, dated the next business day, rule 9). The Bank's terms allow free use with attribution, due diligence on accuracy, and a notice to buyers when the content goes into a paid service. The OECD's Canadian business confidence series ends in July 2026 (overdue by two months), so it was not kept: business confidence stays a gap for Canada. |
| Canada second batch from Statistics Canada, 17 Dec 2026 | Decision | Nine more series: core CPI (all-items excluding food and energy, seasonally adjusted, 2002=100), services CPI (not seasonally adjusted), household final consumption (chained 2017 dollars), general government gross debt (all levels, quarterly), retail sales in current prices and as a chained volume, household non-mortgage loans (consumer credit), chartered banks' non-mortgage loans to companies (business loans) and the value of building permits. Retail and permits start only in 2017 and 2018 (the older tables are inactive and define the series differently), so their history is short and is not spliced. Definitions that differ from the US series are declared in `COMPARED_AS` (debt is general government against federal; retail excludes food services; permits are values against counts). Release dates checked against each point's `releaseTime`; the debt table was dated too early at first and was reloaded. Still gaps for Canada: net international investment position and external assets and liabilities (no quarterly table found with the headline totals), personal income, employment cost index, new home sales, government debt to GDP, interest expense, commercial property, financial stress, auto sales, factory orders, producer prices (final demand), real income excluding transfers, business confidence. |
| Canada third batch and match quality, 17 Dec 2026 | Decision | Eight more Statistics Canada series from the second opinion's "include" list, each found in the catalogue and read first: new motor vehicle sales (20-10-0085, dollars, not seasonally adjusted: the seasonally adjusted unit series is empty), manufacturing new orders (16-10-0047, monthly from 1992), international investment position assets, liabilities and net (36-10-0485, quarterly from 1990, market value), household disposable income (36-10-0112, quarterly from 1961; the distribution tables 36-10-0663, -0587 and -0588 the opinion named end in 2025 and begin in 1999 or 2020, so they were not used), compensation per hour worked (36-10-0206) and the central government's public debt charges (member 5 of 10-10-0133, which republishes Finance Canada's Fiscal Monitor monthly from April 2009, so no canada.ca scrape is needed). Not built: the Bank of Canada Business Outlook Survey indicator (Valet publishes it as a new series for every survey since 2017, not one history). Match quality (rule 39) was set for every series with a declared definition difference: 13 Canadian series and 6 US or euro-area series merged on 16 Dec 2026 are CLOSE_PROXY (`app/data/match_quality.py`); no WEAK_PROXY is loaded yet. |
| Canada weak proxies, 18 Dec 2026 | Decision | Three WEAK_PROXY series (rule 39), each under its own Canadian concept so no cross-country chart can draw it against the real indicator, and each shown in the matrix as a note on the gap it stands in for (the gap stays a GAP): new housing price index (18-10-0205, monthly from 1981) for new home sales; commercial building construction price index, 15 metropolitan areas (18-10-0289, quarterly from 1981, 2023=100 checked against the data) for commercial property prices; raw materials price index (18-10-0268, monthly from 1981) for producer prices (the industrial product price index is already held under industrial producer prices). Its base period is not stated in the table metadata, so the unit says only Index. Not built: real income excluding transfers (it would be derived from stored series, rule 16), financial stress (no Canadian index published) and government debt to GDP (derived). |
| Australia, 18 Dec 2026 | Decision | 28 series from the ABS data API (19) and the RBA tables (9), each read from the source's own structure and checked against its unit multiplier: national accounts GDP, household consumption and real unit labour costs (trend, weak proxy); labour force employment, job vacancies, wage price index; current account, goods and services balance and international investment position (assets, liabilities, net); company profits, wholesale sales; dwelling starts, building approvals, retail turnover; producer prices, trimmed mean and services CPI; RBA 2-year and 10-year yields, 3-month bank bills, M3, credit to business and personal credit, three debt-securities series. Frequency and history (owner's decision, 18 Dec 2026: highest frequency, full history): the RBA's retired history files (`f02dhist.xls`, `f01dhist.xls`, same series ids as the current tables, read with `xlrd`) extend daily bond yields back to 1995 and the daily 3-month bank bill rate back to 1976 (loaded from 1990), so both are daily with full history; trimmed mean and services CPI are the ABS's own published annual % change, each period from exactly one product: services from quarterly CPI up to August 2018 (from 1975), the retired monthly CPI indicator September 2018 to March 2025 (within 0.2 points of the new CPI) and the new complete monthly CPI from April 2025; trimmed mean from quarterly CPI (from 1983) up to March 2025 and the new complete monthly CPI from April 2025, because the retired indicator's trimmed mean differs from the new one by 0.3 to 0.7 points (partial against complete monthly collection), so it is not used (the new annual change cannot start before April 2025, as it needs 12 months of the new index); index levels on the two bases cannot be joined without deriving a series (rule 16), % changes do not depend on the base. The index-level trimmed mean loaded earlier is replaced. ABS release dates are assumptions dated late from the latest period each flow showed on 18 Dec 2026; the ABS release calendar has not been read (rule 12), and no clock time is declared. Retail trade (`RT`) ended in June 2025 and is replaced by `HSI_RETAIL_TURNOVER`. The RBA's Treasury note rates end in 2013, so the 3-month yield is bank bills, a close proxy; credit to business (`DLCACBN`) ended June 2019 and the non-financial business series is used. ABS shows foreign assets as negative and net IIP as liabilities minus assets: both flagged CLOSE_PROXY. OECD Australia core CPI and M3 candidates retired. Not loaded: new vehicle sales (the industry body FCAI sells its reports and bars reproduction without written permission), government debt, budget balance and interest expense (the AOFM Data Hub has only annual figures from 2017-18, and neither aofm.gov.au nor finance.gov.au answered from this machine), personal income, industrial production, factory orders, new home sales, commercial property prices.  Four more series loaded 19 Dec 2026 against gaps (reasons are shown in the admin dashboard, Proxy series table): manufacturing output prices (ABS PPI, close proxy for industrial producer prices); manufacturing and mining gross value added, quarterly chain volume (weak proxy for industrial production: separate industries, adding them would be a derived series); total compensation of employees (weak proxy for personal income: labour income only, household disposable income is not in the API); the existing real unit labour costs stays the weak proxy for unit labour costs (nominal is not published). The ABS flows `ANA_IND_GVA` and `ANA_INC` label their values `UNIT_MULT` 0 (units) but publish millions: total industry GVA there equals GDP in `ANA_AGG` (720,867, `UNIT_MULT` 6), so the declared scale for these three series is 0 and the unit text is millions. Government finance (19 Dec 2026, after an outside audit of the gap list was checked at the ABS): four annual series from the ABS Government Finance Statistics Excel tables (Commonwealth general government, accrual basis), read from every annual release since 2007-08 (current .xlsx files, 2017-18 to 2019-20 .xls, and the archived 5512.0 pages whose links redirect to ausstats.abs.gov.au) because each release holds only ten years; the newest release's value wins for a year and each value is dated with the release it came from. Net lending/borrowing and interest expenses (excluding interest on defined benefit superannuation) run 1998-99 to 2024-25, the whole of the ABS's accrual series (the oldest release that has them, 2006-07, starts at 1998-99; the interest row was renamed from `Other interest expenses` to `Interest expenses n.e.c.` in 2017-18 and agrees in all nine overlapping years). Gross debt is `Borrowing` to 2016-17 and the `Equals L1` matrix line from 2020-21, 24 years in all: the 2017-18 to 2019-20 releases publish debt securities and loans as separate lines (the ABS changed the balance-sheet classification) and have no combined line, so those three years stay empty rather than being summed (rule 16); Borrowing and L1 are the same instruments but no year overlaps, which is an assumption. Net debt (L2) as % of GDP exists only from 2020-21 (the debt matrices were added in that release; the whole 2018-19 release, 93 files, has no net debt or GDP ratio), five years; the old dollar `Net debt` row (to 2016-17) is a different definition and is not spliced. The reasons show beside each indicator in the admin dashboard (Short or incomplete history). The audit's claim that these were published was right; its claim that unemployment duration is available was not: Labour Force, Australia, Detailed (the release with duration of job search) ceased after March 2026, so it is not loaded. Still not loaded: real income excluding transfers (derived, rule 16), retail trade volume (ABS series ceased after June 2025; the household spending indicator is a different measure), vehicle sales (FCAI, paid), factory orders (not published), new home sales (HIA, paid), commercial property prices (no official index), financial stress (no official composite index), unemployment duration (ABS source ceased). |
| Staged candidates at release | Decision | A staged candidate is asked at the release moment of the series it is timed against, every 2 minutes for 30 minutes, like that series (rule 35); before then it is read once a day. Blocked suppliers are left alone. This makes the publisher-versus-FRED timing comparison fair; the FRED lag itself is still unmeasured |

## Completeness audit, 19 Dec 2026 (rule 40)

Audit of all 2,055 live series: `docs/completeness-audit-2026-12-19.csv`. Each short start was
re-checked against the producer with no start limit.

- **BIS (423 short):** 405 start where the BIS starts; 7 debt-security series hold data from 1973 to
  1977 that rule 33 truncates at 1990; 11 global-liquidity series were loaded before the BIS began
  its data in 1999 and were reloaded (now 1999). No other BIS series is cut by us.
- **Eurostat (598 checked):** every series starts where its Eurostat dataset starts (re-fetched
  with no start limit; first period equal in all 598). Older BPM5 data sits with the national banks
  (a second producer, rule 16), not in Eurostat.
- **US Census:** our 1992 start was a cut of ours (the API holds housing vacancy from 1956 and
  resales from 1963). The start is now 1990 (rule 33) and the six series reloaded. The four
  construction-spending series start in 2002 in the API but Census's own files hold them from 1993:
  needs a file connector (open).
- **Canada:** older tables of Statistics Canada joined for retail sales (1991), building permits
  and factory and wholesale sales (1990), and the Bank of Canada's yields from Statistics Canada
  table 10-10-0139-01 (equal to Valet over 2001 to 2012). Levels differ at the join by up to 4%
  (retail +3.8% at January 2017); the join month's change is a break, and the series' dashboard
  note says so. Values are as published, never rescaled.
- **Open owner decisions (older data exists, not as the same series):** Japan real GDP from 1980
  (Cabinet Office retroactive file, reference quality before 1994); Canada industrial production
  (fixed-1997-dollar table, 1981) and core CPI (rebased index); Canada trade balance (exports less
  imports is derived); Australia retail turnover (retired ABS Retail Trade from 1982, a different
  survey) and monthly CPI (the IMF holds quarterly only); euro-area balance of payments (derived
  from goods plus services, 1999); UK retail and IKBJ (quarterly before 1997); China M3 (index from
  1990); Census SIC-based history (a different definition).
- **Not yet checked at a producer:** FRED-only series, EIA (host refused our client), BEA
  international investment position (BEA returns 2006 onward), RBA (host refused our client),
  OECD, IMF and World Bank short starts, Treasury interest series, and the Eurostat euro-area
  aggregates (starts equal across EA composition, reasons unverified).
- **Behind the producer (timeliness):** ECB monthly balance of payments (one month), ECB HICP annual
  rate (one month), ONS BOKI and J5EK (one month), OECD CLI China (one month), Eurostat euro-area
  household consumption (one quarter): to be refreshed.

## Coverage contract, break register and remediation records (rules 41 to 43), 19 Dec 2026

Phase one of Appendix D (report-only). `uv run python -m app.cli register-contract` loads the
reviewed records; `doctor` reports what is missing.

- **Coverage declarations** (`docs/coverage-declarations.csv`, 1,097 series): the earliest and latest
  period the source offers, read on 19 Dec 2026 by re-fetching with no start limit (all BIS and
  Eurostat series that were short) or from the producer's page (series with a reason on the
  dashboard). 958 live series have no declaration yet; the doctor names them. Seven BIS
  international debt series have no source value for 1990 up to their first held quarter, so their
  declared first is that quarter.
- **Break register** (16 breaks, `app/data/contract_records.py`): every join I made between tables
  or files, with effective date, kind, source and the difference. No adjustment is applied and no
  break-adjusted view exists. Any series the code joins from several tables must have a break; a
  test fails otherwise. Unregistered joins elsewhere are not known yet.
- **Remediation records** (4 incidents, 27 series): Census housing (start was 1992), BIS global
  liquidity (loaded before its data began), Canada older tables, ABS government finance (older
  releases). The catalog version before and after is the same (`catalog_version`), because the
  catalog declarations (source decision, change kind, adjustment, variant, unit) did not change; the
  data path read more history. Pre-first-load history carries no vintages (rule 6).
- **Not yet recorded:** remediations before 19 Dec 2026 (the earlier Japan, China, UK and Australia
  work) have no records, and breaks in sources joined before this session are not listed.

### Follow-up, 19 Dec 2026 (owner list of open items)

- **Canada joins: open decision.** The owner has not decided whether to keep the older Statistics
  Canada tables joined to the current ones or to cut the seven series back (rules 16, 36). They stay
  as loaded, each join is a registered break, and the admin dashboard marks every one "OPEN
  DECISION" beside the indicator until the owner settles it (`OPEN_DECISIONS`). *Settled 24 Dec 2026: kept,
  see* Canada's joined history *below.*
- **US construction spending:** four series read Census's own seasonally adjusted history
  workbooks for 1993 to 2001; they equal the API to the last digit over the 298 shared months, so
  no break. Pre-1993 monthly data was not found on the history page.
- **Break register scan:** besides the table and file joins, every source change (36 retired series,
  rule 38) is a break, derived from the source decisions, and the Bank of England's change of market
  data provider on 18 Dec 2026 is registered (the Bank states the curves stay within 0.5 to 2 basis
  points). 53 breaks in all. A scan of the code and of this register found no other join; breaks in
  sources joined before this session may still be missing, so the count is not declared complete.
- **Source health (rule 37):** `source-health` and the coverage listing show, per supplier,
  consecutive failures, the breaker, the last successful run, the release check and the owner
  (the QuFin owner). A blocked supplier's pairs show as gaps in the coverage matrix until cleared.
  The refusals seen from EIA and the RBA came from the research agents' own client, not from a
  QuFin connector; no supplier is blocked.
- **Rule 44:** `app/data/defects.py` holds seven defect records. Six are resolved with a detector
  (a doctor check or a test); one is open: the release check on a schedule independent of
  ingestion (the last scheduled refresh ran on 17 Dec 2026), which needs the owner's approval to
  create the scheduled task.

### Switzerland, 22 Dec 2026 (first batch)

- **Loaded (4 series, original producer: Federal Statistical Office, FSO):** retail trade nominal
  turnover index (2000), wholesale nominal turnover index (2021), job vacancies (1997) and jobs
  (1991), all seasonally adjusted, read from the FSO's SDMX service (`ingest-fso`). Terms read at
  opendata.swiss on 22 Dec 2026: open use, source named. Index bases are the FSO's own.
- **Not loaded, duplicate:** the real retail turnover index duplicates Eurostat's `ESTAT_RETAIL_CH`,
  which republishes it (rule 16). Rule 38 prefers the FSO; the change goes through a source
  decision and a measured release cycle, not a second series.
- **Not loaded, terms:** the Swiss National Bank allows its data for non-commercial purposes only
  (snb.ch copyright page, read 22 Dec 2026). The 3-month yield (`zimoma`, 1972) and money supply
  (`snbmonagg`, 1984) are verified and waiting for the owner's decision on commercial use (rule 7).
  The SNB 10-year and 2-year Confederation yield cubes stopped in July 2025.
- **Still to source:** unemployment, trade and current account, debt and budget, producer prices
  (the FSO publishes only a spreadsheet whose address changes with each release), building
  permits, wages. About ten gaps are US-specific and need a "not applicable" decision.

### Switzerland, 23 Dec 2026 (round two: Swiss National Bank)

- **Loaded (4 series, original producer: Swiss National Bank, SNB):** current account balance and
  goods balance (quarterly, cube `bopcurrq`, from 1990; the cube starts 1983), monetary aggregate
  M3 (monthly level, `snbmonagg`, from 1990) and the Confederation 3-month money market rate
  (monthly average, `zimoma` code `EG3M`, from 1992 when the table starts). Read keyless from the
  SNB data portal with `ingest-snb`, one request a second, plain client name. Dimension codes
  verified against each cube's `/dimensions/en` on 23 Dec 2026.
- **Terms and tag:** non-commercial use only (snb.ch copyright page, read 22 Dec 2026). Allowed
  under QuFin's declared non-commercial use; tagged "License" for the day that changes
  (docs/licence-register.md).
- **Design choice:** the 3-month rate is a monthly average, not a daily close; the SNB table
  offers no daily series for it. M3 is the SNB's own monthly series, not seasonally adjusted.
- **Not loaded:** the 2-year and 10-year yields (the SNB cubes stopped in July 2025, so they are
  not timely); public finances (`pubfin` on the SNB portal repeats the Federal Finance
  Administration's figures and mixes in its forecasts for 2026 to 2030, so the original producer
  is read instead, see below).
- **Not loaded, too late:** Eurostat's Swiss monthly unemployment rate (`une_rt_m`, geo CH, from
  2010) was loaded and removed the same day: its latest month was September while October was
  due 1 Dec, so it failed the release check (it republishes the FSO's rate, which is the
  original producer).
- **FSO PX-Web (`www.pxweb.bfs.admin.ch/api/v1/en`):** the root lists 576 tables. A burst of
  about 40 requests, one a second, got HTTP 429 ("too many requests in too short timeframe") on
  23 Dec 2026. Per rule 28 nothing more was asked that day; retry later at a slower pace
  (one request every 5 seconds or slower), or find the published limit first.
  **Retried the same day at one request every 6 seconds (language `de`; `en` returns 400 for
  table metadata): no 429.** Read the titles of the 60 tables on work, wages, services turnover
  and construction. None fits: wages are the biennial structure survey, construction tables are
  annual (new dwellings, projects), services turnover is the quarterly series already held through
  `ingest-fso`. There is no unemployment, producer price or monthly building permit table there.
- **Still to source:** unemployment (FSO or SECO), producer prices, building permits, wages,
  government budget balance and debt (Federal Finance Administration, Excel files).

### Hong Kong, 23 Dec 2026

- **Loaded (8 series, original producers):** from the Census and Statistics Department (C&SD):
  real GDP in chained (2024) dollars (quarterly, from 1990; the table starts 1973), consumer
  price index and underlying index, both as the change over 12 months (monthly), unemployment
  rate (seasonally adjusted) and employed persons (3-month moving averages), retail sales volume
  index and value (monthly, from October 2004). From the Hong Kong Monetary Authority (HKMA): the
  3-month interbank rate, end of month (from July 1996). Read keyless with `ingest-censtatd` and
  `ingest-hkma`, one request a second, plain client name. Table rows verified on 23 Dec 2026.
- **One source per pair (rule 16, rule 38):** the IMF consumer price series for Hong Kong
  (`IMF_CPI_HKG`) was replaced by the C&SD series. It had been deleted with `prune-stale`, against
  rule 16; on 24 Dec 2026 it was restored from the backup of 23 Dec (253 months, October 2005 to
  October 2026, original load dates) and retired. Same measure, but not identical: 0.07 points
  apart on average, 0.75 at most, the most in 2009-10 and 2020; the reason was not confirmed.
- **Terms and tag:** HKMA: the API is free, commercial use is allowed with the HKMA named
  (apidocs.hkma.gov.hk and its terms page, read 23 Dec 2026). C&SD: no terms page was found for
  the web table API (the site's footer and notice pages were not reachable by link); the series
  are tagged "License" until the Department's terms are read (docs/licence-register.md).
- **Design choice:** the interest rate is the month-end value, from the HKMA's end-of-period
  table (`hk-interbank-ir-endperiod`). The HKMA also publishes a period-average table and a daily
  table (both carry the 3-month rate, both from July 1996); the earlier note here that the daily
  endpoint offers only overnight and 1-month rates was wrong (it was a different, liquidity
  endpoint) and is withdrawn. Unemployment and employment are the Department's 3-month moving
  averages, dated by the last month of the window.
- **Both ends (rule 40.3), checked 23 Dec 2026.** "Offered" is the first and last non-empty
  period in the source table; "held" is what is stored (1990-01-01 is the default start, rule 33).

  | Series | Held first | Held last | Offered first | Offered last |
  |---|---|---|---|---|
  | CSD_REAL_GDP | 1990-Q1 | 2026-Q3 | 1973-Q1 | 2026-Q3 |
  | CSD_CPI | 1990-01 | 2026-11 | 1981-10 | 2026-11 |
  | CSD_CORE_CPI | 2007-01 | 2026-11 | 2007-01 | 2026-11 |
  | CSD_UNEMPLOYMENT_RATE | 1990-03 | 2026-11 | 1985-03 | 2026-11 |
  | CSD_EMPLOYMENT | 1990-03 | 2026-11 | 1985-03 | 2026-11 |
  | CSD_RETAIL_VOLUME | 2004-10 | 2026-10 | 2004-10 | 2026-10 |
  | CSD_RETAIL_VALUE | 2004-10 | 2026-10 | 2004-10 | 2026-10 |
  | HKMA_HIBOR_3M | 1996-07 | 2026-11 | 1996-07 | 2026-11 |

- **Search for older data (rule 40.1), 23 Dec 2026:**
  - Underlying CPI (2007): the table notes explain it (relief measures began in 2007). Nothing
    older exists for this measure.
  - Retail sales (October 2004): every retail table found (620-67001, -67002, -67003, -67011,
    -67012) starts in 2004. The table note says past statistics on the previous classification
    (HSIC 1.1) can be downloaded; the file could not be found (download links load by script).
    **Open item:** locate it; it would be a different classification, not spliced in.
  - HIBOR (July 1996): the HKMA's end-of-period, period-average and daily tables all start in
    July 1996. Earlier HIBOR comes from the Hong Kong Association of Banks, another producer: not
    read, not spliced in.
  - Unemployment and employment: the first value from 1990 is March 1990, then 24 months are empty inside the series
    until February 1993 (only quarter-end windows are published before 1993); no reason in the
    table's notes. Recorded, not filled.
- **Not loaded:** money supply and exchange-rate series (the HKMA endpoint names were not found
  in the documentation), merchandise trade and visitor arrivals (no matching C&SD table id was
  found; visitor arrivals have no concept yet), nominal GDP, GDP deflator, labour force (no
  concept yet), government budget and debt, property prices beyond BIS, 2-year and 10-year yields
  (the Exchange Fund notes are not in the tables found).

### Singapore, 24 Dec 2026

- **Loaded (33 series, 34 with unemployment), all from the SingStat Table Builder:** the table and
  row of each are in `app/data/sg_ids.py`; what the source offers, what is held, the searches and
  the terms are in `docs/intake-records.csv` (dates there are UTC). No period is missing in any.
- **The source cuts long replies (found 24 Dec 2026):** at most 5,000 values come back, with no
  warning. Table M451002 read whole ends its oil exports in March 2012; read by row it runs to
  November 2026. The connector asks for one row and refuses a reply that reaches the limit.
- **One source per pair (rules 16 and 38):** the IMF consumer price series (`IMF_CPI_SGP`, from
  2006) is replaced by SingStat's (from 1961 at the source) and is out of the catalog. The two
  are not identical: over 249 shared months the IMF's 12-month rate equals the rate of SingStat's
  unadjusted index (M213751) exactly, and differs from that of the seasonally adjusted index
  stored (M213752, chosen under rule 29) by 0.09 points on average and 0.76 at most. The IMF
  copy is retired and kept (rule 16, owner's decision of 24 Dec 2026).
- **Late starts:** each has a note in `match_quality.py`. Services prices (2014), the investment
  position (2013 Q4) and the government balance (April 2011) have no older data at the same
  frequency at SingStat; the annual tables go further back and are not joined. **Open:** money
  supply before 1991, bank loans before July 2021 and the 10-year yield before June 1998, because
  the Monetary Authority's own site was not read (its pages return a script, not text).
- **Breaks registered:** money supply (July 2021, narrower definition, -2.7% at the join), job
  vacancies (2006, public sector added), government balance (April 2015, new IMF manual), office
  prices (1998 Q4, weights) and both yields (2000, average instead of most common bid).
- **No policy rate:** the Monetary Authority steers the exchange rate and sets no policy interest
  rate, so the pair is marked not applicable.
- **Release dates** are design choices, dated late (rule 9); the producers' calendars were not
  read.
- **Not loaded:** 3-month yield (only compounded SORA, which looks backward), employment (only
  quarterly changes), consumer credit (only a total that includes housing loans), corporate
  profits (only gross operating surplus), capital account (published only with the financial
  account), producer prices of all goods, housing starts and permits.
- **Residential property prices, swapped on the owner's decision (24 Dec 2026):** the BIS series
  (`BIS_SPP_SG`, 1998 Q1 to 2026 Q2) gives way to the Urban Redevelopment Authority's own index
  (`SINGSTAT_HOME_PRICES`, table M212261, 1975 Q1 to 2026 Q3 at the source). They are the same
  index: in all 114 shared quarters the BIS value is the Authority's times 0.75259 (another base
  year). It covers private homes only, not public (HDB) homes. The BIS copy is retired and
  kept (rule 16), so it is never deleted by `prune-stale`.
- **Replacing a live series (rule 16, v3.18):** `publish` compares the two number by number
  (`app/domain/replacement.py`), then retires the old and serves the new in one step, only where
  `app/data/source_baseline.py` names both. Design choices: 12 shared periods at least, one
  constant factor within 0.01%, a 12-month rate within 0.051 points.

### India, 24 Dec 2026

- **Source:** the statistics ministry, the Reserve Bank's database and the industry ministry timed
  out, rbi.org.in returned 403 and data.gov.in's robots.txt forbids automated access. None was
  worked around. India is served from the OECD, the IMF and FRED until the producers can be read;
  the swap then follows rule 16, *Replacing a series*.
- **Consumption, suspect quarter:** the OECD's adjusted volume rises 8.5% in 2019 Q2 and falls 6.8%
  in Q3; the unadjusted figures do not. The IMF's copy has the same values. Kept as published.
- **3-month rate, suspect months:** January and February 2016 are about 1.5 points below their
  neighbours. Not confirmed at the Reserve Bank. Kept as published.
- **Not joined:** the IMF's older bond yield (FRED `INTGSBINM193N`, 2005-01 to 2017-05) states no
  maturity and differs from the 10-year yield by up to 0.45 points.
- **Not loaded because out of date or too rare:** wholesale prices (IMF, ends October 2025),
  monthly business confidence (OECD, ends May 2026), unemployment (IMF, annual only).
- **BIS:** checked later the same day, see *BIS gaps* below. The BIS
  service answered 503 to every request on 24 Dec 2026. Open: retry.

### Load checks and the intake gate, 23 Dec 2026 (v3.17)

| Judgement | Status | Basis |
|---|---|---|
| Thresholds of the load checks (`app/domain/load_checks.py`) | Measured on the store | Up to 8 past updates of each live series were replayed (series with more than 60,000 rows left out), 16,535 in all: 20 were flagged. 13 were a monthly label on quarterly values (`ABS_TRIMMED_MEAN`, monthly only from May 2025, and `ABS_SERVICES_CPI`, from October 2018); 2 a new base year (German and Canadian real GDP); 2 one event, FRED's change of total consumer credit from billions to millions (`TOTALSL`, 7 Feb 2025); 3 new values of exactly zero, now allowed. No current series fails. A second run after that change (15,803 updates) flagged the same causes and nothing else |
| A constant shift of more than 0.5% is a new base | Design choice | A rebase is a break (rule 42), so a person registers it; ordinary revisions do not move every value by one factor |
| A new value is an outlier at 20 times the largest ever stored | Design choice | Wide on purpose: a real shock (US initial claims in spring 2020 reached 10 times their earlier record) must not be held; a slip of three decimals must |
| Candidates timed under rule 38 are not held | Design choice | They are measured, never served or relied on (rule 2) |
| One period behind the source is not a failure of `verify-coverage` | Design choice | The next refresh collects it; rule 2 times it |

### New Zealand, 24 Dec 2026

- **Source:** Stats NZ's release files, 16 series. The Reserve Bank of New Zealand's robots.txt bars
  AI agents by name, so only that file was read; money and rates come from the IMF and the OECD.
  Open: the owner decides whether the Reserve Bank is to be read, and how.
- **Real GDP replaced (rule 16):** Stats NZ's own expenditure measure replaces the OECD copy. It held
  2026 Q3 against 2026 Q2. Over 146 shared quarters the level differs by 0.10% on average and 0.98%
  at most, because Stats NZ has revised its figures since.
- **Payments codes:** Stats NZ's file names its rows by code only. The codes were confirmed by adding
  them up (goods plus services plus income balances equal the current account, 2026 Q3).
- **Not replaced:** the OECD's exports, imports and income balances are unadjusted US dollars, as for
  18 other economies; Stats NZ's are New Zealand dollars. They are not the same series, although
  Stats NZ's hold one more quarter. Consumer prices stay with the BIS: Stats NZ's 12-month rate is
  the same number (0.0006 points at most) and ends in the same quarter, so it is not fresher.
- **Joined:** retail sales from June 1990 and broad money from 1990, each to a copy equal in every
  shared period before revisions. **Not joined:** older factory prices (6.3% step) and retail volume
  (growth differs by 1.9 points on average).
- **Employment break:** the survey was redesigned in June 2016 (press reports; Stats NZ's own method
  paper was not read). Registered.
- **Not loaded, too rare:** government balance, debt and interest (annual only at Stats NZ).
- **BIS:** checked later the same day, see *BIS gaps* below.

### BIS gaps for India and New Zealand, 24 Dec 2026

- **Route:** the BIS API still answered 503, "Application is not available". The BIS's own download
  files (data.bis.org, allowed by its robots.txt, dated 22 Dec 2026) were read instead with
  `ingest-bis --files`. Against 109 to 146 stored quarters of three series the values were equal.
- **Added:** central government debt securities, India from 2011 Q1 and New Zealand from 1990 Q1
  (`BIS_DSSCG_*`). General government, as other economies have it, is not published for either:
  India's covers long-term securities only, from 2015 Q2.
- **Confirmed:** `QINGAN770A` and `QNZGAN770A`, taken from FRED, equal the BIS's own values in all 146
  quarters. The BIS has no market-value figure for either economy.
- **Not published by the BIS:** household and corporate debt service (India and New Zealand), any debt
  service (New Zealand), debt securities of companies and of banks, commercial property prices
  (both). These gaps need another source.
- **Suspect step:** India's debt securities fall 5.8% in rupees in 2015 Q2. Registered.

### Canada's joined history, settled 24 Dec 2026

The seven joins marked "OPEN DECISION" on 19 Dec 2026 are kept. Rule 40 asks for the same producer's
archived tables before a shorter history is accepted, and rule 42 for each join to be a registered
break. Every shared month or day of the old and new tables was compared at the source:

| Series | Join | Shared | Level gap | Yearly changes: correlation, mean difference |
|---|---|---|---|---|
| Retail sales | 2017-01 | 72 months | +3.7 to +6.7% | 0.999, 0.6 points |
| Building permits | 2018-01 | 87 months | -3.5 to +2.7% | 0.999, 0.4 points |
| Building permits | 2017-01 | 12 months | -3.0 to +8.4% | too short; monthly changes 0.83 |
| Factory orders | 1992-01 | 72 months | -6.3 to +3.2% | 0.958, 1.4 points |
| Wholesale sales | 1993-01 | 135 months | -6.2 to +0.8% | 0.963, 0.9 points |
| 10-year, 2-year yields | 2001-01 | about 6,490 days | one day differs, by 0.01 (2026) | - |
| 3-month yield | 2001-01 | 6,493 days | 25 days differ, by 0.01 (2024 to 2026) | - |

- **Corrected:** the notes of 19 Dec 2026 gave smaller gaps (up to 4%).
- **Weakest joins:** factory orders and wholesale sales, whose older tables use the 1980 industry
  classification; their monthly changes before the join are a rougher guide (correlation 0.7).
- Values stay as published, never rescaled. The change in each join month is a break, not a movement.

### Indonesia's credit, revised by the BIS, accepted 24 Dec 2026

- **What was held:** `BIS_CREDIT_ID` and `BIS_CREDGAP_ID`, as every value before 2016 moved by the
  same factor (1.19). The owner accepted both. `BIS_TCHH_ID` had loaded with the same revision.
- **Why, in the BIS's words** (list of changes to the data set, 7 Dec 2026): "Revised data: use of
  financial accounts from 2016 onwards for Indonesia." Its country notes name BPS-Statistics
  Indonesia as the source from 2016 Q1; before, it adds up bank credit and cross-border bank loans.
- **Checked:** bank credit is unchanged (33.8% of GDP in 2026 Q1), so the rise from 39.8 to 50.1% is
  lending the old sum left out. Values before 2016 are the BIS's adjusted estimate.
- **Break:** registered at 2016-01 for the three series. The earlier values stay as older vintages.

## Series that start after 1990: the publishers' actual first dates, checked 25 Dec 2026

`docs/actual-start-dates.csv` lists all 1,445 live series whose first value is later than 1990. For
each it gives QuFin's first date, the publisher's own first date, and what is known about the gap.

| Finding | Series |
|---|---|
| Earlier data exists in the publisher's own series and is missing here | 1 |
| An older table exists; joining it needs the owner's decision | 147 |
| The publisher's table starts late, and a reason is recorded | 51 |
| The publisher's table starts late; its older tables have not been searched | 1,103 |
| The publisher was not reached | 143 |

- **How it was checked:** each publisher was asked again for everything from 1900. None of those that answered was cut
  by a start limit of ours within the table it is loaded from.
- **What that does not prove:** that no older table exists elsewhere at the same publisher (rule 40).
- **The mistake found:** `IEABC`, the US current account. The recorded reason ("adjustment starts with
  1999") was wrong. FRED's copy starts in 1999; the Bureau of Economic Analysis publishes the same
  adjusted series from 1960, and 109 of the 110 shared quarters are equal (the other is a revision).
  The same risk applies to the other series read from FRED: their original publishers were not asked.
- **Older tables, compared by number:** Canada's industrial production (1981), core consumer prices
  (1978), trade balance (1988) and retail volume (2004); five others are described in the file.
- **138 monthly balance of payments series:** Eurostat has quarterly figures that start a year or more
  earlier (11 years on average). No earlier monthly figures were found.
- **Not reached:** the OECD (115, hourly request limit), the ECB (8, slow to answer), the BIS (8),
  the Australian Bureau of Statistics (7, its site answered 503) and Stats NZ (5).

### US current account read from BEA, 25 Dec 2026

- **Change:** `IEABC` keeps its id and its stored vintages, but is read from the Bureau of Economic
  Analysis (international transactions, `BalCurrAcct`) instead of FRED's copy, from 1990 (rule 33).
- **Same series:** 109 of the 110 quarters both hold are equal; 2026 Q2 is a revision (-246,023 to
  -259,961 million dollars). It adds 36 quarters (1990 to 1998) and 2026 Q3.
- **Checked:** the goods, services, primary and secondary income balances add up to it within
  1 million dollars in every quarter read from BEA (1989 to 1992 and 2024 to 2026).
- **Stopped by the load gate:** 1991 Q2 (+2,525) is small beside the values stored since 1999. It is
  real: secondary income was in surplus in 1991 Q1 and Q2.

## Search for older tables behind the late starts, 25 Dec 2026

The owner asked for every late start to be checked, not only within the table it is loaded from.
`docs/actual-start-dates.csv` holds the result for each series; it replaces the counts of the first
check above (`IEABC` has left the list, as it now starts in 1990).

| Finding | Series |
|---|---|
| Older tables searched, nothing earlier for the same measure | 948 |
| A reason is recorded | 73 |
| An older or different version exists; using it needs the owner's decision | 228 |
| Older tables not searched yet | 81 |
| The publisher was not reached in this check | 114 |

**Older data found that was not known before (81 series):**

- **Sweden, retail sales volume** (`ESTAT_RETAIL_SE`): the same Eurostat table holds 1991 to 2023 on the
  2015 base; the 2021 base, which is loaded, starts in 2023.
- **Industrial production, 18 economies:** Eurostat's archive of past releases goes back to between 1980
  and 1999. Yearly changes differ from ours by 0.1 (Germany) to 5.4 points (Slovakia) on average.
- **Unemployment, Austria and Estonia:** the same archive has 1993 and 1997.
- **Japan, balance of payments (10 series):** the note that only annual data exist before 1996 was wrong.
  The Bank of Japan's discontinued monthly table runs from January 1985 to December 2001.
- **Japan, investment position (3):** the Bank of Japan holds 2014 as well; 47 shared quarters are equal.
- **United States, Federal Reserve total assets** (`WALCL`): the weekly releases show the same line before
  December 2002 (read back to January 1997).
- **Euro area, monthly balance of payments (8):** Eurostat holds the 19-member area from 1999.
- **BIS debt securities (33):** the same file holds older figures at market value, in national currency or
  from an older compilation (the United Kingdom's government debt from 1963, ours from 2020).
- **Five others:** `BIS_CPP_SA`, `ECIALLCIV`, `JPNRGDPEXP`, `ONS_BOKI` and `ONS_IKBJ`.

**How each source was searched**

- **Eurostat:** every unit and adjustment in the same table, the whole catalogue and the archives of past
  releases (industrial production and unemployment).
- **BIS:** every version of the same series in the full data files.
- **World Bank, IMF prices:** sister indicators; an annual rate starts 12 months after its index.
- **FRED (22 series besides `IEABC`):** 10 settled at the publisher, 7 with an older version, 2 on the
  reason already recorded, 3 open (`DHHNGSP`, `LRUNTTTTZAQ156S`, `WEI`).

**Limits:** two recorded reasons (`IEABC` and Japan's balance of payments) proved wrong, so the reasons
recorded before 25 Dec 2026 are to be read again at the publisher. The Reserve Bank of Australia (403), the
Bureau of Labor Statistics and the Energy Information Administration refuse our program; the Australian
Bureau of Statistics answered 503. Nothing was loaded or joined in this check.

## Older history joined, 25 Dec 2026

The owner approved repairing the five strongest gaps found above. Each was compared number by number
first. Four were joined; one and part of another were not.

| Series | Was | Now | Comparison with what was held |
|---|---|---|---|
| `WALCL`, Federal Reserve total assets | 2002-12-18 | 1996-06-26 | 28 shared weeks: all equal to the values first published; the present ones are 0.13% lower since the Fed moved discounts on its securities into assets on 18 Apr 2013 |
| `ESTAT_RETAIL_SE`, Swedish retail volume | 2023-01 | 1991-01 | The 2015 base reads 12.7 to 13.7% higher in the 12 shared months |
| `MOF_BOP_TRADE_SA`, Japan's goods and services balance | 1996-01 | 1990-01 | 72 shared months: mean gap 21 on 5,069 (100 million yen), single months 491 on average, 3,052 at most; correlation 0.96 |
| `MOF_IIP_NET`, `MOF_IIP_ASSETS`, `MOF_IIP_LIAB`, Japan's investment position | 2015 Q1 | 2014 Q1 | Equal in all 47 shared quarters |

- **Values stay as published.** Nothing is rescaled in the store; every join is in the break register.
- **A new base year is not a movement.** Sweden's index steps down about 13% in January 2023 because its
  unit changes. No change, score or momentum is calculated across a break of kind `base year`
  (`app/domain/changes.py`, `app/domain/scorecard.py`); the level chart shows the step. Statistics Sweden's
  own table has no total before 2023 on the new base either.
- **Bank of Japan:** used for the first time, for the periods the Ministry of Finance no longer
  carries. Its terms bar commercial use, so the four series carry the "License" tag.
- **Not joined: Japan's other balance of payments series (9, from the OECD).** Ours are seasonally adjusted
  US dollars; the Bank's older table is in yen. A join would need our own conversion, which is not published data.
- **Not joined: German industrial production.** The archive goes back to 1980, but QuFin keeps data from 1990,
  so it would add one year, on an older base; whether 1990 covers all of Germany was not confirmed.

The list in `docs/actual-start-dates.csv` now has 1,443 series: `MOF_BOP_TRADE_SA` starts in 1990 and has left
it, and 222 are left with an older or different version.

## The remaining OECD start dates, 25 Dec 2026

All 140 OECD series that start after 1990 have now been asked. None starts earlier at the OECD than here;
Turkey's services balance gained 1991 Q4 (`OECD_BOP_SBAL_TUR`, reloaded). In `docs/actual-start-dates.csv` 7
series (Australian Bureau of Statistics) are still not reached, and 169 have not had their older tables searched
(88 of them are the OECD series that answered now).

**Settled the same day (removed): Turkey, 1991 Q4.** In the five OECD balance of payments series of Turkey (`GCRE`, `GDEB`,
`SBAL`, `SCRE`, `SDEB`) the first value is the whole year 1991, not a quarter: goods exports are 13,593 against
3,303 to 4,161 in the quarters of 1992. The OECD publishes it so. The first true quarter is 1992 Q1.

The current values of 1,919 monthly and quarterly series were scanned for the same fault (a first value the size
of a year); only Turkey's are affected. Eight series jump more than 50 times in level inside their history
(`BIS_CBPOL_BR`, `BIS_DSSFIN_SK`, `BIS_DSSNFC_GR`, `BIS_IDS_BY`, `BIS_IDS_RO`, `ESTAT_BOP_IIPN_IS`, `IMF_RES_SVK`,
`OECD_BOP_KABAL_CHN`); their reasons were not checked at the publisher.

## Refresh, backup and late publishers, 25 Dec 2026

**The automatic refresh had stopped on 22 Dec.** It started only at sign-in and one failed look ended it
("database is locked" was reproduced on 25 Dec). Now the watcher waits up to 60 seconds for the database,
carries on after a failed look, and Windows starts it again within 15 minutes if it is not running
(`scripts/schedule-tasks.ps1`). The lock of a closed program is replaced at once. It needs the owner to be
signed in to the computer.

**Failures are shown in the app** (`app/jobs/ops_alerts.py`, the admin banner): refresh stopped or failed, a
source that refused, a load waiting for review, a late or missing backup, the daily check's errors. The
dashboard button no longer hides a stopped refresh: the scheduler leaves its own heartbeat.

**Backup:** every day at 03:00, a checked and compressed copy, seven kept (`app/jobs/backup.py`). The second
copy goes to `QUFIN_BACKUP_DIR`. **Open, for the owner:** that folder is not set, so all copies are on one disk.

**The 23 late series, checked against what each publisher holds** (`app/data/publisher_schedules.py`):

| Series | Finding | Done |
|---|---|---|
| Australia, 2 and 10-year yields | The RBA releases table F2 weekly, on Fridays, to two business days earlier; QuFin expected it daily | Date corrected: next 29 Dec |
| United Kingdom, 2-year yield | The Bank of England paused its curves for Christmas and resumes on 4 Jan 2027, on new data providers from the curve of 18 Dec | Date corrected |
| 20 others (Albania 9, IMF 6, Greece, Malta, India, Spain, Australia's business confidence) | The publisher has the newer month for other countries, not for these | Recorded; they stay overdue and unusable until a value arrives |

- **Estimate, not observation:** for sources without vintages the stored release dates of past periods are
  derived from a rule, so a country that always reports later than its peers is called late. Only dates seen
  from November 2026 on are real. The lag of these 20 is to be measured once enough real dates exist.
- **Holidays:** the RBA's closed days (25 and 28 Dec, 1 Jan) come from its holiday list as a search engine shows
  it; its site refuses our program.
- **Real unit labour costs, Australia:** the stored code was missing; `sync-taxonomy` set it.

### Jumps, gaps and older tables, 25 Dec 2026

- **Eight large jumps:** none is a data error. Six are real events (Brazil's rate at the Collor plan,
  Belarus's first Eurobonds, China's capital account near zero, Iceland's bank estates, Romania's
  return to bond markets, Slovak central bank bills). Two are changes of method, now registered as
  breaks: Greek company bonds (2010 Q2, cause not documented) and Slovak reserves at euro entry.
- **Euro entry:** the same fall in reserves was found in 16 more countries (by 8 to 93%) and
  registered. Claims in euro and on the euro area stop counting as reserves on that day.
- **Gaps inside a series:** 48 series had missing periods with no reason recorded; no check looked for
  them. 47 are gaps in the publisher's own data, each confirmed and noted. Irish retail volume lacked
  191 months (2005-02 to 2020-12) that Eurostat holds on its 2015 base; they are now joined with two
  base-year breaks. The doctor reports a new gap without a reason as an error every day.
- **OECD archive** (`sdmx.oecd.org/archive`): searched for 106 series. For most it starts in the same
  month. Ten balance of payments series of Brazil, Israel, Mexico and Turkey are equal to it for the
  first 24 to 60 shared quarters and are joined back to 1990. Others differ from the first
  shared quarter and are not joined. Turkey's 1991 Q4 now holds the quarter, not the whole year.
- **History check (`verify-coverage`):** completed for 78 series at 8 publishers with no difference. Four OECD
  series for India are still to be checked: the OECD asked for a pause (429).
- **Late-start reasons, Asia and Pacific:** 32 re-read. One was wrong: Hong Kong's retail survey is
  online from 1981 as scanned monthly reports, still to be read. Reasons that rest on search text
  only say so.
- **Coverage declarations:** 834 added; the series left have an older table to decide on or a search
  still open.
- **Open, owner's decision:** 137 monthly balance of payments series replaced quarterly ones that
  start up to 14 years earlier, so older years were lost in the swap of 9 Dec 2026.
- **Zeros that mean no figure:** Census writes 0 for total residential and nonresidential
  construction in 1993 to 2001, the World Bank for Venezuela's trade in 1991 to 2011, and Eurostat for
  Lithuania's external assets, liabilities and net position in 1995 and 1996. QuFin had stored them
  as data. They are now dropped at every load (`app/data/placeholder_zeros.py`), and the doctor
  reports any new series that opens with zeros or is mostly zeros. Nine others were looked at and
  kept as published; for seven capital accounts the publisher does not say what 0 means.
- **ECB reserves excluding gold, 2013:** the ECB's table is 18 to 20% below the ECB's own monthly
  template in all of 2013 and equal within 0.4% from January 2014. Kept as published, registered as
  a suspect value.
- **Swiss 3-month bill yield:** 1990 and 1991 joined from the Swiss National Bank's own workbook,
  equal in all 184 shared months.
- **Late-start reasons, Europe, America and other older tables:** 95 more series re-read. Wrong
  reasons were corrected for the US public debt, Japan's investment position and US construction.
- **Added: 10-year government bond yields for 27 EU countries** (Eurostat `irt_lt_mcby_m`, 13 of
  them from January 1990). The ECB produces them; Eurostat's copy starts earlier for seven countries
  and agrees within 0.15 points (mostly 0.01). The 14 late starts were searched at the ECB, in
  the OECD archive and at FRED.
- **Added: employment (32 countries) and household spending (34 countries)**, quarterly, from
  Eurostat's national accounts (`namq_10_pe`, `namq_10_gdp`). Finland, France and Norway's spending
  reach 1990; most others start in 1995, the first year Eurostat asks for. Older copies at the OECD
  cover other measures and are not joined. Eleven quarters that Eurostat marks as breaks are
  registered, with Romania 2002 (change of method) and North Macedonia 2022 (7% fall, cause not
  confirmed).
- **Added: domestic producer prices for 33 countries**, monthly, from Eurostat (`sts_inppd_m`,
  2021 = 100). 13 reach January 1990. Older months come from the same table on 2010 = 100 (seven
  countries) or from the OECD's copy of the same measure (Finland, Hungary, Ireland, Norway,
  Portugal, Slovenia); each join is a registered base-year break. The OECD's copies for Denmark and
  Turkey drift from Eurostat's and are not joined. Ireland's and Luxembourg's monthly swings are
  large, and Eurostat's 2021 base changed their size a lot.
- **Corrected: the euro area's producer prices (`ESTAT_EA_PPI`) are the total, not the domestic
  market.** The figures were always Eurostat's `sts_inpp_m`, home and export sales together; the
  title was wrong. **Owner, 25 Dec 2026:** the domestic series (`ESTAT_PPI_EA21`) now serves
  `industrial_producer_prices`, as for the member countries, and the total stays under its own
  concept, `total_producer_prices`. Both start in 1995: 1995 to 1999 come from Eurostat's older base
  years, which count 20 and 19 members (registered breaks). The OECD's copy (1981) drifts 1.7% in
  60 shared months and is not joined.
- **Trader positioning (CFTC) joined the automatic refresh.** It was loaded by hand only and stood at
  17 Nov 2026; all 15 markets were brought to 21 Dec 2026.
- **Trader positioning reaches back to the start of each report.** Commodities from January 1990
  (natural gas April 1990, Brent October 2011), currencies from 13 June 2006, when the financial
  report's history begins. The CFTC published that report on 3 December 2010, so older weeks count as
  public only from then. Row counts, first dates and sums equal the CFTC's for all 18 contracts. The
  Mexican peso, Brazilian real and South African rand were added. Release days before 2015 follow the
  CFTC's rules of the time and err late.
- **The release calendar rebuild no longer locks the database.** It compared every event with every
  other (about five minutes with the write lock held, so loads in that time failed). It now takes
  seconds and writes once, at the end; the result was compared with the old code's on a copy.
- **ECB data portal:** its robots.txt names and refuses several automated programs. QuFin's own daily
  load uses it. Open, the owner's decision; no other request is made to it until then.
- **Open, owner's decision:** US factory series on the older classification (1958 to 2001) are 2 to
  7% higher than today's. Canada's older tables were joined with gaps of up to 6.3%; one rule should
  apply to both.

## Currency data: yields and exchange rates, 26 Dec 2026

| Assumption or decision | Status | Evidence |
|---|---|---|
| Twelve more exchange rates against the dollar | Decision | The Fed's H.10 release, read through FRED (`app/data/fx_ids.py`). Reference prices, shown and never scored, like the seven majors. The large steps are real events (China 1994, Mexico 1994, Korea 1997), not breaks. Mexico starts on 8 November 1993 and Brazil on 2 January 1995 in the Fed's own history tables |
| Ten-year yields for the UK and Japan from the Bank of England and the Ministry of Finance | Verified | The same files as the two-year yields already served. The Ministry's figures are 0.04 points from the OECD's monthly copy on average, in 455 shared months |
| Swiss two- and ten-year yields from the Swiss National Bank | Verified | Cube `rendeiduebm`, month-end. It equals the closed cube `rendoblim` in all 451 shared months; the Bank's new method from August 2025 is a registered break |
| Swedish two-year yield from the Riksbank | Verified | Daily. The Riksbank names Refinitiv as its source, so the series carries the "License" tag. Empty at the source from 23 January to 18 February 1990 for the ten-year bond too; no reason is stated |
| German two-year yield from the Bundesbank | Verified | Daily from 7 August 1997. The Bundesbank holds month-end figures from 1972: another frequency, not joined |
| Ten-year yields for Norway, South Korea and South Africa from the OECD, through FRED | Decision | As New Zealand's. Korea starts in October 2000: ten-year Treasury bonds were first issued that year (Asian Development Bank, bond market guide for Korea) |
| Mexico's ten-year yield is not loaded | Open | The OECD's copy misses a month in 60 places since 2001. The Bank of Mexico's own series lacks 66 months (read 29 Dec 2026) |
| Norway's central bank data portal is not used | Open, owner's decision | Its robots.txt refuses several automated programs. Read 26 Dec 2026; no other request was made |
| China's real GDP is stored as the published growth rate | Decision | From the OECD, 1993 Q1 on. The OECD's amounts change price basis in 2026 without earlier years being restated: they give 9.5% for the first quarter of 2026 where the statistics office published 5.0%. The rate is never changed again |
| China's factory output and retail sales are read from the statistics office's release pages | Decision | Its database refuses automated requests, the pages answer and there is no robots.txt (26 Dec 2026). Months before late 2023 are the OECD's copy of the same figures, equal in the four months compared |
| China's January and February | Decision | Published together. Output growth is held in February and January is empty; retail sales are split into two equal halves, as the OECD's copy does. The two retail halves are not separate measurements |
| China's retail sales amounts understate 2025 growth | Verified | The office lowered its 2024 base by about 0.9% without publishing months. Its own 2025 growth is about one point higher than the amounts give (November 2025: 1.3% against 0.3%). A break is recorded at January 2025; 2026 agrees |
| China's output growth covers firms above a sales threshold | Verified | The group changed in 2007 and 2011 (yearbook 2012); both breaks are recorded. Other countries' indexes cover all industry |
| China's and Hong Kong's reserves except gold are the IMF's reserve template less its gold | Verified | The IMF's usual table stopped in June 2026 for China and February 2024 for Hong Kong; the template runs to October. Over the shared months they agree within 0.05% and 0.3% (one month 1.0%), so the older table fills the months before the template begins |
| Switzerland's producer prices come from the IMF's copy | Decision | From 1963, about a month behind the Federal Statistical Office, whose price tables were not found in its data service (26 Dec 2026). Close proxy: the index covers all producer prices, the US series final demand |
| The United Kingdom has no 3-month government yield in QuFin | Open | The Bank of England's curve gives a 3-month point on 1 of 13 days in December 2026, so it cannot serve a daily series |
| Mexico, Norway and South Africa: goods and services balances come from the IMF | Decision | On 26 Dec 2026 the IMF held a later quarter than the OECD for all three, and its quarters reach back to 1979, 1975 and 1960 against 2006, 2005 and 1960. Norway is empty at the IMF from 1992 Q1 to 1993 Q4, with no reason stated |
| Korea's money supply is M2 on the definition of late 2025 | Verified | From November 2003. The Bank of Korea left fund shares out of M2. Older copies are about 9% and 43% higher over the shared months, so they are not joined |
| South Africa's industrial production is manufacturing only | Decision | The OECD holds no total for industry; labelled a close proxy |
| South Africa's employment before 2008 is not comparable with later quarters | Verified | Two quarters a year to 2007, then every quarter, with a rise of 21.7% where they meet. A break is recorded at 2008 Q1 |
| Switzerland's survey unemployment rate starts in 2010 | Verified | The labour force survey was held in the second quarter only from 1991 to 2009 (Federal Statistical Office). Those single quarters are left out |
| Money supply steps in Denmark (2003, 2004, 2010, 2011), Mexico (December 2000) and Sweden (December 1990, January 1999) | Unverified cause | The steps are in the OECD's figures, most of them in its older copy too. No document stating the causes was found; breaks are recorded and the figures are kept as published |
| Mexico's retail sales for October 1992 | Suspect, kept | 30% above the months on either side in both copies of the OECD's figures; recorded as a suspect value |
| World oil supply, demand, OECD stocks, OPEC output and spare capacity come from the EIA's Short-Term Energy Outlook | Decision | Its file runs to the end of the next year. A month is stored only after an outlook published once the month has ended, so no forecast is stored. The latest months are the EIA's estimates and are revised |
| Outlook release days follow a rule | Verified for 2027 | First Tuesday after the first Thursday, Wednesday after a Monday holiday: equal to all twelve dates the EIA lists for 2027. The hour was not read and is left empty |
| Gas storage release days | Verified for 2025 to 2027 | The EIA's schedule page. Other years move a holiday Thursday to the next working day |
| World oil demand before 1993 | Unverified | The usual fall from December to January is smaller in 1991 and 1992 than in most later years. No note about it was found |
| Metal, crop, gas and coal prices are the World Bank's monthly averages | Decision | One file with history to 1960. Copper, nickel, maize and coffee equal the IMF's copies on FRED (median difference 0.1% or less since 2010). Wheat (19%) and soybeans (13%) do not: the two publishers do not follow the same price, so they are not interchangeable |
| Iron ore starts in 2006 | Verified | Before that the file holds yearly contract prices in US cents per 1% of iron. The column's unit label was never changed; the publisher's description says recent prices are in dollars per dry ton |
| Changes of grade, place or source in a price | Verified | Taken from the publisher's description sheet and recorded as breaks for thirteen prices |
| Urea and DAP fertiliser are not loaded | Open | In the same file both fall sharply in February 2011 and jump back in June 2011 (DAP 547, 414, then 576 dollars a tonne) while a third fertiliser, TSP, does not. No note explains it. Urea also swings by 80% in 1995 and 1996. Another source is needed |
| Rubber means the RSS3 grade | Verified | The World Bank moved its own index to another grade (TSR20) in 2018, but that price begins in 1999. RSS3 begins before 1990 and agrees with the IMF's price: median difference 0.1% to 1.0% in every period, 419 months compared |
| Defect, 26 Dec 2026 (rule 44): four series were published and could not be used | Verified | `OECD_BCI_BALANCE_CAN`, `OECD_BCI_BALANCE_NOR`, `OECD_BCI_BALANCE_IND` and `OECD_CCI_BALANCE_BRA` went live although QuFin did not recognise their unit ("Percentage balance of opinions"). Cause: `publish` did not check the unit, and the release check that does was postponed for the batch. Closed by: the unit is recognised, `publish` refuses a series whose unit is not the declared one, and both are tested |
| A balance of opinions counts as an index | Convention | A survey's share of positive minus negative answers is a pure number, as the Eurostat confidence series already declare |
| World Bank price release day | Design choice | The page gives only the next date (5 January 2027). The third working day of the month is used, which is a day late rather than early |
| Energy and commodity prices are filed under the United States | Design choice | Like the oil prices held before. They are world markets, so no country is shown as missing them |

## Analyst pack and first audit by a worker, 26 Dec 2026

| Assumption | State | Evidence |
|---|---|---|
| A note about missing periods is not a reason for a late start | Convention | 27 late series carried only a note such as "Only year ends to 1999"; the coverage pack no longer counts it as a start reason (rule 40) |
| 96 late starts have an audit finding but no declaration | Open | Listed as `NOT DECLARED` by `analyst-pack --coverage`; the start was looked at on 25 Dec 2026 and rule 41 still wants what the source offers |
| `WB_TRD_KHM` starts in 1993 but its declaration says 1960 | Open | The start-date audit says the World Bank has 1960 to 1970 and then nothing until 1993: load the early years or correct the record |
| Two recorded notes do not explain the gap beside them | Open | `STATCAN_JOB_VACANCIES` (Apr to Sep 2020) and `SNB_BILL_3M` (1992 to 1993): the notes are about the start or the join (rule 40) |

## Withdrawn values, 26 Dec 2026

| Assumption | State | Evidence |
|---|---|---|
| FRED blanked old daily energy prices by mistake; QuFin keeps FRED's own last value | Verified | On 16 Sep 2026 FRED blanked 1,768 days of `DHHNGSP`, 686 of `DCOILWTICO` and 882 of `DCOILBRENTEU`. The EIA's API still gave all 3,336 with the same value on 26 Dec 2026. No value is taken from a second source (rules 16, 40); if FRED shows a value again, that one is used. Kept in `app/data/withdrawn_values.py`, applied at every load |
| `DEXSFUS` and `DTWEXBGS` rightly lost days | Verified | Of 337 and 130 blanked days, all but 5 and 24 are days without a Federal Reserve pound rate either: US bank holidays. The rest are single days, not explained one by one |
| `PCEC96` holds values from 2007, `NEWORDER` from Feb 1992, `ISRATIO` from 1992, `CLVMNACSCAB1GQIT` from 1996 | Verified | FRED lists older months without a value, and QuFin had counted them as history. The start is now the first value. Why FRED shows no older real spending or Italian GDP is open (rule 40) |
| Three Brent prices differ between FRED and the EIA | Open | 28 and 29 Dec 2016 and 16 Apr 2018: 54.95, 54.97 and 72.05 at FRED; 53.93, 54.95 and 73.18 at the EIA. QuFin shows FRED's, the source it reads |
| The EIA also has a few days FRED never had, and the reverse | Open | 9, 14 and 10 days at the EIA only; 2, 8 and 9 at FRED only. Not filled |
| 12 daily FRED series start on their first trading day, not 1 Jan 1990 | Verified | FRED lists the holiday without a value; the declarations now give the first value |

## Pair and commodity packs, 26 Dec 2026

| Assumption | State | Evidence |
|---|---|---|
| A currency is judged by one economy: the euro by the euro area, the dollar by the United States | Convention | `HOME` in `app/jobs/gap_workbook.py`, as in the gap workbook |
| US 10-year and 3-month yields in a rate gap are worked out | Convention | `DFII10` plus `T10YIE`, less `T10Y3M` for 3 months, on days all have; not stored twice (rule 16) |
| Daily yields meet a monthly one as that month's average, or its last value where the monthly series is a month-end figure | Convention | Read from the title of the series; tests in `tests/test_market_pack.py` (rule 23) |
| `HKMA_HIBOR_3M` stands for the 3-month yield | Close proxy | It is an interbank rate and the US side is a Treasury bill; it had no note and now has one (rule 39) |
| Stocks are compared with the mean of the nearest week in each of the last five years | Convention | Five values are needed, within four days of the date; otherwise it is left out |
| The indicators watched beside each commodity are a choice, not a finding | Convention | `app/data/market_views.py`; no test of cause has been made |

## Fundamental and scorecard packs, 26 Dec 2026

| Assumption | State | Evidence |
|---|---|---|
| The replay store gives the same scores as the database | Verified | 30 readings from 2012 to 2026, seen and complete, every indicator identical; held by `tests/test_quant_pack.py` |
| The scorecard is tested against the broad dollar index only, overall score, 1 and 3 months | Convention | Fixed before the result was read. Two tests in all; a new one is added here first. Results are private (rule 20) |
| Results that share months count once | Convention | A 3-month test has a third as many separate results; the margin uses that number |
| Past scores use today's recipe | Open | It was written knowing those years, so they are not a record of forecasts. Only live snapshots are (`score_snapshots`) |
| Economies are placed only with the same publisher, unit, frequency, adjustment and period | Convention | At least eight; the euro area is left out (rule 23) |
| Reserves in months of imports need reserves and quarterly imports in dollars | Convention | Held for 14 economies; reserves can exclude gold |

## Public finances from Eurostat, 26 Dec 2026

| Assumption | State | Evidence |
|---|---|---|
| Amounts are unadjusted; the balance as a share of GDP is seasonally adjusted | Convention | Every economy has unadjusted amounts. Single quarters compare only when adjusted; Norway and Switzerland publish no adjusted figure and say so in their record |
| Late starts are the producer's | Verified, reason partly open | The EU programme asks for quarterly sector accounts from 1999 Q1 and debt from 2000 Q1 (Regulation 549/2013, Annex B, list of tables, copy at the Austrian Parliament). For Austria (2001), Germany, Estonia, Ireland, Iceland, Norway and the euro area (2002) Eurostat says only that the length varies by country |
| Denmark's balance is empty from 2024 Q1 to 2025 Q4 | Verified | Eurostat's metadata: no update was sent to match the corrected annual surplus, so it withholds the figures. The IMF still shows quarters for those years; they are not used |
| Norway's debt from 1995 Q4 to 1999 Q4 comes from Statistics Norway | Verified | Table 11559 equals Eurostat's figures from 2000 to 2011 and is within 0.22% after |
| A quarter is dated on the last weekday of the fourth month after it | Convention | Eurostat publishes about 113 days after the quarter; the rule errs late (rule 9) |
| Romania's balance in 1995 Q2 and Q3 is doubtful | Open | -29% and +21% of GDP, nearly cancelling. Registered as a suspect value, kept as published |
| Very large single quarters are real events | Open | Iceland 2008 Q4 and 2016 Q1, Ireland 2010 Q1, Greece 2013 Q2 (bank rescue, stated by Eurostat), Cyprus 2018 Q3 (bank restructuring, stated by Eurostat). For Iceland and Ireland no cause is stated in the metadata |

## Public finances from the IMF outlook, 27 Dec 2026

| Assumption | State | Evidence |
|---|---|---|
| The IMF's mark `LATEST_ACTUAL_ANNUAL_DATA` separates actual years from forecasts | Verified | Editions of October 2025, April 2026 and October 2026 compared: the marks move on with each edition. The notes of the UAE and Qatar name an older period in the same words in all three, so they are taken as old text |
| FY2024/25 is filed under 2024, for Egypt under 2025 | Verified | The IMF's country notes. South Africa's has no direct statement for the mark; the earlier year is used |
| Year Y is dated the end of October of Y+1; later for nine economies | Convention | The same three editions; the rule errs late (rule 9) |
| Older debt years are joined when the first five shared years agree within 0.2 points of GDP | Convention | Global Debt Database against the outlook, 27 Dec 2026. Chile misses it and is not joined |
| Iran's debt rises from 11 to 46% of GDP in 2015 and 2016 because arrears were counted | Verified in part | The IMF's visit statement of October 2016 speaks of 40% once arrears are recognised. Read as a search extract: the IMF's site refuses QuFin |
| Other large jumps are real events | Open | Currency falls (Argentina, Russia, Ukraine, Ghana, Nigeria 1999), debt relief (Congo, Cameroon, Serbia), wars (Kuwait, Ukraine), 2009 and 2020. Judged from exchange rates and the IMF's older debt table, not from a document for each |
| Eight series with an unexplained jump are not loaded | Open | `HELD_BACK` in `imf_outlook_ids.py` |

## Business confidence and leading indicators, 27 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| The OECD's US business confidence is the ISM manufacturing survey | Verified | The OECD's US balance turned back into a PMI (half the balance plus 50) gives 29.4 for May 1980 and 41.5 for April 2020, ISM's published figures. So the series is tagged License |
| Canada is not missing | Verified | `OECD_BCI_BALANCE_CAN` is held from 1998 Q3. The OECD has no monthly version |
| US consumer confidence from the OECD is not loaded | Decision | It is built from the Michigan survey, already stored (rule 16) |
| Russia's two OECD surveys are not loaded | Verified | Business confidence stopped in January 2022 and consumer confidence in May 2023 |
| Hong Kong's 2009 to 2011 quarters come from twelve press releases | Verified | Better minus worse, all surveyed sectors. The releases equal the table in the five shared quarters compared (2012 Q1 to 2013 Q1), and the table's balance is better minus worse in all 60 quarters |
| Hong Kong cannot start earlier | Verified in part | The releases read for 2007 Q4 to 2008 Q4 give words, not percentages. The full survey reports were not read |
| Ukraine's index starts in 2008 Q2 because one of its five questions does | Verified | Recomputed from the five questions, equal in all 74 quarters |
| Hong Kong and Ukraine are close matches, not the same measure | Decision | Both cover all sectors and look ahead; the shared series is manufacturing (rule 18) |

Looked for and not loaded, 27 Dec 2026:

| Economy | What exists | Why not |
|---|---|---|
| Malaysia | Confidence indicator, quarterly (Department of Statistics) | Published in PDF statements only; the latest shows two years, no table file found |
| Russia | Business climate indicator, monthly (Bank of Russia) | No data file found on its page |
| Saudi Arabia | Business confidence index, monthly (GASTAT) | The site refused QuFin's client |
| Argentina | Business tendency survey, monthly (INDEC) | The site did not answer |
| Nigeria | Business expectations survey (Central Bank) | PDF reports only |
| Iceland, Armenia, Uzbekistan | Quarterly surveys | PDF reports, or the site did not answer |
| Azerbaijan, Moldova, Ghana, Kenya, Egypt | Nothing found | Web search only |
| Belarus | Survey stopped in 2014 | Discontinued |

## Canada's four open indicators, 27 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Factory prices count as PPI where a country has no wider index | Decision | The owner's, 27 Dec 2026: 37 economies, shown blue as a close match (`STANDS_IN` in `app/data/match_quality.py`). The series keeps its own name, is stored once and is never ranked beside a wider index. The US, Australia, New Zealand and Switzerland keep their own. 37 gaps closed via close match, no new data loaded |
| Canada's factory prices are not missing | Verified | `STATCAN_IPPI` (table 18-10-0265-01) is held from 1990, under industrial producer prices, the measure the US holds as `PPIIDC`. The row "producer prices" is US final demand, which Canada does not publish |
| Canada has a financial stress index | Verified | The Bank of Canada's own (`FVI_FSI_CAN`), monthly from January 1981, no month missing |
| The stress index's publication day is not stated | Convention | November 2026 was there on 26 December. Dated the 10th of the second month after (rule 9) |
| New homes sold and finished are a close match for US new home sales | Decision | Both count newly built homes sold. Canada counts them when finished, detached and semi-detached, in metropolitan areas; the US counts signed contracts |
| Canada has no commercial property price index | Verified | Statistics Canada publishes building costs (18-10-0289-01, which replaced 18-10-0276-01 in 2024) and commercial rents (18-10-0260-01), not sale prices. The BIS has none for Canada. Marked as not published, no longer a gap; building costs stay held as a weak stand-in |
| Canada's real income without transfers stays a gap | Decision | Not US-only: Statistics Canada publishes "Primary household income" (36-10-0112-01, quarterly from 1961), which is income before transfers. It is not adjusted for inflation, so it would be a stand-in, not a match. Not loaded, for that reason (owner, 27 Dec 2026) |

## Canada's own indicators, 28 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Canada's own measures are loaded even where the US has no match | Decision | The owner's, 28 Dec 2026. Monthly GDP, population 15 and over, participation rate, hours worked, primary household income and insurance claims, each under a Canadian indicator and judged on Canada's own history (rule 39) |
| Primary household income is loaded | Decision | Reopens the owner's decision of 27 Dec 2026. Being nominal is no reason to leave a series out (rule 10). It is a weak stand-in: real income excluding transfers stays a gap and names it |
| Primary income says something disposable income does not | Verified | After inflation (`IMF_CPI_CAN`), the two moved in opposite directions in 29 of 147 quarters, 1990 to 2026 Q3, revised data. In 2020 Q2 primary fell 5.5% and disposable rose 13.9% on the year |
| Employment insurance claims are loaded with an unexplained jump | Decision | The owner's exception of 28 Dec 2026 to step 2 of `docs/procedures/load-series.md` (an unexplained jump is not loaded). Vector 1992295, table 14-10-0005-01: down 23% in December 2006, up 38% in January 2007, in Ontario and Quebec too, no reason found at the source. The jump is a registered break and a warning beside the series. The gap of March to September 2020 (programme suspended, table note 5) and July 2016 (about 87,000 automatic renewals, The Daily, 22 Sep 2016) are explained |
| Monthly GDP before 1997 is not joined | Open | Table 36-10-0390-01 runs from 1981 to July 2007 in 1997 dollars; yearly changes differ by 0.30 points on average, 0.92 at most, over 115 months. Joining needs rescaling |
| Population and claims lead; participation, hours and primary income move with the economy | Unverified | Expected from how they work; not tested on figures as first published |
| Release days are dated late | Convention | Claims: the 28th of the second month after; October came out on 16 December. The rest are the same releases as series already held: GDP by industry, Labour Force Survey, national accounts. On 28 Dec 2026 the last came out on 23 Dec, 4 Dec and 30 Nov (rule 9) |
| "Thousands of hours" is a unit of hours | Convention | Read as "other", like the US workweek (`app/domain/units.py`) |

## Euro area gaps filled, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Eight euro area series are loaded | Decision | The owner's, 29 Dec 2026, after all 19 gaps were read at Eurostat and the ECB. All stored values equalled the source on loading |
| Each is a close match, not the same measure | Judgement | The difference is stated beside each series (`match_quality.py`): for example a vacancy rate for openings, and turnover indexes for sales in money |
| Loans and consumer credit are the seasonally adjusted stocks from 2003 | Decision | Rule 29 prefers the adjusted series; unadjusted stocks from September 1997 are not joined |
| Large moves in those stocks are not all lending | Verified | ECB BSI stock change against the transactions series, read 29 Dec 2026; eight months registered as breaks |
| The December 2005 jump in permits is Greece | Verified | Greek index 825 to 2757 to 408. That new VAT caused it is an inference from timing |
| Permits and wholesale turnover are dated later than other short-term series | Convention | On 23 Dec 2026 permits ended in August and wholesale in September (rule 9) |
| The euro area current account is not stored | Verified | It equals goods, services, primary and secondary income balances within 0.0001 million euro over 166 months (rule 16). How to show it is open |
| Five euro area gaps have only a stand-in; four had no current series | Open | Stand-ins: household income, company operating surplus, long-term unemployment rate, motor trade turnover, sentiment indicator. Not found: factory orders, housing starts, new home sales, commercial property prices (ECB series ends 2018 Q2) |

## WTO trade volumes and average tariffs, 29 Dec 2026

Since 29 Dec 2026, 40 WTO volume series and 43 tariffs are served; see "Trade volumes, labour cost and Mexico's prices" below.

| Assumption or decision | Status | Evidence and what is open |
|---|---|---|
| WTO volumes are taken for 30 economies outside the EU | Decided under rule 38 | The WTO offers 67 of the 87 economies. Eurostat publishes a monthly, seasonally adjusted volume index for the 27 EU members (`ext_st_27_2020msbec`) and the euro area (`ext_st_easitc`), read 29 Dec 2026, so it is their source. Those Eurostat series are not loaded yet |
| Ten more are left out: Albania, Armenia, Bahrain, Egypt, Iran, Iceland, Kenya, Kuwait, Nigeria, Venezuela | Open | Each moved by 25% or more in at least one quarter outside 2020 and no reason was found (Kuwait's exports: -81% in 2026 Q2, then +316%) |
| Moves of 25% or more that were kept | Judged | Japan's exports, 2009 Q1 (-28%), taken as the global financial crisis; Ukraine, 2008 Q4 and 2022 Q1 to Q3, taken as that crisis and the invasion. Neither was looked up at the producer |
| 12 of the 30 are CLOSE_PROXY | Read at the source | The WTO flags every quarter of Belarus, Colombia, India, Indonesia, Moldova, New Zealand, North Macedonia, Russia, Saudi Arabia, Serbia, South Africa and Ukraine as "Estimate". It flags no quarter of the other 18 |
| Tariffs are taken for 42 economies and the EU | Decided under rules 1 and 16 | The EU's one tariff is stored once, for the euro area. Economies whose latest year is before 2025 are left out |
| Zero tariffs of Hong Kong and Singapore are kept as real | Confirmed 29 Dec 2026 | Hong Kong: the WTO's profile (https://ttd.wto.org/en/profiles/hong-kong-china) gives 0.0 and 100% of lines duty-free in 2025. Singapore: APEC's 2018 progress report says imports are tariff-free except six lines, beer (two) and samsu (four); its 0.1 to 0.2 in 2012 to 2015 is as the WTO publishes it, and why it rose then was not looked up. Both are in `ZEROS_KEPT` |
| Colombia, India and Turkiye tariffs are left out | Open | Changes of three points or more in a year: Colombia 2011 and 2014, India 2018 and 2021, Turkiye 2022 (10.7 to 16.8). One search each for India and Turkiye did not confirm a reason; Colombia was not searched |
| The largest move of 20 volume series was looked up | Checked 29 Dec 2026 | The series that no other source would replace. 15 have a cause a source names. Three are inferences: Australia's imports 2017 Q3 (a gas platform), Belarus's 2022 Q3 and Chile's 2009 Q4 (recoveries). One is a break: Indonesia's imports, January 2008. Every move that the World Bank or the IMF covers appears there too, though they may share sources with the WTO. Each cause is in `docs/intake-records.csv`. Only the largest move of each series was looked up |
| Chile's exports, 2012 Q4 (+7%) | Open, served with a disclaimer | The jump is in the WTO's own figures, not made by QuFin. The World Bank and the IMF show +12%; the national accounts show exports up 4.7% after a fall of 4.3% (https://tradingeconomics.com/articles/03182013114325.htm). The owner decided on 29 Dec 2026 to load it with a disclaimer |
| Release dates are the last day of the stated update month | Derived (rule 9) | The API lists April, June, September and December for volumes and July for tariffs. The WTO's statistics page shows October 2026 and January 2027 for its volume leaflet, which does not agree; to be checked at the next update |
| Other sources for the 30 economies: eight staged, others open | Open (rules 34 and 38) | See the next table. No volume pair may be served from the WTO until the candidates below are staged or found ineligible |

### Other sources for WTO trade volumes, read 29 Dec 2026

The gap is the average difference in yearly growth from the WTO, 2006 to 2026, in points.

| Economies | Other source, latest period | Against the WTO | Position under rule 38 |
|---|---|---|---|
| Japan | Bank of Japan real exports and imports, monthly, to Nov 2026 | Same figures (gap 0.0) | The producer should serve. The Bank's site notice bars commercial use without permission (licence register), so License |
| Norway | Statistics Norway table 08241, adjusted, quarterly, to 2026 Q3 (15 Oct 2026) | Same figures (gap 0.0) | The producer should serve. CC BY 4.0. Eurostat has no volume index for it |
| United Kingdom | ONS BQKQ and BQKO, monthly, to Oct 2026 | Imports the same (0.0); exports 2.2 | The producer should serve |
| Hong Kong | C&SD tables 410-51001 and 410-51002, monthly, not adjusted, to Oct 2026 | 0.6 and 0.7 | The producer should serve |
| Malaysia | DOSM `tradeidx`, monthly, from 2015, adjustment not stated, to Nov 2026 | 0.9 and 1.2 | The producer should serve. It starts ten years later than the WTO (rule 33) |
| Singapore | SingStat M451482, monthly, adjusted, at 2023 prices, to Nov 2026 | 0.3 and 0.8 | The producer should serve |
| Brazil | Funcex through Ipeadata, monthly, to Sep 2026 | 1.5 and 1.2 | Not eligible yet (rule 7): its site reserves all rights and states no terms of reuse. The trade ministry has an index of its own, but its page has an invalid certificate, which was not bypassed |
| Korea | Bank of Korea ECOS tables 403Y002 and 403Y004, monthly, from 1988 to Nov 2026, not adjusted | 2026 only: 3.5 and 4.2 | The producer should serve. Read with the Bank's public sample key (ten rows a request); a load needs a free key of QuFin's own, and its terms were not found |
| Turkiye | TurkStat quantity indices, monthly, Oct 2026 according to the press | Not compared | Open: its data service answers 401 without an account |
| United States | Census Bureau real exports and imports, chained 2017 dollars, monthly, adjusted, from 1994 to Oct 2026 (realexp.xlsx, realimp.xlsx) | 0.6 and 0.8 | The producer should serve. It starts in 1994, as the file does; earlier months were not searched for (rule 33) |
| New Zealand | Stats NZ overseas trade indexes, quarterly, adjusted, from 1990 to 2026 Q3 | Exports 5.5, imports 3.2 | The producer should serve. Its exports follow the national accounts (correlation 0.93, gap 1.4); the WTO's estimate does not (0.49, 5.4). The release is marked provisional; the connector reads it until the final file is out |
| Argentina | INDEC, quarterly, to 2026 Q2 | Exports 2.1, imports 3.8 | The WTO is one quarter fresher |
| The other 18 | None that a program can read was found. Canada, Australia and Chile refused (403); Belarus, Ukraine and North Macedonia did not answer | - | The WTO, provisional |

- **IMF** (ITG, quarterly, not adjusted, 2010=100): 26 economies to 2026 Q2, one quarter behind. It disagrees with the WTO on Korea (10.9 points on exports), Brazil's exports (10.8) and Russia (10.1); the World Bank agrees with the WTO on Korea (0.9) and Brazil (1.4).
- **World Bank** (Global Economic Monitor, monthly, adjusted): the latest period is between March and July 2026 where it is current, and several economies stopped between 2015 and 2024.
- **OECD** (quarterly national accounts, goods, to 2026 Q3): a national accounts measure, so a different concept.
- **A fault found and fixed:** the OECD repeats a series key within one reply when several series are asked for, and `SdmxClient` kept only the last piece. It now joins them, and stops if a period has two values. The 344 OECD series stored had no holes.
- **Staged on 29 Dec 2026:** 16 series (`TRADE_VOLUME_CANDIDATES`) for Japan, Norway, the United Kingdom, Hong Kong, Malaysia, Singapore, the United States and New Zealand. Each period is dated by the day it was first read, because no release dates are derived yet (rule 9). The Norwegian pair is timed although Norway is one of Eurostat's economies, because Eurostat publishes no volume index for it.

## Euro area stand-ins and the other gaps, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Each of the eleven remaining gaps was put to the owner | Decision | 29 Dec 2026: show the current account as calculated; load commercial property and four stand-ins; search car registrations, factory orders and new home sales; leave income excluding transfers and housing starts |
| The current account counts as held | Verified | Goods, services, primary and secondary income balances add to the ECB's figure (rule 16) |
| Economic sentiment, disposable income, operating surplus and long-term unemployment fill no gap | Decision | Weak proxies in `match_quality.py`; each gap stays a gap and names its proxy |
| A commercial property quarter is dated a year after it ends | Assumption | On 29 Dec 2026 the ECB series ended in 2025 Q4; its release calendar was not read (rule 9) |
| Wage costs are industry, construction and market services from 2002 | Decision | The owner's; the series with public services starts in 2010 and was replaced. A view dated before 29 Dec 2026 still shows the earlier composition from 2010, beside the new one for 2002 to 2009 |
| Some countries publish new dwelling sales | Verified | Eurostat `prc_hpi_hsnq` and national sources, read 29 Dec 2026; no euro area total. Nothing loaded |
| Car registration figures are not cleared for use | Open | The ECB's terms exclude third-party data without the originator's permission, and ACEA's release asks for written consent |

## Leading indicators loaded outside the United States, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Ten leading series are loaded | Decision | The owner's, 29 Dec 2026: building permits for Norway, Sweden and Denmark; job vacancies for those three, the United Kingdom and Hong Kong; Hong Kong's 2-year yield; Brazil's household debt service. All stored periods agreed with the source on loading |
| Mexico's 10-year yield from the OECD is not loaded | Verified | 66 months from July 2001 are not served |
| Brazil's 10-year yield from the OECD is not loaded | Judgement | Values near 9 per cent and repeated month to month do not look like Brazil's government bond yield; its definition was not read |
| Large jumps in Nordic permits are project lumpiness or policy deadlines | Assumption | They reverse or follow the cycle; the Swedish one of December 2006 is read as the end of a subsidy, an inference |
| Sources QuFin does not yet connect to are left for later | Open | Statistics Norway needs onboarding and their terms read |
| The Bank of England's robots rules list the database page the money supply connector calls | Open | Read 29 Dec 2026; not changed |

## Gaps of the twenty currencies, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Seventy-five series are loaded for fifteen economies | Decision | The owner's, 29 Dec 2026: load what is clean without asking, and list the rest for a decision. Every id is in `docs/intake-records.csv` under this date |
| Nineteen balances are calculated, not stored | Verified | Current accounts of GB, JP, NO, SE, DK, CN, BR and ZA and trade balances of CH, SE, DK and BR against the total the same publisher prints: within 0.5 million, but for Japan's 1996 Q1 (323 million US dollars). Seven goods balances are exports less imports |
| A 3-month interbank rate stands for the 3-month yield in six economies | Decision | Same treatment as Australia, New Zealand and India; shown as a close match |
| China's 3-month rate was left out for a missing month | Superseded | Loaded later the same day; see the next section |
| Government credit of seven economies is at nominal value | Verified | The BIS gives no market value for them; shown as a close match (`BIS_TCGOVN_*`) |
| Hong Kong's money supply jumps at month ends | Assumption | January 2021 rose 17%; HKMA releases name share-offering loans as a cause of such moves in other months |
| Hong Kong's producer prices rose 11% in 2026 Q1 | Verified | The Census and Statistics Department's release of 12 Jun 2026 gives +17.7% on the year |
| Norway's government debt securities rose by half in 2008 and 2009 | Assumption | Read as the bills issued to banks against covered bonds; no source was read |
| Bank of Japan prices were left out for its terms | Superseded | Rule 7 loads and tags such a series while QuFin is non-commercial; producer prices were loaded later, see the last section |
| Car registrations and vehicles sold stand for car dealers' sales in Sweden and Brazil | Decision | Same treatment as New Zealand; shown as a close match. Brazil's figures come from the dealers' federation (Fenabrave) and are in the central bank's open data catalogue |
| Sweden's loans in kronor replace the euro copies at the ECB | Verified | The ECB's figures move with the krona's rate; Statistics Sweden's do not |
| Disposable income, operating surplus and wage bills are stand-ins in every economy | Decision | Same treatment as the euro area, the owner's of 29 Dec 2026; loaded later the same day; see the next section |
| Large single-month moves in these series are not explained | Open | Each series' three largest are written in `docs/intake-records.csv`; no cause was read |
| SingStat refused some requests | Settled | It answered 403 to table searches on 29 Dec 2026, made outside the connector. The owner agreed to resume; the connector read both trade volumes the same day without a refusal |
| South Africa's 3-month rate for February 2022 looks wrong at the OECD | Open | 2.98 between 3.87 and 4.22, with the policy rate at 4.0 (BIS); kept as published |
| Korea's unit labour costs were left out for two falls | Superseded: loaded later the same day with the falls in the note | The OECD's series falls 11.6% in 2000 Q1 and 6.8% in 2008 Q1 and stays lower; no reason was found |

## Close matches and stand-ins loaded with a warning, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Sixty-eight series are loaded for thirteen economies with their flaws named | Decision | The owner's, 29 Dec 2026, on the rows marked close match or stand-in in the decision workbook. Unexplained jumps are named in the match note and in `docs/intake-records.csv`; `docs/procedures/load-series.md` would otherwise have left them out |
| Thirty-four fill a gap and thirty-four are stand-ins | Judgement | `match_quality.py` and `stand_ins.py`. A stand-in sits under an indicator of its own country and the shared gap stays open (rules 37 and 39) |
| Eight rows marked stand-in were loaded as close matches | Judgement | The same measure is already a close match in other economies: retail sales value of GB, SE and MY, car registrations of CH, the GB stress index, and Malaysia's motor trade, wholesale and retail tables, which are published apart |
| Four series are calculated from two published ones | Derived | Swedish starts add two building types; Hong Kong company loans leave out loans to people; the long-term shares of MY and NZ divide two counts. A period missing from either part is not stored |
| Brazil's service prices are an index built from monthly changes | Derived | Series 10844, 100 at the end of 1990. The level means nothing alone; its changes are the publisher's. Prices rose by over 40% a month in early 1994 |
| China's 3-month rate lacks January 2006 | Verified | The OECD serves no value. `KNOWN_MISSING` in `ingest_oecd.py` accepts that month only |
| Mexico's capital account is 0 in every quarter served before 2002 | Open | Kept as published, as for eight other economies; the IMF gives no reason. 1994 and 1995 are not served |
| Singapore's nine rows are not loaded | Open | SingStat was cleared by the owner on 29 Dec 2026 and answers again; data.gov.sg answered 429 and was not asked again. The nine were not tried since |
| The current account as % of GDP of HK, SG and KR is not loaded | Verified | No ratio is published for HK and SG, and GDP in current prices is not stored. The OECD's figure for Korea has no value from 2025 Q1 to 2026 Q2 and then 24.2% |
| The Reserve Bank of New Zealand's terms allow programs up to 120 requests an hour with a named User-Agent | Open | Search extracts of its terms page, 29 Dec 2026; the page itself was not opened, and its robots.txt says otherwise |

## Japan's producer prices, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Japan's producer prices come from the Bank of Japan, tagged License | Decision | The owner's, 29 Dec 2026, under rule 7. The Bank was asked on 16 Dec 2026 about money statistics only, not prices |
| The index without consumption tax is used, not the headline | Judgement | The headline steps up when the tax rises (April 1997: +1.93% against 0.00%; April 2014: +2.91% against +0.19%), which is not a change in producers' prices. Both are published on the same day |
| It is a close match for industrial producer prices and fills the wider producer price row too | Judgement | Factory goods are 892.3 of 1,000 weights; farm goods, minerals, power and scrap are the rest. Stored once (rule 16), counted twice in the matrix through `STANDS_IN` |
| A month is dated the 16th of the next, or the next weekday | Derived | November came out on 10 Dec 2026 and December is due on 14 Jan 2027 on the Bank's calendar; errs late (rule 9). Japanese holidays are not tracked |

## Mexico from the Bank of Mexico, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Eight series are loaded, three of them with a warning | Decision | The owner's, 29 Dec 2026. The three are factory unit labour cost, factory pay and public debt interest |
| Core CPI is a close match, not a direct one | Judgement | Mexico's core index keeps processed food, drink and tobacco (table CP154) |
| Factory pay and unit labour cost sit under the shared indicators | Judgement | Same idea, narrower scope. Pay jumps about 30% each December and May, so only the change from a year before is meaningful |
| Public debt interest is worked out month by month | Derived | The bank publishes a running total for the year (`SG5`); each month is the total less the month before. February 2009 comes out at -313 million, as published |
| Public debt interest is the whole financial cost | Judgement | Interest on domestic debt alone (`SG268`) leaves out foreign debt. The total includes support for debtors: 3% in 2026, 25% in 2002 |
| Release dates are set late by group | Derived | Prices the 12th of the next month; loans and public finances the 10th of the second month; factory figures the 1st of the third month; the yield the next weekday (rule 9) |
| Producer prices and vehicle sales are not loaded | Open | Every producer price table read stops in June 2011, vehicle sales in December 2011. INEGI took price indexes over on 15 July 2011. Its key came the same day: see the section below |
| Mexican pay before 2007 comes from the OECD, as a row of its own | Decision | The owner's, 29 Dec 2026: keep the bank's series and add the OECD's for the years it lacks. `OECD_HOURLY_PAY_MEX` is pay per hour, the bank's is pay per person, so they are not joined (rules 16, 33 and 40). It is loaded in full from 1990, since a series must be current |
| The OECD pay index steps up 9.5% in July 2021 | Unverified cause | Growth from a year before averages 13.3% in 2021 and 16.5% in 2022, against 8.1% and 10.8% in the bank's series; the two agree within 0.2 points on average since 2023. A 2021 change in outsourcing law is possible, not confirmed |
| OECD hourly earnings are dated the 15th of the third month after | Derived | First dates in FRED's dated copy, January to September 2025 and July to September 2026. October 2025 to June 2026 came months later |

## Trade volumes, labour cost and Mexico's prices, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Goods trade volumes come from the producer in eight economies and from the WTO in 20 | Decision under rule 38 | Producer: Japan, Norway, the United Kingdom, Hong Kong, Malaysia, the United States, New Zealand, Singapore. Korea is from the WTO by the owner's decision: the Bank of Korea gives a key only to holders of a Korean phone, card or certificate. Brazil and Turkiye wait for terms and an account |
| Malaysia's trade volumes are the department's seasonally adjusted ones | Verified, served with a disclaimer | Its file `tradeidx_sa.csv` ends in December 2025; the Excel file of the November 2026 release holds the months since. In 26 shared months they differ by 2.2% at most, by revision |
| Malaysia's adjusted import figures printed for January to August 2026 were wrong | Verified | The releases gave 168.8 for January after 236.9 for December; the unadjusted index fell 3.7%. The file of the November release gives 229.2. Only the newest release is read |
| Malaysia's volumes of 2005 to 2014 are the WTO's quarters | Decision, rule 40 | The owner's, 29 Dec 2026. Times 1.150239 (exports) and 0.963571 (imports), from 2015. Yearly growth differs by 2.0 and 1.5 points on average over 2016 to 2026, by 8.7 and 4.3 at most |
| Labour cost of 27 economies covers industry, construction and market services (B-N) | Decision | The definition Denmark, Norway and the euro area already hold. It starts earlier than the version with public services in France, Austria and Sweden; Germany loses 1996 |
| Malta's labour cost lacks 22 quarters | Verified, served with a disclaimer | Eurostat marks 2008 Q1 to 2010 Q3 and 2016 Q1 to 2018 Q3 confidential. Malta's statistics office publishes the index only through Eurostat (https://nso.gov.mt/themes_sources___met/labour-cost-index/, read 29 Dec 2026) |
| Labour cost breaks: Sweden 2008, Hungary 2019, Serbia 2018 | Verified | Eurostat's quality report (bonuses included from 2008) and its break flags |
| Israel's central bank assets start in October 2001 | Verified | The BIS file shows zero for the three months before, which are not values |
| Australia's debt securities are a series of their own | Judgement | The Bureau published no combined debt total for 2017 to 2019, but a debt securities line for every year. Adding its loans line would be 0.1 to 1.5% off, so the total keeps its hole and the securities line stands beside it. Read from the workbooks saved on 18 Dec 2026 |
| INEGI's indicator numbers are placed in its topic tree before use | Method | INEGI names staff, pay, purchases and sales alike ("46 Comercio al por menor"). The first five numbers picked by name were the wrong measures; none was stored |
| INEGI's trade revenue has inflation taken out | Verified in part | Its releases say "ingresos reales" (https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2023/emec/emec2023_06.pdf). Which price index is used was not read. The two series are weak proxies, and the gaps in current money stay open |
| Mexico's factory prices before 1994 come from the OECD | Verified | INEGI's figures are the OECD's (`MEXPPDMMINMEI`) times 0.78778934977800 in all 359 shared months |
| Mexico's total producer prices start in December 2003 | Open | The Bank of Mexico's older index was not compared |
| INEGI prices are dated the 12th of the next month, trade the 24th of the second | Derived | November's prices came out on 9 Dec 2026, October's trade on 17 Dec 2026; errs late (rule 9) |
| The OECD refused a request on 29 Dec 2026 | Settled | The refused query was written by hand, outside the connector. The owner cleared the block the same day, and the connector's requests succeeded. Fifteen series were loaded: broad money of three economies, Chile's factory output, and 11 trade balances |
| Seven of those balances are continued backwards with the IMF's | Verified | Argentina before 2006, Israel's goods before 1995, Chile before 2003, Colombia before 2000. The IMF equals the OECD in the shared quarters except a few recent revisions; each join is in the break register |
| Every recorded issue is shown as a disclaimer | Rule 46 | Built from the break register, the match and history notes, the intake record, and the declarations of calculated and joined series (`app/domain/disclaimers.py`) |

## National source first, 29 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Canada's factory output before 1997 comes from Statistics Canada's own older table | Decision, rule 40 | The owner's, 29 Dec 2026. Table 36-10-0393-01 (1997 dollars, 1981 to 2007) times 1.388460. In 1997 the two are within 0.4%; later yearly growth differs by 1.0 point on average, 2.8 at most. Table 36-10-0378-01 (1986 dollars, factor cost) fits less well |
| Germany's labour cost index starts in 1997 | Verified | The statistics office's own file begins in 1997 Q3 (https://www.destatis.de/static/de_/opendata/data/arbeitskostenindex_x13.csv). Eurostat has 1996 only for a wider measure with public services, so it is not joined |
| Canada's monthly GDP before 1997 comes from Statistics Canada's own older table | Decision, rule 40 | The owner's, 29 Dec 2026. Table 36-10-0390-01 (1997 dollars) times 1.503303; within 0.02% in 1997, yearly growth 0.3 points apart on average, 0.9 at most |
| Canada's core CPI of 1990 and 1991 comes from the older basket | Decision, rule 40 | The owner's, 29 Dec 2026. Table 18-10-0014-01 times 0.652507; yearly growth 0.12 points apart on average, 0.55 at most |
| Canada's retail volume starts in 1992 instead of 2017 | Decision, rule 40 | The owner's, 29 Dec 2026. Table 20-10-0078-01 times 1.083388 for 2004 to 2016 (0.7 points apart on average, 2.5 at most) and table 20-10-0028-01 times 1.335586 for 1992 to 2003, checked on three shared months only |
| Canada's trade balance stays from 1997 (changed on 30 Dec 2026, see below) | Decision | The owner's, 29 Dec 2026. Table 12-10-0070-01 has 1988 on, 94 million dollars a month apart on average |
| Sweden's retail sales of 1990 come from the older table | Decision, rule 40 | The owner's, 29 Dec 2026. TAB929 times 0.565438; yearly growth 0.1 points apart on average, 0.4 at most |
| Brazil's trade balance before 1995 is not filled | Judgement | The older export and import series (SGS 2946, 3034) are on a customs basis, about 1,000 million dollars a year above the balance of payments one: another measure |
| UK trade series start in 1997 at every frequency | Verified | The quarterly figures of BQKQ, BQKO, BOKI and IKBJ begin in 1997 Q1 too, read on 29 Dec 2026 |

## The 60 staged sources, 30 Dec 2026

The dashboard said each "fills a gap" when no series was named beside it. The coverage matrix says otherwise.

| Statement | Status | Evidence |
|---|---|---|
| 12 are timing copies of live United States series | Verified | They name the series they are timed against (BLS and FRED). They stay staged |
| 13 are already held | Verified | Real GDP for Australia; goods, or goods and services, balances for Australia, Brazil, Canada, Switzerland, China, the euro area, Japan, Korea, Mexico, Norway, the United States and South Africa. No longer registered (rule 16) |
| 4 are calculated from live series, and so is Turkey's goods and services balance | Verified | Exports less imports: Russia (goods, and goods and services) equals the OECD in all 130 quarters; Turkey's goods in 139 of 140 (the OECD's 1991 Q4 is a known error); Iceland's is in euros at Eurostat, dollars at the OECD |
| 23 gaps are filled | Rules 34, 38, 40 | Five policy rates (AM, AZ, BY, GH, MD) and Russia's unemployment from the IMF; Argentina's real GDP from INDEC; 16 BIS series: central bank assets (ID, KW), company debt (LT, LV), international debt (KE, LI, NG, OM, RU), Russia's policy rate, exchange rate indexes, credit, credit gap, household credit and debt service |
| Argentina's real GDP comes from INDEC, not the IMF | Rule 38 | INDEC's quarters are the IMF's times four in all 90 shared quarters: INDEC states a yearly rate |
| Russia is loaded with a warning | Decision | The owner's, 30 Dec 2026. The BIS writes that it "ceased receiving data from public authorities in Russia after 28 February 2022" (https://data.bis.org/help/legal, read that day) and uses public or commercial sources |
| 8 stay staged | Judgement | See the next table |

| Left staged | Why |
|---|---|
| Congo, international debt | The BIS shows no figure from 2003 Q4 to 2025 Q3, although a bond of 478 million dollars issued in December 2007 was outstanding (Cleary Gottlieb, London Club restructuring) |
| Cambodia, international debt | 15 quarters of at most 87 million dollars, one of them missing |
| Kuwait, international debt | 38 quarters missing. Up 21 and 16 thousand million dollars in 2025 Q4 and 2026 Q3; the sovereign bond of October 2025 explains 11 of the first, and the rest was not traced |
| Korea, central bank assets | Up 16% in February 2011; no cause was found, and the BIS marks no break. The Bank of Korea needs a key only residents can get |
| Russia, house prices | Down 23% in 2011 Q1; no cause was found |
| Russia, dollar credit | Up 139% in 2015 Q4; no cause was found |
| Kuwait, consumer prices | The newest month is July 2026, and June 2026 shows 0.0 between 2.5 and 2.2 |
| Turkey, current account | Stops at 2026 Q1 at Eurostat |

## Two balances taken further back, 30 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Canada's goods balance from 1990 to 1996 comes from Statistics Canada's own older table | Decision, rule 40 | The owner's, 30 Dec 2026, replacing the one of 29 Dec. Table 12-10-0070-01, exports less imports, times 1.004682. In 1997 the two are at most 13 million Canadian dollars a month apart; to 2010, 26 million on average. The larger gaps (290 million on average, 2011 to 2014) are revisions the archived table never received. Yearly growth differs by 0.2 points on average for exports (2.6 at most) and 0.1 for imports (3.0 at most) |
| `STATCAN_TRADE_BALANCE` covers goods only but stands under the goods and services balance | Open | Its note says so. Statistics Canada's quarterly balance with services was not compared |
| Norway's goods balance comes from Statistics Norway | Rule 38, the owner's choice of 30 Dec 2026 | Table 09672, quarterly from 1981, one quarter ahead of Eurostat's, which starts in 2012. In euros the two differ by 679 million a quarter on average (6,070 at most) on a level of 12,452; correlation 0.995. Imports count freight and insurance (CIF) |
| The euro area's goods balance stays from 2013 | Judgement | The ECB's series for the 19 members starts in 1999, but in 2013 its balance stands 25% above that of today's membership, and exports and imports need different factors |
| The OECD's copies were not used for either | Rule 40, point 6 | They are quarterly and in US dollars; Canada's also counts services |

## Money supply, seasonally adjusted, 31 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| Australia, Japan, Norway and Korea are served seasonally adjusted | Rules 16, 29, 38 | `RBA_M3_SA` (table D3, DMAM3S), `BOJ_M3_SA` (database MD02, MAM1XEM3M3MO), `SSB_M3_SA` (table 10948), `OECD_M3_SA_KOR` (MABM, adjusted). The unadjusted `RBA_M3`, `OECD_M3_JPN`, `OECD_M3_NOR` and `OECD_M3_KOR` are retired and kept |
| How far they are from the unadjusted ones | Verified | Yearly growth, average and largest gap in points: Australia 0.08 and 0.40; Japan 0.12 and 1.33; Korea 0.20 and 0.74; Norway 0.12 and 0.92, with 2008 left out |
| Japan before April 2003 comes from the OECD's adjusted copy | Rule 40, point 6 | Times 0.010053. The Bank's older money stock is M3 plus CDs and not adjusted. The Bank's monthly averages reached November 2026 but are another measure |
| Norway's "M3" at the OECD is Statistics Norway's old M2 before 2008 | Verified | Equal to closed table 08180 in all 145 shared months. The OECD puts the present M3 after it unjoined, so its copy falls 5.8% in January 2008; the old series ran on and was flat. The older months are taken times 0.942819, the ratio over 2008. To March 2015 yearly growth of the two differs by 0.8 points on average, 1.8 at most |
| Norway starts in December 1992 | Decision | The owner's, 31 Dec 2026: 35 months of unadjusted figures stay in the retired series. No adjusted figure begins earlier |
| Korea's own central bank is not used | Verified | It gives keys to residents only |
| South Africa stays unadjusted | Judgement | The OECD's adjusted copy swings more than the unadjusted one from 2001 to 2005 (average change of monthly growth 1.9 against 1.3 points) and moves yearly growth by up to 4.2 points in 2004. No cause was found, and no adjusted series was found at the Reserve Bank |

## Labour cost of the whole economy, 31 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| 29 economies hold a second labour cost index, for the whole economy | The owner's decision, 31 Dec 2026 | Eurostat `lc_lci_r2_q`, B-S, `ESTAT_LABOUR_COST_*`. It adds public administration, schools and hospitals to the business index (B-N), so it is another measure, not a copy (rule 16). Yearly growth differs by more than 2 points in 51 of 103 quarters in Greece and in none in six economies |
| It is one indicator with one name, so 58 economies show a gap | Rules 18 and 37 | `labour_cost_whole_economy`. The euro area's version starts in 2010 and is not loaded |
| Greece starts in 2009 | The owner's decision, 31 Dec 2026 | Eurostat has 2000 to 2008. The index falls 7.3% in 2007 Q4, rises 7.3% and falls 8.2% in 2008 Q4, mostly in education; neither Eurostat nor the producer's quality report gives a cause. The periods left out are set in `SERVED_FROM` (`app/data/gap_ids.py`) |
| Breaks: Germany 2022, Croatia 2016, Hungary 2019, Portugal 2008, Serbia 2018 | Verified | Eurostat's break flags and the producers' quality reports (`https://ec.europa.eu/eurostat/cache/metadata/EN/lci_esqrs_<geo>.htm`). Croatia's and Portugal's hold for the business index too and were missing there |
| Hungary's jumps of 2022 Q1 and 2026 Q1 are a bonus of six months' pay for soldiers and police | Verified | https://think.ing.com/snaps/huge-wage-growth-in-hungary-distorted-by-bonus/ and https://www.portfolio.hu/en/economy/20250224/hungary-to-pay-firearms-money-again-in-2026-743467. Public administration rises 54% and 73% in those quarters |
| Hungary's jump of 2005 Q1 is the extra month's pay moved from December to January | Verified | https://gki.hu/wp-content/uploads/gki/haviprognozis_en_20050228.pdf |
| Slovenia's jump of 2025 Q4 is the new winter bonus | Verified in part | Due by 18 December 2025 in the public and private sectors: https://selih.si/en/labour-law/right-to-winter-bonus/. Its share of the rise was not measured |
| Serbia's jump of 2019 Q4 is a public pay rise of 8% to 15% | Verified in part | https://www.srbija.gov.rs/vest/en/145263/government-to-increase-salaries-from-8-to-15-percent-as-of-1-november.php. Education rises 46%, more than its 9% pay rise explains |
| Malta 2024 Q4 (teachers' pay deal) and Portugal 2012 Q2 (holiday bonuses suspended) | Judgement | The jumps sit in education and in public services. The deal was signed in July 2024 (https://maltatoday.com.mt/news/national/130250/government_and_teachers_union_finalise_sectoral_agreement_for_educators); no source was found that links either event to the index |
| Romania's rise of 2000 Q2 (education up 90%) has no known cause | Open | Shown in the series' disclaimer |
| The other large moves are in the business index too | Verified | Checked for all 29, quarter by quarter, wherever the index moves 5% or more |

## Older published figures carried into live series, 31 Dec 2026

| Statement | Status | Evidence |
|---|---|---|
| 686 older figures of 26 whole-economy labour cost series were added as closed vintages | The owner's decision, rules 6 and 43 | The staged copies were first read on 12 Dec 2026; Eurostat revised the series on 22 Dec 2026; the live series were loaded on 30 Dec 2026 and held only the revised figures, dated from their first release. Moved with `carry-vintages`. Periods 1996 to 2026 Q2, source `lc_lci_r2_q` |
| No current figure changed | Verified | All current figures of the 29 series equal those before the move; reads as of 15 and 21 Dec 2026 equal the staged copies' for every period served. Before the move 686 of them did not |
| Catalog version | Rule 43 | `9f964a8476a2` before and after: no series, source or decision changed |
| What an as-of read before 12 Dec 2026 shows | Estimate | The figures as they stood on 12 Dec 2026, from each period's derived release date. Revisions made earlier were never seen |
| Bulgaria, Estonia and Lithuania have no older figures | Verified | Eurostat changed nothing on 22 Dec 2026 in what the copies hold |
| Greece 2000 to 2008 is archived, not served | The owner's decision of 31 Dec 2026 to start in 2009 | 36 quarters and 10 older figures, with the whole copy, in the private archive `archive-greece-labour-cost-2000-2008`; SHA-256 of `observations.csv` starts `102cbf171277a507` |
| 21 staged copies deleted on 31 Dec 2026 held 274 older figures | Correction | Australia's real GDP (146) and goods and services balance (127), New Zealand's goods balance (1). Their loss was not stated when the deletion was decided. All 2,606 rows were recovered from the backup into the private archive `archive-deleted-staged-copies-2026-12-31`; SHA-256 of `observations.csv` starts `665dda06818bd34a` |
| No staged copy is removed while it holds something its live series lacks | Decision | The owner's, 31 Dec 2026. `staged-check` compares periods, current figures and older published figures; `prune-staged` runs it, removes only copies that are named, and refuses the whole request if one holds more. The owner's decision to lose one is given with `--accept` |
| The check proves itself on every run | Design choice | It first compares `ESTAT_LABOUR_COST_MT` with a damaged version of itself and stops unless it finds the missing period, the changed figure and the older 125.6 of 2026 Q1. A hand-written check had reported "no older figures" where there were hundreds: SQLite reads a date column as a number, so `realtime_end < '9999'` matches nothing. A database without that series gives no result and deletes nothing |
| 86 copies listed for removal are still stored: 48 can go, 38 are held | Verified | `staged-check`, 31 Dec 2026. 27 of the 38 hold older figures, and 11 only other differences or no single live series to compare with |
| The watcher asks each supplier in its own lane | Correction | 31 Dec 2026, D-2026-12-31-03. A hung or retrying supplier delays no other (`tests/test_lanes.py`). Not yet seen on a live release |
| Watchdog limits of 2, 15 and 60 minutes, and which reports are tier B | Design choice | The owner's text of 31 Dec 2026 gives the limits. Tier A is US jobs, CPI and producer prices; central-bank decisions have no release clock yet, so they are not watched |
| Open pages are told of a figure within seconds of it being stored | Verified | 31 Dec 2026, on a copy of the database: 1.2 s from stored to shown. It says nothing about how soon QuFin fetches a figure, which is still every 2 minutes at a release (rule 35) |
| The BLS API is raced against FRED; BLS release pages are not read | Decision | The owner asked on 31 Dec 2026 to race BLS against FRED by reading the pages. Rule 28 bars page scraping where an API exists, so the API is used. Whether the API lags the release (a BLS note of 2013 says one day) is what the race measures |
| Request ceilings and release pace per supplier | Assumption | Where a supplier publishes no limit, `app/connectors/policy.py` sets QuFin's own (1,800 an hour and 5,000 a day by default). At a release: every 2 minutes, 5 for the OECD, 10 for data.gov.my and Stats NZ, 15 for BIS, IMF, World Bank and WTO. No ceiling guarantees a supplier never refuses |
| Printed release days read on 1 Jan 2027 | Decision | US (Census trade, Chicago and Dallas Fed, H.6, gasoline), SingStat and the World Bank Pink Sheet are in `app/data/official_dates.py`; a printed day now beats a stated rule. Eurostat's whole release feed is read. The OECD refused (403) and the IMF calendar lists none of our datasets, so both stay estimated |
| Which missing days are shown as estimates | Decision | World Bank annual indicators are "not scheduled"; OECD (403), IMF (not in its calendar), Stats NZ (not checked), Statistics Canada (two weeks only) and unmatched Eurostat releases are "unavailable" with the reason. The estimated day is kept inside QuFin so the refresh knows roughly when to ask |

## Source reads and jumps (1 January 2027)

| Item | Status | Note |
|---|---|---|
| The recorded series are read at their sources in a 30-day cycle | Assumption | A thirtieth a day (`READ_EVERY`). Rule 36 says the daily check "reads the recorded series at their sources" and does not say all each day; this reading is for the owner to confirm. A change at a source that brings no release can take up to 30 days to be seen |
| Jump: 8 robust standard deviations and larger than every earlier change but the largest | Assumption | QuFin's own threshold, set on the stored history of 1 January 2027; not validated against known errors. Warning only |
| Alarm limits: a run over 15 minutes, or over 10% of its requests tried again | Assumption | 15 minutes is past nine in ten of the 239 runs of 29 Dec 2026 to 1 Jan 2027 (5 minutes would have rung for 73). The 10% is QuFin's own, not yet tried on recorded retries |
| FRED release details are kept 7 days | Decision | A series' release and producers rarely change; asked again after 7 days |

## Moldova and Nigeria consumer prices from national publishers (1 January 2027)

| What | Status | Basis |
|---|---|---|
| `STATMD_CPI` replaces `IMF_CPI_MDA` | Verified | Candidates at 1 Jan 2027: the Bureau, monthly, latest November 2026 (updated 10 Dec 2026); the IMF, monthly, latest July 2026. 319 shared months from 2000 differ by 0.06 points on average, 0.47 at most |
| Moldova 1995 to 1999 worked out from the Bureau's index, 1992 to 1994 taken from the IMF | Design choice | Rule 40 point 6; the series are not equal, so the join needs the owner's approval (point 6c) |
| `CBN_CPI` replaces `IMF_CPI_NGA` | Verified | Candidates at 1 Jan 2027: the Central Bank, monthly, latest November 2026; the IMF, monthly, latest August 2026. 247 of 248 shared months agree to one decimal |
| Nigeria, June 2025 | Unverified | The Bank shows 26.06, the same as May; the IMF 25.29. The reason was not found; the Bank's figure is stored and the difference shown |
| The Bank's table address is a supported way to read it | Unverified | It is what the Bank's page calls; no documentation was found |
| Release days: 12th (Moldova), 18th (Nigeria) of the following month | Convention | Dated late on purpose (rule 9); not read from a release calendar |
| The statistics bureau of Nigeria, the original producer, was not read | Unverified | Its documents were not searched; the Central Bank republishes its headline rate |
