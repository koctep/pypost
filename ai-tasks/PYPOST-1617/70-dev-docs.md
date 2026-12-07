# PYPOST-1617: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/observability_audit.md` | **Updated** — added `PYPOST-1617` report and debt links; a current executive summary (`333` modules / `70,191` LOC; `179` logger modules / `1,382` logger calls; `88.3%` conformance; `96` legacy shapes; catalog coverage `21.7%`; `77 / 153` expected-condition `ERROR` calls; `67` Prometheus and `67` OTel instruments with `67/67` name and label-key parity and `61/61` protocol parity; `20` findings: `0 P0`, `10 P1`, `7 P2`, `3 P3`; verdict MODERATE RISK; all `4` static Make gates green); verified positive controls; a 20-row finding → `TD-*` → Jira map with the sibling keys each finding coordinates with; the `TD-1`–`TD-12` → `PYPOST-1658`–`PYPOST-1669` debt table and suggested order; the `13` sibling keys and the parts they own; a known-doc-drift note; the recommended severity, redaction, volume, correlation, and metrics guidance (§ 4.7 policy, marked as recommended and owned by `TD-2`/`TD-5`/`TD-6`/`TD-7`/`TD-8`/`TD-9`/`TD-12`); the current entry-point logging matrix. Corrected stale facts: "no settings-driven log level" (now GUI only, `PYPOST-743` partially resolved), `31` instruments (now `67`, plus the test-only OTel backend), "alert endpoint in WARNING — P2" (remediated in `PYPOST-744`), `PYPOST-741` "remediated" (partially resolved), sibling-audit labels. Corrected the MCP activity sensitive-data row from `PASS` to Partially remediated (`R-P2-006`, `PYPOST-748`; residual `PYPOST-1631`). Replaced the raw `pytest` metrics command with `make test` and the raw guardrail command with a CI-only comment (`PYPOST-1635`). Relabelled the `PYPOST-688` figures as a historical baseline with a then/now table and a 12-row follow-up scorecard (`5` Resolved / `6` Partially resolved / `1` Regressed: `R-P3-002`) | Keep the developer-facing observability summary aligned with the 2026-12-07 codebase and its tracked follow-ups (`10-requirements.md`: `doc/dev/observability_audit.md` is refreshed in Step 8), and keep `PYPOST-688` as historical context |
| `doc/dev/README.md` | **Updated** — Audits index label for `observability_audit.md` changed to `(PYPOST-688 / PYPOST-1617)` | Let developers find both the baseline and the re-audit from the dev docs index; same pattern as `PYPOST-1613`–`PYPOST-1616` |

Every number in `observability_audit.md` is copied from [30-audit-report.md](30-audit-report.md)
(§§ 1, 2.1, 3.1–3.2, 4.2–4.8, 5.3, 7.1–7.7, 8.2–8.4, 9.1–9.3, 10.1–10.2, 10.5) or from
[60-tech-debt.md](60-tech-debt.md) (`TD-*` rows, coverage matrix, `PYPOST-688` residual table,
cross-reference table). No figure was recomputed.

*Scope notes:*

- Per `AC-10`, there were no edits under `pypost/`, `tests/`, `scripts/`, `.github/`, the
  `Makefile`, or other build files. No new `doc/dev/` page was added.
- **Reviewed, no change needed in this step:**
  - `doc/dev/logging.md` is not changed. Its drift is itself audit findings with owning tickets:
    the `Log Format` section (`F-P3-002`, rewritten by `TD-3` /
    [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660)), the event catalog coverage
    and stale `main_window_exit_storage_idle` row (`F-P3-002`, `TD-11` /
    [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668)), the "`DEBUG` may include
    full URLs" rule (`F-P2-001`, `TD-9` /
    [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666)), and recording the § 4.7
    severity policy (`F-P1-002`, `TD-2` /
    [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659)).
  - `doc/prometheus_monitoring.md` is not changed. Its drift (`44` vs `67` instruments, `20`
    undocumented, default host `0.0.0.0` vs `127.0.0.1`, OTel availability claim, two dead
    counters) is `F-P2-004` / `F-P2-006`, owned by `TD-10` /
    [PYPOST-1667](https://pypost.atlassian.net/browse/PYPOST-1667) with the dead-counter decision
    from `TD-8` / [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665). The report's
    § 10.2 cross-audit note for `F-P2-004` says "Doc edit in a follow-up ticket (not Step 8 of
    this task)", and `TD-10` adds the drift check that must land with the fix.
  - `doc/dev/sensitive_data_masking_policy.md` is not changed; its update is part of `TD-9`.
  - `README.md` and `doc/user/getting-started.md` (OTel availability) are not changed; they move
    with the `TD-10` wire-or-retire decision.
  - `observability_audit.md` lists both docs under **Known doc drift** and tells developers to
    treat the code as authoritative until the owning ticket lands.
