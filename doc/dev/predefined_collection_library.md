# Predefined Collection Library

## Overview

PyPost exposes the repository's official examples as the predefined
`pypost-examples` collection library. It is a local template intended for browsing, inspection,
collection import, and MCP experiments. The source remains read-only so application actions do
not modify the maintained examples.

## Architecture

- `PredefinedLibraryService` locates and validates the bundled examples root.
- `LibraryManagerService` combines the predefined record with explicit user library connections.
- `LibraryPresenter` and `LibraryListWidget` render the template as a predefined source and
  expose only safe actions for it.
- Existing manifest and collection import services read the same validated manifest-declared
  files used by connected libraries.

The predefined record is discovered in memory and is not written to the durable connection
registry. This prevents automatic startup discovery from changing user configuration.

## API / Usage

### `pypost.core.bundled_resources.bundled_examples_root()`

Provides authoritative filesystem discovery of the bundled PyPost examples root directory.
It resolves candidate paths using a strict hierarchy:
1. **Sibling source checkout**: Checks `examples/` relative to the active `pypost` module
   (`Path(pypost.__file__).resolve().parent.parent / "examples"`). Requires `__init__.py` and
   a readable `pypost-library.yaml` whose `id` matches `pypost-examples`.
2. **Package resource**: Queries `importlib.resources.files("pypost.bundled_examples")` traversable
   when backed by a filesystem directory containing `pypost-library.yaml`.
3. **Fallback**: Returns `None` when neither location is present or valid.

### `PredefinedLibraryService(root=None)`

Creates the bundled-library boundary. When `root` is omitted (`None`), it automatically calls
`bundled_examples_root()` to locate the shipped examples root. Callers may also pass an explicit
`Path` or `str` root (e.g. in test suites).

### `LibraryManagerService(..., predefined_root=None)`

Pass `predefined_root` when the application resource layout is known by the composition root.
`list_connections()` returns the validated predefined record before explicit connections. The
record has stable ID `pypost-examples`, source type `Predefined bundled library`, and
`is_read_only=True`.

When constructing a manager around an explicitly injected test or alternate connection store,
pass `include_predefined=True` to include the template deliberately; the default application
manager enables it automatically.

### `copy_predefined_library(destination)` / `PredefinedLibraryService.copy_to(destination)`

Copies the validated examples to a new destination, rejects an existing destination or a path
inside the bundled source, validates the copy, and registers it as an ordinary editable local
library. Changes to the copy do not change `examples/`.

During copying, `copy_to` filters out packaging and runtime artifacts (`__init__.py`,
`__pycache__`, `*.pyc`) via `shutil.ignore_patterns`. This ensures user library copies stay pure
collection data without Python packaging artifacts.

## Configuration

No user setting is required. The examples manifest remains at `examples/pypost-library.yaml` and
declares the collection files, variables, and profiles. A packaged deployment must provide that
manifest and its declared collection files at the injected resource root.

## Troubleshooting

- **The predefined row is absent:** inspect `LibraryManagerService.diagnostics`; the manifest may
  be missing, invalid, have the wrong `pypost-examples` identity, or reference missing files.
- **An edit action is rejected:** the predefined row is intentionally read-only. Use
  `copy_predefined_library()` or the Library Manager's editable-copy action first.
- **A copy fails:** choose a new destination outside the bundled examples and ensure the parent
  directory is writable.

## Validation

Run the scoped checks through the repository Makefile:

```bash
make test PYTEST_ARGS='tests/test_predefined_library_pypost_1281_repro.py'
make lint
make typecheck
make verify-ai-tasks
```

## Planned Built-in MCP Source (PYPOST-1335)

This section records the epic architecture and progression across child issues.
See the [decomposition and issue dependencies](../../ai-tasks/PYPOST-1335/decomposition.md) and
[approved architecture](../../ai-tasks/PYPOST-1336/20-architecture.md) for acceptance criteria.

### Architecture and Ownership

The Built-in source is a filtered, read-only view of the shipped `pypost-examples`
library. It offers Jira Cloud, GitLab, and GitHub MCP collections; the generated `mcp.json`
synthetic test fixture remains available only through the examples library.

| Issue | Responsibility | Status |
| --- | --- | --- |
| PYPOST-1348 | Package `examples/` as `pypost.bundled_examples`; build guards | Complete |
| PYPOST-1349 | Shared locator and predefined-library integration | Complete |
| PYPOST-1350 | `builtin-collections.yaml` view and structural validation | Implemented |
| PYPOST-1351 | Persisted marker, runtime resolution and headless daemon startup | Implemented |
| PYPOST-1352 | Checked save, reconciliation, replacement and env refresh | Implemented |
| PYPOST-1353 | Built-in dialog source, read-only picker and server-table UI | Implemented |
| PYPOST-1354 | Editable paired-environment copy | Implemented |
| PYPOST-1355 | Copy for editing into a workspace collection | Implemented |
| PYPOST-1356 | Offline upgrade/copy end-to-end verification and user docs | Planned |

These nine children belong to epic PYPOST-1335 and sprint 2025, totaling 37 SP. Completed
PYPOST-1334 supplies the GitHub collection and environment and is linked to the epic.

