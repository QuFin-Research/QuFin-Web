"""Command-line jobs.

uv run python -m app.cli migrate
uv run python -m app.cli ingest-fred            # every series in the catalog
uv run python -m app.cli ingest-fred CPIAUCSL UNRATE --start 2010-01-01
uv run python -m app.cli ingest-cftc                 # CFTC positioning, no key needed
uv run python -m app.cli ingest-bls                  # BLS series (Employment Cost Index)
uv run python -m app.cli ingest-eia                  # EIA weekly oil supply and demand
uv run python -m app.cli ingest-ecb                  # euro area series from the ECB
uv run python -m app.cli ingest-oecd                 # OECD leading indicators, confidence
uv run python -m app.cli ingest-imf                  # IMF reserves (where FRED lacks them)
uv run python -m app.cli ingest-staged               # candidate sources, loaded but never served
uv run python -m app.cli candidates                  # which candidate is timed against which pair
uv run python -m app.cli measure-candidates          # their release lags, and what rule 38 would do
uv run python -m app.cli staged-check [COPY=LIVE...]  # what copies hold that live series lack
uv run python -m app.cli prune-staged COPY=LIVE... [--yes]  # remove copies held in full
uv run python -m app.cli decide-sources [--apply]    # confirm the provisional decisions it supports
uv run python -m app.cli promote-candidate ID --as NEW --from DATE --reason TEXT  # a winner
uv run python -m app.cli carry-vintages COPY=LIVE... [--apply]  # older figures to live
uv run python -m app.cli ingest-eurostat             # Eurostat: industrial production, core HICP
uv run python -m app.cli ingest-worldbank           # World Bank annual indicators (new economies)
uv run python -m app.cli ingest-bcb                  # Brazil: unemployment, goods trade balance
uv run python -m app.cli ingest-singstat             # Singapore: every SingStat series
uv run python -m app.cli ingest-riksbank             # Sweden: 2-year government bond yield
uv run python -m app.cli ingest-bundesbank           # Germany: 2-year Federal securities yield
uv run python -m app.cli ingest-nbs                  # China: factory output, retail sales
uv run python -m app.cli ingest-wto                  # WTO: trade volumes and average tariffs
uv run python -m app.cli ingest-statsnz              # New Zealand: every Stats NZ series
uv run python -m app.cli ingest-datagovmy            # Malaysia: leading index, prices, output
uv run python -m app.cli ingest-scb                  # Sweden: bank loans
uv run python -m app.cli ingest-indec                # Argentina: real GDP from INDEC
uv run python -m app.cli ingest-nbu                  # Ukraine: the business outlook index
uv run python -m app.cli ingest-census               # US Census: retail, orders, housing
uv run python -m app.cli ingest-bea                  # US international accounts (BEA)
uv run python -m app.cli ingest-ons                  # UK ONS: unemployment, real GDP, core CPI
uv run python -m app.cli ingest-boe                  # Bank of England Database: UK M4 money
uv run python -m app.cli ingest-estat                # Japan e-Stat: consumer prices
uv run python -m app.cli ingest-mlit                # Japan MLIT: property price indices
uv run python -m app.cli ingest-statcan             # Canada Statistics Canada series
uv run python -m app.cli ingest-fso                  # Switzerland Federal Statistical Office series
uv run python -m app.cli ingest-snb                  # Switzerland National Bank series
uv run python -m app.cli ingest-censtatd             # Hong Kong Census and Statistics series
uv run python -m app.cli ingest-hkma                 # Hong Kong Monetary Authority series
uv run python -m app.cli intake-check                # rule 45: intake records against the catalog
uv run python -m app.cli request-log [--repeats N]   # what was asked of each supplier
uv run python -m app.cli publish [SERIES...]         # rule 45: staging to live, once checked
uv run python -m app.cli held-loads [--accept S]     # rule 41: loads that failed their checks
uv run python -m app.cli backup                      # the daily database backup
uv run python -m app.cli daily-check [--notify]      # rule 36: the doctor on its own schedule
uv run python -m app.cli doctor-selftest             # rule 36: every known fault must be caught
uv run python -m app.cli verify-coverage             # rule 45: compare the source with the records
uv run python -m app.cli intake-draft SERIES...      # rule 45: probe a new series, draft its record
uv run python -m app.cli ingest-boc                 # Canada Bank of Canada yields
uv run python -m app.cli ingest-abs                 # Australia Bureau of Statistics series
uv run python -m app.cli ingest-rba                 # Australia Reserve Bank tables
uv run python -m app.cli ingest-banxico              # Bank of Mexico: prices, loans, pay, yield
uv run python -m app.cli ingest-inegi                # INEGI, Mexico: producer prices, trade
uv run python -m app.cli ingest-boj                  # Bank of Japan: producer prices
uv run python -m app.cli ingest-trade-volumes        # goods volumes: Japan, US, Malaysia, Norway
uv run python -m app.cli ingest-mof                  # Japan Ministry of Finance: JGB yields
uv run python -m app.cli ingest-bis                  # BIS policy rates, exchange rates, credit
uv run python -m app.cli ingest-treasury             # Treasury debt, rates, interest
uv run python -m app.cli sync-taxonomy               # canonical codes, pillars and countries
uv run python -m app.cli build-calendar              # releases: previous, actual, next due
uv run python -m app.cli seed-benchmarks             # the 15 benchmark G20/GCC indicators
uv run python -m app.cli doctor [--fix]           # database health check and safe repair
uv run python -m app.cli prune-stale [--yes]         # remove series the catalog no longer lists
uv run python -m app.cli refresh [--force|--watch]  # the data refresh, for a scheduler
uv run python -m app.cli coverage-matrix --out FILE  # every country against every indicator (CSV)
uv run python -m app.cli gap-workbook --out FILE  # the same as an Excel file, with what is needed
uv run python -m app.cli analyst-pack --country JPN  # or --pair USDJPY, --commodity WTI
uv run python -m app.cli check-data                  # release-schedule check of every source
uv run python -m app.cli source-decision ...         # record, confirm or stage a source (rule 38)
uv run python -m app.cli source-history [--country]  # which source served each pair, and when
uv run python -m app.cli catalog-version             # scorecard and catalog versions (rule 20)
uv run python -m app.cli scorecard-bias              # the scorecard must show no directional bias

Ingest commands finish with the release-schedule check and exit non-zero when any series is
overdue or discontinued, so a scheduler surfaces it.
"""

import argparse
import contextlib
import logging
import os
import sqlite3
import sys
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from app.connectors.abs_api import AbsApiClient
from app.connectors.abs_gfs import GfsClient
from app.connectors.banxico import BanxicoClient
from app.connectors.base import REQUESTS_SENT
from app.connectors.bcb import BcbClient
from app.connectors.bea import BeaCalendarClient, BeaClient
from app.connectors.bis import BisCalendarClient
from app.connectors.bis_files import BisFileClient, BisOutageClient
from app.connectors.bls import BlsClient
from app.connectors.boc import BocClient
from app.connectors.boe import BoeClient
from app.connectors.boe_yields import BoeYieldClient
from app.connectors.boj import BojClient
from app.connectors.boj_real_trade import BojRealTradeClient
from app.connectors.bundesbank import BundesbankClient
from app.connectors.cbn import CbnClient
from app.connectors.censtatd import CensTatdClient
from app.connectors.census import CensusCalendarClient, CensusClient
from app.connectors.census_real_trade import CensusRealTradeClient
from app.connectors.cftc import CftcClient
from app.connectors.datagovmy import DataGovMyClient
from app.connectors.dosm import DosmClient
from app.connectors.ecb import EcbClient
from app.connectors.eia import EiaClient
from app.connectors.estat import EstatClient
from app.connectors.eurostat import EurostatCalendarClient, EurostatClient
from app.connectors.fred import FredClient
from app.connectors.fso import FsoClient
from app.connectors.hkma import HkmaClient
from app.connectors.imf import ImfClient
from app.connectors.indec import IndecClient
from app.connectors.inegi import InegiClient
from app.connectors.ledger import RequestLedger
from app.connectors.mlit import MlitClient
from app.connectors.mof import MofClient
from app.connectors.nbs import NbsClient
from app.connectors.nbu import NbuClient
from app.connectors.oecd import OecdClient
from app.connectors.ons import OnsCalendarClient, OnsClient
from app.connectors.pinksheet import PinkSheetClient
from app.connectors.policy import allowed, policy, supplier
from app.connectors.rba_csv import RbaCsvClient
from app.connectors.riksbank import RiksbankClient
from app.connectors.scb import ScbClient
from app.connectors.singstat import SingStatClient
from app.connectors.snb import SnbClient
from app.connectors.ssb import SsbClient
from app.connectors.statcan import StatcanClient
from app.connectors.statmd import StatmdClient
from app.connectors.statsnz import StatsNzClient
from app.connectors.throttle import Throttle, paused_text, pauses
from app.connectors.treasury import TreasuryClient
from app.connectors.worldbank import WorldBankClient
from app.connectors.wto import WtoClient
from app.core.config import get_settings
from app.data.benchmarks import BENCHMARK_SERIES
from app.data.candidates import CANDIDATES
from app.data.commodity_ids import PRICE_BY_ID
from app.data.macro_catalog import CATALOG, DEFAULT_OBSERVATION_START
from app.data.positioning_catalog import COT_CONTRACTS, DEFAULT_COT_START
from app.data.source_baseline import BASELINE
from app.data.trade_volume_ids import TRADE_VOLUME_BY_ID, TRADE_VOLUMES
from app.domain import contract
from app.domain.load_checks import REQUESTED_START
from app.domain.versioning import SCORECARD_VERSION, catalog_version
from app.jobs import (
    analyst_pack,
    build_calendar,
    carry_vintages,
    coverage_matrix,
    decide_sources,
    doctor,
    fetch_release_dates,
    fundamental_pack,
    gap_workbook,
    ingest_au,
    ingest_banxico,
    ingest_bea,
    ingest_bis,
    ingest_bls,
    ingest_boc,
    ingest_boe,
    ingest_boj,
    ingest_census,
    ingest_cftc,
    ingest_ecb,
    ingest_eia,
    ingest_estat,
    ingest_eurostat,
    ingest_fso,
    ingest_hk,
    ingest_imf,
    ingest_inegi,
    ingest_mlit,
    ingest_mof,
    ingest_national,
    ingest_oecd,
    ingest_ons,
    ingest_snb,
    ingest_staged,
    ingest_statcan,
    ingest_trade_volumes,
    ingest_treasury,
    ingest_worldbank,
    ingest_wto,
    lanes,
    market_pack,
    measure_candidates,
    promote,
    quant_pack,
    race,
    refresh,
    staged_check,
    sync_taxonomy,
    watchdog,
)
from app.jobs import source_health as source_health_job
from app.jobs.check_data import DataCheck, check_all, check_macro, check_positioning, format_report
from app.jobs.ingest_fred import ingest, prune, replaced_series, stale_series
from app.jobs.scorecard import bias_backtest, format_bias_report
from app.jobs.verify_coverage import verify_coverage
from app.stores.candidates import CandidateStore
from app.stores.db import get_engine, session_scope
from app.stores.jobs import BlockStore, JobStore
from app.stores.macro import MacroStore
from app.stores.migrate import upgrade_to_head
from app.stores.raw_zone import RawZone
from app.stores.release_dates import ReleaseDateStore
from app.stores.source_decisions import CONFIRMED, PROVISIONAL, SourceStore


