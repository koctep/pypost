# PYPOST-1756 Safe persistence diagnostics

## Research

At `90b81917` the classifier walks causes for classification even when context is suppressed.
Keep those fields stable. For display follow [Python exception chaining](https://docs.python.org/3/library/exceptions.html#exception-context)
with explicit cause first, then unsuppressed context. The [roadmap](00-roadmap.md) maps
the handlers and distinguishes diagnostic warnings from summaries with only a result.

## Implementation Plan

1. **Failing repro** in `tests/test_mcp_safe_traceback.py`. Raise a canary-bearing
   error inside a named local function, classify it and log the stage. Assert that
   captured warnings include the function and exclude the canary. The missing
   function should fail first on the existing implementation. Use no external services.
2. Add the formatter and diagnostic field, then extend the warnings until green.
   Test cause precedence, suppression, cycles, groups, absent frames, limits and
   secrecy across all inputs listed in the roadmap. Inject failures at each changed
   log site with temporary storage and check function names and secrecy.
3. Narrow three handlers. Test handled and propagated exceptions at each, including
   deep JSON recovery. Add a reusable AST count and boundary comment check in
   `tests/test_exception_boundaries.py`. Run the roadmap quality gates and update
   all three guides.

## Architecture

```text
Settings store / library transaction -> classify_persistence_exception
                                    -> core.safe_traceback.safe_traceback
                                    -> PersistenceDiagnostic -> warning logger
Settings store / library transaction -> existing result objects -> UI
```

- A pure Python core utility lets other adapters reuse the formatter without UI imports.
  `safe_traceback(exc: BaseException) -> str` follows traceback links and keeps the
  last 20 frame locations per exception in a bounded deque. Use module name, line
  and code name only. Keep the output on one line. Render the type and
  `at <no frames>` when empty. Track identities, stop at two causes and ignore
  group members. Avoid exception formatting, source lookup, locals and notes.
- The classifier stores the string in a defaulted `PersistenceDiagnostic.traceback`
  for compatible callers. Pass it as a logging argument to stage, rollback and
  journal warnings with diagnostics. Keep summaries and result objects unchanged.
  Ten broad transaction boundaries protect rollback and each needs its own reason.
- Strict loading wraps read and parse failures in `StrictConfigError`. The initial
  existence check can raise `OSError`. Comparing ordinary parsed settings needs
  no other expected exception. Catch only these two in `_settings_match_expected`.
  Unexpected comparison failures must propagate. Protect rollback on that path
  with a completion flag and a `finally` block around the comparison.
- Isolate JSON decoding in a private helper. Translate only decoder `RecursionError`
  to `ValueError` with an explicit cause so a deeply nested journal stays on disk
  and the constructor can finish. In `_recover_pending` catch only `OSError`,
  `ValueError`, `KeyError` and `TypeError`. Include the file check in this boundary.
- Best-effort cleanup receives a staged journal with a guaranteed backup directory
  or no journal. Handle only `OSError` so filesystem failures preserve the result
  and contract violations surface.

## Q&A

**Why separate rendering from classification?** Display suppression must hide private
context without changing existing category or cause fields.