Packaging maps `pypost.bundled_examples` to `examples/`, keeping one tracked source.
The shared locator first checks the `examples/` sibling of the imported `pypost`, then
the installed package resource, and returns `None` when neither is usable. The Built-in
view validates its collection and environment paths against the shipped library manifest.

A Built-in server persists `library_id = manifest_id = "pypost-examples"`, its
`library_collection_path`, and `bundled_library=True` (PYPOST-1351). Resolution uses the
predefined record directly, so a connected library with the same ID cannot shadow the bundle.
`LibraryRuntimeResolver` re-reads the installed collection on each start, including
headless daemon startup, to pick up content shipped by an application upgrade.

### Curated Built-in Catalog (`examples/builtin-collections.yaml`)

The Built-in catalog is declared in `examples/builtin-collections.yaml`. It provides a curated,
declarative registry of supported out-of-the-box MCP integrations shipped in the bundled examples
library:

```yaml
version: "1.0.0"
entries:
  - id: "jira-cloud-mcp"
    name: "Jira Cloud MCP"
    collection: "collections/jira_mcp.json"
    environment: "environments/jira_cloud.json"
  - id: "gitlab-mcp"
    name: "GitLab MCP"
    collection: "collections/gitlab_mcp.json"
    environment: "environments/gitlab.json"
  - id: "github-mcp"
    name: "GitHub MCP"
    collection: "collections/github_mcp.json"
    environment: "environments/github.json"
```

Key principles of the catalog format:
- **Curated entries**: Specifically pairs Jira Cloud, GitLab, and GitHub MCP collections with
  their respective template environments (`environments/jira_cloud.json`,
  `environments/gitlab.json`, `environments/github.json`).
- **Explicit exclusion of test fixtures**: The synthetic test fixture `collections/mcp.json`
  is deliberately omitted from this catalog. It does not possess a paired template environment
  and is intended solely for internal fixture testing, not as a user-facing built-in integration.
- **Manifest validation**: Every collection path listed under `entries` must be explicitly
  declared in the root `pypost-library.yaml` manifest. Catalog entries referencing undeclared or
  missing collections are excluded with diagnostic logs.

### `BuiltinCollectionEntry`

Defined in `pypost.core.builtin_collections.BuiltinCollectionEntry` as an immutable frozen
dataclass representing one curated entry:
- `collection_path`: Relative path within the examples root (e.g. `collections/jira_mcp.json`).
- `environment_path`: Relative path to paired template environment (for example,
  `environments/jira_cloud.json`).
- `name`: Human-readable display name, extracted from the catalog entry or the collection file.
- `collection_id`: Stable identifier of the collection (e.g. `jira-cloud-mcp`).
- `version`: Version string declared in the collection JSON (or `None`).

#### Identity Matching via `selection()`

To ensure seamless integration with the existing `McpServerConfiguration` model and library
selection mechanisms, `BuiltinCollectionEntry.selection()` produces a dictionary matching the
server configuration identity contract:

```python
entry.selection()
# -> {
#      "library_id": "pypost-examples",
#      "manifest_id": "pypost-examples",
#      "path": "collections/jira_mcp.json",
#    }
```

This guarantees identity alignment across the UI, persistent settings, and runtime resolution
subsystems without hardcoding path structures elsewhere.

### `BuiltinCollectionView`

`pypost.core.builtin_collections.BuiltinCollectionView` serves as the domain view layer over
`PredefinedLibraryService`:

- **Read-Only View Layer**: Operates purely over the validated predefined library root. It never
  modifies, writes, or persists data back into the bundled examples directory.
- **Fresh File Loading**: To prevent stale caches when application or library files are updated,
  `load_collection(collection_path)` and `load_paired_environment(collection_path)` perform fresh
  reads from disk on every invocation. Successive calls yield distinct model instances.
- **Graceful Diagnostics**: Rather than crashing the application or throwing uncaught exceptions
  during listing, missing catalog files, corrupted YAML, missing collections, or path traversal
  attempts are captured in `view.diagnostics` and logged with structured telemetry. When errors
  occur, `list_entries()` safely returns an empty list `[]`.
- **Identity Predicate**: `is_builtin(configuration)` checks whether a given
  `McpServerConfiguration` targets a valid curated built-in collection by verifying that
  `configuration.library_id == "pypost-examples"` and that `configuration.library_collection_path`
  matches one of the curated entries.

### Built-in MCP Server Configuration and Startup (PYPOST-1351)

`McpServerConfiguration` and `MCPServerRegistry` support out-of-the-box built-in MCP servers
backed directly by the shipped bundled examples library.

#### Configuration Model (`McpServerConfiguration.bundled_library`)

`McpServerConfiguration.bundled_library: bool = False` distinguishes built-in MCP servers from
workspace and normal library servers:
- **Default value**: Defaults to `False` when omitted, ensuring backward compatibility with
  existing persisted configuration files.
