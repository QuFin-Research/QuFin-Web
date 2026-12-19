Verdict: Claude Code's "check often, fetch only what is due" + per-series backoff mechanism is the right architecture for QuFin—YES, tell it to build it, PROVIDED you fix four specific flaws in its plan so it doesn't violate RULEBOOK.md (Rule 2, Rule 24, Rule 28, Rule 35) or create overlapping SQLite locks.
Here is what refresh.py () actually does today, where Claude Code's diagnosis is spot-on, and the four guardrails you must require before it writes code:

1. Why Claude Code's Core Mechanism Is Right (Verified Against refresh.py)

Look at lines 82–90 of refresh.py ():
python
fresh = macro_status(s.meta, s.last_period, releases.get(s.meta.id, {}), today).freshness
if not fresh.usable or (fresh.next_due is not None and fresh.next_due <= today):
    due[s.meta.source].append(s.meta.id)
Use code with caution.
• The exact bug in refresh.py: plan() checks fresh.next_due <= today (date, not datetime) and not fresh.usable (which includes every overdue series). It has zero memory of when a series was last polled!
• If you trigger refresh every 15 minutes (96 times/day), any series due today that hasn't dropped yet—and every already-overdue series—will be hammered 96 times a day, directly violating Rule 28 ("runs no more often than the data changes... stays inside the stated limits with margin") and risking an IP ban.
• Why polling every 15 minutes + per-series attempt backoff beats 100 individual release-time cron jobs: A 15-minute scheduler + per-series backoff gives you ≤15-minute release pickup across all global timezones (Tokyo, Frankfurt, London, Washington) using a single stateless cron job, without maintaining fragile timezone/DST schedules for 1,339 series.

2. Four Critical Guardrails to Add to Claude Code's Plan


Guardrail 1 — Do NOT let a 15-minute cron spawn overlapping refresh runs (SQLite Lock & Rule 35 Budget Collision)

• The Trap: Look at refresh.py line 66: RETRY_LADDER = (15, 60, 300, 900, 3600) (up to 81 minutes of retries inside execute()!). If one refresh run hits a transient 503 and enters the 900s or 3600s retry rung, and your 15-minute scheduler fires a second refresh run while the first is still running, you will get overlapping subprocesses hammering the same supplier and locking SQLite (qufin.db).
• Required Fix:
	1. Enforce the single-instance OS file lock (qufin.db.refresh.lock) at the top of the refresh CLI command so a 15-minute tick exits cleanly (0 / "already running") if a prior refresh process is still alive.
	2. Wire settings.refresh_run_timeout_seconds (INGEST_RUN_TIME_BUDGET_SECONDS = 14400 in §0.2) into execute(..., budget_seconds=settings.refresh_run_timeout_seconds * 0.9) per Rule 35 ("The ladder may use at most 90% of INGEST_RUN_TIME_BUDGET_SECONDS"), which is currently defaulted to None in execute()!

Guardrail 2 — Fix the Rule 2 Exit-Code Trap on Quiet 15-Minute Ticks

• The Trap: Look at refresh.py lines 101–102 and 191–196:
	• When plan() finds any(step.skip_reason is None), it appends check-data.
	• When check-data sees any overdue series in the catalog (even one skipped by backoff!), check-data exits 1, causing refresh to mark the entire JobStore run as FAILED ("1 of 2 steps failed")!
	• If you run refresh every 15 minutes while even one IMF series is overdue, your admin dashboard will fill up with 96 FAILED job runs per day, drowning out real ingest failures.
• Required Fix: Distinguish in refresh.py between:
	• No series due to poll (steps == []): Do not spawn a JobStore failure; exit 0 cleanly ("nothing due").
	• check-data returning overdue (exit 1 with release report) vs. actual ingest failed: Keep check-data exiting non-zero on overdue series as Rule 2 requires, but ensure refresh reports "overdue" cleanly without mislabeling an expected backoff skip as an ingest crash.

Guardrail 3 — Enforce Rule 28 Frequency Ceiling ("runs no more often than the data changes") & Release-Window Tightening (Rule 35)

• Rule 28 check: Rule 28 explicitly mandates: "It runs no more often than the data changes: a monthly series is not fetched hourly."
• Required Backoff Schedule (record in docs/data-pipeline.md per Rule 27):
	• Before release window (now < next_release_at): Never poll (0 requests).
	• On due date / release window (today == next_due, status still ok): Poll every 15 minutes for the first 2 hours after release window opens (to catch exact publication within 15 min), then back off to 1 hour, then 3 hours for the rest of the day.
	• Once overdue (status == overdue): Poll at most once every 24 hours (once a day) until the series recovers—never every 15 minutes or 3 hours!
	• Once discontinued or review: Never poll automatically until a human resolves it (Rule 1, Rule 36).
	• Manual "Run refresh" button in Admin UI: Pass --force to bypass the per-series backoff timer when you manually click refresh, while scheduled ticks respect backoff.

Guardrail 4 — Update RULEBOOK.md & Docs in the Same PR (Rule 24, Rule 25, Rule 27)

• app/jobs/refresh.py is explicitly listed under Rule 2 and Rule 35 in RULEBOOK.md ().
• When Claude Code adds the per-series attempt-tracking table/store and tests, ensure:
	1. New test file(s) are added to Rule 35's Tests: line in RULEBOOK.md and Appendix B is regenerated via scripts/build_rule_index.py (Rule 24).
	2. The backoff schedule and refresh lock are documented in docs/data-pipeline.md (Rule 27).
	3. Zero AI assistant attribution appears in code, comments, or commit messages (Rule 25).

Exact Instruction to Reply to Claude Code

"Yes, build the 15-minute calendar-driven refresh with per-series attempt backoff, subject to four requirements: (1) add an OS-level single-instance lock so overlapping 15-minute runs cannot collide or lock SQLite, and pass budget_seconds = 0.9 * refresh_run_timeout_seconds per Rule 35; (2) if plan() has zero due steps after backoff, exit 0 cleanly without logging a failed run; (3) enforce backoff tiers of 15 min (first 2h on due date) -> 1h -> 3h -> once per 24h once overdue, never auto-polling discontinued/review series, with a --force flag for manual admin refreshes; and (4) update docs/data-pipeline.md (Rule 27) and RULEBOOK.md Rule 35 + Appendix B (Rule 24) in the same PR, with no tool attribution (Rule 25)."