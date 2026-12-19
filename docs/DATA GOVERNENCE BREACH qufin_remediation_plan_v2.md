# QuFin Data-Integrity Remediation Plan v2
# Replaces the generic governance draft. Every action is mapped to the QuFin Rule Book.
# Principle: data integrity first, then comparability, then transparency (Part 0, 0.3.1).

## 0. Verdict on the previous draft
- Sound: source contracts (Sec.3), three-pass audit (Sec.5), scorecard + stewards (Sec.6), overall sequence shape.
- Non-compliant as written: ratio splice of stored history (violates 16, 33, 36); automatic failover to a
  substitute source (violates 38/3); serving stale data past grace (violates 3/S2); proxy rotation (banned by 28).
- Missing: point-in-time/vintage stamping of remediations (6/20/38), Rule 26 change process, Canada diagnosis.

## 1. Canada join — DECISION REQUIRED THIS WEEK
Diagnose first (the 4% boundary shift is usually a variant/adjustment/base-year difference, rules 18/29):
(a) Same measure, same source, deeper table  -> Rule 33 full-history load INTO the same series.
    Reload must obey rule 38 vintage stamping: pre-load history gets derived release dates (rule 9)
    capped at first-load, labelled un-vintage-stamped (rule 6).
(b) Different measure (SA/NSA change, survey redesign, base year) -> keep as a SEPARATE series with
    variant metadata, tooltip + comparison notice (rules 18/29). Never spliced (16/33).
(c) UNDO the current unadjusted join either way: joined-with-jump is a defect (rules 16/36).
(d) A ratio-spliced presentation is allowed ONLY as a derived view that is never stored (rule 16:
    exactly-derivable series are not stored; cf. rule 10 deflation), and ONLY after a Rule 26 change
    + rule 12 assumptions-register entry. Default until then: separation.
Store break date, factor (if any), and measure difference as queryable metadata, not dashboard prose (upgrade the warning to a structured break annotation).

## 2. The 8 "slightly different measure" series — freeze now
- Default: separate series, labelled with the measure change and effective date (rule 18 variant + rule 29 notice).
- Four checks before any joining decision: concept match (definition/unit/SA/price basis, rules 10/29);
  overlap stability; explainable break size; metadata + source citation (rule 12).
- Passing all four does NOT authorize splicing stored data. Outcomes: separate series, or (after Rule 26)
  a derived splice view. Failing any check: separate series, permanently.

## 3. Source-onboarding contract — enforce through existing machinery, not a parallel framework
Per source, assert in the release check / doctor (rules 2, 36):
- Coverage: earliest/latest available + frequency vs. declaration (rules 1, 33, 37). A 2002 start against a
  1993 source FAILS the run (this would have caught the US construction series and the Canada omission).
- Backfill: full offered depth from 1990-01-01, shallow-source recorded (rule 33).
- Freshness: grace periods per Part 0; update cadence vs. release calendar (rules 9, 35).
- Break: any discontinuity registered as a break/source-change event BEFORE publication (rules 38, 12);
  doctor reports unregistered breaks as defects (extend rule 36 via Rule 26 PR).
Record every judgement in docs/assumptions-register.md (rule 12); a judgement with no row is a defect.

## 4. Blocked/degraded sources (EIA, RBA) — compliant state machine
- NO proxy rotation, address/key rotation, or traffic splitting (rule 28, banned).
- Within request: exponential retries 2/4/8s, honour Retry-After up to 120s (rule 35).
- Across attempts: capped ladder ~15s/60s/5m/15m/1h (+-20% jitter), <=90% of INGEST_RUN_TIME_BUDGET_SECONDS (rules 35, 0.2).
- 403 or outlasting 429: STOP for the run (rule 28); series falls to rule-3 unusable; it drops from scores (S2).
  NO automatic failover to a substitute source (rule 38: substitute serves only after a reviewed PR records
  the source decision; until then the pair has no usable series).
- Source-health registry: consecutive-failure count, circuit-breaker tripped, owner named, gap visible in the
  run report and coverage listing (rules 2, 36, 37). Degraded source may serve ONLY inside the grace window;
  past grace it is out (rule 3, S2). Last-known-good beyond grace is forbidden.
- Docs: add/refresh the EIA and RBA rows in docs/data-connections.md with limits and the date read (rules 27, 28, 7).

## 5. ~200 unchecked series — three-pass audit
Pass 1 (automated, all series, codify as data-quality library run by doctor):
  coverage vs. source declaration; freshness vs. contract; no missing periods at declared frequency;
  no unexplained level shift above threshold; PLUS rule 16 fingerprint duplicate scan; rule 8 provenance
  labelling; rule 38 vintage stamping present for any reloaded history; rule 22 change-kind admissibility.
Pass 2 (triage by materiality): series feeding models/dashboards first; long tail flagged 'unverified'.
Pass 3 (source reconciliation): rules 16/18/29 checks for failures; FRED: definitions + revision/vintage
  history (rule 6); IMF/OECD: units, frequency, seasonal adjustment verified at source (rules 10, 12).

## 6. Scorecard, quality gate, ownership — extend, don't duplicate
- Gate = rule 3 usable flag + rule 2 non-zero exit; structural checks = rule 36 doctor; perf = rule 15.
- Dimensions: completeness (expected history present), freshness (lag vs. contract), consistency
  (unregistered break), coverage (population vs. expectation), source health (breaker tripped).
- Below threshold -> series blocked from publication; alert raised; named steward per source domain
  (US macro, Canada, BIS, multilateral) owns contract, break register, alert response.
- New mechanisms (break register, publication gate, derived-splice view) require Rule 26 PRs + Appendix C
  entries BEFORE implementation. S1-S9 via the S-rule procedure. Rules are never loosened to pass (rule 26).

## 7. Revised sequence
Week 1: undo/regularize Canada join (Sec.1); freeze the 8 series (Sec.2); file Rule 26 PRs for the
  derived-splice view, break register, and gate (Sec.6).
Weeks 2-3: build US construction file reader; add rule 33 depth assertions to doctor; vintage-stamp all
  reloaded history (rules 6, 9, 38); EIA/RBA degraded-state implementation (Sec.4) + data-connections rows.
Sprint: Pass 1 across the ~200 series; materiality triage; deploy gate on highest-materiality series.
Ongoing: contract checklist on every new series; every remediation lands with assumptions-register +
  source-history updates and catalog/scorecard versioning so past scores never change silently (rule 20).

## 8. Definition of done
The pipeline refuses to publish a series whose history is truncated, whose freshness has lapsed past grace,
or whose break is undocumented; every refusal has a named owner; every adjustment is metadata, not a
rewritten number; and backtests read only what was knowable at the as-of date (rules 3, 6, 16, 20, 33, 36, 38).
