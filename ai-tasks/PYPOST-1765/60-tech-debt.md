# PYPOST-1765 — Load audit limitations

## Scope and quality

No new blocker or production workaround. The 100 calls and 20 ms delay
define a fixed synthetic workload. Every test inherits a 120-second timeout.
The local port allocator releases a port before worker startup, so a competing
listener could occasionally interfere with startup.

## Coverage and performance

Isolation and restart cover both worker modes. The timing baseline covers
one Streamable HTTP burst per route with a thread proxy. It cannot establish
sustained capacity, process performance or SSE latency. Client scheduling,
connection limits and provider execution all affect observed overlap.
The extra upstream sessions may contribute to latency. This comparison
does not isolate their cost.

## Follow-up tasks

No new ticket required. [PYPOST-1101](https://pypost.atlassian.net/browse/PYPOST-1101)
tracks session reuse. Three strict expected failures remain non-blocking
for this audit.

- [PYPOST-1766](https://pypost.atlassian.net/browse/PYPOST-1766) — resource reading
- [PYPOST-1767](https://pypost.atlassian.net/browse/PYPOST-1767) — cleanup after cancellation
- [PYPOST-1768](https://pypost.atlassian.net/browse/PYPOST-1768) — interrupted responses
