# PYPOST-1763 — Protocol audit debt

## Trade-offs and code quality

The cancellation probe reads the SDK's private request counter immediately
before a single sender starts its call. An SDK change may require revisiting
that assumption. Every probe has a 60-second timeout. Strict expected failures
match only the observed defect signatures and require review when fixed.

## Coverage limits

The protocol probes use Streamable HTTP and the thread runner. They leave SSE,
process-mode protocol parity and binary resources untested. Cursor forwarding,
resource templates, log notifications and end-to-end cancellation propagation
require separate design decisions. Their absence alone does not establish a defect.

## Performance

Eight provider sessions served the proxied operations scenario. Fresh sessions
reset state and add initialization cost. [PYPOST-1101](https://pypost.atlassian.net/browse/PYPOST-1101)
tracks reuse. The load study belongs to [PYPOST-1765](https://pypost.atlassian.net/browse/PYPOST-1765).

## Follow-up tasks

Both findings are non-blocking for the audit. The [reproduction command](50-observability.md)
exposes both failures in `tests/test_mcp_proxy_protocol.py` with passing direct controls.

- **Medium — resource conversion**. `test_proxy_protocol[read-proxy]` fails
  because the SDK receives a tuple without a content attribute. Adapt the
  response to preserve URI, media type and data. Cover text and binary reads.
  Jira: [PYPOST-1766](https://pypost.atlassian.net/browse/PYPOST-1766)
- **Medium — cancellation cleanup**. `test_proxy_protocol[cancel-proxy]`
  leaves one of two provider sessions open after the three-second deadline.
  Ensure bounded teardown even if the provider continues work after cancellation.
  Jira: [PYPOST-1767](https://pypost.atlassian.net/browse/PYPOST-1767)
