# PYPOST-1764 — Proxy diagnostic evidence

## Logs and activity

The audit observes existing production diagnostics. The thread proxy runs
with DEBUG capture for its logger. Missing credentials produced
`category=unresolved_variable`. HTTP failures included `http_status` values
401, 403 and 503. Delayed responses produced `category=timeout`. TLS against
a plaintext loopback listener produced `category=network_error`.

Synthetic values were absent from captured logs, activity entries, recorded
metric calls and observed client errors. The provider intentionally returned
the authorization value in a successful tool result. Clients can see that
response, so operators must trust the provider with forwarded credentials.

## Metrics and limits

A recording tracker checked `track_mcp_response_sent` outcomes against
activity entries. Completed failures recorded an error. Successful calls
after recovery recorded success. The TLS case only exercised failure.
The audit covers metric arguments at the proxy boundary. It does not measure
exporter delivery or production throughput.

## Validation

Run `make test-mcp-proxy-wire`. The [JUnit report](mcp-proxy-wire.xml)
includes six passing authorization cases and one strict expected failure.
For the truncated response, HTTPX logged `RemoteProtocolError` but the client
received no error within six seconds. The same session successfully listed
tools after the local deadline. The probe checks recovery and canary absence
before raising `InterruptedResponseTimeout`. It makes no claim about an
error metric for the stalled request.

Reproduce that failure directly with the following command.

```sh
make test WORKERS=1 PYTEST_ARGS="tests/integration/test_mcp_proxy_authorization.py -m slow -k disconnect --runxfail"
```
