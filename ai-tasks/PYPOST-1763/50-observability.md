# PYPOST-1763 — Protocol diagnostics

## Signals

Each probe pairs a direct provider request with the same scenario through
the proxy. Provider counters track session opens and closes. Events distinguish
interrupted calls from work that finishes after client cancellation. The
client received the synthetic INFO notification only on the direct path.
These observations stay in the fixture. The audit adds no production logging
or metrics.

## Evidence

The [JUnit report](mcp-proxy-wire.xml) records 14 passes and two
`skipped` entries of type `pytest.xfail`. Both direct controls passed.

- `read-proxy` returned a resource conversion error.
- `cancel-proxy` closed one of two provider sessions within three seconds.

Run `make test WORKERS=1 PYTEST_ARGS="tests/test_mcp_proxy_protocol.py -m slow --runxfail"`
to expose both failures. JUnit case times include startup, waits and teardown.
The report omits request and response bodies.
