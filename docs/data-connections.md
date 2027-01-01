# Data connections

How QuFin connects to every data source: where it goes, how it authenticates, how it behaves under
failure, and how each number gets from the publisher to the dashboard. Keep this file current: a
connector pull request updates its row here (rule 27 in `RULEBOOK.md`). No secret ever appears in
this file; keys are named by the setting that holds them.

## 1. The mechanism, common to every source

1. **Official APIs only.** QuFin reads the publisher's own published API (or an official aggregator
   such as FRED). It does not scrape web pages. Sites that forbid scraping are used for names only.
2. **One shared base** (`app/connectors/base.py`, class `HttpSource`). Every connector subclasses it
   and adds only the endpoints and the parsing:
   - HTTPS `GET` through `httpx`, with the operating system's certificate store (`truststore`).
   - Up to 3 retries with exponential backoff (1 s, 2 s, 4 s) on network errors, HTTP 429 and 5xx,
     honouring the publisher's `Retry-After` (seconds or an HTTP date, at most 120 s). BLS uses `POST`
     with the same retry policy.
   - Every response body is saved untouched to the **raw zone** before it is parsed.
   - Errors never echo the request URL, so a key in a query string cannot leak into a log.
3. **Raw zone** (`app/stores/raw_zone.py`, folder `QUFIN_RAW_DIR`, git-ignored). Layout
   `<source>/<YYYY-MM-DD>/<name>-<HHMMSS>-<sha256>.<ext>`, written once and never overwritten, with a
   line per file in `manifest.jsonl` (path, checksum, size, time). Any stored number can be traced
   to the exact response it came from. Credentials never reach it.
4. **Parse and validate**, then store **point in time** (`macro_observations`: every value with the
   dates it was valid; CFTC reports in their own tables). Where the source serves no history of
   revisions (EIA, ECB, OECD, Treasury, BLS), a changed value is stored as a new vintage from the day
   QuFin sees it, and a new period is dated by its release (rule 6).
5. **Release dates** come from the publisher's real calendar where one exists (FRED release dates,
   the CFTC schedule), otherwise from its stated rule, erring late (rule 9).
6. **The release check** (`python -m app.cli check-data`) tests every series against its schedule,
   the duplicated-data check and the unit and currency declarations (rules 1-3, 16, 23). Every
   `ingest-*` command ends with it and exits non-zero on a failure.
7. **Keys** live in `services/api/.env` (git-ignored), loaded as settings with the `QUFIN_` prefix
   (`app/core/config.py`). Blank means not set. A secret scan (gitleaks) runs on every pull request.

## 2. The sources