- The Code Audit Hub table in `doc/dev/documentation_audit.md` and the "Related Audits" labels
  in the sibling audit pages (`architecture_audit.md`, `security_audit.md`, `test_audit.md`,
  `maintainability_audit.md`, `performance_audit.md`, `documentation_audit.md`,
  `dependencies_audit.md`) were not changed. That matches `PYPOST-1613`–`PYPOST-1616`, which
  left the hub table and the other pages' labels alone too.
- Every follow-up is documented as open. The doc does not describe any remediation as done
  unless the audit verified it (the `5` Resolved `PYPOST-688` items and the earlier
  `PYPOST-1122` / `PYPOST-1333` rows, which the doc already carried).
- `00-roadmap.md` is not edited by this step; the orchestrator owns the Step 8 marks.

## Key Maintainer Takeaways

- **Full audit report:** [30-audit-report.md](30-audit-report.md)
- **Developer-facing summary:**
  [doc/dev/observability_audit.md](../../doc/dev/observability_audit.md)
- **Strong format and inventory baseline:** `0` f-string, non-literal, or `print()` messages;
  `88.3%` strict conformance; Prometheus and OTel at `67/67` name and label-key parity and
  `61/61` protocol parity.
- **P1 risks are in newer long-running components and missing policy:** a resolved WebSocket URL
  and alert webhook secrets in logs (`F-P1-001`, `F-P1-010`), `77` of `153`
  `ERROR`/`exception` calls (`50.3%`) for expected conditions (`F-P1-002`), process-mode MCP metrics dropped (`F-P1-003`), no per-reason
  failure counters (`F-P1-004`), fragmented entry-point logging with no file sink (`F-P1-005`),
  no identifier, cause, or duration on failure events and no cross-component identifier
  (`F-P1-006`, `F-P1-007`), unbounded per-call logs on the inbound MCP surface (`F-P1-008`), and
  double-counted HTTP counters (`F-P1-009`).
- **PYPOST-688 delta:** `5` Resolved, `6` Partially resolved, `1` Regressed (`R-P3-002`, the
  Prometheus metrics inventory: exact at `44` on 2026-08-23, now `67` in code with `20`
  undocumented).

## Follow-up Jira Links