def _migrate(_args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    print("Database is at the latest migration.")
    return 0


def _ingest_fred(args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.fred_api_key is None:
        print(
            "QUFIN_FRED_API_KEY is not set. Get a free key at "
            "https://fred.stlouisfed.org/docs/api/api_key.html",
            file=sys.stderr,
        )
        return 2
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "fred"]
    with (
        FredClient(
            settings.fred_api_key.get_secret_value(), settings.fred_base_url, raw=_raw_zone()
        ) as client,
        session_scope() as session,
    ):
        results = ingest(client, session, series_ids, args.start)
        removed = [] if args.series else prune(session)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} vintage rows" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<10} {status}")
    for series_id in removed:
        print(f"{series_id:<10} removed: no longer in the catalog")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_eia(args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.eia_api_key is None:
        print(
            "QUFIN_EIA_API_KEY is not set. Get a free key at https://www.eia.gov/opendata/",
            file=sys.stderr,
        )
        return 2
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "eia"]
    with (
        EiaClient(
            settings.eia_api_key.get_secret_value(), settings.eia_base_url, raw=_raw_zone()
        ) as client,
        session_scope() as session,
    ):
        results = ingest_eia.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<22} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_bea(args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.bea_api_key is None:
        print(
            "QUFIN_BEA_API_KEY is not set. Get a free key at https://apps.bea.gov/API/signup/",
            file=sys.stderr,
        )
        return 2
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "bea"]
    with (
        BeaClient(settings.bea_api_key.get_secret_value(), raw=_raw_zone()) as client,
        session_scope() as session,
    ):
        results = ingest_bea.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<22} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_census(args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.census_api_key is None:
        print(
            "QUFIN_CENSUS_API_KEY is not set. Get a free key at "
            "https://api.census.gov/data/key_signup.html",
            file=sys.stderr,
        )
        return 2
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "census"]
    with (
        CensusClient(settings.census_api_key.get_secret_value(), raw=_raw_zone()) as client,
        CensusCalendarClient(raw=_raw_zone()) as site,
        session_scope() as session,
    ):
        results = ingest_census.ingest(client, session, series_ids, args.start, site=site)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<34} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_ecb(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "ecb"]
    with EcbClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_ecb.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<36} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_treasury(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "treasury"]
    with TreasuryClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_treasury.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<26} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_oecd(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "oecd"]
    with OecdClient(raw=_raw_zone(), ledger=_ledger()) as client, session_scope() as session:
        results = ingest_oecd.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised months" if r.error is None else f"FAILED: {r.error}"
        if r.error and r.error.startswith("deferred:"):
            status = r.error.upper()[:9] + r.error[9:]
        print(f"{r.series_id:<20} {status}")
    _finish_report(checks)
    failed = [r for r in results if r.error and not r.error.startswith("deferred:")]
    return 0 if not failed and _all_usable(checks) else 1


def _ingest_imf(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "imf"]
    with ImfClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_imf.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised months" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<16} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _blocked_sources() -> dict[str, str]:
    """Suppliers that refused and have not been cleared by the owner (rule 28): source -> reason."""
    with session_scope() as session:
        kept = {source: row.reason for source, row in BlockStore(session).all().items()}
    # a refusal any program met, in a run or not, and the notices in force
    return pauses([c.source for c in CANDIDATES] + list(refresh.SOURCE_COMMAND)) | (
        Throttle().refusals() | kept
    )


def _clear_block(args: argparse.Namespace) -> int:
    """The owner has dealt with the cause of a supplier's refusal: calls to it may resume."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        blocked = BlockStore(session).clear(args.source)
        resting = Throttle().clear(args.source)
        if not blocked and not resting:
            print(f"{args.source} is not blocked")
            return 1
    print(f"{args.source} cleared: the next refresh may ask it again")
    return 0


def _limits(_args: argparse.Namespace) -> int:
    """Each supplier's limits, what was asked of it in the last day and whether it is resting."""
    used = Throttle().today()
    now = time.time()
    print(f"{'supplier':<12} {'asked 24h':>9}  {'most allowed':<36} {'at release':>10}  state")
    for source in sorted({supplier(s) for s in refresh.SOURCE_COMMAND} | set(used)):
        rules = policy(source)
        asked, until, refused = used.get(source, (0, 0.0, None))
        state = "REFUSED" if refused else ("resting" if until > now else "ok")
        pace = f"{int(rules.release_every.total_seconds() // 60)} min"
        print(f"{source:<12} {asked:>9}  {allowed(source):<36} {pace:>10}  {state}")
    return 0


def _pause(args: argparse.Namespace) -> int:
    """Record a supplier's notice (an outage, a holiday, a postponement), end it, or list them."""
    gate = Throttle()
    if args.source and args.end:
        print(f"{args.source}: " + ("notice ended" if gate.resume(args.source) else "no notice"))
        return 0
    if args.source:
        if not (args.until and args.reason):
            print("give --until and --reason, or --end", file=sys.stderr)
            return 2
        until = args.until if args.until.tzinfo else args.until.replace(tzinfo=UTC)
        if until <= datetime.now(UTC):
            print("--until is already past", file=sys.stderr)
            return 2
        gate.pause(args.source, args.reason, until.timestamp())
    noted = gate.paused()
    for name, notice in sorted(noted.items()):
        print(f"{name}: {paused_text(*notice)}")
    if not noted:
        print("no notice is in force")
    return 0


def _request_log(args: argparse.Namespace) -> int:
    """Per supplier and command: requests sent, how many asked the same thing again, and how many
    got no good answer. With --repeats, what was asked more than once by one process."""
    rows = Throttle().log(datetime.now(UTC).timestamp() - args.hours * 3600)
    groups: dict[tuple[str, str], list[tuple[int, str, int]]] = defaultdict(list)
    for r in rows:
        groups[(r.source, r.command)].append((r.pid, r.what, r.status))
    print(f"{'supplier':<12} {'command':<20} {'sent':>6} {'different':>9} {'failed':>6}")
    for (name, command), asked in sorted(groups.items()):
        different = len({what for _, what, _ in asked})
        failed = sum(not 200 <= status < 400 for *_, status in asked)
        print(f"{name:<12} {command:<20} {len(asked):>6} {different:>9} {failed:>6}")
    if args.repeats:
        again = Counter((r.pid, r.source, r.what) for r in rows)
        for (_, name, what), times in again.most_common(args.repeats):
            if times > 1:
                print(f"{times:>4} x {name} {what}")
    if not rows:
        print("no request recorded")
    return 0