- **Validation rules (`validate_server_type_requirements`)**:
  - When `bundled_library` is `True`: requires `library_id="pypost-examples"`, `manifest_id`, and
    `library_collection_path`.
  - Rejection of non-examples `library_id`: setting `bundled_library=True` with any `library_id`
    other than `"pypost-examples"` raises
    `ValueError("bundled_library requires library_id 'pypost-examples'")`.
  - Rejection of missing `library_id`: setting `bundled_library=True` on a workspace server
    (where `library_id` is unset) raises `ValueError("bundled_library requires library_id")`.
  - Normal library and workspace rows: unaffected by this flag when `bundled_library=False`.
    Existing legacy rows carrying both `library_id` and a stale `collection_id` continue to validate
    and run with `library_id` precedence.

#### Runtime Resolution and Startup (`MCPServerRegistry`)

`MCPServerRegistry` resolves and manages the runtime lifecycle of built-in MCP server instances:
- **Default bundled adapter (`_BundledLibraryAdapter`)**: `MCPServerRegistry` initializes an
  internal private adapter backed by `BuiltinCollectionView` and `PredefinedLibraryService`. It
  exposes authoritative connections for `library_id="pypost-examples"` independently of whether
  an external `library_service` was injected.
- **View membership validation**: In `_runtime_inputs`, only curated entries returned by
  `BuiltinCollectionView.list_entries()` are permitted to start. If `library_collection_path` is
  missing from the curated view (for instance, uncurated test fixtures like `collections/mcp.json`
  or missing paths), startup cleanly fails and `_missing_reference` reports diagnostic
  `"missing built-in collection"`.
- **Runtime isolation**: Resolution calls `LibraryRuntimeResolver.resolve` with an empty
  `LocalLibraryOverlay(library_id="pypost-examples")` and no preset. This guarantees that user
  library configurations, stored overlays, or presets never shadow or alter the shipped
  collection or environment variable values. Variables are resolved strictly from the selected
  workspace environment and manifest defaults.
- **Auto-update on application upgrade**: Because resolution loads the bundled library directly
  on each server start, any updates to the shipped package collection files automatically reflect
  on subsequent server start without requiring modifications to persisted server settings.
- **Headless daemon compatibility**: `DaemonRuntime` instantiates `MCPServerRegistry` without
  an external `library_service`. Built-in MCP servers start seamlessly in headless daemon mode
  without requiring external library services or manual wiring changes.

### Built-in MCP Server Lifecycle and Controller Save (PYPOST-1352)

`MCPServerRegistry` and `McpServerSettingsController` implement robust lifecycle management,
dynamic reconfigure, manifest-preserving environment refresh, and checked persistence for
Built-in MCP server rows (`configuration.bundled_library=True`).

#### Registry Lifecycle Management (`MCPServerRegistry.reconcile_references`)

When workspace collection sets change or configuration dialogs (such as the Environment Manager)
close, `MCPServerRegistry.reconcile_references(valid_collection_ids, valid_environment_ids)`
reconciles reference validity across all running server instances:
- **Decoupling from workspace collections**: For Built-in rows
  (`configuration.bundled_library=True`), reference validation is completely decoupled from
  `collection_id` and `valid_collection_ids`. Because Built-in rows have `collection_id=None`,
  evaluating workspace collections would falsely stop running Built-in endpoints. Changes to
  `valid_collection_ids` have zero effect on running Built-in servers.
- **Validation against curated catalog**: Collection validity is checked against the curated
  catalog entries retrieved via `self._builtin_view.list_entries()`. Specifically,
  `configuration.library_collection_path` must exist within the set of curated entry paths.
- **Environment lookup**: Environment validity is checked against `valid_environment_ids` (or
  `self._environment_lookup` when IDs are omitted).
- **Diagnostic status on failure**: Running Built-in instances are halted only when their selected
  environment is deleted (`"{instance_id} cannot run: missing environment for port {port}"`) or if
  the curated collection entry is missing from the bundle (`"{instance_id} cannot run: missing`
  `built-in collection for port {port}"`).

#### Dynamic Reconfiguration (`MCPServerRegistry.reconfigure`)

Running Built-in instances can be reconfigured dynamically (such as updating ports or host settings)
without interruption:
- **Reference validation (`_validate_replacement_references`)**: Checks that the replacement's
  `library_collection_path` belongs to `self._builtin_view.list_entries()` and that its
  `environment_id` resolves in `_environment_lookup`. Workspace collections are never evaluated and
  no `collection_id` is required.
- **In-place migration**: The registry performs zero-downtime reconfiguration by binding the new
  manager before stopping the existing instance, keeping the endpoint active.

#### Environment Refresh with Preserved Manifest Defaults (`MCPServerRegistry.refresh_environment`)

When workspace environment variables are updated:
- **Targeted resolution**: `MCPServerRegistry.refresh_environment(environment_id)` identifies all
  servers selecting that environment ID. For Built-in rows, it re-resolves the runtime configuration
  via `LibraryRuntimeResolver` using `self._bundled_adapter` and candidate overlay
  `LocalLibraryOverlay(library_id="pypost-examples")`.
- **Preservation of manifest defaults**: Rather than replacing runtime variables with raw
  environment key-values (which would discard manifest defaults for variables the user environment
  omits), resolver re-execution guarantees that manifest default variables survive when the
  environment omits them, while applying updated workspace values and overridable key suppliers.