- **New Debt issues ([60-tech-debt.md](60-tech-debt.md)):**
  - `TD-1` (High — `F-P1-001`, `F-P1-010`):
    [PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658)
  - `TD-2` (High — `F-P1-002`, `F-P2-007`):
    [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659)
  - `TD-3` (High — `F-P1-005`, `F-P3-003`):
    [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660)
  - `TD-4` (High — `F-P1-003`):
    [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661)
  - `TD-5` (High — `F-P1-004`):
    [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662)
  - `TD-6` (High — `F-P1-007`):
    [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663)
  - `TD-7` (High — `F-P1-008`, `F-P2-008`):
    [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664)
  - `TD-8` (High — `F-P1-009`, `F-P2-002`, `F-P2-005`):
    [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665)
  - `TD-9` (Medium — `F-P2-001`):
    [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666)
  - `TD-10` (Medium — `F-P2-004`, `F-P2-006`):
    [PYPOST-1667](https://pypost.atlassian.net/browse/PYPOST-1667)
  - `TD-11` (Low — `F-P3-001`, `F-P3-002`):
    [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668)
  - `TD-12` (High — `F-P1-006`):
    [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669)
- **Cross-referenced existing tickets (`13`, none fully covers a finding):**
  [PYPOST-1625](https://pypost.atlassian.net/browse/PYPOST-1625),
  [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626),
  [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628),
  [PYPOST-1630](https://pypost.atlassian.net/browse/PYPOST-1630),
  [PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631),
  [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632),
  [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635),
  [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645),
  [PYPOST-1646](https://pypost.atlassian.net/browse/PYPOST-1646),
  [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647),
  [PYPOST-1649](https://pypost.atlassian.net/browse/PYPOST-1649),
  [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654),
  [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655)
- **Pre-existing failing tests (`14` files, no new issue):** mapped to
  [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474),
  [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567),
  [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554),
  [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636),
  [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639),
  [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553),
  [PYPOST-1552](https://pypost.atlassian.net/browse/PYPOST-1552), and
  [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566)
  ([60-tech-debt.md](60-tech-debt.md)).

## Validation

Both commands ran from the repository root on 2026-12-07 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `td-log run test --task PYPOST-1617 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8 --jobs=1 pypost/` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1617 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (558 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` checks `doc/user/` and `README` files, not `doc/dev/`. The relative links and anchors
in `doc/dev/observability_audit.md` and `doc/dev/README.md` were therefore also checked with a
read-only `python3 -I` script kept outside the repository: every target file and every
`#anchor` resolves.

`git status --porcelain` after this step: ` M doc/dev/README.md`,
` M doc/dev/observability_audit.md`, `?? ai-tasks/PYPOST-1617/`, `?? ai-tasks/sprint-2129/`.
`git diff --stat HEAD -- pypost/ tests/ scripts/ Makefile pyproject.toml .github/` is empty.

## Acceptance Checklist

- [x] `doc/dev/observability_audit.md` has a current `PYPOST-1617` state: finding counts by
  severity, verified positive controls, key metrics, and the `PYPOST-688` delta (`5` / `6` / `1`,
  `R-P3-002` Regressed).
- [x] Follow-up issue map: each of the `20` findings → owning `TD-*` → `PYPOST-1658`–`PYPOST-1669`,
  with the sibling keys it coordinates with, as stated in [60-tech-debt.md](60-tech-debt.md).
- [x] `PYPOST-688` content relabelled as a historical baseline; stale baseline claims corrected.
- [x] Links to `ai-tasks/PYPOST-1617/` use `../../ai-tasks/PYPOST-1617/...` from `doc/dev/`.
- [x] Every number traces to [30-audit-report.md](30-audit-report.md) or
  [60-tech-debt.md](60-tech-debt.md).
- [x] `doc/dev/README.md` Audits entry reads `Observability and Logging Audit (PYPOST-688 /
  PYPOST-1617)`.
- [x] `doc/dev/logging.md` and `doc/prometheus_monitoring.md` left unchanged, with the owning
  tickets recorded.
- [x] `AC-10`: no edits to `pypost/`, `tests/`, `scripts/`, `Makefile`, CI, or build files;
  `ai-tasks/sprint-2129/` and `00-roadmap.md` untouched.
- [x] `make lint` and `make verify-ai-tasks` exit `0` through `td-log`.

## Related Docs

- [doc/dev/observability_audit.md](../../doc/dev/observability_audit.md) — published developer
  audit summary
- [doc/dev/logging.md](../../doc/dev/logging.md) — event naming convention and catalog (drift
  tracked in `PYPOST-1659`, `PYPOST-1660`, `PYPOST-1666`, `PYPOST-1668`)
- [doc/prometheus_monitoring.md](../../doc/prometheus_monitoring.md) — operator metrics reference
  (drift tracked in `PYPOST-1667`)
- [doc/dev/sensitive_data_masking_policy.md](../../doc/dev/sensitive_data_masking_policy.md) —
  masking policy (update tracked in `PYPOST-1666`)
- [doc/dev/daemon.md](../../doc/dev/daemon.md) — headless daemon and its metrics fail-fast