| Source | What QuFin takes | Protocol and address | Authentication | Command | Series |
|---|---|---|---|---|---|
| **FRED / ALFRED** (St. Louis Fed) | US macro and market series with full revision history | REST `https://api.stlouisfed.org/fred`: `/series`, `/series/observations` (real-time periods 1776-07-04 to 9999-12-31 for every vintage), `/series/vintagedates`, `/series/release`, `/release/sources` | Key in the query: `QUFIN_FRED_API_KEY` | `ingest-fred` | 75 |
| **EIA** (US Energy Information Administration) | 12 weekly petroleum series (stocks, production, trade, demand) not on FRED | REST `https://api.eia.gov/v2/seriesid/PET.<id>.W`, paged by `length` and `offset`, newest first | Key in the query: `QUFIN_EIA_API_KEY` | `ingest-eia` | 12 |
| **EIA** gas storage and oil outlook | US gas in storage (weekly), world oil supply and demand, OECD stocks, OPEC output and spare capacity (monthly) | REST `https://api.eia.gov/v2/seriesid/<id>`, ids in `app/data/commodity_ids.py` | Key in the query: `QUFIN_EIA_API_KEY` | `ingest-eia` | 6 |
| **CFTC** Commitments of Traders | Positioning, once a week to 11 December 2026 and twice a week (Wednesday and Friday) since: Traders in Financial Futures for 13 financial contracts, legacy report for 5 commodities | Socrata open data `https://publicreporting.cftc.gov/resource/gpe5-46if.json` (financial) and `.../6dca-aqww.json` (legacy), SoQL `$where`, `$order`, `$limit`, `$offset` | None | `ingest-cftc` | 15 contracts |
| **ECB** Data Portal | Euro area policy rate, HICP, core HICP, M3; euro area bank loans to companies and consumer credit (from 29 Dec 2026); commercial property prices (from 29 Dec 2026); from 29 Dec 2026, with a warning: Danish bank loans to companies and consumer loans (`BSI`), stress indexes of the United Kingdom (`CISS`), Sweden and Denmark (`CLIFS`) | SDMX 2.1 REST `https://data-api.ecb.europa.eu/service/data/<flow>/<key>?format=jsondata` | None | `ingest-ecb` | 4 |
| **OECD** Data Explorer | Composite leading indicator, business and consumer confidence for 14 economies; real GDP (4 economies; the Euro Area source change to Eurostat is prepared under assumptions-register §5k) and the current account (12), quarterly, added 22 Nov 2026 (batch D) (batch B, 22 Nov 2026: the leading indicator for China, business confidence for five and consumer confidence for four more economies); from 29 Dec 2026, with a warning: China's 3-month rate, South African permits, Danish housing starts, Korean unit labour cost, Mexico's current account as % of GDP | SDMX 2.1 REST `https://sdmx.oecd.org/public/rest/data/<flow>/<key>?format=jsondata` (section 3) | None | `ingest-oecd` | 33 |
| **Bank of Japan** (Time-Series Data Search) | Producer prices excluding consumption tax (`BOJ_PPI`, database PR01, monthly, from 29 Dec 2026); seasonally adjusted M3 at the end of the month (`BOJ_M3_SA`, database MD02, from April 2003); the older periods of 4 Ministry of Finance series: trade balance 1990 to 1995, investment position 2014 | REST `https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=BP01&code=...`; dates as `198501` (month or quarter); two seconds apart. No release dates: a month is dated the 16th of the next, money the 16th of the month after | None | `ingest-boj`, `ingest-mof` | 6 |
| **IMF** (International Liquidity, reserve template, balance of payments, investment position, money, labour, producer prices, World Economic Outlook) | Official reserves excluding gold, in US dollars, for economies FRED does not carry; the series listed in `imf_flow_ids.py`; yearly government balance and debt of 50 economies (`imf_outlook_ids.py`, flow `IMF.RES,WEO`, one XML request for all, cut at the last actual year); from 29 Dec 2026, with a warning: Malaysia's government bond yield, Mexico's capital account; from 30 Dec 2026 policy rates of Armenia, Azerbaijan, Belarus, Ghana and Moldova and Russia's unemployment | SDMX 2.1 REST `https://api.imf.org/external/sdmx/2.1/data/IMF.STA,IL,13.0.1/<area>.RXF11_REVS.USD.M?format=jsondata`; JSON only with `Accept: application/vnd.sdmx.data+json`, and the body starts with a byte-order mark; one series per request with a pause; no release dates (derived, `app/data/imf_calendar.py`) | None | `ingest-imf` | 9 |
| **BLS** (US Bureau of Labor Statistics) | No served series: the connector reads the trial (staged) copies of 11 US series and, from the minute of their releases, races them against FRED (`app/jobs/race.py`: all ids in one request every 20 s for at most 30 minutes, at most 90 requests a release; nothing is stored but the seconds). It is also kept for a BLS series FRED lacks. The Employment Cost Index is on FRED (`ECIALLCIV`, seasonally adjusted, with vintages), so the BLS copy was removed (Rule H, 12 Nov 2026) | REST `POST https://api.bls.gov/publicAPI/v2/timeseries/data/` with a JSON body (`seriesid`, `startyear`, `endyear`); history fetched in year windows (10 years keyless, 20 with a key) | Optional key: `QUFIN_BLS_API_KEY` (keyless works within 25 queries a day; 50 requests per 10 seconds) | `ingest-bls` | 1 |
| **BIS** (Bank for International Settlements) Data Portal | Central bank policy rates (22 economies, Kuwait added), nominal and real effective exchange rates (27), credit-to-GDP ratio and gap (26), residential property prices (25); and, added 17 Nov 2026: household and government credit to GDP (41 and 28 economies), debt service ratios (29, 16, 16), US-dollar credit to non-banks (11), central bank total assets, quarterly (45), international debt securities (68), debt securities of government, non-financial and financial corporations (42, 38, 41), commercial property prices (7) and year-on-year consumer prices for Malta, New Zealand and Serbia (3); and, added 22 Nov 2026 (batch A, 98 series): policy rate +7, effective exchange rates +29 each, credit to GDP and its gap +15 each, residential property prices +3; and, added 30 Dec 2026 (16 series): Russia on eight measures, central bank assets of Indonesia and Kuwait, international debt of Kenya, Liechtenstein, Nigeria and Oman, company debt of Lithuania and Latvia | SDMX REST API v2 `https://stats.bis.org/api/v2/data/dataflow/BIS/<flow>/1.0/<key>` (flows `WS_CBPOL`, `WS_EER`, `WS_CREDIT_GAP`, `WS_SPP`, `WS_TC` (version 2.0), `WS_DSR`, `WS_GLI`, `WS_CBTA`, `WS_DEBT_SEC2_PUB`, `WS_NA_SEC_DSS`, `WS_CPP`, `WS_LONG_CPI`), SDMX-JSON requested in the `Accept` header; one request per measure returns every economy | None | `ingest-bis` |  637 |
| **FSO** (Swiss Federal Statistical Office) | Retail and wholesale turnover indexes, job vacancies, jobs; from 29 Dec 2026, with a warning: new cars registered | SDMX CSV `https://disseminate.stats.swiss/rest/data/<agency>,<flow>,1.0.0/<key>`, one request a second | None | `ingest-fso` | 4 |
| **SNB** (Swiss National Bank) data portal | Current account and goods balance (quarterly), M3 (monthly), Confederation 3-month money market rate and 2-year and 10-year yields (monthly); from 29 Dec 2026, with a warning: machinery orders and unsecured consumer loans | Whole cube as CSV `https://data.snb.ch/api/cube/<cube>/data/csv/en`, rows picked by dimension code, one request a second; dimensions at `/api/cube/<cube>/dimensions/en`; no published limit found | None | `ingest-snb` | 6 |
| **Riksbank** (SWEA API) | Swedish 2-year government bond and 3-month Treasury bill yields (daily) | JSON `https://api.riksbank.se/swea/v1/Observations/<series>/<from>/<to>`; calls limited per address, number not stated; twelve seconds apart | None (a free key raises the limit) | `ingest-riksbank` | 1 |
| **Bundesbank** time series (SDMX) | German 2-year yield on Federal securities (daily) | CSV `https://api.statistiken.bundesbank.de/rest/data/<flow>/<key>?format=csv&lang=en`; no published limit found; two seconds apart | None | `ingest-bundesbank` | 1 |
| **NBS** (National Bureau of Statistics of China) | Factory output growth, retail sales (monthly) | HTML release pages under `https://www.stats.gov.cn/english/PressRelease/`; no robots.txt, no limit found; one and a half seconds apart. A refresh reads the list and the newest release only (`--full` reads all) | None | `ingest-nbs` | 2 |
| **C&SD** (Hong Kong Census and Statistics Department) | Real GDP (quarterly), consumer price index and underlying index (12-month change), unemployment rate and employed persons (3-month averages), retail sales volume and value, expected business situation (net balance); job vacancies (table 215-16001); manufacturing prices (520-62001), private consumption (310-31007), industrial production (610-65001), payroll per person (220-19021), wholesale receipts (660-69001) and median days unemployed (210-06404), all from 29 Dec 2026; from 29 Dec 2026, with a warning: factory orders on hand, prices of miscellaneous services, median household income | JSON web table API `https://www.censtatd.gov.hk/api/get.php?id=<table>&lang=en&full_series=1` (tables `310-31001`, `510-60001`, `510-60002`, `210-06101`, `620-67001`, `330-41001`), rows picked by `freq`, `sv`, `svDesc`; one request a second; no published limit or terms page found | None | `ingest-censtatd` | 8 |
| **NBU** (National Bank of Ukraine) | Business outlook index, quarterly from 2008 | One workbook with every quarter, `https://bank.gov.ua/files/macro/Q_BOS_long.xlsx`, sheet `main_eng`; one request a load. Published about 16 days after the quarter | None | `ingest-nbu` | 1 |
| **Moldova statistics bureau** | Consumer prices, monthly | PxWeb service `statbank.statistica.md/PxWeb/api/v1`, tables PRE012600 and PRE012300; two requests a load. Stated limit 10 calls in 10 seconds (`?config`, read 1 Jan 2027); QuFin waits 1.1 s between requests and stops on 403 | None | `ingest-statmd` | 1 |
| **Central Bank of Nigeria** | Headline inflation, monthly | `https://www.cbn.gov.ng/api/GetAllInflationRates`, the data behind the Bank's inflation page; one request holds every month. No limit stated (read 1 Jan 2027); QuFin waits 2 s and stops on 403 | None | `ingest-cbn` | 1 |
| **INDEC** (Argentina, through the government's open data service) | Real GDP, seasonally adjusted, quarterly from 2004 (`INDEC_REAL_GDP`) | REST `GET https://apis.datos.gob.ar/series/api/series/?ids=<series>&format=json&limit=1000&metadata=full`; the reply names the series, its unit and its frequency. No robots.txt on the host (404, read 30 Dec 2026) and no stated limit; two seconds between requests, and a refusal stops the run. Dated late, the 28th of the sixth month after the quarter begins | None | `ingest-indec` | 1 |
| **data.gov.my** (Department of Statistics Malaysia) | Leading index (from 1991), producer prices (2010), industrial production (2015), core consumer prices (2018) and factory prices (2010), monthly; private consumption (2015), quarterly; from 29 Dec 2026; from 29 Dec 2026, with a warning: motor trade, wholesale and retail sales and retail volume (2018), employment (2010), long-term share of the unemployed (2016), median wage (2022), service producer prices (2015), service wages (2019), government debt service (1999, Ministry of Finance) | `https://api.data.gov.my/data-catalogue/?id=<table>`, JSON records by month; the documented limit is 4 requests a minute, so requests are 16 seconds apart and a table is asked for once a run. No release dates: each month is dated after the usual day | None | `ingest-datagovmy` | 6 |
| **Stats NZ** release files | 25 New Zealand series (`app/data/nz_ids.py`): national accounts, labour, prices, trade, sales, consents; from 29 Dec 2026 also government interest, operating surplus, business and household debt, household income, residential building work, factory sales, long-term share of the unemployed, non-tradable prices | The newest release file named on `https://www.stats.govt.nz/large-datasets/csv-files-for-download/` or the release page, CSV by series reference; a file is read once a run | None | `ingest-statsnz` | 25 |
| **SCB** (Statistics Sweden) | Bank loans to companies and consumer loans (from 2006), average weeks unemployed (2005), new cars registered (1990), monthly; from 29 Dec 2026; from 29 Dec 2026, with a warning: housing starts, factory orders, price to assessed value of commercial buildings, operating surplus, household income, manual labour cost, retail sales | PxWebApi 2, `https://api.scb.se/OV0104/v2beta/api/v2/tables/<table>/data`, one selection for each variable, JSON-stat 2; 30 calls in 10 seconds allowed, one a second made. No release dates: each month is dated after the usual day | None | `ingest-scb` | 4 |
| **HKMA** (Hong Kong Monetary Authority) open API | 3-month HIBOR, end of month; 2-year Exchange Fund Note yield and money supply M2, Hong Kong dollar part (from 29 Dec 2026); from 29 Dec 2026, with a warning: loans to companies and to consumers, quarterly from 2018 (`loans-by-sector-ais`) | `https://api.hkma.gov.hk/public/market-data-and-statistics/monthly-statistical-bulletin/er-ir/hk-interbank-ir-endperiod`, JSON records by `end_of_month`; one request a second; no limit stated | None | `ingest-hkma` | 1 |
| **ONS** (UK Office for National Statistics) | Unemployment rate (`MGSX`), real GDP (`ABMI`), core CPI 12-month rate (`DKO8`) and goods trade balance (`BOKI`), where FRED has no current SA series with vintages (Rule H); job vacancies (`AP2Y`), services consumer prices (`D7F5`), household spending (`ABJR`) and unit labour costs (`LNNL`), from 29 Dec 2026; from 29 Dec 2026, with a warning: labour cost per hour (`FZLT`), government interest (`NMFX`), company operating surplus (`CAER`), long-term share of the unemployed (`YBWI`), real household income (`NRJR`), retail sales value (`J5C4`) | REST `GET https://www.ons.gov.uk/<time series page>/data` returns the whole series as JSON; one request per series, paced two seconds apart. Limits read 13 Nov 2026 at developer.ons.gov.uk/bots: 120 requests per 10 s and 200 per minute, `Retry-After` honoured on 429, bots asked to name themselves with a contact URL (the client's User-Agent does). The `/data` endpoint is the page's own public link and is not described on the terms or developer pages: unverified against the supplier's documentation | None | `ingest-ons` | 4 |
| **BEA** (US Bureau of Economic Analysis) | Quarterly international accounts from the Data API (key `QUFIN_BEA_API_KEY`): the current account (`IEABC`), the goods, services, primary-income, secondary-income and capital-account balances, exports and imports of goods and services, and the net, asset and liability investment positions (`BEA_ITA_*`, `BEA_IIP_*`). Command `ingest-bea`. Not yet: the annual tables (direct investment, multinational enterprises, services by country) |
| **Census Bureau** | US economic indicators from the EITS API (key `QUFIN_CENSUS_API_KEY`): advance retail sales, durable goods orders, factory orders, shipments and inventories, business and wholesale inventories and sales, construction spending, new home sales detail and housing vacancies (`CENSUS_*`). Command `ingest-census`. Release dates and times come from the Bureau's schedule pages. Not yet: advance international trade and wholesale, services (QSS), quarterly financial report, business formation |
| **Eurostat** statistics API | Industrial production (seasonally and calendar adjusted, 2021 = 100) for the euro area (`EA21`), Germany, France, Italy; core HICP annual rate for Germany, France, Italy; core HICP for 33 further economies and industrial production for 29 (batch B, 22 Nov 2026); real GDP (8 economies) and the current account (11), quarterly (`namq_10_gdp`, `ei_bpm6ca_q`), added 22 Nov 2026 (batch C); headline HICP annual rate (consumer prices) for 36 EU, EFTA and candidate economies from 19 Nov 2026 (rule 38); monthly unemployment (`une_rt_m`, SA) for 19 EU members; residential HPI for 20 EA/EU/EFTA geographies, quarterly (`prc_hpi_q`, eligibility PR, 26 Nov 2026); Euro Area unemployment and real GDP source changes prepared 29 Nov 2026 (`une_rt_m`, `namq_10_gdp`; see assumptions register 5k); euro area labour cost index, job vacancy rate, building permits, unit labour cost, wholesale and retail turnover (from 29 Dec 2026); economic sentiment, household disposable income, operating surplus, long-term unemployment (from 29 Dec 2026); building permits and job vacancy rates of Norway, Sweden, Denmark (from 29 Dec 2026); from 29 Dec 2026, with a warning: motor trade and wholesale turnover of Norway and Denmark, Danish retail turnover, operating surplus and household income, Norwegian labour cost, Swiss operating surplus and pay, long-term unemployment of Switzerland, Norway and Denmark; from 31 Dec 2026, labour cost of the whole economy for 29 economies (`ESTAT_LABOUR_COST_*`, `lc_lci_r2_q`, B-S), beside the business one | REST `GET https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/<dataset>?format=JSON&geo=...` (datasets `sts_inpr_m`, `prc_hicp_minr`, `une_rt_m`, `prc_hpi_q`, `namq_10_gdp`; from 26 Dec 2026 `gov_10q_ggnfa` and `gov_10q_ggdebt`, public finances, 151 series), JSON-stat, one series per request, paced two seconds apart. Read 13 Nov 2026 (api-getting-started and copyright notice pages): no key, no rate limit stated, no User-Agent rule, large extractions answer an asynchronous 413 (not reached by one series). The API announced a maintenance window on Friday 13 November 14:00 to 23:00 | None | `ingest-eurostat` / `ingest-staged` | 189 catalogued at that count, 151 more on 26 Dec 2026, + 25 registered Eurostat candidates; 3 EA21 source-change records remain staged pending review |
| **World Bank** Indicators API v2 | Real GDP, unemployment, current account (% of GDP) and goods and services trade balance, annual, for the 50 economies added with the 85-country list | REST `GET https://api.worldbank.org/v2/country/<ISO3;ISO3>/indicator/<code>?format=json`, at most ten countries per request, paced three seconds apart, four minutes allowed per response, four retries. Read 13 Nov 2026 (developer help desk and terms pages): no key, no rate limit stated beyond not exceeding "reasonable request volume", no `per_page` maximum stated. The API answered 502 and timed out on a request for 50 countries on 13 Nov 2026 | None | `ingest-worldbank` | 158 |
| **World Bank** commodity prices | 23 metal, crop, gas and coal prices, monthly averages | The page `https://www.worldbank.org/en/research/commodity-markets` gives the link to the monthly workbook, whose address changes every year: two requests a load, three seconds apart. robots.txt allows the page, and the file's host has none (404), read 26 Dec 2026 | None | `ingest-worldbank` | 23 |
| **Bank of Mexico** (SIE API v1) | Mexico: core and core services CPI, performing business and consumer loans, 2-year bill yield, factory pay and unit labour cost, public debt interest (`BANXICO_*`) | REST `GET https://www.banxico.org.mx/SieAPIRest/service/v1/series/<code>/datos?locale=en`, token in the `Bmx-Token` header; dates as `28/12/2026`, `N/E` for no figure. Limits (read 29 Dec 2026): 200 history requests in 5 minutes, 10,000 a day; QuFin waits two seconds between requests. Series codes are listed at `/cat/sectores/<n>` and `/cat/estructuras/<table>`. No release dates: dated late, by group | Free token, `QUFIN_BANCO_DE_MEXICO_API_KEY` | `ingest-banxico` | 8 |
| **INEGI** (Mexico, indicators API v2.0) | Mexico: total and factory producer prices, real revenue of wholesalers and of car dealers, monthly (`INEGI_*`) | REST `GET https://www.inegi.org.mx/app/api/indicadores/desarrolladores/jsonxml/INDICATOR/<number>/en/00/false/BIE-BISE/2.0/<token>?type=json`. The token is part of the address, so the client keeps addresses out of errors and logs. No published limit found; two seconds between requests, and a refusal stops the run | Free token, `QUFIN_INEGI_API_KEY` | `ingest-inegi` | 4 |
| **WTO** Timeseries API v1 | Export and import volume indices, quarterly, for the 20 economies whose producer has none a program can read (40 series) (`WTO_EXPORT_VOLUME_*`, `WTO_IMPORT_VOLUME_*`); average applied tariff, yearly, for 43 (`WTO_TARIFF_*`) | REST `GET https://api.wto.org/timeseries/v1/data?i=<indicator>&r=<economies>&ps=<years>&fmt=json`, one request per indicator for every economy: three a load. Limits stated on the subscription page (https://apiportal.wto.org/products, read 29 Dec 2026): 10 calls a second and 10,000 an hour, and 1 a second for `data`; QuFin waits two seconds between requests and stops after a refusal. No robots.txt on the host (404). Replies are not always UTF-8 | Free key, `QUFIN_WTO_API_KEY`, sent in a header | `ingest-wto` | 103 |
| **Bank of Japan** (research data file) | Real exports and imports of Japan, monthly (`BOJ_REAL_*`), tagged License | Workbook `https://www.boj.or.jp/en/research/research_data/reri/rs_reri.xlsx`, one request a load. No published limit found; two seconds between requests | Keyless | `ingest-trade-volumes` | 2 |
| **Department of Statistics Malaysia** | Export and import volume indices of Malaysia, monthly (`DOSM_*_VOLUME`) | Seasonally adjusted. CSV `https://storage.dosm.gov.my/trade/tradeidx_sa.csv`, and the Excel file "Export & Import Seasonal Adjustment" of the newest release, found through the calendar `https://www.dosm.gov.my/portal-main/arc`. 2005 to 2014 are the WTO's quarters (`app/data/trade_volume_archive.py`). The department's API allows 4 requests a minute (https://developer.data.gov.my/rate-limit, read 29 Dec 2026); QuFin waits 15 seconds between requests. The file host has no robots.txt (404); www.dosm.gov.my allows all | Keyless | `ingest-trade-volumes` | 2 |
| **Statistics Norway** StatBank API v2 | Export and import volume indices of Norway, quarterly, table 08241 (`SSB_*_VOLUME`); balance of goods, quarterly, table 09672 (`SSB_GOODS_BALANCE`); seasonally adjusted M3, monthly from 2008, table 10948 (`SSB_M3_SA`) | REST `https://data.ssb.no/api/pxwebapi/v2/tables/<table>/data`, one request a series, two seconds apart. The published limit was not looked up | Keyless | `ingest-trade-volumes` |4 |
| **Census Bureau** (real goods trade history) | Real exports and imports of goods, monthly (`CENSUS_REAL_*`) | Workbooks `https://www.census.gov/foreign-trade/statistics/historical/realexp.xlsx` and `realimp.xlsx`, two requests a load. robots.txt asks for 3 seconds between requests (read 29 Dec 2026), which is kept | Keyless | `ingest-trade-volumes` | 2 |
| **Stats NZ** (overseas trade indexes) | Export and import volume indices, quarterly (`STATSNZ_*_VOLUME`) | The release file `overseas-trade-indexes` from the page the `statsnz` connector already reads, 10 seconds between requests (robots.txt) | Keyless | `ingest-statsnz` | 2 |
| **Banco Central do Brasil** SGS | Unemployment rate (PNAD Continua, series 24369) and monthly goods trade balance (22707); household debt service ratio (29034, from 29 Dec 2026); from 29 Dec 2026, with a warning: federal net interest (4607), service prices built from monthly changes (10844), household income (29023) | REST `GET https://api.bcb.gov.br/dados/serie/bcdata.sgs.<code>/dados?formato=json&dataInicial=dd/mm/yyyy&dataFinal=dd/mm/yyyy`, windows of at most ten years, one window every two seconds. Endpoint verified live 13 Nov 2026 (both series to September 2026). **Terms and limits not read** (no browsing this session): the ten-year rule is as recalled, the answer for a window with no data is HTTP 404 "Value(s) not found", handled as empty | None | `ingest-bcb` | 2 |
| **SingStat** Table Builder | 36 Singapore series: national accounts, goods trade volumes, prices, balance of payments, investment position, output, retail sales, vacancies, money, loans, yields, government finance and debt, private home and office prices (`app/data/sg_ids.py`), and unemployment (table M182342) | REST `GET https://tablebuilder.singstat.gov.sg/api/table/tabledata/<id>`; the search endpoint `/api/table/resourceid?keyword=` found the table. Verified live 13 Nov 2026 (1992 1Q to 2026 3Q). A reply holds at most 5,000 values and is cut off without saying so, so one row is asked for at a time (`?seriesNoORrowNo=`). Terms read 24 Dec 2026 (docs/licence-register.md); no rate limit is stated; one request every two seconds | None | `ingest-singstat` | 1 |
| **Statistics Canada** Web Data Service | 40 Canadian series: GDP, prices, the labour market, output, trade, household and government accounts (`app/data/statcan_ids.py`) | REST `GET https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange?vectorIds="<vector>"&startRefPeriod=&endReferencePeriod=`, one vector a request. Limits read 28 Dec 2026 in its [user guide](https://www.statcan.gc.ca/en/developers/wds/user-guide): 25 requests a second for each address; large volumes belong in its Delta File. QuFin leaves one second between requests, names itself and stops on a 403 or a lasting 429. New data comes at 8:30 Eastern on business days; from midnight until then some methods return nothing, and a table being updated can answer 409. Verified live 28 Dec 2026. Terms read 17 Dec 2026 | None | `ingest-statcan` | 40 |
| **Bank of Canada** Valet | 2-year, 10-year and 3-month yields, daily, and the Canadian financial stress index, monthly (`app/data/boc_ids.py`) | REST `GET https://www.bankofcanada.ca/valet/observations/<series>/json?start_date=`. Verified live 27 Dec 2026. Terms read 17 Dec 2026; one series every two seconds | None | `ingest-boc` | 4 |
| **ABS** data API | Connector only: any SDMX flow, e.g. `ABS,CPI,2.0.0` | SDMX `GET https://data.api.abs.gov.au/rest/data/<flow>/<key>`. Verified live 21 Nov 2026 (CPI, 2026 Q3). **Terms not read**; one request every two seconds | None | none yet | 0 |
| **RBA** tables | Connector only: any table, e.g. D3 monetary aggregates | CSV `GET https://www.rba.gov.au/statistics/tables/csv/<table>-data.csv`; the header's publication date dates the newest period; the site refuses an unnamed client. Verified live 21 Nov 2026. **Terms not read**; one table every two seconds | None | none yet | 0 |
| **Bank of England** IADB | Connector only: any IADB code, e.g. LPMVWYR (M4) | CSV `GET https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?...`. Verified live 21 Nov 2026. **Terms not read**; one series every two seconds | None | none yet | 0 |
| **US Treasury** Fiscal Data | Debt to the Penny, average interest rates, interest expense | REST `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/...`, filters `record_date:gte:<date>`, paged | None | `ingest-treasury` | 3 |

Total: 629 macro series and 15 positioning contracts (644 sources), each checked by `check-data`.

Not connected yet: World Bank and central-bank batch 1 (backlog P1-23 and P1-24).
A BEA key exists in the local `.env` but has no connector: FRED carries those series
(old rule 17, FRED first, replaced by rule 38 on 18 Nov 2026). The BLS connector currently loads no series: the Employment Cost Index (`ECIALLCIV`) and JOLTS job
openings (`JTSJOL`) both come from FRED, because the same series from BLS would be a duplicate
(rule 16, and old rules 17 and H). The licence status of every source is in `docs/licence-register.md`.

The ECB, OECD and every later SDMX source share one parser, `app/connectors/sdmx.py`: it reads
SDMX-JSON, turns periods (day, month `2026-10` or the IMF's `2026-M10`, quarter, year) into dates, and returns each series with its
attributes (units, scale) exactly as the publisher states them.

## 2b. Supplier limits and how QuFin keeps within them (rule 28)

What each supplier publishes was read on its own site on 12 Nov 2026 (pages named below). "Not
stated" means the pages read gave no number; QuFin then keeps its own conservative gap. Every
connector sends the `User-Agent` `QuFin-data-client/1.0 (+https://github.com/QuFin-Research/QuFin-Web)`,
waits at least `min_interval` between requests (`app/connectors/base.py`, set per connector), honours
`Retry-After`, and after a 403 or 429 that outlasts its retries asks for nothing more in that run.

| Source | What the supplier states | QuFin's gap and sizes | Source of the statement |
|---|---|---|---|
| FRED / ALFRED | Per-minute limit **not stated**; the terms let the Bank set bandwidth or transaction limits. `limit` up to 100,000 observations per request; vintage dates per request capped (2,000 for JSON). Each application should use its own key | 0.6 s; page 100,000; 1,900 vintages per request | fred.stlouisfed.org/docs/api (series_observations, overview, api_key) and /legal |
| BLS API v2 | 500 queries a day (registered), 50 series per query, 20 years per query, 50 requests per 10 s; BLS may block a user who tries to exceed or circumvent limits. Unregistered v1: 25 a day, 25 series, 10 years | 0.5 s; windows of 20 years with a key, 10 without; one series per run today | bls.gov/developers (api_faqs, termsOfService) |
| EIA API v2 | 5,000 rows per request. No official rate limit; informal guidance of under 5 requests a second and about 9,000 an hour avoids throttling. Bulk files at eia.gov/opendata/bulk refreshed twice daily. EIA may block use that exceeds or circumvents its limits | 0.5 s; page 5,000 | eia.gov/opendata (faqs, terms-of-service) |
| US Treasury Fiscal Data | No limit stated; default page size 100, no maximum stated; no key | 0.5 s; page 10,000 (**maximum not verified**) | fiscaldata.treasury.gov/api-documentation |
| CFTC (Socrata) | CFTC states none. Socrata: requests without an app token share one pool per IP address and get HTTP 429 when throttled; no numbers. `$limit` maximum not found | 0.5 s; page 5,000; no app token yet | dev.socrata.com/docs/app-tokens.html; publicreportinghub.cftc.gov |
| BIS | No numeric limit; the terms let the BIS limit or suspend an IP address at any time without notice. Bulk CSV and SDMX files at data.bis.org/bulkdownload | 1 s; one request per measure (5 a run); run at most daily | data.bis.org/help/legal, /bulkdownload |
| OECD | Terms read 22 Nov 2026 (owner's copy; the page refuses automated reads): the OECD may change query limits and monitor use; the API section was empty in the copy. Observed: HTTP 429 after about 70 requests in a row | 3 s; one series per request; **40 requests an hour, counted across runs, 15 of them kept in reserve for the scheduled refresh's release polls (bulk loads stop at 25)** (`HttpSource.batch`, `request_ledger.json`): when spent the ingest stops with `DEFERRED` lines and a later run takes the rest. HTTP 429 seen at about 60 an hour on 9 Dec 2026 | observation recorded in section 3 |
| ECB | **Not verified** (the ECB pages returned HTTP 503 on 12 Nov 2026) | 1 s | none yet |
| IMF | No numeric limit on the IMF API page; the page points to a portal account for the API explorer and does not say whether data queries need a key | 1 s; one request per run of series | data.imf.org/en/Resource-Pages/IMF-API |

**One limit for all programs.** The refresh's lanes, the race, the daily read, the panel's button
and a load by hand are separate programs, so each request is booked first in one shared file
(`services/api/.supplier_requests.db`, `app/connectors/throttle.py`). The figures per supplier are
in `app/connectors/policy.py`; `python -m app.cli limits` shows them with the last day's use. Every
limit there is below the supplier's own, or QuFin's own ceiling where none is stated.

- A share of each limit is kept for releases, so bulk work and the daily read cannot use it up.
- 429: nobody asks before the supplier's `Retry-After`; a wait over two minutes is not retried.
- 403: nobody asks until the owner runs `python -m app.cli clear-block <supplier>`.
- Five failed requests in a row: the supplier rests 5 minutes, doubling up to 6 hours.
- The daily read covers a thirtieth of the recorded series, takes the suppliers in turn, never more
  than a supplier's share of a run (`probe_per_run`), and leaves alone one with a release in the
  next hour.

**Open work (rule 28):** read the OECD, ECB and IMF limit pages and replace "not verified"; find the
Treasury and CFTC page-size maximums; consider an app token for the CFTC and bulk files for EIA if
load grows. Runs of any connector stay at most as frequent as its data changes.

## 3. Worked example: the OECD

**What the OECD is for:** leading indicators and confidence surveys for countries FRED does not carry
reliably (FRED's copies of OECD data are mostly stale).

**Address and key.** One request fetches one series:

```
https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,/<REF_AREA>.M.<MEASURE>.IX..AA.IX..H?format=jsondata&startPeriod=2026-05-01
```

- Dataflow `OECD.SDD.STES,DSD_STES@DF_CLI,` (agency, dataflow, latest version).
- The key lists the dataflow's dimensions in order: `REF_AREA . FREQ . MEASURE . UNIT_MEASURE .
  ACTIVITY . ADJUSTMENT . TRANSFORMATION . TIME_HORIZ . METHODOLOGY`. QuFin fixes frequency `M`
  (monthly), unit `IX` (index), adjustment `AA` (amplitude adjusted, long-term average = 100),
  transformation `IX` and methodology `H`, leaves activity and time horizon empty, and varies only
  the area (`USA`, `JPN`, `KOR` ...) and the measure: `LI` (composite leading indicator), `BCICP`
  (business confidence), `CCICP` (consumer confidence).
- **Tested live on 6 Nov 2026:** `USA.M.LI.IX..AA.IX..H` returned HTTP 200, content type
  `application/vnd.sdmx.data+json`, 8.9 kB, latest value 101.0 for September 2026.

**Authentication:** none. **No release dates:** the API serves none, so QuFin dates each month the
15th of the second month after it (next weekday), `app/data/oecd_calendar.py`: late for most series,
never early for the slow ones.

**How QuFin behaves, and why** (`app/jobs/ingest_oecd.py`):

- **One fully specified key per request.** The OECD returns broken, partial histories for queries
  that cover several series (checked 6 Nov 2026), so they are never used.
- **A pause of 3 seconds between requests**, because the OECD limits requests per hour (it answered
  HTTP 429 after about 70 in a row). A full load of 34 series fits, but a repeated load may have to
  wait for the limit to reset.
- **A completeness check:** every month from the first to the last must be present; a gap means a
  broken or partial response and the series is rejected, not stored.
- **Declared units:** the series is stored with the OECD's own units, adjustment and frequency, and
  the unit and currency declaration is verified against them at every load (rule 23).
- A changed value is stored as a new vintage; `check-data` then confirms the latest month fits the
  schedule.

**By hand:** open the address above in a browser, or run
`curl "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,/USA.M.LI.IX..AA.IX..H?format=jsondata&startPeriod=2026-05-01"`.

## 4. Running a load

```
cd services/api
uv run python -m app.cli ingest-fred        # also: ingest-eia, ingest-cftc, ingest-ecb, ingest-oecd, ingest-treasury
uv run python -m app.cli check-data         # release, duplicate and unit checks of every source
```

Each command accepts series ids and `--start`, prints what changed per series, then prints the
release check and exits non-zero if any series is overdue, discontinued or needs review.

## 5. Adding a connector

1. Verify the series at the publisher: dataflow and key, latest observation, release schedule, units
   and currency, whether it is live, and the licence for use in a paid product (rules 1, 7, 12).
2. Subclass `HttpSource` (or `SdmxClient` for SDMX sources); parse; write the ingest job; derive the
   release dates from the publisher's calendar or stated rule (rule 9).
3. Declare each series in the catalog: global name and acronym (rule 19), cycle with a reason,
   change kind (rule 22), unit and currency (rule 23). No duplicate of a series already stored
   (rules 16, 17).
4. Record every judgement in `docs/assumptions-register.md`, the licence in
   `docs/licence-register.md`, the calendar in `docs/release-calendars.md`, and the row here.
5. Load live, run `check-data`, and put its result in the pull request.