#### Controller Save and Checked Persistence (`McpServerSettingsController.upsert_mcp_server`)

`McpServerSettingsController.upsert_mcp_server` provides dedicated persistence and validation for
Built-in server rows:
- **Dedicated branch**: Built-in saving executes in an explicit branch
  (`if configuration.bundled_library:`) that strictly precedes generic library handling
  (`if configuration.library_id:`).
- **Curated view membership validation**: The controller verifies that
  `configuration.library_collection_path` matches a curated entry in
  `self.registry._builtin_view.list_entries()`. Uncurated or non-catalog paths are rejected with
  `ValueError("builtin_invalid: uncurated built-in collection path ...")`.
- **Preflight resolution**: Resolves runtime configuration through `LibraryRuntimeResolver` using
  `self.registry._bundled_adapter` and an empty overlay candidate to preflight validation before
  touching persisted settings.
- **Complete overlay isolation**: Executes
  `LibraryMcpSaveTransaction(store=store, ..., overlay={})`. Passing `overlay={}` guarantees that
  no overlay files are created or modified on disk. Shipped bundled library resources remain
  strictly read-only.
- **Isolation against duplicate external libraries**: Resolving via `self.registry._bundled_adapter`
  ensures that user-connected external libraries sharing the identifier `pypost-examples` cannot
  shadow, corrupt, or alter curated Built-in definitions.
- **Transactional rollback**: If the server is running, the controller applies changes via
  `self.registry.reconfigure`. If stopped or new, it commits candidate settings via the transaction
  and updates the registry via `self.registry.upsert`. Any failure during save or registry upsert
  triggers atomic rollback of settings and registry snapshots, leaving existing state intact.

### Built-in Collection Source in MCP Servers Dialog (PYPOST-1353)

`_McpServerEditor`, `McpServersDialog`, and `McpControlsPresenter` integrate the curated
`BuiltinCollectionView` into the interactive UI:

#### Collection Source Selection and Widget Visibility (`_McpServerEditor`)

- **Third collection source option**: The Collection Source dropdown in `_McpServerEditor`
  provides `"Built-in"` (`"builtin"`) alongside `"Workspace collection"` (`"workspace"`) and
  `"Connected library"` (`"library"`).
- **Curated picker population**: Selecting `"Built-in"` displays the `_builtin_collection` picker,
  dynamically populated from `BuiltinCollectionView.list_entries()`. Each entry item text is
  formatted with a `(read-only)` suffix (e.g., `Jira Cloud MCP (read-only)`).
- **Informational tooltip**: Each picker entry carries a tooltip:
  `"Shipped with PyPost and updated on application upgrade (read-only)."`
- **Hiding preset and overlay widgets**: Built-in collections do not support user presets or
  variable overlays. When `"Built-in"` is selected, `_library_profile` and `_library_variables`
  (and their layout labels) are hidden, alongside workspace `_collection` and library pickers.
- **Strict environment requirement**: Saving a Built-in server requires both a collection and a
  workspace environment selection. If no environment is chosen, `_accept_if_complete` rejects save
  with inline error `"Collection and environment are required."`.

#### Configuration Emission and Editing Preselection

- **Emitted configuration**: On save, `_McpServerEditor.configuration()` emits an
  `McpServerConfiguration` with:
  - `bundled_library = True`
  - `library_id = "pypost-examples"`
  - `manifest_id = "pypost-examples"`
  - `library_collection_path = entry.collection_path`
  - `library_collection_index = None`
  - `collection_id = None`
  - `environment_id = str(self._environment.currentData())`
- **Editing preselection**: Opening an existing server with `configuration.bundled_library=True`
  preselects `"Built-in"` in `_collection_source`, preselects the matching entry in
  `_builtin_collection`, and preselects the saved `environment_id`.
- **Backward compatibility guard**: Legacy rows pointing to `library_id="pypost-examples"` where
  `bundled_library=False` continue to open under `"Connected library"` (`"library"`), preserving
  backward compatibility for unbundled library rows.

#### Server Overview Table (`McpServersDialog`)

- **Read-only description in table**: In `McpServersDialog._populate_table`, rows with
  `configuration.bundled_library=True` render their collection column as:
  `Built-in / <name> (read-only)` (e.g. `Built-in / Jira Cloud MCP (read-only)`), resolved via
  `_builtin_view` by matching `configuration.library_collection_path`.

#### Presenter Dependency Injection (`McpControlsPresenter`)

- **View injection**: `McpControlsPresenter._open_mcp_servers` resolves `builtin_view` from
  `controller.registry._builtin_view` and injects it into `McpServersDialog`. The dialog passes
  `builtin_view` down to `_McpServerEditor` instances during server addition and editing.
