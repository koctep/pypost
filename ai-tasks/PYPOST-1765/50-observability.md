# PYPOST-1765 — Load and worker diagnostics

## Measurements

The [JSON report](mcp-proxy-load.json) contains the environment, raw call
durations in milliseconds, median, nearest-rank p95 and throughput. The
timed burst excludes initial discovery. Both routes completed 100 calls.
Peak active provider handlers reached 13 directly and 4 through the proxy.

Provider session opens count handshakes. Each path opened one setup session.
Calls opened zero additional sessions directly and 100 through the proxy.
The direct session and all 101 proxied sessions closed. The report omits credentials
and tool content. Production logging and metrics remain unchanged.

## Failure diagnosis

The [JUnit report](mcp-proxy-wire.xml) identifies the worker mode for each
restart case. Check identity and marker mismatches for routing errors.
Check session counts, runner shutdown and port probes for cleanup failures.
Both modes passed. Elapsed times describe this host and workload only.
