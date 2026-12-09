# Roadmap: PYPOST-1672

## Task Metadata

- **Implementation language**: Markdown (planning artifacts) + Jira process for this task; the
  child issues created under PYPOST-1648 are implemented in Python (`pypost/core/`,
  `pypost/core/qt/`, `pypost/ui/dialogs/`, pytest suites under `tests/`).

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] Read parent epic PYPOST-1648 (Jira, read-only) and its source audit PYPOST-1616
    (`ai-tasks/PYPOST-1616/30-audit-report.md` `F-P1-003`, `60-tech-debt.md` `TD-3`,
    `doc/dev/maintainability_audit.md` Complexity Hotspots)
  - [x] Locate the six target functions (file:line, size, audit `CC` / `ND`, callers, covering
    tests) and the applicable gates (`FILE_CAPS`, `make check-baseline-metrics`, `make lint`,
    `make typecheck`); record that no make target measures `CC` / `ND` today
  - [x] Run read-only JQL duplicate and ownership checks (8 query groups, recorded in
    `10-requirements.md` § Duplicate and Ownership Check)
  - [x] Write requirements artifact `ai-tasks/PYPOST-1672/10-requirements.md` with the initial
    candidate decomposition `DCF-1`..`DCF-7` (final shape decided in Step 2)
  - [x] Run `make lint` and `make verify-ai-tasks` via `td-log run test`
  - Review: FAIL (2 fixable gaps: `resolve` and `_on_ssl_errors` test-file lists);
    reviewer-exact fixes applied by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - [x] Read epic PYPOST-1648 (labels `audit`, `code-quality`, `tech-debt`; High; no links),
    PYPOST-1672 (sprint 2133 active, board 34), and neighbours PYPOST-1647, PYPOST-1626,
    PYPOST-1652 (Epic), PYPOST-1569, PYPOST-1654, PYPOST-1655 (Epic), PYPOST-1660, PYPOST-1661,
    PYPOST-1637, PYPOST-1643, PYPOST-1621 (Jira, read-only)
  - [x] Read the six functions at HEAD `ef032ce3` and design helper extraction per function
    (clusters, helper names, expected `CC` / `ND`, risks, characterization tests)
  - [x] Decisions: keep `DCF-7` and run it first (stdlib-`ast` `make check-complexity` ratchet);
    keep `DCF-6` separate; split `DCF-2` into `DCF-2a` (characterization, unblocked) and `DCF-2b`
    (decomposition, blocked by PYPOST-1647), both in sprint 2133; all children Debt / High
  - [x] Final children: `DCF-7`, `DCF-1`, `DCF-6`, `DCF-3`, `DCF-5`, `DCF-4`, `DCF-2a`, `DCF-2b`
    (indicative 29 SP; final SP from Step 4 estimation)
  - [x] Step 4 Jira procedure and decomposition-notes location
    (`ai-tasks/PYPOST-1648/decomposition-notes.md`) specified
  - [x] Write `ai-tasks/PYPOST-1672/20-architecture.md`
  - [x] Run `make lint` and `make verify-ai-tasks` via `td-log run test`
  - Review: FAIL (8 fixable gaps), executor fix round 1 → re-review PASS
- [x] **STEP 3: Failing Repro Test**
  - [x] N/A — no behavioral change (decomposition and planning task; red and characterization
    tests belong to the child issues, see `20-architecture.md` § This task)