- **Input groups**: Related constructor inputs travel in frozen dataclasses from
  `pypost/ui/mcp_dialog_inputs.py`:

  | Group | Built by | Passed to |
  | --- | --- | --- |
  | `McpServerOperations` | `McpControlsPresenter` | `McpServersDialog` |
  | `McpServersWorkspace` | `McpControlsPresenter` | `McpServersDialog` |
  | `LegacyMcpSetting` | `McpControlsPresenter` | `McpServersDialog` |
  | `McpEditorWorkspace` | `McpServersDialog` | `_McpServerEditor` |
  | `McpEditorDefaults` | `McpServersDialog` | `_McpServerEditor` |
  | `McpEditorLibrary` | `McpServersDialog` | `_McpServerEditor` |

  The dialog builds the editor groups on every Add or Edit. The `collections` and `environments`
  lists are therefore fresh snapshots, while `get_collections` and `get_environments` stay live.
  The dialog takes `library_service` and `builtin_view` as separate inputs. The editor takes
  `configuration`, `existing_configurations` and `builtin_view` separately. Add a new input to
  the matching group instead of adding a constructor parameter, and set a new editor input in
  both `_add` and `_edit`.

### Editable Paired Environment Workflow (PYPOST-1354)

#### Overview

The Built-in server editor offers an optional **Create editable copy of paired environment**
action for local Built-in servers. It derives an editable workspace environment, saves it through
the canonical environment owner, then selects it after durable acknowledgment. Any existing
workspace environment remains a valid manual choice, and saving still requires an environment.
The raw paired template loader and shipped template files remain unchanged.

#### Architecture and Ownership

```mermaid
flowchart LR
    Editor[MCP server editor] --> View[BuiltinCollectionView derivation]
    Editor --> Dialog[McpServersDialog]
    Dialog --> Controls[McpControlsPresenter]
    Controls --> Owner[EnvPresenter canonical owner]
    Owner --> Storage[StorageManager or encrypted gateway]
    Storage --> Ack[Durable outcome]
    Ack --> Owner
    Owner --> Published[Canonical list and editor selection]
```

`EnvPresenter` injects its `create_workspace_environment` bound method into
`McpControlsPresenter`. The callback is forwarded through `McpServersDialog` to each
`_McpServerEditor`, alongside a live environment supplier. Dialogs never construct another
storage manager or persist their local environment snapshots.

The presenter delegates the scoped staging algorithm to `env_presenter_creation.py`. A copy
is staged outside the canonical list and selectors until its save succeeds. Saves initiated
while the copy is pending include the staged candidate, preserving unrelated environment
updates. Successful publication appends to the latest canonical list and preserves the
application-wide active environment; only the initiating editor selects the new copy.

Encrypted creation uses a reserved negative save sequence. Only that sequence's `persisted`
outcome publishes the candidate; worker dispatch, unrelated outcomes, and
`coalesced_into_newer_save` cannot acknowledge it. On failed/incomplete completion the staging
state is cleared. `discard_pending_environment` removes the failed candidate from an already
queued snapshot before dispatch, retaining its existing request-update disposition sequences.
The gateway delivers save outcomes before starting its pending worker.

The editor disables repeated copy while pending. Completion uses a weak reference, checks Qt
object validity and closed-dialog state, and captures the selected paired path/source. A saved
copy remains canonical if the editor changes source, but is not selected into the changed
context. Closing the editor leaves persistence owned by the presenter.

#### API and Usage

`BuiltinCollectionView.load_paired_environment(collection_path)` reads the raw template. Use
`derive_paired_environment(collection_path, existing_environments=())` to build a sanitized
copy without persisting it:

```python
candidate = builtin_view.derive_paired_environment(collection_path, workspace_environments)
```

Derivation deep-copies variable containers and metadata, clears values whose keys are hidden,
preserves non-secret defaults and `enable_mcp`, assigns a fresh UUID, and chooses the first
available display name (`name`, `name (2)`, and so on). The presenter rechecks ID and name
collisions against its current canonical environments at admission.

The shared callback types live in `pypost.core.environment_creation`:

```python
EnvironmentCreationCompletion = Callable[[Environment | None, str | None], None]
CreateEnvironment = Callable[[Environment, EnvironmentCreationCompletion], bool]
```

Call `EnvPresenter.create_workspace_environment(candidate, completion)` on the GUI thread.
A `True` result means admitted, not necessarily persisted. The completion receives
`(persisted_environment, None)` on success or `(None, user_safe_error)` on failure, exactly once
for an admitted operation. With encryption disabled, completion can run before the call returns.
With encryption enabled, it follows the correlated gateway outcome on the GUI thread.
A `False` result means rejection with no later completion; keep the existing selection and allow
retry. Register pending UI state before invoking the callback to support synchronous completion.

Standalone editors may omit `create_environment`; their copy action is disabled. Production
composition supplies both creation and the live environment supplier. Do not treat a missing
persistence owner as successful creation or add a candidate directly to a dialog-local list.

#### Configuration, Provenance, and Encryption

`Environment.builtin_environment_path: str | None = None` stores the exact validated
manifest-relative paired path, such as `environments/github.json`. It is serialized through
the existing environment adapter and survives rename/reload. Legacy environments default to
`None`; names, prefixes, and variable overlap do not infer origin.

The action is highlighted only when no canonical environment has that exact provenance.
Entries sharing one paired template legitimately share the marker. The action stays available
for repeated copies after the first matching environment exists.

