# PYPOST-1757 Worker and WebSocket error handling

## Research

At `4c40880a`, process termination and pipe cleanup ignore arbitrary failures.
[Python process semantics](https://docs.python.org/3/library/multiprocessing.html#multiprocessing.Process.close)
explain why a closed process can raise `ValueError`. The two reader shutdown
callers can also race outside the supervisor lock. A second pipe close can send
`None` to `os.close`. Preserve the specific fallback so the monitor survives.

The certificate characterization tests currently group custom defects with
deleted Qt objects. The close-code conversion can be tested independently of
which numeric values a particular Qt binding accepts.

## Implementation Plan

**Failing repro first.** In `tests/test_mcp_supervisor_boundaries.py`, use a fake
live process whose terminate method raises a custom error. Assert that
`_escalate_kill` propagates it. The current implementation silently returns.
Run this test before product edits and make it green first.

Use mocks with named failing functions, explicit timeouts and no real workers,
sockets or sleeps. Test both outcomes in each row.

| Site | Expected behavior | Unexpected behavior |
| --- | --- | --- |
| Escalation and both stop calls | Inject OS or closed-process errors into terminate and kill with scripted liveness. Check continuation. | Assert the custom error escapes each call and reaches the reaper log during reaping. |
| Spawn and restart child endpoints | Fake process start and pipe pair. Raise OS error on child close and observe reader setup. | Custom close error escapes both methods. |
| Reader stop | Fake both OS and double-close errors. Check stop signal and thread cleanup. | Custom close error escapes. |
| Activity decoding | Inject each agreed input error and check the warning without invoking the callback. | Raise a canary-bearing defect from decoder and callback separately. Verify function, secrecy and delivery of a second valid message. |
| Restart send and process start | Fail each before a wait. Assert exact log message, traceback function and failure handling. | These are deliberate last-resort paths. Assert failure state or scheduled retry rather than propagation. |
| WebSocket close | Replace protocol enum factory with a callable raising ValueError and verify normal close. | A custom error escapes before socket close. |
| Fingerprint and expiry | In `test_websocket_ssl_errors_characterization.py` use RuntimeError for deleted objects and ValueError for invalid data. Check empty fingerprint or absent expiry. | Inject `_Boom` separately from digest and expiry and assert propagation. |

Extend `tests/test_exception_boundaries.py` with both ceilings. Run the
[roadmap](00-roadmap.md) gates and unchanged secrecy tests.

## Architecture

```text
stop_worker / reaper -> process termination and pipe cleanup
reader -> _apply_ipc_message -> decode_activity_entry -> on_activity
                            -> safe_traceback -> supervisor logger
_attempt_restart -> _spawn_restart_process / _send -> _handle_restart_failure
QtWebSocketTransport -> Qt close enum / certificate helpers -> Qt socket or metadata
```

Keep public interfaces, locking, retry policy and ownership unchanged.
Use typed local recovery as listed in the roadmap. Within the reader boundary,
decode before entering the callback execution context. Catch expected input
errors around decoding alone. The shared outer boundary logs the existing
callback event with `safe_traceback(exc)` and no raw payload or exception.
Preserve instance and execution identifiers.

Use `exc_info=True` on both restart error logs without changing message templates.
Continue delegating to the existing failure handler. Document all 13 retained
boundaries. WebSocket conversion falls back to `CloseCodeNormal` only for bad
values. Certificate helpers independently preserve the other field when a
known failure makes one unavailable.

## Q&A

**Why keep the shared reader boundary?** An unexpected decoder or consumer
failure must be visible while the next message can still be processed.
General monitor isolation remains with PYPOST-1735.
