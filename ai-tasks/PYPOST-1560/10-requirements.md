# PYPOST-1560: Validate unique MCP server ports before persisting configuration

## Goals

Ensure that every MCP server configuration change enforces global port uniqueness before any
configuration data is persisted, protecting user settings and running endpoints from corrupt saves
and silent data integrity violations.

From a business perspective, users managing multiple MCP servers (local workspace collections,
connected library collections, built-in collections, and upstream proxies) expect reliable,
conflict-free endpoint management:

- **Prevent corrupt saved settings**: A configuration containing two server rows with the same port
  must never be written to disk, even when the rows target different bind hosts, because ports
  identify MCP endpoints globally across the application.
- **Protect active servers and existing settings**: Rejecting an invalid duplicate-port save before
  writing journals, settings, or overlays guarantees that previously saved configurations and
  currently running server endpoints remain untouched and operational.
- **Guide users proactively in the editor**: Users adding a new server should not be steered into
  an already-occupied legacy port by default, and users submitting a duplicate port should receive
  a clear, actionable validation message rather than a generic persistence failure.
- **Preserve legitimate edits**: Editing an existing server row without changing its port must
  always succeed without falsely treating the row's own port as a conflict.
- **Keep error causes clear**: Configuration-level port collisions between configured rows must
  remain distinct from runtime operating-system port conflicts caused by external processes.

## Implementation Language

- Python

## User Stories

- As an MCP server user, I want adding a new proxy, workspace, connected library, or built-in
  server with a port already used by another configured server row to be rejected before anything
  is written, so that my existing configuration and running servers stay intact.
- As an MCP server user, I want editing an existing server row to allow keeping its current port
  without a false conflict error, while changing its port to one already assigned to another row
  is rejected cleanly.
- As an MCP server user, I want duplicate port checks to apply consistently even if two server
  rows specify different bind hosts, so that saved configurations remain valid under strict reload.
- As an MCP server user, I want the server editor dialog to suggest an available port rather than
  an already-configured legacy port when adding a new row where practical, and to show a clear
  validation message if I enter a duplicate port.
- As an MCP server user, I want configuration port-uniqueness errors to be distinct from runtime
  socket bind failures when starting or reconfiguring a server, so that I know whether to fix my
  saved row ports or stop an external process holding the port.

## Definition of Done

1. **Failing Reproduction Established First**:
   - Before any production behavior changes, an automated failing reproduction demonstrates that
     saving a server row with a duplicate port currently bypasses uniqueness validation at the
     persistence boundary.

2. **Pre-Persistence Uniqueness Validation**:
   - Adding or updating any MCP server row (proxy, workspace collection, connected library, or
     built-in collection) validates the candidate application settings for unique ports before any
     save journal, settings file, or library overlay write occurs.
   - Reconfiguration paths for both stopped and running server rows preserve the unique-port
     invariant and leave the prior settings and running server registry intact if rejected.

3. **Global Port Uniqueness Across Hosts and Rollback Safety**:
   - Duplicate ports are rejected even when the conflicting server rows use different bind hosts.
   - Rejected saves perform no partial writes and preserve previous persisted settings, overlay
     state, and active runtime server endpoints.
   - Unique-port saves across all row types continue to persist and activate normally.

4. **Server Editor Dialog Usability**:
   - The server editor dialog presents a clear, usable validation message when the user attempts
     to save a port already assigned to another configured server row.
   - When adding a new server row, the editor avoids pre-populating a port that is already
     assigned to an existing server row where practical.
   - When editing an existing server row, the editor allows saving that row with its own existing
     port without false rejection.

5. **Separation from Runtime Bind Conflicts**:
   - Configuration-time duplicate-port validation remains separate from runtime operating-system
     socket bind conflict detection and error reporting.

6. **Automated Verification and Quality Gate**:
   - Automated tests cover duplicate ports across identical and different bind hosts, successful
     unique-port saves, self-port preservation during edits, and rollback/no-write safety upon
     rejection.
   - Repository quality gates and task artifact checks pass.

## Task Description

### Business Problem and Context

Users can configure multiple independent MCP server endpoints in the application, each with its
own host, port, and source type (workspace collection, connected library collection, built-in
collection, or upstream proxy). By product rule, each configured server row must use a globally
unique port regardless of its bind host.