No new setting or secret store is introduced. `AppSettings.env_encryption_enabled` controls the
existing save route; `None` follows `PYPOST_ENV_ENCRYPTION_ENABLED`. Key sources and encryption
policy are unchanged; see [environment encryption](environment_encryption_at_rest.md) and
[asynchronous environment storage](environment_storage_async.md). Unencrypted saves complete
synchronously, while encrypted saves use the existing worker and atomic workspace write.

#### Troubleshooting and Diagnostics

- **Copy is disabled:** verify local/Built-in source, a valid paired entry, and the injected
  creation callback. A pending copy also disables repeated creation.
- **Creation is rejected:** admission closes during teardown or while another copy/storage
  operation is active. Wait for storage to drain and retry; preserve the previous selection.
- **Template loading fails:** verify the curated collection's paired file and validated entry.
  The inline error reports a safe retry message; bundled files must remain read-only.
- **Persistence fails:** use the existing storage failure reporting. The failed candidate is
  not published, and a queued staged snapshot is cleaned before dispatch. Resolve workspace
  permission/key configuration problems and retry.
- **Copy saved but not selected:** check whether the editor changed source or closed during
  persistence. This intentionally prevents a late callback selecting into an unrelated context.
- **Highlight remains after a similarly named environment exists:** inspect exact provenance.
  Legacy and unrelated environments remain selectable but do not prove template derivation.

The derivation event is `builtin_paired_environment_derived`. The canonical workflow emits
`workspace_environment_creation_admitted`, `_rejected`, `_succeeded`, and `_failed` with stable
reason codes, IDs, negative correlation sequences, and counts. UI template/owner exceptions
emit `builtin_paired_environment_copy_failed` with a fixed reason. New diagnostics omit variable
values, display names, template contents, and raw exception text. Existing storage/lifecycle
metrics are reused; no copy-specific metric schema or dashboard is introduced.

#### Make Validation

```bash
make test PYTEST_ARGS='tests/test_mcp_builtin_paired_env.py'
make test PYTEST_ARGS='tests/test_env_presenter.py tests/test_environment_storage_gateway.py'
make lint
make typecheck
make verify-ai-tasks
make check
```

The 18-case paired-copy repro uses explicit timeouts and bounded worker/event-loop gates. It
covers immutable sanitized derivation, provenance, UI optionality/highlighting, callback
admission/completion, canonical ownership/wiring, failed retry, and real encrypted acknowledgment
with unrelated queued updates. Baseline full-suite failures are tracked separately in
[the task debt report](../../ai-tasks/PYPOST-1354/60-tech-debt.md); focused green evidence must
not be presented as a claim that all repository tests pass.

### Editable Workspace Collection Workflow (PYPOST-1355)

#### Overview

The local Built-in MCP editor offers **Copy for editing** for the selected curated collection.
It creates an independent workspace collection and selects it in the open editor. The visible
note states that workspace copies no longer receive shipped updates. The original bundled
collection remains read-only and unchanged; other servers retain their associations.

Copying persists an asset independently of configuring a server. **Save** switches that server
to the selected Workspace collection. **Cancel** retains the original server association and
keeps the workspace copy; cancelling a new-server editor creates no server configuration.
The selected workspace environment is preserved. This action does not create an environment.

#### Architecture and Canonical Ownership

MainWindow injects `CollectionsPresenter.create_workspace_collection` through
`McpControlsPresenter.set_collection_creator`, `McpServersDialog`, and `_McpServerEditor`.
`BuiltinCollectionCopy` in `pypost.ui.mcp_builtin_collection_copy` handles action visibility,
safe inline feedback, and selection. It never writes storage or inserts into a dialog-local list.

The owner rejects active collection loads/imports and teardown. It deep-copies the source,
clears `library_link`, allocates a fresh collection UUID, and chooses a free display name:
`<Built-in name> (copy)`, then `(copy) (2)`, `(copy) (3)`, and so on. The pure import planner
reserves request/WebSocket IDs; copy preparation also reserves MCP profile IDs. Request payloads,
variables, presets, descriptions, and versions remain equivalent; identity changes prevent
global workspace lookup indexes from shadowing another editable copy. Nested presets are
isolated by the initial deep copy.

The creation helper saves the new collection through `RequestManager.storage.save_collection`
before publishing it. Successful saving is followed by `RequestManager.apply_loaded_collections`,
request-index rebuilding, tree refresh/state restoration, and `collections_changed`. Existing
listeners refresh MCP tools and environment choices. The returned copy is resolvable through
`CollectionsPresenter.collection_by_id` and normal editable request lookup. The editor reloads
choices from the live provider, switches source, then selects the saved ID after source-change
handling clears incompatible identities.

#### API and Usage

The shared type and pure preparation function live in `pypost.core.collection_creation`:

```python
CreateWorkspaceCollection = Callable[[Collection], Collection | None]
plan = prepare_workspace_collection(source, existing_collections)
```

The planner returns an import plan and performs no IO. For application creation, call
`CollectionsPresenter.create_workspace_collection(source)` on the GUI thread. It returns the
canonical saved Collection on success, `None` on busy/disposed rejection, or raises the original
save error after attempting narrow cleanup. This callback is synchronous: a returned collection
means persistence and publication completed. There is no separate admission acknowledgement,
worker, delayed completion, or pending snapshot as there is for encrypted environment creation.

