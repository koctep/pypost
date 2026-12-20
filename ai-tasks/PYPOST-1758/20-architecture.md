# PYPOST-1758 Library failure boundaries

## Research

At `e74cf783`, both YAML readers assume only parser exceptions escape
`safe_load`. [PyYAML documentation](https://pyyaml.org/wiki/PyYAMLDocumentation)
describes standard tag construction, which includes Python conversions. A malformed
explicit tag may raise a conversion error. Both JSON readers also need to handle
decoder recursion. A recursion error lacks the line and column of a JSON syntax
error. Keep available location information and use absent coordinates otherwise.

The presenter calls the guard before mutation in both worker callbacks.
`LibraryOperationWorker.run` forwards unexpected errors through `operation_failed`
to `_worker_failed`. After clone deletion, the store-backed fallback removes
metadata before deleting the overlay. A subsequent disconnect may return false
because the record is already absent. `load_libraries()` replaces the in-memory
rows from the store or rescans the directory and emits the updated list.
Test that recovery path without repeating a destructive operation.

## Implementation Plan

**Failing repro first.** In `tests/test_library_reader_boundaries.py`, call
`deserialize_manifest_from_yaml("!!bool maybe")`. Expect a manifest syntax
diagnostic. Verify the original code leaks KeyError before changing the reader.

1. Parameterize both readers over the [malformed input matrix](00-roadmap.md).
   Assert diagnostic type, manifest code and chained cause. Exercise actual deep
   nesting and inject decoder recursion if a runtime accepts deeper documents.
   Confirm unexpected parser defects escape. Keep model validation separate.
2. Use temporary library roots for two ordinary servers. Corrupt the first
   manifest or collection independently. Check its unresolved state and a
   successful second check. Exercise non-UTF-8 files and inject unexpected
   defects separately at both read sites. Open the server table with missing
   and malformed files using Qt fixtures and no live processes.
3. Exercise manifest refresh, pull, branch switch and clone with successful
   service fakes and a malformed manifest. Check the absent manifest signal,
   success outcomes and propagation of an unexpected read error.
4. Inject a known guard error and assert blocking. Run workers synchronously
   with an unexpected error from the dirty check. Capture failure and assert
   neither pull nor switch was called. Simulate confirmed deletion and inject
   overlay OS errors versus programming errors. Verify warning and completion
   for the former, propagation and row disappearance after reload for the latter.
5. Inject a named failure carrying a secret at each of the six diagnostic
   boundaries. Check the function and absence of the secret in captured logs,
   continued refresh of other servers, recovery attempts and row error state.
   Run the unchanged reconfiguration tests and AST limits, then the roadmap gates.

## Architecture

```text
YAML / JSON -> manifest and collection readers -> domain errors
    -> registry reference check -> unresolved server, continue
    -> server table -> missing description fallback
    -> presenter manifest refresh -> absent manifest signal
presenter guard -> pull or switch worker -> completion / failure signal
registry and presenter diagnostic boundaries -> safe_traceback -> logger
```

- Translate only the parser calls using the exact exception sets in the roadmap.
  Preserve reader signatures and exception chaining. Add both domain errors to
  the dialog description fallback. Other consumers retain existing interfaces.
- Keep local catches narrow. The registry returns false for known reference
  failures, the presenter reports absent metadata for known refresh failures,
  and guard errors block before work. Unexpected errors reach the worker or
  caller. Retain the outer delete failure recorder and re-raise.
- Use `safe_traceback(exc)` at the five registry boundaries and presenter
  status boundary. Preserve status strings. Keep the remaining recording and
  shutdown handlers intact and document the reason for each broad boundary.

## Q&A

**Why normalize errors before narrowing callers?** A malformed first library
must never abort the remaining reference checks or misreport a completed Git
operation. A single conversion at the reader keeps that contract consistent.