- [x] **STEP 4: Development**
  - [x] Estimates (draft mode, table order): 5, 5, 2, 3, 3, 5, 3, 5 = 31 SP; none
    above 5
  - [x] Created 8 Debt children one by one (`jira_create_issue`, table order, no batch create),
    each verified immediately with `jira_get_issue` (type Debt, parent PYPOST-1648, priority
    High, labels `audit` / `code-quality` / `tech-debt`, exact summary, `customfield_10016`):
    - [x] PYPOST-1717 — `DCF-7` complexity gate — 5 SP
    - [x] PYPOST-1718 — `DCF-1` `resolve` — 5 SP
    - [x] PYPOST-1719 — `DCF-6` `_on_ssl_errors` — 2 SP
    - [x] PYPOST-1720 — `DCF-3` `worker_main` — 3 SP
    - [x] PYPOST-1721 — `DCF-5` `reconcile_references` — 3 SP
    - [x] PYPOST-1722 — `DCF-4` `_McpServerEditor.__init__` — 5 SP
    - [x] PYPOST-1723 — `DCF-2a` `_monitor_loop` characterization — 3 SP
    - [x] PYPOST-1724 — `DCF-2b` `_monitor_loop` decomposition — 5 SP (estimate caveat on
      PYPOST-1647 shape in description)
  - [x] Forward reference: PYPOST-1723 description updated to name PYPOST-1724
    (`jira_update_issue` 204), re-verified with `jira_get_issue`
  - [x] Sprint: `jira_add_issues_to_sprint` 2133 (204); `customfield_10020` contains id 2133 for
    all 8 keys; parent PYPOST-1648 and SP re-checked in the same query
  - [x] Links (best effort, D-8): 17 of 17 accepted (204) and verified via `issuelinks`; none
    rejected:
    - `Blocks`: PYPOST-1724 is blocked by PYPOST-1647 and by PYPOST-1723
    - `Relates`: PYPOST-1718, 1719, 1720, 1721, 1722, 1724 → PYPOST-1717; PYPOST-1722 →
      PYPOST-1652, PYPOST-1569; PYPOST-1721, 1722, 1724 → PYPOST-1626; PYPOST-1719, 1724 →
      PYPOST-1655; PYPOST-1720 → PYPOST-1660, PYPOST-1661
  - [x] AC-6 JQL (first run, no index lag):
    - `project = PYPOST AND parent = PYPOST-1648 AND key != PYPOST-1672 AND sprint = 2133`
      → 8 (PYPOST-1717..PYPOST-1724)
    - `project = PYPOST AND parent = PYPOST-1648 AND key != PYPOST-1672 AND (sprint != 2133 OR
      sprint is EMPTY OR cf[10016] is EMPTY)` → 0
  - [x] Decomposition notes written: `ai-tasks/PYPOST-1648/decomposition-notes.md`
  - [x] Run `make lint` and `make verify-ai-tasks` via `td-log run test`
  - Review: PASS (1 nit applied by orchestrator: `decomposition-notes.md` "Quality Gates list")
- [x] **STEP 5: Code Cleanup**
  - [x] Scope verified read-only: `git diff --stat` empty, `git status` shows only untracked
    `ai-tasks/PYPOST-1648/`, `ai-tasks/PYPOST-1672/`, `ai-tasks/sprint-2133/`; no `pypost/`,
    `tests/`, or `Makefile` change
  - [x] Markdown hygiene over `ai-tasks/PYPOST-1672/*.md` and
    `ai-tasks/PYPOST-1648/decomposition-notes.md`: line length by characters (UTF-8 aware), no
    `file://`, no relative links, fences balanced — no fix needed, 0 files edited for cleanup
  - [x] Write `ai-tasks/PYPOST-1672/40-code-cleanup.md`
  - [x] Run `make lint` and `make verify-ai-tasks` via `td-log run test`
- [x] **STEP 6: Observability**
  - [x] Verdict: Jira-only / no product runtime change — no logs or metrics added
  - [x] Inventory of log / metric call sites in the six target functions at HEAD `ef032ce3`
    (29 log call sites: 28 `logger.*` + 1 `logging.basicConfig`; 0 metric calls) recorded as
    preserve-lists per child
  - [x] Write `ai-tasks/PYPOST-1672/50-observability.md`
  - [x] Run `make lint` and `make verify-ai-tasks` via `td-log run test`
  - Steps 5-6 review: PASS (3 nits applied by orchestrator: character count in 40, failure-line
    wording in 50, per-site log list cited from `decomposition-notes.md`)