def _blocks(_args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    blocked = _blocked_sources()
    for source, reason in sorted(blocked.items()):
        print(f"{source}: {reason}")
    if not blocked:
        print("no supplier is blocked")
    return 0


def _ingest_staged(args: argparse.Namespace) -> int:
    """Load the candidate sources without serving them (rule 38). Reported, never a failed run."""
    upgrade_to_head(get_engine())
    blocked = _blocked_sources()
    chosen = [
        c
        for c in CANDIDATES
        if args.source in (None, c.source)
        and (not args.only or c.id in args.only)
        and c.source not in blocked  # rule 28: a blocked supplier is not called
    ]
    if not chosen:
        print("no candidates: nothing is staged (rule 38, Bloc aggregator first)")
        return 0
    settings = get_settings()
    needed = {c.source for c in chosen}
    if "fred" in needed and settings.fred_api_key is None:
        print("QUFIN_FRED_API_KEY is not set: FRED candidates cannot be loaded", file=sys.stderr)
        return 2
    with contextlib.ExitStack() as stack:
        clients: dict[str, object] = {}
        if "imf" in needed:
            clients["imf"] = stack.enter_context(ImfClient(raw=_raw_zone()))
        if "fred" in needed and settings.fred_api_key is not None:
            clients["fred"] = stack.enter_context(
                FredClient(
                    settings.fred_api_key.get_secret_value(),
                    settings.fred_base_url,
                    raw=_raw_zone(),
                )
            )
        if "eurostat" in needed:
            clients["eurostat"] = stack.enter_context(EurostatClient(raw=_raw_zone()))
        if "oecd" in needed:
            clients["oecd"] = stack.enter_context(OecdClient(raw=_raw_zone(), ledger=_ledger()))
        if "bis" in needed:
            # Its download files while the service is down, as in `ingest-bis`.
            bis = stack.enter_context(BisOutageClient(raw=_raw_zone()))
            clients["bis"] = bis
        if "ecb" in needed:
            clients["ecb"] = stack.enter_context(EcbClient(raw=_raw_zone()))
        if "bls" in needed:
            bls_key = settings.bls_api_key
            clients["bls"] = stack.enter_context(
                BlsClient(bls_key.get_secret_value() if bls_key else None, raw=_raw_zone())
            )
        for national in (  # the producers' own trade volumes
            BojRealTradeClient,
            CensTatdClient,
            CensusRealTradeClient,
            DosmClient,
            OnsClient,
            SingStatClient,
            SsbClient,
            StatsNzClient,
        ):
            if national.source in needed:
                clients[national.source] = stack.enter_context(national(raw=_raw_zone()))
        session = stack.enter_context(session_scope())
        results = ingest_staged.ingest(clients, session, chosen, args.start)
    for r in results:
        status = (
            f"{r.rows} new or revised observations" if r.error is None else f"FAILED: {r.error}"
        )
        print(f"{r.series_id:<22} {status}")
    if isinstance(bis := clients.get("bis"), BisOutageClient) and bis.outage:
        print(BIS_FILES_NOTE)
    failed = sum(r.error is not None for r in results)
    print(f"staged: {len(results) - failed} of {len(results)} candidates loaded")
    return 0 if not failed else 1


def _copies(texts: list[str]) -> dict[str, str | None]:
    """COPY or COPY=LIVE: a staged copy, and the live series that repeats it."""
    pairs = (t.partition("=") for t in texts)
    return {copy: live or None for copy, _, live in pairs}


def _staged_check(args: argparse.Namespace) -> int:
    """What each staged copy holds that its live series does not. Changes nothing."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        copies = _copies(args.copies) or {
            s.meta.id: None for s in MacroStore(session).list_series(("staged",))
        }
        try:
            results = staged_check.check(session, copies)
        except (staged_check.CanaryError, ValueError) as exc:
            print(f"staged-check: stopped, no result: {exc}")
            return 2
    for r in results:
        print(r)
    held = sum(not r.safe for r in results)
    print(f"staged-check: proved itself; {len(results)} copies, {held} to hold")
    return 1 if held else 0


def _prune_staged(args: argparse.Namespace) -> int:
    """Remove the named staged series no candidate names any more, after a backup. Needs --yes."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        stale = ingest_staged.stale_staged(session)
        copies = _copies(args.copies)
        if not copies:
            print(f"staged series no candidate names: {len(stale)}")
            print("nothing removed; name the ones to remove, as COPY or COPY=LIVE")
            return 1 if stale else 0
        if unknown := sorted(set(copies) - set(stale)):
            print(f"refused: not staged, or still named by a candidate: {', '.join(unknown)}")
            return 2
        try:
            staged_check.refuse_loss(session, copies, args.accept)
            if not args.yes:
                print(f"{len(copies)} can be removed; run again with --yes to back up and remove")
                return 1
            backup = doctor.backup_database(session)
            removed = ingest_staged.prune_staged(session, copies, args.accept)
        except (staged_check.CanaryError, ValueError) as exc:
            print(f"refused, nothing removed: {exc}")
            return 2
        print(f"removed {removed} staged series; backup: {backup}")
    return 0


def _candidates(_args: argparse.Namespace) -> int:
    """Which candidate serves which pair, and what has been seen of it."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        store, sightings = MacroStore(session), CandidateStore(session)
        stored = {s.meta.id: s for s in store.list_series(("staged",))}
        print(f"{'candidate':<22} {'pair':<22} {'serves':<20} {'last period':<12} first reads")
        for c in CANDIDATES:
            row = stored.get(c.id)
            last = row.last_period.isoformat()[:7] if row and row.last_period else "not loaded"
            reads = len(sightings.measurable(c.id)) if row else 0
            print(f"{c.id:<22} {c.country + ' ' + c.concept:<22} {c.serves:<20} {last:<12} {reads}")
    return 0


def _measure_candidates(_args: argparse.Namespace) -> int:
    """Rule 38: each candidate's lag against the series that serves its pair. Records nothing."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        measured = measure_candidates.measure_all(session, CANDIDATES)
    print(
        f"{'candidate':<22} {'serves':<16} {'served':>6} {'candidate':>9}  "
        f"{'earlier (served/cand/level)':<27} {'verdict':<18} action"
    )
    for m in measured:
        if m.served_median is None:
            print(f"{m.candidate_id:<22} {m.serves:<16} no period published since staging yet")
            continue
        split = f"{m.served_wins}/{m.candidate_wins}/{m.level}"
        plus = "+" if m.bounded else " "  # at least: one side had not shown a period yet
        print(
            f"{m.candidate_id:<22} {m.serves:<16} {m.served_median:>5}d "
            f"{m.candidate_median:>7}d{plus} "
            f"{split:<27} {m.verdict:<18} {m.recommendation}"
        )
    waiting = sum(m.served_median is None for m in measured)
    print(f"{len(measured) - waiting} of {len(measured)} measured; {waiting} waiting for a release")
    return 0


def _decide_sources(args: argparse.Namespace) -> int:
    """Rule 38: what the measurement means for each provisional decision. --apply confirms only."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        outcomes = decide_sources.plan(session, CANDIDATES)
        print(f"{'candidate':<22} {'pair':<22} {'decision':<12} {'action':<12} why")
        for o in outcomes:
            c = o.candidate
            pair = f"{c.country} {c.concept}"
            print(f"{c.id:<22} {pair:<22} {o.status or '-':<12} {o.action:<12} {o.why}")
        counts = {a: sum(o.action == a for o in outcomes) for a in decide_sources.ACTIONS}
        print(", ".join(f"{n} {a}" for a, n in counts.items() if n))
        if args.apply:
            done = decide_sources.apply(session, outcomes)
            print(
                f"confirmed {len(done)} decisions in this database; to keep them for every "
                "database set status to confirmed in app/data/source_baseline.py"
            )
        elif counts[decide_sources.CONFIRM]:
            print("nothing recorded; run again with --apply to confirm them")
    return 0


def _promote_candidate(args: argparse.Namespace) -> int:
    """Move a winning staged candidate into the catalog series a reviewed pull request added."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        try:
            done = promote.promote(
                session, args.candidate, args.series, args.effective_from, reason=args.reason
            )
        except promote.PromotionError as exc:
            print(f"refused: {exc}")
            return 2
    print(
        f"{done.candidate_id} -> {done.series_id}: {done.observations} observations and "
        f"{done.sightings} first reads moved; {done.retired} is retired from {args.effective_from}"
    )
    return 0


def _carry_vintages(args: argparse.Namespace) -> int:
    """Move the older published figures of staged copies into their live series (rule 6)."""
    pairs = [tuple(p.split("=", 1)) for p in args.pairs]
    if any(len(p) != 2 for p in pairs):
        print("refused: write each pair as COPY=LIVE")
        return 2
    upgrade_to_head(get_engine())
    with session_scope() as session:
        try:
            done = carry_vintages.carry(session, pairs, apply=args.apply)
        except carry_vintages.CarryError as exc:
            print(f"refused, nothing changed: {exc}")
            return 2
    for d in done:
        print(
            f"{d.copy_id} -> {d.series_id}: {d.carried} older figures"
            f", {d.already_there} already there, {len(d.not_served)} in periods not served"
        )
    print(f"{'moved' if args.apply else 'would move'} {sum(d.carried for d in done)}")
    return 0


def _ingest_ons(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "ons"]
    with OnsClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_ons.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<16} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_estat(args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.japan_e_stat_api_key is None:
        print(
            "QUFIN_JAPAN_E_STAT_API_KEY is not set. Get a free application ID at "
            "https://www.e-stat.go.jp/en/mypage/view/api",
            file=sys.stderr,
        )
        return 2
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "estat"]
    with (
        EstatClient(settings.japan_e_stat_api_key.get_secret_value(), raw=_raw_zone()) as client,
        session_scope() as session,
    ):
        results = ingest_estat.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<18} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _source_health(args: argparse.Namespace) -> int:
    """Per supplier: failures, breaker, last success, last release check, owner (rule 37)."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        rows = source_health_job.source_health(session, date.today())
        print(source_health_job.format_health(rows))
    return 0


def _register_contract(args: argparse.Namespace) -> int:
    """Load the reviewed coverage declarations, break register and remediation records."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        counts = contract.register(session, catalog_version(session))
    print(
        f"declarations {counts['declarations']}, breaks {counts['breaks']}, "
        f"remediation rows {counts['remediations']}"
    )
    return 0


