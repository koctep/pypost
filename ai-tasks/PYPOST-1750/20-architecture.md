# PYPOST-1750 — Group MCP dialog and editor dependencies

## Research

- `McpServersDialog` is built once in production, by `McpControlsPresenter`. `_McpServerEditor`
  is built twice, by `_add` and `_edit`. Tests in 14 files build the two classes 45 times.
- `make check-complexity` caps `_McpServerEditor.__init__` at CC 1 / ND 0.
  `tests/test_mcp_server_editor_init_complexity.py` also rejects new functions in the dialog
  module outside the phase-helper block. A trial run of `make complexity-report` measured a
  constructor with a dataclass instance as its default at CC 1 / ND 0.
- [Dataclasses][dc] support frozen instances and keyword-only fields. A frozen group whose
  fields all default to `None` holds no mutable state, so one default instance can be shared.
- `pypost/core` and `pypost/models` do not import `pypost.ui`.
- `scripts/audit_dialogs_inventory.py` and its tests require every module in `pypost/ui/dialogs/`
  to appear in the PYPOST-374 audit report. No inventory or packaging check lists single modules
  directly under `pypost/ui`, and `pyproject.toml` already packages `pypost.ui`.
- `tests/test_solid_audit_baseline.py` compares the presenter's line count with
  `ai-tasks/PYPOST-376/baseline-metrics.md`. `make check-baseline-metrics` checks only caps.

## Implementation Plan

### Failing repro (Step 3)

Add `tests/test_mcp_dialog_dependencies.py`, parametrized over both classes and marked
`@pytest.mark.timeout(10)`. For each `__init__`, excluding `self`, assert:

- at most seven parameters;
- no `*args` or `**kwargs`, which would hide inputs from the count.

It fails today because the counts are 18 and 16. It imports only existing classes, so it fails
on the assertion and not on an import. It needs no `QApplication`, network or files. Run it with
`make test PYTEST_ARGS="tests/test_mcp_dialog_dependencies.py -q"`.

### Development (Step 4)

Each iteration ends with its affected test files passing.

1. **Test builders, no production change.** Add the flat-name builders, for now passing their
   arguments straight to the current constructors. Move all 45 constructions to them, including
   the dynamic one listed under "Test migration". Add the behavior guards from that section,
   which must pass on the old code.
2. **Input module.** Add `pypost/ui/mcp_dialog_inputs.py`. Nothing uses it yet.
3. **Editor, landing together:** the constructor, `_add`, `_edit`, the body of
   `make_server_editor`, and the assertions on editor inputs. The editor repro case turns green.
4. **Server list, landing together:** the constructor, `_open_mcp_servers`, the body of
   `make_servers_dialog`, and the assertions on dialog inputs. The second repro case turns green.
   Once the presenter settles, run `make baseline-metrics` and include the updated
   `ai-tasks/PYPOST-376/baseline-metrics.md`. `tests/test_solid_audit_baseline.py` must pass.
5. **Gates.** Run `make lint`, `make typecheck`, `make check-baseline-metrics`,
   `make check-complexity` and `make test`. Raise no cap or typing baseline.

## Architecture

```text
McpControlsPresenter -- operations, workspace, legacy --> McpServersDialog
McpServersDialog._add / _edit -- workspace, defaults --> _McpServerEditor
pypost/ui/mcp_dialog_inputs (six dataclasses) <-- presenter, dialog module, test builders
pypost/ui/mcp_dialog_inputs --> pypost.core, pypost.models
```

### Input groups

New module `pypost/ui/mcp_dialog_inputs.py`, beside `mcp_port_validation.py` and the other MCP
helpers. Every class is `@dataclass(frozen=True, kw_only=True)` and has no methods. Fields
without a default are required.

| Class | Field | Type | Default |
| --- | --- | --- | --- |
| `McpServerOperations` | `configurations` | `Callable[[], list[McpServerConfiguration]]` | |
| | `status_for` | `Callable[[str], McpServerStatus]` | |
| | `save` | `Callable[[McpServerConfiguration], None]` | |
| | `remove`, `start`, `stop` | `Callable[[str], None]` | |
| | `activity` | `Callable[[str], list[McpActivityEntry]]` | |
| | `save_library` | `Callable[[McpServerConfiguration, dict, object], None] \| None` | `None` |
| `McpServersWorkspace` | `collections` | `Callable[[], Iterable[Collection]]` | |
| | `environments` | `Callable[[], Iterable[Environment]]` | |
| | `create_environment` | `CreateEnvironment \| None` | `None` |
| | `create_collection` | `CreateWorkspaceCollection \| None` | `None` |
| `LegacyMcpSetting` | `environment` | `Callable[[], Environment \| None]` | |
| | `host`, `port` | `str`, `int` | |
| `McpEditorWorkspace` | `collections` | `list[Collection]` | |
| | `environments` | `list[Environment]` | |
| | `get_collections` | `Callable[[], Iterable[Collection]] \| None` | `None` |
| | `get_environments` | `Callable[[], Iterable[Environment]] \| None` | `None` |
| | `create_collection` | `CreateWorkspaceCollection \| None` | `None` |
| | `create_environment` | `CreateEnvironment \| None` | `None` |
| `McpEditorDefaults` | `environment` | `Environment \| None` | |
| | `host`, `port` | `str`, `int` | |
| `McpEditorLibrary` | `selections` | `list[dict[str, object]] \| None` | `None` |
| | `service` | `Any` | `None` |
| | `worker_factory` | `Callable[..., Any] \| None` | `None` |

### Constructors

Both stay keyword-only.

