# PYPOST-1750 — Observability

## Logging

No log was added and production code did not change in this step. The refactoring adds no
operation, branch or failure path, and `pypost/ui/mcp_dialog_inputs.py` holds only frozen
dataclasses without methods. The production diff touches no logging or metrics line, so these
events keep their levels and fields:

- **Presenter:** INFO when the server list opens, with the server count, and WARNING when there is
  no controller.
- **Server list:** INFO for add, edit, remove and library overlay saves, with identifiers and
  counts. WARNING for a failed save, with the error type, category and stage but not its text.
- **Editor:** DEBUG for a suggested port, an accepted save and most rejected saves. WARNING for
  custom header errors, a failed built-in catalogue and failed built-in copies. INFO for the
  variable wizard.

## Secrets

The generated `repr` of an input group would include its collections and environments, which can
hold secrets. Every log call in the dialog and presenter modules was read: none formats an input
group, a collection or an environment object. They pass identifiers, names, counts, host and port,
status fields, fixed text, or error text.

One risk predates this task. The custom header WARNING quotes the rejected header name, so a whole
`Authorization: Bearer ...` line typed into the name column would be logged. Step 7 should assess
it.

## Metrics

None was added. The presenter still records active environment changes through its metrics tracker.

## Validation

`make test` passed for the three files below and `tests/test_mcp_dialog_wiring.py`, which has no log
assertions.

- `test_mcp_controls_presenter.py`: server list opened, and no controller.
- `test_mcp_servers_dialog.py`: server added, without the header secret.
- `test_mcp_server_editor_construction_characterization.py`: port suggested, and built-in catalogue
  failed.

No test names the edit, remove, overlay save or failed save messages of the server list, or the
editor's accepted save, rejected save, wizard and built-in copy messages. This gap predates the
task, and no tests were added for it.