def _ingest_boc(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "boc"]
    with (
        BocClient(raw=_raw_zone()) as client,
        StatcanClient(raw=_raw_zone()) as older,
        session_scope() as session,
    ):
        results = ingest_boc.ingest(client, session, series_ids, args.start, earlier=older)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised days" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<20} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_abs(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "abs"]
    with (
        AbsApiClient(raw=_raw_zone()) as client,
        GfsClient(raw=_raw_zone()) as gfs,
        session_scope() as session,
    ):
        results = ingest_au.ingest_abs(client, session, series_ids, args.start, gfs=gfs)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_rba(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "rba"]
    with RbaCsvClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_au.ingest_rba(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_fso(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "fso"]
    with FsoClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_fso.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_snb(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "snb"]
    with SnbClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_snb.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_nbs(args: argparse.Namespace) -> int:
    from app.jobs import ingest_nbs

    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "nbs"]
    with NbsClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_nbs.ingest(client, session, series_ids, args.full)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_cb_yields(args: argparse.Namespace, source: str, client_type: type) -> int:
    from app.jobs import ingest_cb_yields

    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == source]
    with client_type(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_cb_yields.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_hk(args: argparse.Namespace, source: str, client_type: type) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == source]
    with client_type(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_hk.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _intake_check(args: argparse.Namespace) -> int:
    from app.jobs import intake_check

    problems = intake_check.static_problems()
    for p in problems:
        print(f"{p.series_id:<28} {p.detail}")
    print(f"intake-check: {len(problems)} problems")
    return 1 if problems else 0


def _probe_client(source: str) -> Any:
    from app.connectors.snb import SnbClient

    if source == "fred":
        settings = get_settings()
        if settings.fred_api_key is None:
            raise SystemExit("QUFIN_FRED_API_KEY is not set")
        return FredClient(
            settings.fred_api_key.get_secret_value(), settings.fred_base_url, raw=_raw_zone()
        )
    if source == "oecd":  # capped per hour, across every program that asks it (rule 28)
        return OecdClient(raw=_raw_zone(), ledger=_ledger())
    if source == "eia":
        settings = get_settings()
        if settings.eia_api_key is None:
            raise SystemExit("QUFIN_EIA_API_KEY is not set")
        return EiaClient(
            settings.eia_api_key.get_secret_value(), settings.eia_base_url, raw=_raw_zone()
        )
    if source == "wto":
        settings = get_settings()
        if settings.wto_api_key is None:
            raise SystemExit("QUFIN_WTO_API_KEY is not set")
        return WtoClient(settings.wto_api_key.get_secret_value(), raw=_raw_zone())
    if source == "banxico":
        settings = get_settings()
        if settings.banco_de_mexico_api_key is None:
            raise SystemExit("QUFIN_BANCO_DE_MEXICO_API_KEY is not set")
        return BanxicoClient(settings.banco_de_mexico_api_key.get_secret_value(), raw=_raw_zone())
    if source == "inegi":
        settings = get_settings()
        if settings.inegi_api_key is None:
            raise SystemExit("QUFIN_INEGI_API_KEY is not set")
        return InegiClient(settings.inegi_api_key.get_secret_value(), raw=_raw_zone())
    clients: dict[str, Any] = {
        "abs": GfsClient,
        "boe": BoeYieldClient,
        "boc": BocClient,
        "bundesbank": BundesbankClient,
        "mof": MofClient,
        "boj": BojClient,
        "rba": RbaCsvClient,
        **ingest_trade_volumes.CLIENTS,
        "nbs": NbsClient,
        "indec": IndecClient,
        "nbu": NbuClient,
        "statmd": StatmdClient,
        "cbn": CbnClient,
        "scb": ScbClient,
        "datagovmy": DataGovMyClient,
        "riksbank": RiksbankClient,
        "bcb": BcbClient,
        "ecb": EcbClient,
        "bis": BisFileClient,  # the whole history in one file; answers while the API is down
        "censtatd": CensTatdClient,
        "eurostat": EurostatClient,
        "hkma": HkmaClient,
        "imf": ImfClient,
        "ons": OnsClient,
        "singstat": SingStatClient,
        "statcan": StatcanClient,
        "statsnz": StatsNzClient,
        "snb": SnbClient,
        "fso": FsoClient,
        "worldbank": PinkSheetClient,  # the commodity prices; the yearly series are older
    }
    return clients[source](raw=_raw_zone())


def _verify_coverage(args: argparse.Namespace) -> int:
    """Read each recorded series at its source; compare with the record and with what is stored
    (rule 45)."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        lines, failures = verify_coverage(session, _probe_client, args.series)
    print("\n".join(lines))
    print(f"verify-coverage: {len(failures)} failures of {len(lines)}")
    return 1 if failures else 0


def _publish(args: argparse.Namespace) -> int:
    """Make new series live once every check passes, and write what is held into the record."""
    from app.domain.intake import save_records
    from app.jobs import publish

    upgrade_to_head(get_engine())
    failures, filled = 0, {}
    with session_scope() as session:
        for series_id in args.series or publish.waiting(session):
            done = publish.publish(session, series_id, _today())
            if done.record is not None:
                filled[series_id] = done.record
                print(f"{series_id:<28} published")
                continue
            failures += 1
            for problem in done.problems:
                print(f"{series_id:<28} NOT PUBLISHED: {problem}")
    if filled:
        save_records(filled)
    print(f"publish: {len(filled)} published, {failures} not")
    return 1 if failures else 0


def _held_loads(args: argparse.Namespace) -> int:
    """List the loads held for review; `--accept` or `--reject` one, with a reason."""
    from app.stores.held_loads import ACCEPTED, REJECTED, HeldLoadStore

    upgrade_to_head(get_engine())
    with session_scope() as session:
        store = HeldLoadStore(session)
        series_id = args.accept or args.reject
        if series_id:
            if not args.reason:
                print('give the reason: --reason "..." (rule 26)')
                return 1
            found = store.decide(series_id, ACCEPTED if args.accept else REJECTED, args.reason)
            if not found:
                print(f"{series_id}: no load is held")
                return 1
            print(
                f"{series_id}: accepted; the next load that agrees with it is written"
                if args.accept
                else f"{series_id}: rejected; the stored data stays"
            )
            return 0
        rows = store.open()
        for row in rows:
            print(f"{row.series_id:<28} held {row.held_on}: {row.detail}")
        print(f"held-loads: {len(rows)} waiting for review")
    return 0


def _daily_check(args: argparse.Namespace) -> int:
    """The doctor on its own schedule, independent of ingestion (rule 36)."""
    from app.jobs import daily_check

    upgrade_to_head(get_engine())
    with session_scope() as session:
        result = daily_check.run(
            session, _today(), _probe_client, lambda text: print(text, flush=True)
        )
    if args.notify and result.alerts:
        daily_check.notify(result.alerts)
    return 1 if result.errors else 0


def _doctor_selftest(_args: argparse.Namespace) -> int:
    from app.jobs import doctor_selftest

    missed = doctor_selftest.run()
    for name in doctor_selftest.FAULTS:
        print(f"{name:<34} {'MISSED' if name in missed else 'caught'}")
    print(f"doctor-selftest: {len(missed)} faults missed of {len(doctor_selftest.FAULTS)}")
    return 1 if missed else 0


def _intake_draft(args: argparse.Namespace) -> int:
    """Probe new series and write the fields only the source can give: the offered first, last and
    frequency, the missing periods and the declaration. `publish` fills in what is held. The
    fields a person must find (search for older data, reasons, terms, other series, breaks) stay
    empty, so `intake-check` fails until they are written (rule 45)."""
    import csv

    from app.domain.contract import DECLARATIONS
    from app.domain.intake import COLUMNS, RECORDS, load_records
    from app.jobs import probe as probe_job

    existing = load_records()
    rows: list[dict[str, str]] = []
    decls: list[list[str]] = []
    clients: dict[str, Any] = {}
    for series_id in args.series:
        source = probe_job.source_of(series_id)
        if source is None:
            print(f"{series_id}: no probe for its source; add one to app/jobs/probe.py")
            return 1
        if series_id in existing:
            print(f"{series_id}: a record exists; edit it by hand")
            continue
        client = clients.setdefault(source, _probe_client(source))
        got = probe_job.probe(series_id, client)
        row = dict.fromkeys(COLUMNS, "")
        row.update(
            series_id=series_id,
            date_checked=_today().isoformat(),
            offered_first=got.first.isoformat(),
            offered_first_in_scope=got.first_in_scope.isoformat(),
            offered_last=got.last.isoformat(),
            frequency=got.frequency,
            missing_periods=str(len(got.missing)),
        )
        rows.append(row)
        decls.append([series_id, row["offered_first_in_scope"], row["offered_last"], got.frequency])
        print(f"{series_id}: offered {got.first}..{got.last}, {len(got.missing)} missing")
    for client in clients.values():
        client.close()
    if args.write and rows:
        new = not RECORDS.exists()
        with RECORDS.open("a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\r\n")
            if new:
                writer.writeheader()
            writer.writerows(rows)
        with DECLARATIONS.open("a", newline="", encoding="utf-8") as fh:
            declared = csv.writer(fh, lineterminator="\r\n")
            for d in decls:
                declared.writerow(
                    [*d, _today().isoformat(), "docs/intake-records.csv: rule 45 intake record"]
                )
        print(f"wrote {len(rows)} draft records; fill in the empty fields")
    return 0


def _ingest_censtatd(args: argparse.Namespace) -> int:
    return _ingest_hk(args, "censtatd", CensTatdClient)


def _ingest_hkma(args: argparse.Namespace) -> int:
    return _ingest_hk(args, "hkma", HkmaClient)


def _ingest_statcan(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "statcan"]
    with StatcanClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_statcan.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_mlit(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "mlit"]
    with MlitClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_mlit.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<16} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_mof(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "mof"]
    with MofClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_mof.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<16} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_boe(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "boe"]
    with (
        BoeClient(raw=_raw_zone()) as client,
        BoeYieldClient(raw=_raw_zone()) as yields,
        session_scope() as session,
    ):
        results = ingest_boe.ingest(client, session, series_ids, args.start, yields=yields)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<16} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_eurostat(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "eurostat"]
    with EurostatClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_eurostat.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised months" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<18} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_worldbank(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "worldbank"]
    prices = [sid for sid in series_ids if sid in PRICE_BY_ID]
    yearly = [sid for sid in series_ids if sid not in PRICE_BY_ID]
    with (
        WorldBankClient(raw=_raw_zone()) as client,
        PinkSheetClient(raw=_raw_zone()) as sheet,
        session_scope() as session,
    ):
        results = ingest_worldbank.ingest(client, session, yearly, args.start) if yearly else []
        if prices:
            results += ingest_worldbank.ingest_prices(sheet, session, prices, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_wto(args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.wto_api_key is None:
        print(
            "QUFIN_WTO_API_KEY is not set. Get a free key at https://apiportal.wto.org/products",
            file=sys.stderr,
        )
        return 2
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "wto"]
    with (
        WtoClient(settings.wto_api_key.get_secret_value(), raw=_raw_zone()) as client,
        session_scope() as session,
    ):
        results = ingest_wto.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<24} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_bcb(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "bcb"]
    with BcbClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_national.ingest_bcb(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised months" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_singstat(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "singstat"]
    with SingStatClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_national.ingest_singstat(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_statsnz(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "statsnz"]
    with StatsNzClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_national.ingest_statsnz(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_datagovmy(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "datagovmy"]
    with DataGovMyClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_national.ingest_datagovmy(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_scb(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "scb"]
    with ScbClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_national.ingest_scb(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_banxico(args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.banco_de_mexico_api_key is None:
        print(
            "QUFIN_BANCO_DE_MEXICO_API_KEY is not set. Get a free token at "
            "https://www.banxico.org.mx/SieAPIRest/service/v1/token?locale=en",
            file=sys.stderr,
        )
        return 2
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "banxico"]
    with (
        BanxicoClient(
            settings.banco_de_mexico_api_key.get_secret_value(), raw=_raw_zone()
        ) as client,
        session_scope() as session,
    ):
        results = ingest_banxico.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<24} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_inegi(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "inegi"]
    with _probe_client("inegi") as client, session_scope() as session:
        results = ingest_inegi.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<28} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_boj(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "boj"]
    with BojClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_boj.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_trade_volumes(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    wanted = args.series or [s.id for s in TRADE_VOLUMES]
    unknown = [sid for sid in wanted if sid not in TRADE_VOLUME_BY_ID]
    if unknown:
        print(f"not trade volumes: {', '.join(unknown)}", file=sys.stderr)
        return 2
    results = []
    with session_scope() as session:
        for source, new_client in ingest_trade_volumes.CLIENTS.items():
            ids = [sid for sid in wanted if TRADE_VOLUME_BY_ID[sid].source == source]
            if not ids:
                continue
            with new_client(raw=_raw_zone()) as client:
                results += ingest_trade_volumes.ingest(client, session, ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<20} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_national_cpi(args: argparse.Namespace, source: str, make: type, run: Callable) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == source]
    with make(raw=_raw_zone()) as client, session_scope() as session:
        results = run(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_statmd(args: argparse.Namespace) -> int:
    return _ingest_national_cpi(args, "statmd", StatmdClient, ingest_national.ingest_statmd)


def _ingest_cbn(args: argparse.Namespace) -> int:
    return _ingest_national_cpi(args, "cbn", CbnClient, ingest_national.ingest_cbn)


def _ingest_nbu(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "nbu"]
    with NbuClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_national.ingest_nbu(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_indec(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "indec"]
    with IndecClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_national.ingest_indec(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<14} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


BIS_FILES_NOTE = "NOTE: the BIS service is down; its download files were read instead"


def _ingest_bis(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "bis"]
    source = BisFileClient if args.files else BisOutageClient
    with source(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_bis.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<22} {status}")
    if isinstance(client, BisOutageClient) and client.outage:
        print(BIS_FILES_NOTE)
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_cftc(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    symbols = [s.upper() for s in args.symbols] or [c.symbol for c in COT_CONTRACTS]
    with CftcClient(raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_cftc.ingest(client, session, symbols, args.start, args.full)
        checks = check_positioning(session, _today())
    for r in results:
        status = f"{r.rows} weekly reports" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.symbol:<8} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


def _ingest_bls(args: argparse.Namespace) -> int:
    settings = get_settings()
    upgrade_to_head(get_engine())
    series_ids = args.series or [s.id for s in CATALOG if s.source == "bls"]
    bls_key = getattr(settings, "bls_api_key", None)
    api_key = bls_key.get_secret_value() if bls_key is not None else None
    if api_key is None:
        print(
            "Note: no BLS registration key; anonymous access is capped at 25 queries/day "
            "and 10 years per request. Get a free key at "
            "https://data.bls.gov/registrationEngine/",
            file=sys.stderr,
        )
    with BlsClient(api_key=api_key, raw=_raw_zone()) as client, session_scope() as session:
        results = ingest_bls.ingest(client, session, series_ids, args.start)
        checks = _release_check(session)
    for r in results:
        status = f"{r.rows} new or revised periods" if r.error is None else f"FAILED: {r.error}"
        print(f"{r.series_id:<18} {status}")
    _finish_report(checks)
    return 0 if all(r.error is None for r in results) and _all_usable(checks) else 1


DEFER_CHECKS_ENV = "QUFIN_DEFER_RELEASE_CHECK"


def _deferred() -> bool:
    """True when the data refresh job runs this command: it runs one release check at the end of
    its run instead of one (about three minutes) after every source."""
    return os.environ.get(DEFER_CHECKS_ENV) == "1"


def _release_check(session: Session) -> list[DataCheck]:
    return [] if _deferred() else check_macro(session, _today())


def _finish_report(checks: list[DataCheck]) -> None:
    """What every ingest ends with (rules 2 and 36): the release report and the doctor line."""
    if _deferred():
        return
    print()
    print(format_report(checks))
    _doctor_summary()


def _doctor_summary() -> None:
    """One line after every ingest (Rule 36): the quick checks, without any repair."""
    with session_scope() as session:
        report = doctor.run(session, _today(), quick=True)
    print(
        f"doctor: {len(report.errors)} errors, {len(report.warnings)} warnings "
        "(uv run python -m app.cli doctor for the list)"
    )


def _prune_stale(args: argparse.Namespace) -> int:
    """Remove the series the catalog no longer lists, after a backup. The doctor only reports them
    (rule 36); removing data is a decision, so it needs --yes."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        replaced = replaced_series(session)
        for old, new in sorted(replaced.items()):
            print(f"kept {old}: {new} replaced it, so it is retired, not deleted (rule 16)")
        stale = [i for i in stale_series(MacroStore(session)) if i not in replaced]
        if not stale:
            print("no stale series")
            return 0
        print("stale series: " + ", ".join(stale))
        if not args.yes:
            print("nothing removed; run again with --yes to back up the database and remove them")
            return 1
        backup = doctor.backup_database(session)
        removed = prune(session)
        print(f"removed {len(removed)} series; backup: {backup}")
    return 0


def _doctor(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        report = doctor.run(session, _today(), fix=args.fix, quick=args.quick)
    print(doctor.format_report(report))
    if args.gaps:
        with session_scope() as session:
            print()
            print(doctor.format_gaps(doctor.unpopulated_pairs(session)))
    return 0 if not report.errors else 1


def _refresh(args: argparse.Namespace) -> int:
    """One tick, or with `--watch` ticks until stopped, sleeping to the next release moment or
    quarter of an hour, so a series is asked at the minute its publisher releases it and not
    before."""
    if not args.watch:
        return _refresh_tick(args)
    upgrade_to_head(get_engine())
    settings = get_settings()
    stale = settings.refresh_run_timeout_seconds
    with refresh.single_instance(refresh.LOCK_FILE, stale) as held:
        if not held:
            print("refresh: another refresh is running; nothing started")
            return 0
        with session_scope() as session:
            JobStore(session).interrupt("scheduler")  # we hold the lock: any left open is dead
            factory = sessionmaker(session.get_bind(), expire_on_commit=False)
        running = lanes.Lanes(factory, settings, after=_after_lanes)
        try:
            while True:
                wait = refresh.WATCH_TICK.total_seconds()
                try:
                    os.utime(refresh.LOCK_FILE)  # alive: the lock must not age out under us
                    wait = _watch_tick(running)
                except Exception as exc:
                    print(f"refresh: FAILED {type(exc).__name__}: {str(exc)[:300]}")
                print(f"refresh: next look in {wait:.0f} s", flush=True)
                time.sleep(wait)
        except KeyboardInterrupt:
            print("refresh: stopped")
            return 0


_racing: dict[datetime, threading.Thread] = {}


def _race_sources() -> dict[str, "race.Latest"]:
    """The BLS API and FRED as the race asks them: each takes and returns FRED's series ids."""
    settings = get_settings()
    found: dict[str, race.Latest] = {}
    if settings.bls_api_key is not None:
        key = settings.bls_api_key.get_secret_value()

        def bls(wanted: list[str]) -> dict[str, date]:
            ids = {race.RIVALS[i]: i for i in wanted}
            with BlsClient(key, urgent=True) as client:
                newest = client.latest_periods(list(ids), _today().year)
            return {ids[i]: day for i, day in newest.items() if i in ids}

        found["bls"] = bls
    if settings.fred_api_key is not None:
        fred_key = settings.fred_api_key.get_secret_value()

        def fred(wanted: list[str]) -> dict[str, date]:
            with FredClient(fred_key, settings.fred_base_url, urgent=True) as client:
                newest = {i: client.latest_period(i) for i in wanted}
            return {i: day for i, day in newest.items() if day is not None}

        found["fred"] = fred
    return found


def _start_races(factory: sessionmaker[Session], now: datetime) -> None:
    with factory() as session:
        releases = race.due(session, now)
    for at, entries in releases.items():
        if at not in _racing:  # once a release; its results are kept, so a restart resumes it
            thread = threading.Thread(
                target=race.run, args=(factory, entries, _race_sources()), daemon=True
            )
            _racing[at] = thread
            thread.start()
            print(f"refresh: racing {len(entries)} series due {at:%H:%M} UTC")


def _race_report(_args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        print(race.report(session))
    return 0


def _watch_tick(running: "lanes.Lanes") -> float:
    """Start what is due and free, leave a heartbeat, and report what missed its deadline. The
    watcher itself asks no supplier, so none can stop this from happening. Returns the sleep."""
    from app.jobs import daily_check, run_log
    from app.stores.held_loads import beat

    now = datetime.now(UTC)
    try:
        for source, release in running.tick(_today(), now):
            print(f"refresh: asking {source} ({'release' if release else 'routine'})")
    except Exception as exc:  # the watchdog below still reports what is missing
        print(f"refresh: FAILED to start lanes {type(exc).__name__}: {str(exc)[:300]}")
    try:
        _start_races(running.factory, now)
    except Exception as exc:
        print(f"refresh: FAILED to start a race {type(exc).__name__}: {str(exc)[:300]}")
    with session_scope() as session:
        beat(session, refresh.HEARTBEAT)
        beat(session, refresh.WATCHER, refresh.series_list_version())
        if pages := watchdog.newly_late(session, now) + run_log.newly(session, now):
            daily_check.notify(pages)
            print("\n".join(f"  ! {page}" for page in pages))
        return refresh.seconds_to_next_tick(session, datetime.now(UTC))


def _after_lanes() -> None:
    """What a run ends with, once for all the lanes that finished: the release check, the
    publishers' dates and the calendar."""
    try:
        done = refresh.subprocess_executor(
            refresh.Step(refresh.CHECK_COMMAND, "release check", ()),
            get_settings().refresh_step_timeout_seconds,
        )
        print(f"refresh: release check {done.status}")
        _fetch_release_dates_if_due()
        with session_scope() as session:
            build_calendar.build(session, _today())
    except Exception as exc:
        print(f"refresh: FAILED after the lanes {type(exc).__name__}: {str(exc)[:300]}")


def _refresh_tick(args: argparse.Namespace) -> int:
    """One look at what is due, then a heartbeat: the daily check notices when these stop."""
    from app.stores.held_loads import beat

    status = _refresh_due(args)
    with session_scope() as session:
        beat(session, refresh.HEARTBEAT)
        beat(session, refresh.WATCHER, refresh.series_list_version())
    return status


def _backup(_args: argparse.Namespace) -> int:
    """One daily backup, checked, then a heartbeat with where it went."""
    from app.jobs import backup
    from app.stores.held_loads import beat

    settings = get_settings()
    try:
        made = backup.run(
            settings.database_url,
            settings.backup_local_dir,
            settings.backup_dir,
            private=analyst_pack.ROOT / "private",
        )
    except (OSError, sqlite3.Error, backup.BackupError) as exc:
        print(f"backup: FAILED {type(exc).__name__}: {exc}")
        return 1
    upgrade_to_head(get_engine())
    with session_scope() as session:
        beat(session, backup.JOB, made.as_json())
    second = made.off_machine or made.problem or "none set (QUFIN_BACKUP_DIR)"
    print(f"backup: {made.file} ({made.megabytes} MB) in {made.folder}; second copy: {second}")
    return 1 if made.problem else 0


def _refresh_due(args: argparse.Namespace) -> int:
    """The data refresh, run from the command line so a scheduler can start it every 15 minutes.
    It is the same plan and run as the admin panel's button, outside the API server: a server
    restart or a sleeping machine no longer interrupts it half way. It asks only for series that
    are due and not asked too recently (rules 28 and 35); `--force` ignores that wait. A tick with
    nothing to do starts no run, so the panel's history holds only real work."""
    upgrade_to_head(get_engine())
    settings = get_settings()
    lock = refresh.LOCK_FILE
    with refresh.single_instance(lock, settings.refresh_run_timeout_seconds) as held:
        if not held:
            print("refresh: another refresh is running; nothing started")
            return 0
        now = datetime.now(UTC)
        with session_scope() as session:
            jobs = JobStore(session)
            jobs.interrupt("scheduler", now)  # we hold the lock: any left open is dead
            if jobs.running(timedelta(seconds=settings.refresh_run_timeout_seconds), now):
                print("refresh: another refresh is running; nothing started")
                return 0
            steps = refresh.plan(session, settings, _today(), now=now, force=args.force)
            if not any(step.skip_reason is None for step in steps):
                skipped = [f"{s.source}: {s.skip_reason}" for s in steps if s.skip_reason]
                print("refresh: nothing due" + (f" ({'; '.join(skipped)})" if skipped else ""))
                return 0
            refresh.record_attempts(session, steps, now)
            run = jobs.start(refresh.JOB, "scheduler", now)
            jobs.set_steps(run.id, refresh.summarize_steps(steps))
            factory = sessionmaker(session.get_bind(), expire_on_commit=False)
        print(f"refresh: {len(steps)} steps")
        refresh.execute(
            run.id,
            factory,
            steps,
            step_timeout=settings.refresh_step_timeout_seconds,
            budget_seconds=settings.refresh_run_timeout_seconds * 0.9,
        )
        with session_scope() as session:
            done = JobStore(session).get(run.id)
        _fetch_release_dates_if_due()
        with session_scope() as session:
            # What landed turns scheduled releases into released ones and schedules the next.
            build_calendar.build(session, _today())
    for step in done.steps if done else []:
        print(f"  {step.command:<18}{step.status:<10}{step.detail}")
    print(f"refresh: {done.status if done else 'unknown'}")
    return 0 if done and done.status == "succeeded" else 1


def _coverage_matrix(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        cells = coverage_matrix.build(session, _today())
    print(coverage_matrix.format_summary(coverage_matrix.summarize(cells)))
    if args.out:
        coverage_matrix.write_csv(cells, Path(args.out))
        print(f"coverage matrix: wrote {len(cells)} rows to {args.out}")
    return 0


def _gap_workbook(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        cells = coverage_matrix.build(session, _today())
        staged = {s.meta.id for s in MacroStore(session).list_series(("staged",))}
    if args.check:
        problems = gap_workbook.check(Path(args.check), cells)
        for problem in problems:
            print(f"gap workbook: {problem}")
        print(f"gap workbook: {len(problems)} differences from the database")
        return 1 if problems else 0
    for note in gap_workbook.stale_notes(cells, gap_workbook.read_notes()):
        print(f"gap workbook: no longer missing, remove its note: {note.subject} {note.indicator}")
    gap_workbook.build(cells, staged, _today()).save(args.out)
    done = gap_workbook.totals(cells)
    if args.record:
        gap_workbook.record_history(done, _today())
    print(
        f"gap workbook: wrote {args.out}: {done.indicators} indicators, {done.held} pairs in "
        f"QuFin, {done.needed} still needed; main currencies {done.fx_main_held} and "
        f"{done.fx_main_needed}"
    )
    return 0


def _analyst_pack(args: argparse.Namespace) -> int:
    """Write a pack of dated numbers, or check a brief against one. It never changes the data."""
    if args.check:
        if not args.pack:
            print("analyst pack: --check needs --pack FILE")
            return 2
        brief, pack = (Path(f).read_text(encoding="utf-8") for f in (args.check, args.pack))
        problems = analyst_pack.check_brief(brief, pack)
        for p in problems:
            print(f"analyst pack: line {p.line}: {p.number} is not in the pack: {p.text}")
        print(f"analyst pack: {len(problems)} numbers without support")
        return 1 if problems else 0
    with session_scope() as session:
        analyst_pack.read_only(session)
        try:
            if args.country:
                place = analyst_pack.find_country(args.country)
                name, text = place.iso3, analyst_pack.country_pack(session, place, _today())
            elif args.pair:
                pair = market_pack.find_pair(args.pair)
                name, text = pair.code, market_pack.pair_pack(session, pair, _today())
            elif args.commodity:
                view = market_pack.find_commodity(args.commodity)
                name, text = view.code, market_pack.commodity_pack(session, view, _today())
            elif args.fundamental:
                place = analyst_pack.find_country(args.fundamental)
                text = fundamental_pack.fundamental_pack(session, place, _today())
                name = f"{place.iso3}-fundamental"
            elif args.scorecard:
                name, text = "scorecard", quant_pack.scorecard_pack(session, _today())
            else:
                name, text = "coverage", analyst_pack.coverage_pack(session, _today())
        except ValueError as exc:
            print(f"analyst pack: {exc}")
            return 2
    default = analyst_pack.RESEARCH / "packs" / f"{_today().isoformat()}-{name}.md"
    target = Path(args.out) if args.out else default
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"analyst pack: wrote {target} ({len(text.split())} words)")
    return 0


def _discover(args: argparse.Namespace) -> int:
    """The discovery probe (rule 34): what each source publishes, against what QuFin holds. It
    stores nothing."""
    from app.connectors.bis import BisClient
    from app.connectors.ecb import EcbClient
    from app.connectors.eurostat import EurostatClient
    from app.connectors.oecd import OecdClient
    from app.jobs import discover

    upgrade_to_head(get_engine())
    with (
        OecdClient(raw=_raw_zone(), ledger=_ledger()) as oecd,
        EurostatClient(raw=_raw_zone()) as eurostat,
        BisClient(raw=_raw_zone()) as bis,
        EcbClient(raw=_raw_zone()) as ecb,
        session_scope() as session,
    ):
        findings = discover.sweep(
            {"oecd": oecd, "eurostat": eurostat, "bis": bis, "ecb": ecb},
            session,
            args.concept,
            _today(),
        )
    print(discover.format_report(findings))
    if args.out:
        discover.write_csv(findings, Path(args.out))
        print(f"wrote {len(findings)} rows to {args.out}")
    return 0


def _check_data(_args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        checks = check_all(session, _today())
    print(format_report(checks))
    return 0 if _all_usable(checks) else 1


def _source_decision(args: argparse.Namespace) -> int:
    """Rule 38: record that a series serves a pair from a date, confirm a provisional decision,
    or stage a candidate. A change retires the previous series (rule 16)."""
    upgrade_to_head(get_engine())
    with session_scope() as session:
        sources = SourceStore(session)
        if args.baseline:
            applied = confirmed = 0
            for b in BASELINE:
                history = sources.history(b.country, b.concept)
                if history and history[-1].effective_to is None:
                    if history[-1].series_id == b.series_id:
                        if b.status == CONFIRMED and history[-1].status != CONFIRMED:
                            sources.confirm(b.country, b.concept)
                            confirmed += 1
                        continue
                elif not history and b.predecessor is not None:
                    p = b.predecessor
                    sources.decide(
                        b.country,
                        b.concept,
                        p.series_id,
                        p.source,
                        p.effective_from,
                        reason=p.reason,
                    )
                sources.decide(
                    b.country,
                    b.concept,
                    b.series_id,
                    b.source,
                    b.effective_from,
                    reason=b.reason,
                    status=b.status,
                )
                applied += 1
            print(
                f"baseline: {applied} decisions recorded, {len(BASELINE) - applied} already there, "
                f"{confirmed} confirmed"
            )
            return 0
        if args.stage:
            sources.stage(args.stage)
            print(f"staged {args.stage}: loaded and timed, never served or scored")
            return 0
        if args.confirm:
            sources.confirm(args.country, args.concept)
            print(f"confirmed the source of {args.country} {args.concept}")
            return 0
        if not (args.series and args.source and args.reason):
            print("a decision needs --series, --source and --reason")
            return 2
        try:
            decision = sources.decide(
                args.country,
                args.concept,
                args.series,
                args.source,
                args.effective_from or _today(),
                reason=args.reason,
                status=PROVISIONAL if args.provisional else CONFIRMED,
            )
        except ValueError as exc:
            print(f"refused: {exc}")
            return 2
        print(f"{decision.country} {decision.concept}: {decision.series_id} ({decision.status})")
        print(f"from {decision.effective_from}; catalog version {catalog_version(session)}")
    return 0


def _source_history(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        decisions = [
            d for d in SourceStore(session).all() if not args.country or d.country == args.country
        ]
    for d in decisions:
        until = d.effective_to.isoformat() if d.effective_to else "now"
        print(
            f"{d.country} {d.concept}: {d.series_id} [{d.source}] "
            f"{d.effective_from} -> {until} ({d.status}) {d.reason}"
        )
    if not decisions:
        print("no source decisions: every pair is served by its catalog series")
    return 0


def _catalog_version(_args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        print(f"scorecard {SCORECARD_VERSION}, catalog {catalog_version(session)}")
    return 0


def _scorecard_bias(args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        report = bias_backtest(session, args.start, args.end)
    print(format_bias_report(report))
    return 0 if report.passed else 1


def _sync_taxonomy(_args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        result = sync_taxonomy.sync(session)
    print(f"{result.countries} countries; {result.series} series coded, {result.changed} changed")
    if result.uncoded:
        print(f"NO CODE for {len(result.uncoded)} series: {', '.join(result.uncoded)}")
    return 1 if result.uncoded else 0


RELEASE_DATES_EVERY = timedelta(hours=24)


def _fetch_release_dates(_args: argparse.Namespace) -> int:
    """Read the release dates the suppliers publish: FRED's release dates (taken from the
    agencies' calendars) and Eurostat's euro indicators calendar. The next calendar build uses
    them in place of dates estimated from the usual lag."""
    upgrade_to_head(get_engine())
    settings = get_settings()
    fred = (
        FredClient(settings.fred_api_key.get_secret_value(), settings.fred_base_url)
        if settings.fred_api_key is not None
        else None
    )
    if fred is None:
        print("QUFIN_FRED_API_KEY is not set: FRED release dates are not fetched", file=sys.stderr)
    with (
        EurostatCalendarClient() as eurostat,
        BeaCalendarClient() as bea,
        CensusCalendarClient() as census,
        OnsCalendarClient() as ons,
        BisCalendarClient() as bis,
        session_scope() as session,
    ):
        result = fetch_release_dates.fetch(
            session, _today(), fred, eurostat, bea, census=census, ons=ons, bis=bis
        )
    if fred is not None:
        fred.close()
    for (source, name), count in sorted(result.stored.items()):
        print(f"{source:9} {name[:60]:60} {count} dates")
    for line in result.failed:
        print(f"failed: {line}", file=sys.stderr)
    return 1 if result.failed and not result.stored else 0


def _fetch_release_dates_if_due() -> None:
    """Once a day, as part of the refresh. A failure never stops the refresh: the calendar keeps
    the dates it has."""
    try:
        with session_scope() as session:
            last = ReleaseDateStore(session).last_fetched()
        if last is None or datetime.now(UTC) - last >= RELEASE_DATES_EVERY:
            _fetch_release_dates(argparse.Namespace())
    except Exception as exc:
        print(f"release dates: not fetched ({type(exc).__name__})", file=sys.stderr)


def _build_calendar(_args: argparse.Namespace) -> int:
    upgrade_to_head(get_engine())
    with session_scope() as session:
        result = build_calendar.build(session, _today())
    print(f"calendar: {result.released} released events, {result.scheduled} scheduled")
    with session_scope() as session:
        unmatched = build_calendar.unmatched(session, "eurostat", _today())
        moved, unlisted = build_calendar.date_changes(session, _today())
    for (source, name, new), old in sorted(moved.items()):
        print(f"moved by the publisher's calendar: {source} {name}, {old} to {new}")
    for (source, name), days in sorted(unlisted.items()):
        listed = ", ".join(map(str, days))
        print(f"WARNING: {source} {name}: the fetched calendar does not list {listed}")
    # one line per release, so the mapping can be filled one at a time
    for name, ids in sorted(unmatched.items()):
        print(f"no Eurostat calendar release for {name}: {', '.join(ids)}")
    return 0


def _seed_benchmarks(_args: argparse.Namespace) -> int:
    """Code the benchmark indicators and show each one's latest real value."""
    upgrade_to_head(get_engine())
    missing = 0
    with session_scope() as session:
        sync_taxonomy.sync(session)
        store = MacroStore(session)
        for series_id in BENCHMARK_SERIES:
            meta = store.get_series(series_id)
            last = store.last_period(series_id)
            if meta is None or last is None:
                print(f"NOT LOADED  {series_id}: run its ingest command first")
                missing += 1
                continue
            value = store.as_of(series_id, None, start=last)[-1].value
            print(f"{meta.canonical_code:<48} {last}  {value}  {meta.units}")
    return 1 if missing else 0


def _ledger() -> RequestLedger | None:
    path = get_settings().request_ledger_path
    return RequestLedger(path) if path else None


def _raw_zone() -> RawZone | None:
    raw_dir = get_settings().raw_dir
    return RawZone(raw_dir) if raw_dir else None


def _today() -> date:
    return datetime.now(UTC).date()


def _all_usable(checks: list[DataCheck]) -> bool:
    return all(c.status.freshness.usable for c in checks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("migrate", help="apply database migrations").set_defaults(func=_migrate)

    fred = sub.add_parser("ingest-fred", help="ingest FRED/ALFRED series with all vintages")
    fred.add_argument("series", nargs="*", help="series IDs (default: the whole catalog)")
    fred.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first observation date (default {DEFAULT_OBSERVATION_START})",
    )
    fred.set_defaults(func=_ingest_fred)

    eia = sub.add_parser("ingest-eia", help="ingest EIA weekly petroleum (oil) series")
    eia.add_argument("series", nargs="*", help="EIA series ids (default: every catalog EIA series)")
    eia.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first week to load (default {DEFAULT_OBSERVATION_START})",
    )
    eia.set_defaults(func=_ingest_eia)

    ecb = sub.add_parser("ingest-ecb", help="ingest euro area series from the ECB Data Portal")
    ecb.add_argument("series", nargs="*", help="series ids (default: every ECB series)")
    ecb.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first period to load (default {DEFAULT_OBSERVATION_START})",
    )
    ecb.set_defaults(func=_ingest_ecb)

    treasury = sub.add_parser("ingest-treasury", help="ingest Treasury Fiscal Data series")
    treasury.add_argument("series", nargs="*", help="series ids (default: every Treasury series)")
    treasury.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first period to load (default {DEFAULT_OBSERVATION_START})",
    )
    treasury.set_defaults(func=_ingest_treasury)

    oecd = sub.add_parser("ingest-oecd", help="ingest OECD leading indicators and confidence")
    oecd.add_argument("series", nargs="*", help="series ids (default: every OECD series)")
    oecd.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first month to load (default {DEFAULT_OBSERVATION_START})",
    )
    oecd.set_defaults(func=_ingest_oecd)

    imf = sub.add_parser("ingest-imf", help="ingest IMF series (reserves)")
    imf.add_argument("series", nargs="*", help="series ids (default: every IMF series)")
    imf.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first month to load (default {DEFAULT_OBSERVATION_START})",
    )
    imf.set_defaults(func=_ingest_imf)

    staged = sub.add_parser(
        "ingest-staged", help="load candidate sources without serving them (rule 38)"
    )
    staged.add_argument(
        "--source", choices=["imf", "fred", "bls", "eurostat", "oecd", "bis", "ecb"], default=None
    )
    staged.add_argument("--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START)
    staged.add_argument(
        "--only",
        action="append",
        metavar="CANDIDATE",
        help="load only this candidate id (repeatable), e.g. after a supplier's rate limit",
    )
    staged.set_defaults(func=_ingest_staged)
    sub.add_parser(
        "candidates",
        help="the candidate sources, the pair each is timed against, and what was read",
    ).set_defaults(func=_candidates)
    pruned = sub.add_parser(
        "prune-staged",
        help="remove named staged series the live ones hold in full (backs up first)",
    )
    pruned.add_argument("copies", nargs="*", metavar="COPY[=LIVE]")
    pruned.add_argument(
        "--accept",
        action="append",
        default=[],
        metavar="COPY",
        help="the owner decided to lose what only this copy holds (repeatable)",
    )
    pruned.add_argument("--yes", action="store_true", help="really remove them")
    pruned.set_defaults(func=_prune_staged)
    checked = sub.add_parser(
        "staged-check", help="what each staged copy holds that its live series does not"
    )
    checked.add_argument("copies", nargs="*", metavar="COPY[=LIVE]", help="default: every copy")
    checked.set_defaults(func=_staged_check)
    sub.add_parser(
        "measure-candidates",
        help="each candidate release lag against the series it is timed against",
    ).set_defaults(func=_measure_candidates)
    decide = sub.add_parser(
        "decide-sources", help="what the measurement means for each provisional decision"
    )
    decide.add_argument("--apply", action="store_true", help="confirm the decisions it supports")
    decide.set_defaults(func=_decide_sources)
    promo = sub.add_parser(
        "promote-candidate", help="move a winning staged candidate into its new catalog series"
    )
    promo.add_argument("candidate", help="the staged candidate id, e.g. CAND_IMF_CPI_DEU")
    promo.add_argument("--as", dest="series", required=True, help="the new catalog series id")
    promo.add_argument("--from", dest="effective_from", type=date.fromisoformat, required=True)
    promo.add_argument("--reason", required=True, help="the measurement, per rule 38")
    promo.set_defaults(func=_promote_candidate)
    carried = sub.add_parser(
        "carry-vintages", help="move the older published figures of staged copies to live series"
    )
    carried.add_argument("pairs", nargs="+", metavar="COPY=LIVE")
    carried.add_argument("--apply", action="store_true", help="really move them")
    carried.set_defaults(func=_carry_vintages)

    bea = sub.add_parser(
        "ingest-bea", help="ingest BEA international transactions and investment position"
    )
    bea.add_argument("series", nargs="*", help="series ids (default: every BEA series)")
    bea.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help="first period to load (default: 1990)",
    )
    bea.set_defaults(func=_ingest_bea)

    census = sub.add_parser(
        "ingest-census", help="ingest Census Bureau economic indicators (retail, orders, housing)"
    )
    census.add_argument("series", nargs="*", help="series ids (default: every Census series)")
    census.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help="first period to load (default: 1992)",
    )
    census.set_defaults(func=_ingest_census)

    ons = sub.add_parser("ingest-ons", help="ingest UK ONS series (unemployment, GDP, core CPI)")
    ons.add_argument("series", nargs="*", help="series ids (default: every ONS series)")
    ons.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help="first period to load (default: each series' own history, 1990 for new series)",
    )
    ons.set_defaults(func=_ingest_ons)

    boe = sub.add_parser("ingest-boe", help="ingest Bank of England Database series (UK M4)")
    boe.add_argument("series", nargs="*", help="series ids (default: every Bank of England series)")
    boe.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help="first period to load (default: each series' own history, 1990 for new series)",
    )
    boe.set_defaults(func=_ingest_boe)

    mof = sub.add_parser("ingest-mof", help="ingest Japan Ministry of Finance series (JGB yields)")
    mof.add_argument("series", nargs="*", help="series ids (default: every Ministry series)")
    mof.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help="first period to load (default: each series' own history, 1990 for new series)",
    )
    mof.set_defaults(func=_ingest_mof)

    estat_jp = sub.add_parser("ingest-estat", help="ingest Japan e-Stat series (consumer prices)")
    estat_jp.add_argument("series", nargs="*", help="series ids (default: every e-Stat series)")
    estat_jp.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    estat_jp.set_defaults(func=_ingest_estat)

    mlit = sub.add_parser("ingest-mlit", help="ingest Japan MLIT real estate price indices")
    mlit.add_argument("series", nargs="*", help="series ids (default: every MLIT series)")
    mlit.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    mlit.set_defaults(func=_ingest_mlit)

    statcan = sub.add_parser("ingest-statcan", help="ingest Canada series from Statistics Canada")
    statcan.add_argument("series", nargs="*", help="series ids (default: every one)")
    statcan.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    statcan.set_defaults(func=_ingest_statcan)

    fso = sub.add_parser(
        "ingest-fso", help="ingest Switzerland series from the Federal Statistical Office"
    )
    fso.add_argument("series", nargs="*", help="series ids (default: every one)")
    fso.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    fso.set_defaults(func=_ingest_fso)

    snb = sub.add_parser(
        "ingest-snb", help="ingest Switzerland series from the Swiss National Bank"
    )
    snb.add_argument("series", nargs="*", help="series ids (default: every one)")
    snb.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    snb.set_defaults(func=_ingest_snb)

    for name, source, client_type, text in (
        ("ingest-riksbank", "riksbank", RiksbankClient, "Sweden: the Riksbank's bond yields"),
        ("ingest-bundesbank", "bundesbank", BundesbankClient, "Germany: Bundesbank bond yields"),
    ):
        cb = sub.add_parser(name, help=text)
        cb.add_argument("series", nargs="*", help="series ids (default: every one)")
        cb.add_argument("--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START)
        cb.set_defaults(func=lambda args, s=source, c=client_type: _ingest_cb_yields(args, s, c))

    nbs = sub.add_parser("ingest-nbs", help="China: the statistics office's monthly releases")
    nbs.add_argument("series", nargs="*", help="series ids (default: every one)")
    nbs.add_argument("--full", action="store_true", help="read every release again, not the newest")
    nbs.set_defaults(func=_ingest_nbs)

    pb = sub.add_parser("publish", help="make new series live once every check passes (rule 45)")
    pb.add_argument("series", nargs="*", help="series ids (default: every one in staging)")
    pb.set_defaults(func=_publish)
    hl = sub.add_parser("held-loads", help="list, accept or reject loads held for review")
    decision = hl.add_mutually_exclusive_group()
    decision.add_argument("--accept", metavar="SERIES")
    decision.add_argument("--reject", metavar="SERIES")
    hl.add_argument("--reason", help="why (kept with the decision)")
    hl.set_defaults(func=_held_loads)
    sub.add_parser(
        "backup", help="a checked, compressed copy of the database, here and in QUFIN_BACKUP_DIR"
    ).set_defaults(func=_backup)
    dc = sub.add_parser("daily-check", help="the doctor and the sources, on their own schedule")
    dc.add_argument("--notify", action="store_true", help="show a Windows notification on alerts")
    dc.set_defaults(func=_daily_check)
    sub.add_parser(
        "doctor-selftest", help="plant every known fault in a test database; each must be caught"
    ).set_defaults(func=_doctor_selftest)

    ic = sub.add_parser("intake-check", help="check the intake records of rule 45")
    ic.set_defaults(func=_intake_check)
    vc = sub.add_parser("verify-coverage", help="read each recorded series at its source (rule 45)")
    vc.add_argument("series", nargs="*", help="series ids (default: every recorded one)")
    vc.set_defaults(func=_verify_coverage)
    idr = sub.add_parser("intake-draft", help="probe new series and draft their intake records")
    idr.add_argument("series", nargs="+", help="series ids")
    idr.add_argument("--write", action="store_true", help="append the drafts to the files")
    idr.set_defaults(func=_intake_draft)

    for name, func, text in (
        (
            "ingest-censtatd",
            _ingest_censtatd,
            "Hong Kong series from the Census and Statistics Dept",
        ),
        ("ingest-hkma", _ingest_hkma, "Hong Kong series from the Hong Kong Monetary Authority"),
    ):
        hk = sub.add_parser(name, help=f"ingest {text}")
        hk.add_argument("series", nargs="*", help="series ids (default: every one)")
        hk.add_argument(
            "--start",
            type=date.fromisoformat,
            default=DEFAULT_OBSERVATION_START,
            help="first period",
        )
        hk.set_defaults(func=func)

    health = sub.add_parser("source-health", help="show the health record of every supplier")
    health.set_defaults(func=_source_health)

    reg = sub.add_parser(
        "register-contract", help="load coverage declarations, breaks and remediation records"
    )
    reg.set_defaults(func=_register_contract)

    boc = sub.add_parser("ingest-boc", help="ingest Canada yields from the Bank of Canada")
    boc.add_argument("series", nargs="*", help="series ids (default: every one)")
    boc.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    boc.set_defaults(func=_ingest_boc)

    abs_ = sub.add_parser("ingest-abs", help="ingest Australia series from the ABS")
    abs_.add_argument("series", nargs="*", help="series ids (default: every one)")
    abs_.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    abs_.set_defaults(func=_ingest_abs)

    rba = sub.add_parser("ingest-rba", help="ingest Australia series from the RBA tables")
    rba.add_argument("series", nargs="*", help="series ids (default: every one)")
    rba.add_argument(
        "--start", type=date.fromisoformat, default=DEFAULT_OBSERVATION_START, help="first period"
    )
    rba.set_defaults(func=_ingest_rba)

    bis = sub.add_parser(
        "ingest-bis", help="ingest BIS policy rates, effective exchange rates and credit-to-GDP"
    )
    bis.add_argument("series", nargs="*", help="series ids (default: every BIS series)")
    bis.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first period to load (default {DEFAULT_OBSERVATION_START})",
    )
    bis.add_argument(
        "--files",
        action="store_true",
        help="read the BIS's download files without asking its API (an outage does it too)",
    )
    bis.set_defaults(func=_ingest_bis)

    cftc = sub.add_parser("ingest-cftc", help="ingest CFTC Commitments of Traders reports")
    cftc.add_argument("symbols", nargs="*", help="QuFin symbols (default: every mapped asset)")
    cftc.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_COT_START,
        help=f"first report date (default {DEFAULT_COT_START})",
    )
    cftc.add_argument("--full", action="store_true", help="re-read all history, not just new weeks")
    cftc.set_defaults(func=_ingest_cftc)

    estat = sub.add_parser("ingest-eurostat", help="ingest Eurostat series (production, core HICP)")
    estat.add_argument("series", nargs="*", help="series ids (default: every Eurostat series)")
    estat.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help="first month to load (default: 1990, or the source's own start)",
    )
    estat.set_defaults(func=_ingest_eurostat)

    wb = sub.add_parser("ingest-worldbank", help="ingest World Bank annual indicators")
    wb.add_argument("series", nargs="*", help="series ids (default: every World Bank series)")
    wb.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help="first year to load (default: 1990, or the source's own start)",
    )
    wb.set_defaults(func=_ingest_worldbank)

    for name, func, label in (
        ("ingest-bcb", _ingest_bcb, "Brazil: unemployment and goods trade balance (BCB SGS)"),
        ("ingest-singstat", _ingest_singstat, "Singapore: every SingStat series"),
        ("ingest-statsnz", _ingest_statsnz, "New Zealand: every Stats NZ series"),
        ("ingest-wto", _ingest_wto, "WTO: goods trade volumes and average tariffs"),
        ("ingest-datagovmy", _ingest_datagovmy, "Malaysia: Department of Statistics tables"),
        (
            "ingest-scb",
            _ingest_scb,
            "Sweden: loans, jobless spells and cars from Statistics Sweden",
        ),
        ("ingest-banxico", _ingest_banxico, "Mexico: Bank of Mexico series"),
        ("ingest-inegi", _ingest_inegi, "Mexico: INEGI producer prices and trade revenue"),
        ("ingest-boj", _ingest_boj, "Japan: producer prices from the Bank of Japan"),
        (
            "ingest-trade-volumes",
            _ingest_trade_volumes,
            "goods trade volumes from the Bank of Japan, Census, DOSM and Statistics Norway",
        ),
        ("ingest-indec", _ingest_indec, "Argentina: real GDP from the statistics office"),
        ("ingest-nbu", _ingest_nbu, "Ukraine: the National Bank's business outlook index"),
        ("ingest-statmd", _ingest_statmd, "Moldova: consumer prices from the statistics bureau"),
        ("ingest-cbn", _ingest_cbn, "Nigeria: headline inflation from the central bank"),
    ):
        nat = sub.add_parser(name, help=f"ingest {label}")
        nat.add_argument(
            "series", nargs="*", help="series ids (default: every series of the source)"
        )
        nat.add_argument(
            "--start",
            type=date.fromisoformat,
            default=DEFAULT_OBSERVATION_START,
            help="first period to load (default: 1990, or the source's own start)",
        )
        nat.set_defaults(func=func)

    stale = sub.add_parser(
        "prune-stale", help="remove series the catalog no longer lists (backs up first)"
    )
    stale.add_argument("--yes", action="store_true", help="really remove them")
    stale.set_defaults(func=_prune_stale)
    doc = sub.add_parser("doctor", help="check the database's health; --fix repairs what is safe")
    doc.add_argument("--fix", action="store_true", help="repair (a backup is taken first)")
    doc.add_argument("--quick", action="store_true", help="skip the vintage overlap scan")
    doc.add_argument(
        "--gaps", action="store_true", help="list unpopulated pairs with tier 3 portals"
    )
    doc.set_defaults(func=_doctor)

    run_refresh = sub.add_parser(
        "refresh", help="load what the sources have published since, for the series that are due"
    )
    run_refresh.add_argument(
        "--force", action="store_true", help="ask every due series now, ignoring the back-off wait"
    )
    run_refresh.add_argument(
        "--watch",
        action="store_true",
        help="keep running, waking at each scheduled release moment (or every 15 minutes)",
    )
    run_refresh.set_defaults(func=_refresh)
    matrix = sub.add_parser(
        "coverage-matrix", help="every country against every indicator, from the database"
    )
    matrix.add_argument("--out", help="write the full matrix to this CSV file")
    matrix.set_defaults(func=_coverage_matrix)
    workbook = sub.add_parser(
        "gap-workbook", help="an Excel file of what is held and what is still needed"
    )
    target = workbook.add_mutually_exclusive_group(required=True)
    target.add_argument("--out", help="write the workbook here")
    target.add_argument("--check", help="compare a saved workbook's totals with the database")
    workbook.add_argument(
        "--record", action="store_true", help="keep today's totals in docs/coverage-history.csv"
    )
    workbook.set_defaults(func=_gap_workbook)
    pack = sub.add_parser(
        "analyst-pack", help="dated numbers for a brief, kept in private/research; changes no data"
    )
    what = pack.add_mutually_exclusive_group(required=True)
    what.add_argument("--country", help="one economy, by its ISO-3 code")
    what.add_argument("--pair", help="one currency pair, such as USDJPY")
    what.add_argument("--commodity", help="one commodity, such as WTI, GOLD or COPPER")
    what.add_argument("--fundamental", help="public finances and external strength, by ISO-3")
    what.add_argument("--scorecard", action="store_true", help="the US scorecard and its tests")
    what.add_argument("--coverage", action="store_true", help="faults and doubts in every series")
    what.add_argument("--check", help="find the numbers in this brief that its pack lacks")
    pack.add_argument("--pack", help="the pack the brief was written from")
    pack.add_argument("--out", help="write the pack here instead")
    pack.set_defaults(func=_analyst_pack)
    probe = sub.add_parser(
        "discover", help="probe the sources for indicators QuFin lacks (rule 34); stores nothing"
    )
    probe.add_argument("--concept", action="append", help="limit to this indicator (repeatable)")
    probe.add_argument("--out", help="write every finding to this CSV file")
    probe.set_defaults(func=_discover)

    bls = sub.add_parser("ingest-bls", help="ingest BLS series (Employment Cost Index)")
    bls.add_argument("series", nargs="*", help="series ids (default: every BLS series)")
    bls.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_OBSERVATION_START,
        help=f"first period to load (default {DEFAULT_OBSERVATION_START})",
    )
    bls.set_defaults(func=_ingest_bls)

    check = sub.add_parser(
        "check-data", help="check every data source is still published on schedule"
    )
    check.set_defaults(func=_check_data)

    decide = sub.add_parser(
        "source-decision", help="record, confirm or stage the source of a country-indicator pair"
    )
    decide.add_argument("--country", help="ISO 3166 alpha-2 of the pair, e.g. PT")
    decide.add_argument("--concept", help="the indicator concept key, e.g. consumer_prices")
    decide.add_argument("--series", help="the series that serves the pair from the date")
    decide.add_argument("--source", help="the source of that series, e.g. eurostat")
    decide.add_argument("--reason", help="why: the candidates measured, per rule 38")
    decide.add_argument("--from", dest="effective_from", type=date.fromisoformat)
    decide.add_argument("--provisional", action="store_true", help="first choice for a new pair")
    decide.add_argument("--confirm", action="store_true", help="confirm the provisional decision")
    decide.add_argument(
        "--baseline", action="store_true", help="record the decisions made before the store"
    )
    decide.add_argument("--stage", metavar="SERIES", help="mark a candidate series as staged")
    decide.set_defaults(func=_source_decision)
    history = sub.add_parser("source-history", help="which source served each pair, and when")
    history.add_argument("--country")
    history.set_defaults(func=_source_history)
    sub.add_parser(
        "catalog-version", help="the scorecard and catalog versions scores are computed with"
    ).set_defaults(func=_catalog_version)
    sub.add_parser(
        "sync-taxonomy", help="set every series' canonical code and pillar; refresh countries"
    ).set_defaults(func=_sync_taxonomy)
    sub.add_parser(
        "fetch-release-dates", help="read the release dates FRED and Eurostat publish"
    ).set_defaults(func=_fetch_release_dates)
    sub.add_parser(
        "build-calendar", help="build the economic calendar from the point-in-time store"
    ).set_defaults(func=_build_calendar)
    sub.add_parser(
        "seed-benchmarks", help="code the 15 benchmark G20/GCC indicators and show their values"
    ).set_defaults(func=_seed_benchmarks)

    bias = sub.add_parser(
        "scorecard-bias",
        help="compare the scorecard users saw each month with complete information",
    )
    bias.add_argument("--start", type=date.fromisoformat, default=date(2012, 1, 1))
    bias.add_argument(
        "--end",
        type=date.fromisoformat,
        default=None,
        help="last month to test (default: four months ago, so complete data exists)",
    )
    bias.set_defaults(func=_scorecard_bias)

    sub.add_parser("race", help="how soon the BLS API and FRED had each release").set_defaults(
        func=_race_report
    )
    sub.add_parser("limits", help="each supplier's limits and today's use").set_defaults(
        func=_limits
    )
    sub.add_parser("blocks", help="suppliers blocked after a refusal (rule 28)").set_defaults(
        func=_blocks
    )
    clear = sub.add_parser("clear-block", help="the owner clears a supplier's block (rule 28)")
    clear.add_argument("source", help="the supplier's source name, e.g. fred")
    clear.set_defaults(func=_clear_block)
    pause = sub.add_parser("pause", help="record a supplier's notice: it is not asked until then")
    pause.add_argument("source", nargs="?", help="the supplier, e.g. abs; none: list the notices")
    pause.add_argument("--until", type=datetime.fromisoformat, help="ISO date or time, UTC")
    pause.add_argument("--reason", help="what the supplier announced")
    pause.add_argument("--end", action="store_true", help="end the notice now")
    pause.set_defaults(func=_pause)
    log_ = sub.add_parser("request-log", help="what was asked of each supplier, from the record")
    log_.add_argument("--hours", type=float, default=24.0, help="how far back (kept 30 days)")
    log_.add_argument("--repeats", type=int, default=0, help="list this many repeated requests")
    log_.set_defaults(func=_request_log)

    args = parser.parse_args(argv)
    ingest_source = {command: source for source, command in refresh.SOURCE_COMMAND.items()}.get(
        args.command
    )
    if ingest_source is not None:  # rule 28: a blocked supplier is not called until cleared
        upgrade_to_head(get_engine())
        reason = _blocked_sources().get(ingest_source)
        if reason is not None:
            advice = (
                f"{ingest_source} is {reason}; `pause {ingest_source} --end` lifts the notice"
                if reason.startswith("paused")
                else f"{ingest_source} is blocked after a refusal ({reason}); "
                f"run `clear-block {ingest_source}` once the cause is fixed"
            )
            print(advice, file=sys.stderr)
            return 2
    if getattr(args, "func", None) is _scorecard_bias and args.end is None:
        args.end = _today() - timedelta(days=125)
    REQUESTED_START.set(getattr(args, "start", None) or DEFAULT_OBSERVATION_START)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        return args.func(args)
    finally:
        if os.environ.get(refresh.COUNT_ENV) == "1":
            print(refresh.format_requests(REQUESTS_SENT), flush=True)


if __name__ == "__main__":
    sys.exit(main())