`BuiltinCollectionView.load_collection(collection_path)` remains the raw loading API. The editor
loads the selected curated entry, deep-copies it, applies the entry's display name, and invokes
the owner. It receives `create_collection` plus `get_collections`, the live canonical supplier.
Standalone controls/dialogs/editors may omit the creation capability; the action is disabled
while existing manual Workspace selection and Save/Cancel continue to work.

#### Configuration and Storage

No new setting, collection provenance field, library connection, or encryption route is added.
Collection copies use the existing workspace JSON storage; environment encryption settings do
not encrypt collection files. Collection definitions retain their values and templates. The
paired-environment action separately clears secret environment defaults as described above.

On Save, the server keeps its server ID and chosen environment, uses the selected workspace
`collection_id`, has `bundled_library=False`, and clears `library_id`, `manifest_id`,
`library_collection_path`, and `library_collection_index`. No other server is reassociated.
The detached collection has `library_link=None` and follows workspace editing rather than
future shipped collection updates.

#### Troubleshooting and Diagnostics

- **Copy is disabled:** verify local/Built-in source, a valid entry, and injected
  `create_collection`. Repeated clicks are disabled during the synchronous operation.
- **Workspace is busy:** finish the active import/load and retry. Teardown also rejects
  admission. No copy is written or selected when admission returns `None`.
- **Template loading fails:** check the curated catalog, manifest membership, and readable
  shipped collection. Keep shipped resources unchanged; the editor shows a safe retry message.
- **Saving fails:** the owner leaves canonical collections, the tree, and editor selection
  unchanged and attempts `delete_collection(new_id)` once. It does not pass a collection name,
  which could delete an unrelated legacy name-based file. Resolve filesystem problems and retry.
- **Cleanup also fails:** `workspace_collection_cleanup_failed` identifies the fresh ID safely.
  A partial file may remain on disk because existing collection writes are not atomic. Inspect
  only that ID's workspace file after resolving filesystem access; do not delete by display name.
  The original save error remains the operation outcome, and no live copy was published.

Owner diagnostics use `workspace_collection_creation_admitted`, `_rejected`, `_succeeded`, and
`_failed`, with IDs, counts, and fixed reasons. Editor exceptions use
`builtin_collection_copy_failed` with `reason=load` or `reason=create`. New logs exclude names,
request/variable values, credentials, and raw exception text. Existing logging/metrics
infrastructure is retained; no copy-specific metric schema is introduced.

#### Make Validation

```bash
make test PYTEST_ARGS='tests/test_mcp_builtin_collection_copy.py'
make test PYTEST_ARGS='tests/test_mcp_servers_dialog.py tests/test_collections_presenter.py'
make lint
make typecheck
make check-baseline-metrics
make verify-ai-tasks
make check
```

The 16-case repro has explicit timeouts and bounded teardown. It covers canonical persistence,
tree/index editability, repeated identity/name safety, independent contents, shipped bytes,
Save/Cancel and environment boundaries, callback forwarding, rejection/failure cleanup, and
safe diagnostics. Filed full-suite baseline failures remain separate in
[the collection-copy debt report](../../ai-tasks/PYPOST-1355/60-tech-debt.md).

### Offline Upgrade and Editable Copy Acceptance (PYPOST-1356)

[The user feature guide](../user/builtin-mcp.md) explains Built-in selection, read-only
collections, both editable-copy actions, shipped updates, and the explicit exclusion of
existing examples-library servers and workspace copies from automatic migration.

The maintained discovery boundaries are
[`bundled_resources.py`](../../pypost/core/bundled_resources.py), which locates the authoritative
installed/source examples root, and
[`builtin_collections.py`](../../pypost/core/builtin_collections.py), which validates curated
catalog entries and loads their collections or paired environments. Keep existing example-path
references unchanged when documenting these boundaries.

Run the connected offline acceptance scenario with:

```bash
make test PYTEST_ARGS='tests/test_mcp_builtin_upgrade_e2e.py -q'
```

The single scenario uses actual editor copy and Save buttons, canonical `EnvPresenter` and
`CollectionsPresenter` persistence, `RequestManager` indexing, on-disk settings through
`McpServerSettingsController`, and the real `MCPServerRegistry`. Its recording manager subclasses
`MCPServerManager` and replaces only socket/thread start/stop. Real `MCPServerImpl.register_tools`
and asynchronous `list_tools` still produce the exposed tool schemas. Resolution, collection
loading, copy ownership, and configuration persistence are not mocked.

The sequence starts a Built-in server with its copied paired environment, then stops it and
replaces the complete temporary bundle at the same injected root with version 2. The next start
must expose updated/added tools and exclude the old tool without changing the saved Built-in
association. It then creates a workspace collection copy, verifies durable contents and identity,
and saves the server against that copy while retaining the selected environment. Removing the
installed bundle root must not prevent the workspace-backed server from starting with its
persisted copied tools. Shipped source bytes remain unchanged by copying.

