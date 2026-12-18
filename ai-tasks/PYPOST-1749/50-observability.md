# PYPOST-1749 — Observability

## Logging and execution context

- Dispatch passes its logger to strategy lookup. INFO start and finish events
  and WARNING unsupported-type events keep their original action and item fields.
- Worker dependency diagnostics use the worker's DEBUG logger. The worker still
  selects the explicit, inherited or newly generated execution ID, enters its
  context during `run` and uses that ID for stop, completion and failure records.
- Saved-item insertion retains the presenter logger, collection ID and distinct
  request, WebSocket and MCP profile ID fields on success and missing collections.
- Strict expression checks retain the template service's DEBUG logger and report
  validation or evaluation failures without adding rendered values.
- The MCP server still owns the per-call execution context, validation diagnostics
  and activity records. The formatter sanitizes bodies, script logs and error details.
- Request-first lookup emits DEBUG hits and misses through the registry logger.

## Metrics

No additional operation or metric label was introduced. Template render metrics and
MCP validation and outcome counters remain with their original owners. The headroom
test uses physical line counts at test time and adds no runtime instrumentation.

## Validation

The focused Make run passed HTTP and MCP execution ID propagation, MCP validation
observability, result masking and strict conversion provenance tests. These cover
concurrent call isolation, cancellation context restoration and secret-safe logs.
The post-fix strategy run checked both unsupported-action warnings with an empty map.