On 2026-12-04, an incident occurred while adding a proxy server in the MCP Servers interface,
surfacing a generic persistence failure (`persistence_failure: MCP settings or overlay could not
be saved`). Investigation confirmed that duplicate configured ports represent a real failure path
at the persistence boundary (though not yet proven to be the cause of that specific incident):

- Building candidate application settings during a server save currently bypasses the global
  unique-port check, allowing invalid duplicate-port settings to be written to disk and only
  rejected afterward when settings are reloaded strictly.
- When creating a new server row, the editor pre-populates the legacy default port even when that
  port is already occupied by an existing server row, and does not proactively warn the user or
  reject the duplicate port before attempting persistence.

### Scope In

- Validating candidate application settings against the global unique-port rule at the shared
  persistence boundary prior to writing any journal, settings store, or library overlay.
- Applying pre-persistence validation consistently across proxy, workspace, connected library, and
  built-in server rows, as well as reconfiguration flows for running and stopped rows.
- Ensuring rejected duplicate-port operations leave prior settings, journals, overlays, and the
  running server registry unmodified.
- Updating the MCP server editor dialog to:
  - Avoid defaulting new rows to an already-configured port where practical.
  - Display a clear validation message when a duplicate port is chosen.
  - Allow editing an existing row while retaining its own port.
- Adding automated tests (starting with a failing reproduction) covering duplicate ports across
  different bind hosts, unique-port saves, edit self-port preservation, and no-write/rollback
  safety, while preserving distinct handling for runtime socket bind conflicts.

### Scope Out

- Changing the global port-uniqueness policy (for example, allowing the same port on different
  bind hosts is explicitly out of scope; ports remain globally unique across all rows).
- Investigating unrelated causes of the 2026-12-04 proxy incident beyond the confirmed duplicate
  port failure path.
- Altering runtime operating-system socket bind conflict detection or external-process error
  messages.
- Modifying settings schema structure or migrating historical configuration files on disk.

### Main Domain Entities

- **MCP Server Row**: A persisted endpoint configuration (proxy, workspace collection, connected
  library collection, or built-in collection) identified by a stable ID and assigned a bind host
  and globally unique port.
- **Application Settings Snapshot**: The complete persisted configuration state containing all
  configured MCP server rows, subject to global port uniqueness.
- **Persistence Boundary**: The atomic save path responsible for staging journals, writing
  settings and library overlays, and rolling back on failure.
- **Runtime Server Registry**: The live manager tracking active and stopped MCP server instances
  and handling live endpoint reconfiguration.
- **MCP Server Editor Dialog**: The user interface used to create new MCP server rows or modify
  existing ones before submitting them to the persistence boundary.

### Constraints and Assumptions

- Ports identify MCP server endpoints globally across all configured rows, irrespective of bind
  host.
- Existing valid configurations and non-conflicting server lifecycle operations (start, stop,
  remove, reconfigure) must remain backward compatible.
- All repository testing, linting, and task verification must follow project quality standards.

## Q&A

- **Why is pre-persistence unique-port validation needed instead of relying on strict reload
  checks?**
  - **Business reason**: Relying on post-write reload checks allows invalid data to touch disk,
    triggers confusing generic persistence failure messages, and risks unnecessary journal and
    rollback churn. Rejecting duplicate ports before any write protects data integrity and gives
    users immediate, understandable feedback.
- **Why should the editor avoid defaulting to an already-configured legacy port?**
  - **Business reason**: When a user already has a server on the legacy port and opens the dialog
    to add a second server (such as a proxy), pre-filling that occupied port sets the user up for
    an immediate collision if they do not manually change it. Choosing an unoccupied port where
    practical prevents accidental conflicts.
- **Is duplicate-port configuration validation the same as a runtime socket bind error?**
  - **Business reason**: No. Configuration validation prevents two saved server rows in the
    application from claiming the same port, whereas a runtime socket bind conflict occurs when
    an external process on the machine is already listening on an otherwise uniquely configured
    port. Keeping them separate ensures accurate diagnostics for the user.
- **Was duplicate port configuration proven to be the root cause of the 2026-12-04 proxy
  incident?**
  - **Clarification**: Duplicate configured ports are a source-confirmed failure path that can
    produce persistence failure symptoms, though not yet proven to be the cause of that specific
    incident. Fixing this path eliminates a confirmed defect independently.