- [x] **STEP 7: Technical Debt Analysis**
  - [x] Jira read-only re-check: 8 children Debt / High / 3 labels / parent PYPOST-1648 /
    sprint 2133 (JQL → 8); AC-6 negative query → 0; rank order PYPOST-1717 first,
    PYPOST-1724 last; PYPOST-1647 To Do, no sprint; neighbours 1626, 1652, 1569, 1655, 1654,
    1660, 1661, 1635, 1704, 1713 read for ownership
  - [x] Repo read-only checks: lambdas in the six spans (`resolve` 4 × `IfExp` → CC 79 vs 75),
    CI lint job (`test.yml:126-135`, `:151`), `make lint`, `FILE_CAPS` (no host capped)
  - [x] Write `ai-tasks/PYPOST-1672/60-tech-debt.md`: TD-1..TD-13, all NON-BLOCKER, all owned
    by existing issues (0 new); TD-2 (High) sprint 2133 cannot empty while PYPOST-1647 is
    outside it — user decision (pull 1647 in or move 1724 out); AC-1..AC-9 status: all met
    (`make check` at COMMIT)
  - [x] Run `make lint` and `make verify-ai-tasks` via `td-log run test`
  - Review: FAIL (6 fixable gaps); TD-13 fixed by orchestrator (`20-architecture.md:7`);
    executor fix round 1 in `60-tech-debt.md` (TD-13 wording, TD-9 1654/1675 and per-issue
    rules, TD-12, TD-4 mitigation marked as recommendation, TD-8 PYPOST-1674, TD-10 `test` job
    lines and uncovered raw-call replacement); Jira re-read (1654, 1674, 1675, 1719, 1720, 1724);
    gates re-run
  - Re-review: FAIL (2 fixable wording gaps), reviewer-exact fixes applied by orchestrator → PASS
  - Phase C blocker review: SAFE TO CLOSE (TD-1..TD-13 NON-BLOCKER; AC-6 JQL 8 / 0 re-run)
  - Phase D: no new Jira issues (every TD row owned by an existing issue); TD-6/TD-9 owner
    cells linked; TD-4/TD-5 and TD-9/TD-12 recommendations commented on PYPOST-1717 and
    PYPOST-1724
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/maintainability_audit.md`: `TD-3` row (`:61`) Scope cell gained a sentence
    saying it was decomposed by PYPOST-1672 into `PYPOST-1717`–`PYPOST-1724`, with a link to
    `#complexity-hotspots`. In Complexity Hotspots (`:192`–`213`), a paragraph (`8` Debt
    children, sprint 2133, `31` SP, all open, link to
    `ai-tasks/PYPOST-1648/decomposition-notes.md`) and a `3`-item planned-order list with
    browse links were added: PYPOST-1717 first, PYPOST-1723 in parallel; PYPOST-1718 → 1719 →
    1720 → 1721 → 1722; PYPOST-1724 after PYPOST-1647 and PYPOST-1723. No audit figure changed
  - [x] No new doc page; `doc/dev/README.md` unchanged
  - [x] Read-only checks: no new non-table line over 100 characters (`:375` was already there),
    link target exists and is not ignored (untracked: commit it with this task), anchor resolves
  - [x] Write `ai-tasks/PYPOST-1672/70-dev-docs.md`
  - [x] Run `make lint` and `make verify-ai-tasks` via `td-log run test` (both exit 0)
  - Review: PASS
  - `make check` at commit: lint and verify-ai-tasks pass; `make test` 513 files, 495 passed /
    11 failed / 7 skipped — the 11 failing files are identical to the PYPOST-1620 baseline
    (pre-existing; this task changes no file under `pypost/` or `tests/`), 0 new failures
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1672/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1672/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1672/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1672/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1672/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
