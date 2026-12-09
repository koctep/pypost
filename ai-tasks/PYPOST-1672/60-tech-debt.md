# PYPOST-1672: Technical Debt Analysis

## Scope and Method

[PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672) is a planning task. It split epic
[PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (13 SP) into 8 Debt children,
PYPOST-1717..PYPOST-1724 (31 SP), in sprint 2133, and wrote
`ai-tasks/PYPOST-1648/decomposition-notes.md`. It changes no product code. The debt below is
debt that the decomposition **introduced or surfaced**: estimate drift, sprint-run risk, gaps
in verification, and coordination with neighbouring issues.

Evidence was collected read-only on 2026-12-09 at detached HEAD `ef032ce3`:

- Jira reads (no writes):
  - `jira_get_issue` PYPOST-1717.
  - JQL over PYPOST-1648 and its children, and over PYPOST-1647, 1626, 1652, 1569, 1655, 1654,
    1660, 1661, 1635, 1704, 1713: status, SP, sprint, rank, labels.
  - Text probes on the child descriptions (`escalate`, `re-estimate`, `decomposition-notes`,
    `50-observability`, `caplog`).
- Repository reads:
  - Lambdas inside the six target spans.
  - `.github/workflows/test.yml` `test` job (`:95`) "Run lint" step (`:132-135`), `:151`.
  - `Makefile` `lint` / `check` (`:240-251`).
  - `scripts/audit_baseline_metrics.py` `FILE_CAPS` (none of the six hosts is capped).
  - The `sprint-runner` loop rules (§ 5.1-5.3).

Live state confirmed now:

- All 8 children: Debt, High, labels `audit` / `code-quality` / `tech-debt`, parent
  PYPOST-1648, sprint 2133. The JQL with those filters returns 8.
- The AC-6 negative query returns 0.
- Sprint rank order matches the planned execution order: PYPOST-1717 first, PYPOST-1724 last.
- PYPOST-1647 (8 SP, High) is To Do and **in no sprint**.

## Shortcuts Taken

- **Estimates come from one estimation subagent, not team planning.** The 31 SP (5, 5, 2, 3,
  3, 5, 3, 5) come from one read-only estimation pass in Step 4. The `DCF-7` tooling child grew
  from 2 SP in Step 1 to 3 SP in Step 2 and to 5 SP at estimation. Real velocity may differ.
  See TD-1 and TD-3.
- **The epic estimate was left at 13 SP.** Jira is read-only for this task, so the drift is
  recorded here rather than fixed (TD-1).
- **`DCF-2b` was created inside sprint 2133 even though its hard blocker is outside it.** AC-5
  and the requirements Q&A chose "create in sprint, mark blocked" (D-4, NFR-3). That moves a
  sprint-close decision onto whoever runs the sprint (TD-2).
- **The complexity gate is a soft dependency, not a hard one** (D-1, FR-9). Children may close
  before PYPOST-1717 with AC-1 recorded as "unverifiable — no make target" (TD-4).

## Code Quality Issues

- **No product code is touched by this ticket.** No file under `pypost/`, `tests/`, `scripts/`,
  `Makefile`, or `.github/` changed (`git diff --stat` empty). Refactoring quality belongs to
  PYPOST-1718..PYPOST-1724.
- **Artifact nit:** `20-architecture.md:7` listed the inputs as "AC-1..AC-8" (resolved in
  Step 7; now AC-1..AC-9). `20-architecture.md:151` already cited AC-9 (TD-13).

## Missing Tests

- **None for PYPOST-1672.** Step 3 is `N/A — no behavioral change`. No test was added or
  changed, so there is no `@pytest.mark.timeout` blocker (`do-testing`).
- **Surfaced for the children:**
  - 10 log messages at 12 call sites in the six spans are not asserted by any test (TD-6).
  - The `DCF-2a` monitor-thread suite carries a timing-flakiness risk (TD-11).

## Performance Concerns

- **None at runtime.** The task executes no product code.
- **CI cost:** adding `make check-complexity` to the CI lint job means the Makefile `.venv` must
  exist there. That job already builds it for `make test-gui-batch` (`test.yml:151`), so the
  step order decides whether time is added (TD-10).

## Technical Debt Items

Blocker means one of PYPOST-1672's own acceptance criteria is broken or incomplete. Deferred work
owned by another issue is never a blocker for this task.

| ID | Item | Priority | Blocker for PYPOST-1672 | Owner |
| -- | ---- | -------- | ----------------------- | ----- |
| TD-1 | Epic SP drift: PYPOST-1648 says 13 SP; its children total 31 SP | Low | NON-BLOCKER | [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) |
| TD-2 | Sprint 2133 cannot empty while PYPOST-1647 is outside it; PYPOST-1724 stalls the run | High | NON-BLOCKER | [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) |
| TD-3 | PYPOST-1724 may need re-estimation to 8 SP after PYPOST-1647 | Medium | NON-BLOCKER | [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) |
| TD-4 | No complexity gate until PYPOST-1717 lands; children that close earlier record "unverifiable" | Medium | NON-BLOCKER | [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) |
| TD-5 | Lambda counting rule undefined; `resolve` calibration is 79 or 75 | Medium | NON-BLOCKER | [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) |
| TD-6 | 10 log messages at 12 sites not asserted by any test | Medium | NON-BLOCKER | [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718), [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720), [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721), [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722), [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) |
| TD-7 | PYPOST-1626 host splits and `FILE_CAPS` headroom vs in-place helper extraction | Medium | NON-BLOCKER | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) |
| TD-8 | `_McpServerEditor` overlap with PYPOST-1652 (parameters) and PYPOST-1569 (port check) | Low | NON-BLOCKER | [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) |
| TD-9 | Concurrent edits: `worker_main` (PYPOST-1660, 1661), broad catches (PYPOST-1655) | Low | NON-BLOCKER | [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720), [PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719), [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) |
| TD-10 | CI "Run lint" step uses the pip interpreter and raw `flake8`, not `make lint` / the Makefile venv | Low | NON-BLOCKER | [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) (complexity CI step), [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (`lint-tests` in CI); replacing raw calls: not in any AC (note) |
| TD-11 | `DCF-2a` drives the real monitor thread (0.05 s tick): timing-flakiness risk | Low | NON-BLOCKER | [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) |
| TD-12 | `file:line` anchors at `ef032ce3` go stale after PYPOST-1647 edits `mcp_process_supervisor.py` | Low | NON-BLOCKER | [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) |
| TD-13 | `20-architecture.md:7` said "AC-1..AC-8" — resolved (now AC-1..AC-9) | Low | NON-BLOCKER | [PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672) |

New Jira issues needed: **none**. Every item is owned by an existing issue; TD-10's leftover
raw-call cleanup has no owner and is decided at PYPOST-1635 pickup (see TD-10).

### TD-1: Epic SP drift (13 SP vs 31 SP)

- **Description:** PYPOST-1648 still carries `customfield_10016 = 13`. Its 8 Debt children sum
  to 31 SP, and PYPOST-1672 itself (2 SP, also a child of the epic) brings the total to 33 SP.
  The drift was planned (NFR-2): characterization suites before each refactor (about 1-2 SP per
  child), the tooling child PYPOST-1717 (5 SP), and the `DCF-2` split.
- **Impact:** Roadmap and epic reports that read the epic field show 13 SP of work that is
  really about 2.5 times larger. Sprint 2133 velocity is **not** affected: the epic is in no
  sprint (`customfield_10020` is null), so nothing is counted twice there.
- **Who decides:** the project owner (the user), who owns the epic. PYPOST-1672 is Jira
  read-only for this change and its scope excludes re-scoping other issues.
- **Options:**
  - (a) Set the epic estimate to 31 SP, the sum of the Debt children, so it matches the plan.
  - (b) Clear the epic estimate and let child roll-up be the single source.
  - (c) Keep 13 SP as the original audit sizing and add a comment that points to
    `decomposition-notes.md`.
  - Recommended: (b) or (a). Either way, comment the decision on PYPOST-1648.
- **Owner:** Jira: [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (covered by
  existing issue; the estimate field lives on the epic itself).

### TD-2: Sprint 2133 cannot be emptied while PYPOST-1647 is outside it

- **Description:** PYPOST-1724 (`DCF-2b`, 5 SP) is hard-blocked by PYPOST-1647 (`TD-2` lock
  discipline, 8 SP, High, To Do, no sprint) and by PYPOST-1723. Both are Jira `Blocks` links.
  Its description says "skip or escalate — do not start". But the `sprint-runner` loop always
  takes the first open issue (`ORDER BY priority DESC, rank ASC`) and has no skip-blocked rule.
  Once PYPOST-1717..PYPOST-1723 are Done, it reaches PYPOST-1724 (rank 9 of 9) and must report
  a hard blocker. The rule for that case is: stop the loop, leave the sprint active, do not
  close the sprint or sweep epics. PYPOST-1648 also cannot close while PYPOST-1724 is open.
- **Impact:** Sprint 2133 cannot close on its own, and the sprint-chaining run (next sprint
  after close) stalls until someone decides. The sprint ends on 2027-01-31.
- **Options (the user or sprint owner decides; outside PYPOST-1672's scope):**
  - (a) **Pull PYPOST-1647 into sprint 2133**, ranked after PYPOST-1723 and before PYPOST-1724.
    That adds 8 SP (41 SP in total). PYPOST-1647 also covers `MCPServerRegistry` and
    `EnvPresenter`, so it is broader than this epic. PYPOST-1723's suite then protects its
    lock-scope refactor, as designed.
  - (b) **Move PYPOST-1724 to the backlog or a later sprint** before the loop reaches it. The
    sprint then empties and closes normally. AC-5 of PYPOST-1672 is unaffected: it is checked
    at creation time.
  - (c) **Do nothing now.** The loop stops at PYPOST-1724 with a hard-blocker report, and the
    user picks (a) or (b) then. Closing the sprint by hand carries the open issue over.
  - Recommended: decide (a) or (b) before the loop reaches PYPOST-1724. Choose (a) only if
    `TD-2` is wanted this sprint.
- **Owner:** Jira: [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) (covered by
  existing issue; it states the blocker and the skip/escalate rule). The blocker itself is
  [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647).

### TD-3: PYPOST-1724 may need re-estimation to 8 SP

- **Description:** The 5 SP estimate assumes PYPOST-1647 leaves the "snapshot-then-act" shape:
  escalation runs outside `_lock`, and helper boundaries follow `20-architecture.md` § DCF-2b.
  If PYPOST-1647 lands a different structure, the per-check helpers and post-lock dispatch must
  be redesigned. `_monitor_loop` is the largest target (340 LOC, CC 65, ND 10).
- **Impact:** The sprint total could rise from 31 to 34 SP. That is still within the 8 SP
  ceiling of FR-2, which requires a written reason.
- **Owner:** Jira: [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) (covered by
  existing issue; its description already says "re-estimate at pickup if the post-1647
  structure differs").

### TD-4: No complexity gate until PYPOST-1717 lands

- **Description:** No make target measures `CC` / `ND` at `ef032ce3`. PYPOST-1717 adds
  `make check-complexity`. The other children depend on it only softly: a child that closes
  first records AC-1 as "unverifiable — no make target" (FR-9). PYPOST-1717 seeds its registry
  with the **six targets** only. Helpers that an earlier child extracted would not be
  registered, so nothing would gate them.
- **Impact:** Possible gap in epic AC-1 (`CC < 15`, `ND <= 3` for every helper). The likelihood
  is low: PYPOST-1717 is rank 1 among the children (verified) and the runner is sequential.
  The gap opens only if PYPOST-1717 is blocked or reordered.
- **Mitigation (recommendation for PYPOST-1717 Step 2; not yet in its description, which seeds
  the six targets only):** PYPOST-1717 registers the helpers of any child already closed and
  records their measured values in its roadmap. A later child that finds unregistered helpers
  adds them while it lowers caps.
- **Owner:** Jira: [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) (covered by
  existing issue).

### TD-5: Lambda counting rule undefined in the PYPOST-1616 formulas

- **Description:** The audit formula excludes "nested inner `def`/`class` bodies" but says
  nothing about `ast.Lambda`. `resolve` has four lambdas with an `IfExp` in their bodies, each
  `key=lambda k: (1 if "." in k else 0)` (`variable_resolver.py:194`, `:204`, `:215`, `:222`).
  If lambda bodies count toward the enclosing function, the result is `CC 79`, the audit value.
  If they are excluded like nested defs, it is 75. The lambdas in the other five spans have no
  counted nodes in their bodies, so the rule changes nothing there:
  - `mcp_worker_process.py:240`, `:253-255`
  - `mcp_servers_dialog.py:483`, `:653`
  - `websocket_transport.py:96`, `:113-114`
  PYPOST-1717's synthetic-test list (BoolOp, IfExp, comprehension `if`, `match`, `elif`,
  nested defs) has no lambda case.
- **Impact:**
  - Calibration of row 1 may differ by 4. The audit-mismatch policy absorbs that: record
    measured vs audit and seed the measured value.
  - If lambdas are excluded and never reported as separate qualnames, branching moved into
    lambdas escapes the gate entirely.
- **Recommendation for PYPOST-1717 Step 2:**
  - Count lambda bodies in the enclosing function, since a lambda has no qualname of its own.
  - Add a synthetic lambda test.
  - State the rule in `doc/dev/`.
- **Owner:** Jira: [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) (covered by
  existing issue; its Step 2 decides the counting rules and the mismatch policy).

### TD-6: Unasserted log messages (10 messages, 12 sites)

- **Description:** `50-observability.md` § Notes lists 10 log messages at 12 call sites in the
  six spans that no existing test asserts. The other 16 `logger.*` sites are already pinned by
  name. Each child must keep every site (template item 3). The child Jira descriptions do not
  name `caplog`. They reach the preserve list only through `decomposition-notes.md` (cited in
  every child's Origin & Context, verified) → `50-observability.md`.
- **Impact:** A refactor can drop, merge, or reorder an unpinned site and still pass the gates.
  Operators lose events such as `mcp_worker_unexpected_exit`, `mcp_worker_fatal`, and the
  supervisor callback-error tracebacks.
- **Owner per site** (each child's FR-10 characterization step pins its sites with `caplog`):

| Child | Unpinned sites |
| ----- | -------------- |
| [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718) | `variable_resolution_validation_failed` (`:282`) |
| [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) | `mcp_worker_unexpected_exit` (`:800`, `:833`); `mcp_supervisor_restarting_callback_error` (`:1058`); `mcp_supervisor_unexpected_exit_callback_error` (`:1069`) |
| [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720) | `mcp_worker_update_tools_failed` (`:282`); `mcp_worker_debug_opcode_rejected` (`:330`, `:339`); `mcp_worker_fatal` (`:347`) |
| [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) | `mcp_server_editor_port_suggested` (`:501`); builtin-collection warning (`:523`) |
| [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721) | `mcp_registry_reconcile_standalone_bundled_server` (`:764`) |

- Jira: [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718),
  [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720),
  [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721),
  [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722),
  [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) (covered by existing issues;
  PYPOST-1724 keeps the PYPOST-1723 pins unchanged).

### TD-7: PYPOST-1626 host splits and `FILE_CAPS` headroom

- **Description:** PYPOST-1626 (Debt, Medium, 8 SP, To Do, no sprint) plans to split the three
  hosts over 1,000 LOC and register `FILE_CAPS` for the results:
  - `mcp_server_registry.py` (1,714 LOC)
  - `mcp_servers_dialog.py` (1,520 LOC)
  - `mcp_process_supervisor.py` (1,303 LOC)
  None of the six hosts is capped today (`scripts/audit_baseline_metrics.py`). D-6 has the
  children extract helpers **in place** and never split modules, and FR-11 forbids raising a
  cap. In-place extraction usually adds lines (new `def` headers, docstrings, parameter lists).
- **Impact:** If PYPOST-1626 lands first with zero-headroom caps, then PYPOST-1721, PYPOST-1722,
  or PYPOST-1724 can be caught between a cap they may not raise and a split they may not make.
- **Mitigation:** The children run first (rank order, D-6). If PYPOST-1626 runs first, it
  leaves headroom on the split modules for pending PYPOST-1648 children, or it waits for them.
  The children's descriptions carry the "before PYPOST-1626 or follow its layout" rule
  (`Relates` links verified in Step 4).
- **Owner:** Jira: [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (covered by
  existing issue; it sets the caps). Child side: PYPOST-1721, PYPOST-1722, PYPOST-1724.

### TD-8: `_McpServerEditor` overlap with PYPOST-1652 and PYPOST-1569

- **Description:** PYPOST-1652 (Epic, Medium, 13 SP, no Debt children yet; planning story
  PYPOST-1674 will decompose it, and a parameter-object child for `_McpServerEditor` is expected
  there) will introduce parameter objects for the 16-parameter constructor. PYPOST-1569 (Debt,
  Low, 2 SP) changes `_conflicting_server_for_port`. PYPOST-1722 decomposes only the
  constructor body, keeps the signature, and does not touch `_conflicting_server_for_port`.
- **Impact:** A merge conflict or a second rewrite of the constructor if the issues run in
  parallel. The scopes do not overlap logically.
- **Owner:** Jira: [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) (covered by
  existing issue; the exclusions and `Relates` links to PYPOST-1652 / PYPOST-1569 are in place).

### TD-9: Concurrent edits to `worker_main` and the broad catches

- **Description:**
  - PYPOST-1660 replaces `logging.basicConfig` at `mcp_worker_process.py:151`. PYPOST-1661
    adds an IPC metrics message. Both edit `worker_main`, which PYPOST-1720 turns into a
    dispatch table.
  - PYPOST-1655 (Epic; planning story PYPOST-1675) will narrow broad catches, including the two
    silent `except Exception: pass` blocks in `_on_ssl_errors` (`websocket_transport.py:124`,
    `:131`) and the silent kill catch in `_monitor_loop`. PYPOST-1719 and PYPOST-1724 move
    those catches into helpers and keep them broad. PYPOST-1654 is not involved: it only adds
    tracebacks to 22 `logger.error` broad-catch sites, and none of these catches logs.
- **Impact:** Rebase work for whichever change lands second. If the new helper locations of
  the catch lines are not recorded, PYPOST-1655's references go stale.
- **Owner:** Jira: [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720),
  [PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719),
  [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) (covered by existing issues).
  Which issue carries which rule (Jira, verified):
  - PYPOST-1720: "whichever lands second rebases" for PYPOST-1660 / PYPOST-1661 (`Relates`).
  - PYPOST-1719: catches stay broad, and the moved catch lines (`websocket_transport.py:124,131`)
    are recorded for PYPOST-1655 (in its AC and Dependencies; `Relates`).
  - PYPOST-1724: only says the kill catch "is not narrowed here" (PYPOST-1655, `Relates`); it
    has no rule to record the moved line. Recording it is a recommendation, not in Jira.

### TD-10: CI "Run lint" step bypasses the Makefile

- **Description:** The `test.yml` lint step (`:132-135`) runs `python -m flake8`,
  `lint_user_docs.py`, and `check_user_docs_links.py` on the interpreter installed by
  `pip install -e ".[dev,otel]"` (`:129-130`). It never calls `make lint`, so CI also skips
  `lint-tests` (the test-lint baseline), which local `make lint` runs. The estimation pass
  raised that PYPOST-1717 must add `make check-complexity` to this job. A make step there needs
  the Makefile `.venv`, which the same job already builds later for `make test-gui-batch`
  (`:151`).
- **Impact:**
  - Local and CI gates diverge (`AGENTS.md` make-only rule).
  - If the complexity step runs before `test-gui-batch`, the `.venv` build moves earlier
    rather than happening twice. A second install is wasted time only if the step order is
    careless.
- **Owner:**
  - Jira: [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717) (covered by existing
    issue) for the `make check-complexity` CI step.
  - Jira: [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (Highest, To Do;
    covered by existing issue) for general local-vs-CI parity: "CI executes make
    check-package-data, lint-tests, and typecheck".
  - **Not covered:** replacing the raw `flake8` / `pytest` steps with make targets is not in any
    issue's AC (PYPOST-1635's AC adds the three make steps only). No new issue is raised here:
    PYPOST-1717 adds a make step and PYPOST-1635 adds `lint-tests`, which closes the gate gap.
    The remaining raw calls are a make-only style gap, not a missing check. Decide at
    PYPOST-1635 pickup whether to widen its scope.
  - [PYPOST-1713](https://pypost.atlassian.net/browse/PYPOST-1713) and
    [PYPOST-1704](https://pypost.atlassian.net/browse/PYPOST-1704) cover the supply-chain jobs
    and the CI documentation in the same file.

### TD-11: `DCF-2a` monitor-thread characterization flakiness

- **Description:** PYPOST-1723 drives the real monitor thread (`_monitor_stop.wait(0.05)` tick)
  with fake workers, injected policies, and samplers. Tests that wait for a transition (restart
  scheduled, heartbeat timeout, RSS kill) depend on timing.
- **Impact:** A flaky suite would undermine the safety net for both PYPOST-1647 and
  PYPOST-1724.
- **Owner:** Jira: [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) (covered by
  existing issue; template item 5 requires `@pytest.mark.timeout` and bounded waits per
  `do-testing`, with event-based waits rather than sleeps).

### TD-12: Stale `file:line` anchors after PYPOST-1647

- **Description:** Child descriptions, `20-architecture.md`, and the preserve lists in
  `50-observability.md` cite lines at `ef032ce3`. PYPOST-1647 rewrites lock scopes in
  `mcp_process_supervisor.py` before PYPOST-1724 starts, so every `_monitor_loop` anchor
  (`:743-1082`, the 12 log sites) will shift. The other children each own a file that no other
  child edits, so their anchors stay valid unless a neighbour (TD-9) lands first.
- **Impact:** Small. The child must re-anchor by qualname and event name, not by line.
- **Owner:** Jira: [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) (covered by
  existing issue; its Step 2 adapts helpers to the post-1647 shape). Re-anchoring by qualname
  is a recommendation, not in Jira.

### TD-13: Stale AC range in `20-architecture.md`

- **Description:** `20-architecture.md:7` (Research § Inputs) said "AC-1..AC-8". AC-9 (no
  product change) exists in `10-requirements.md` and is cited at `20-architecture.md:151`.
- **Impact:** Cosmetic. No requirement is missing.
- **Owner:** Jira: [PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672) (covered by
  this issue). **Resolved in Step 7 by the orchestrator:** `20-architecture.md:7` now reads
  "AC-1..AC-9" (one-token edit; no other content changed).

## PYPOST-1672 Acceptance Criteria Status

| AC | Status | Evidence |
| -- | ------ | -------- |
| AC-1 Epic analysed | Met | `20-architecture.md`: each of the six functions maps to one child (`resolve` 1718, `_on_ssl_errors` 1719, `worker_main` 1720, `reconcile_references` 1721, `_McpServerEditor.__init__` 1722, `_monitor_loop` 1724 with test-only part 1723, D-4); the four epic ACs map to the child template |
| AC-2 Sizing | Met | `customfield_10016` re-read now: 5, 5, 2, 3, 3, 5, 3, 5; none above 5; no 8 SP child |
| AC-3 Independently testable | Met | Every child names its characterization file, covering test files, and make targets (`decomposition-notes.md`); hard edges only PYPOST-1647 / 1723 → 1724 |
| AC-4 Jira creation | Met | JQL now: 8 issues match Debt + High + all 3 labels + parent PYPOST-1648 + sprint 2133; summaries carry `[PYPOST-1648]` |
| AC-5 Sprint placement | Met | All 8 in sprint 2133 (active, board 34) |
| AC-6 JQL verification | Met | Recorded in `00-roadmap.md` § STEP 4 (8 / 0); negative query re-run now → 0 |
| AC-7 No duplicates | Met | `10-requirements.md` § Duplicate and Ownership Check; overlaps recorded on the children with 17 links |
| AC-8 Artifacts and gates | Met for Step 7 | `00-roadmap.md`, 10, 20, 40, 50, 60 exist; `make lint` and `make verify-ai-tasks` exit 0 (§ Validation); `make check` is due at COMMIT, as the AC states |
| AC-9 No product change | Met | `git status --short`: only untracked `ai-tasks/PYPOST-1648/`, `ai-tasks/PYPOST-1672/`, `ai-tasks/sprint-2133/`; `git diff --stat` empty |

## Follow-up Tasks

### Blockers

- **None.** No item breaks or leaves incomplete an acceptance criterion of PYPOST-1672.

### Non-Blockers (covered by existing issues)

- TD-1: Jira: [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648). Decide the epic
  estimate (user).
- TD-2: Jira: [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724). Decide whether to
  pull PYPOST-1647 in or move PYPOST-1724 out before the loop reaches it (user).
- TD-3, TD-12: Jira: [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724).
- TD-4, TD-5: Jira: [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717).
- TD-6: Jira: [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718),
  [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720),
  [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721),
  [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722),
  [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723).
- TD-7: Jira: [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626).
- TD-8: Jira: [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722).
- TD-9: Jira: [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720),
  [PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719),
  [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724).
- TD-10: Jira: [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717),
  [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635).
- TD-11: Jira: [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723).
- TD-13: Jira: [PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672) (resolved).

### New Issues

- **None required.** No `Jira: _none_` item.

### Pre-Existing Test Failures

- None observed. No test suite was run: no file under `pypost/` or `tests/` changed.

## Validation

All gates run through `td-log run test --task PYPOST-1672 -- make <target>` (make-only rule,
`AGENTS.md`):

- [x] `make lint`: exit 0
- [x] `make verify-ai-tasks`: exit 0