The fixture uses a temporary valid manifest/catalog and JSON assets, placeholder secret values,
and explicit disabled environment encryption; it needs no credential/key configuration. Hidden
values are emptied in the environment copy. No sockets, network threads, HTTP invocation, live
accounts, or real installation service are exercised. Transport/invocation and encrypted-storage
coverage remain in their focused suites. The test has a 60-second timeout and 5-second bounded
GUI waits and teardown, and closes editors before clearing the registry and presenters.

If this scenario fails, first identify the boundary: environment persistence/selection, saved
source association, fresh shipped resolution, tool registration, or detached workspace lookup.
Do not hide an actual behavior failure behind a skip or an artificial red expectation. A live
bind error cannot originate from this recording transport. Known repository-wide audit snapshots,
Make install timeouts, and fixture flake8 reporter failures are separately recorded in
[the task debt report](../../ai-tasks/PYPOST-1356/60-tech-debt.md); distinguish their exact nodes
from an acceptance failure.

User documentation validation runs through `make lint-docs check-docs-links`; artifact validation
uses `make verify-ai-tasks`. The default documentation targets scan user guides/README files,
so validate this developer guide explicitly with the existing validators through a temporary
Make target when editing it. The task roadmap records the complete `make check` result and
baseline-relative classification.

### Structural Consistency Testing Principles

Paired template environments serve as user templates and configuration baselines. To ensure
they never drift from manifest definitions while avoiding brittle value checks or breaking live
fixtures, automated contract tests (`tests/test_builtin_collections.py`) enforce structural
consistency rules:

1. **Manifest Variable Validation**: The set of variable keys present in the paired environment
   must strictly equal the set of collection variable names declared in the library manifest
   (`pypost-library.yaml`). Missing or extraneous keys fail validation.
2. **Secret Hidden Keys**: Every variable declared as `secret: true` in the manifest must be
   registered in the environment's `hidden_keys` list.
3. **Non-Empty Committed Placeholders**: Secret variables in the committed environment files
   must contain non-empty string placeholders (e.g. `your-jira-api-token`).
4. **Overridable Keys Subset**: All keys listed in `mcp_overridable_keys` must be a strict subset
   of the environment's variable keys.
5. **No Value Comparison**: Structural testing explicitly avoids comparing actual variable
   values against manifest presets or defaults. This guarantees that realistic placeholders
   and test fixtures (e.g. `tests/test_example_fixtures.py`, `tests/test_jira_mcp_live_smoke.py`)
   remain functional and uncorrupted.

### Usage and Editable Copy Workflows

Users select Built-in in the MCP server editor, choose a read-only collection, and select a
workspace environment. Saving requires an environment. The implemented optional paired-copy
workflow is described above; it creates fresh identity, conflict-safe naming, retained metadata,
and empty secret values.

Built-in variables use the selected workspace environment, with manifest defaults only for
missing keys. Built-in resolution applies no library preset or overlay, and the controller save
writes no shared library overlay.

Copy for editing creates an editable workspace collection and selects it in the open editor.
Only Save switches the persisted server to that copy; Cancel leaves the server on Built-in
while retaining the workspace copy. Copies no longer receive shipped updates.

### Diagnostics and Limits

- Missing bundle: the locator will retain the predefined-library-unavailable diagnostic
  (PYPOST-1349). Check the sibling tree or installed package contents.
- Invalid view: missing files, invalid JSON, or invalid membership produces an empty Built-in list
  with a diagnostic (PYPOST-1350). Check the shipped view and manifest.
- Non-entry collection path: a persisted row will load but will not be served, reporting
  `missing built-in collection` (PYPOST-1351); saving it will raise `builtin_invalid`
  (PYPOST-1352). Select a valid curated entry.
- Deleted selected workspace environment: lifecycle reconciliation will stop the running server
  and report `missing environment` (PYPOST-1352). Select or create a workspace environment.

There is no migration of existing workspace or Library servers. Missing marker fields will
default to `False`, and `library_id` precedence over a stale `collection_id` will remain intact.
Ordinary-library lifecycle repairs (reconcile collection resolve, reconfigure validation, and
`LibraryRuntimeResolver` env refresh) are documented under
[Ordinary library lifecycle (PYPOST-1347)](mcp_server_registry.md#ordinary-library-lifecycle-pypost-1347).

### Packaging Implementation and Verification (PYPOST-1348)

The packaging foundation introduced in PYPOST-1348 establishes `examples/` as package data
without maintaining a separate source copy:
- `pyproject.toml` explicitly declares `packages` including `pypost.bundled_examples`, mapped via
  `[tool.setuptools.package-dir]` to the repository `examples/` directory.
- `[tool.setuptools.package-data]` explicitly matches `pypost-library.yaml`, `README.md`,
  `collections/*.json`, `environments/*.json`, and reserves `builtin-collections.yaml`.
- An isolated verification script `scripts/check_package_data.py` inspects built wheels to verify
  that every application initializer and all required bundled examples members are present and
  identical to their canonical sources.
- The `make check-package-data` target builds an isolated wheel with `pip wheel --no-deps` into a
  temporary directory and executes `scripts/check_package_data.py` to ensure package integrity.
  This check runs as part of `make test-slow`.
