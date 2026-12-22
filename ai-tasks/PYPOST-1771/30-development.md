# PYPOST-1771 — Wait migration and retained delays

## Observable waits

All nine fixed Qt waits were replaced. Search, settings and in-flight stream
checks wait for visible progress. Late flush checks in presenter and agent
suites use a precise single-shot sentinel before the final assertion. The
presenter fixture discards queued chunks, tears down workers and delivers the
owned widget's deferred deletion before releasing references.

Discovery, fetch, attach, registry, metrics, TCP and websocket readiness now
use named deadlines, explicit state transitions or bounded thread events.
The [testing guide](../../doc/dev/testing.md) covers the six audited skips.

## Retained delays

| Test area | Timing contract |
| --- | --- |
| Slow drip and websocket echo | Sample individual event-loop ticks for responsiveness. Slow drip also allows partial progress before cancellation, replacement or close. |
| Variable import, collection import and stream export | Deliberately slow producers expose stale completion, loading state and responsiveness. |
| Fetch abort, adaptive joins and teardown | Blocking doubles exercise checkpoint, join and cancellation budgets. |
| MCP wire, raw TCP and concurrent load | Pace fragmented traffic, sustained load and delayed shutdown. |
| MCP subprocess, stdio and heartbeat | Simulate hangs, delayed diagnostics and missed heartbeats. Observe forbidden restart windows. |
| MCP process readiness and zombie reaping | Preserve bounded transient-error retry and last-exception diagnostics outside Qt. |
| Git cancellation, parallel runner and Makefile preparation | Poll process trees under deadlines and retain survivor information for cleanup. Child scripts deliberately remain alive. |
| Shared venv, port allocation and collection harness | Preserve injectable clocks, contention backoff and startup error reporting without Qt event dispatch. |

## Focused verification

The ordered presenter module passed after the baseline SIGBUS. Targeted
`make test` groups passed for UI (12 files), collection and MCP (6), and
port readiness (6), with overlapping modules. Seven modules passed on
recheck including discovery, agent body presentation, presenter and UI wait
diagnostics. The live-server bind suite passed its new timeout and success
case using the same reserved socket before and after listening.