- `McpServersDialog`, six inputs: `operations`, `workspace`, `legacy`, `library_service=None`,
  `builtin_view=None`, `parent=None`.
- `_McpServerEditor`, seven inputs: `workspace`, `configuration`, `defaults`,
  `existing_configurations=None`, `library=McpEditorLibrary()`, `builtin_view=None`,
  `parent=None`.

The default `McpEditorLibrary()` avoids a fallback branch in `__init__`. The constructor passes
group fields to the existing phase helpers, whose signatures, order and caps stay the same.
Fallbacks for the live providers, `builtin_view` and the worker factory stay where they are.
`McpServersDialog` copies group fields to its current private attributes, so its methods do not
change except `_add` and `_edit`. No function is added to the dialog module.

### Opening the editor

`_add` and `_edit` each build new groups on every call, with collections, environments and
configurations read in the same order as today:

```python
workspace=McpEditorWorkspace(
    collections=list(self._collections()),
    environments=list(self._environments()),
    get_collections=self._collections,
    get_environments=self._environments,
    create_collection=self._create_collection,
    create_environment=self._create_environment,
),
```

`defaults` carries the legacy environment (`None` in `_edit`), host and port. `library` carries
only the service. `existing_configurations` is `list(self._configurations())`, and `parent` is
`self`. The two methods keep separate construction code because a shared helper would break the
frozen function list.

### Presenter

`_open_mcp_servers` builds the three dialog groups inline. It keeps the `getattr` lookup for
`save_library_server`, the `list(...)` wrapper around environments and the explicit parent. The
estimate is 391 lines: 6 more for the call and 1 for the import. The cap stays at 407.

### Import cycles

None arise. `pypost/ui/mcp_dialog_inputs.py` imports only `pypost.core` and `pypost.models` at
run time and needs no `TYPE_CHECKING` block. It refers to neither dialog class nor the presenter.
The existing `TYPE_CHECKING` import of `_McpServerEditor` in `mcp_builtin_collection_copy.py`
stays. That module reads editor widgets, not constructor inputs, so it does not change.

### Test migration

`tests/helpers/mcp_dialogs.py` provides `make_servers_dialog(**inputs)` and
`make_server_editor(**inputs)`, which accept the old flat names. Each uses an explicit table from
flat name to group and field.

- Unknown names raise `TypeError`. Missing required names still fail in the dataclass.
- Only supplied names are forwarded, so production defaults stay under test. Without library
  inputs, `library` is omitted.
- Values pass through uncopied because characterization tests check object identity.

`tests/test_mcp_library_collection_pypost_1280_repro.py:502-504` gets the dialog class through
`_require` and calls it as `dialog_class(...)`. A search for `McpServersDialog(` misses it. Keep
the `_require` check and build the dialog with `make_servers_dialog`.

These assertions change individually:

- **CH-1 `SIGNATURE`:** assert the exact ordered names and defaults of the seven inputs, and of
  the fields of the three editor groups. Keep the keyword-only, return annotation and
  46-attribute checks. Also assert that the groups are frozen. Update the module docstring
  (lines 3-5), which says the tests stay unchanged.
- **`test_mcp_builtin_collection_copy.py`**
  - Line 126: `workspace` is an editor input, and `create_collection` and `get_collections` are
    in `signature(McpEditorWorkspace)`.
  - Line 501: `workspace` is a dialog input, and `create_collection` is in
    `signature(McpServersWorkspace)`.
  - Lines 500, 513 and 514: read `create_collection` and `get_collections()` from
    `kwargs["workspace"]` and compare them with the same values.
- **`test_mcp_builtin_paired_env.py:279`:** read `create_environment` from `kwargs["workspace"]`
  and compare it with the same method.
- **`test_mcp_controls_presenter.py`**
  - Lines 121-128: the same eight equality checks on fields of `kwargs["operations"]`.
  - Lines 129-133: the same checks on `collections` and `environments` of `kwargs["workspace"]`,
    and on `environment`, `host` and `port` of `kwargs["legacy"]`.
  - Lines 134-135: unchanged, because `library_service` and `parent` stay top level.
  - Line 120: update the "13 injected callables" comment. Step 8 updates the same wording in
    `doc/dev/testing.md:2628`.
- **`test_mcp_builtin_dialog.py:401-402`:** unchanged, because `builtin_view` stays top level.

Behavior guards added in iteration 1 cover wiring that a wrong grouping could break. They replace
`_McpServerEditor.exec`, so no modal loop or wait is needed, and set an explicit timeout:

- `_add` and `_edit` show current collections and environments on a second opening;
- the open editor's providers return items created after it opened;
- `_add` and `_edit` forward `library_service` and `builtin_view`;
- the editor's parent is the server list;
- the legacy button appears only with MCP enabled, and preselects that environment.

## Q&A

**Does this follow the proposed grouping?** Yes. Related values travel together, and the inputs
that tests or callers set alone stay top level. The additions are the variadic check in the repro,
the builders landing before the constructor change, and separate editor and dialog iterations.
These keep each breaking change small.

**Why not pass the dialog's workspace group to the editor?** The dialog holds providers, while the
editor needs snapshots plus optional providers. One shared type would blur that difference.

**Why not pass the presenter's controller as `operations`?** The dialog would then depend on the
controller's method names, and tests could no longer supply single callbacks.

**Why a separate module, and why outside `dialogs/`?** It keeps the dialog module's function list
unchanged and lets PYPOST-1626 split that file without moving the inputs. It is not a dialog, so
it does not belong in the dialog inventory.

[dc]: https://docs.python.org/3/library/dataclasses.html
