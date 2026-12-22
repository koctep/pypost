# PYPOST-1559: Send requests to valid URLs that end with a slash

**Implementation language**: Python

## Goals

Many APIs publish endpoints whose address ends with `/`, and some answer only at that exact
address. PyPost currently refuses to send such requests, so its users cannot work with those APIs
at all, and PyPost offers no setting that avoids the refusal.

The refusal is a side effect of a deliberate safeguard. When a variable at the end of a path is
left blank, the address silently becomes a broader one: "one project" turns into "all projects",
called with the same method and credentials. The safeguard judges only the final address, where a
deliberate trailing slash and a blank variable look identical.

Business goal: let users call the endpoint they wrote, trailing slash included, without giving up
the protection against blank variables.

## User Stories

- **US1 (API user)**: As a user working with an API that requires a trailing slash, I want to send
  the request exactly as I wrote it, so that I receive the API's response instead of a local error.
- **US2 (API user)**: As a user, I want to call the root of a server with or without the final `/`,
  so that I can use services and health checks published there.
- **US3 (user with environments)**: As a user who keeps the base address in a variable, I want a
  value that ends with `/` to work when it forms the end of the address.
- **US4 (operator exposing MCP tools)**: As an operator, I want a request whose final path variable
  is blank to stay refused, so that an agent cannot reach a broader endpoint with my credentials.
- **US5 (AI agent)**: As an agent calling a PyPost tool, I want a clear error when I leave a path
  argument blank, so that I can correct it.

## Definition of Done

Criteria 1–8 are verified by offline automated checks run through `make` targets.

1. A request to a URL with a deliberate trailing slash, such as `https://example.com/api/users/`,
   is sent and its response is shown.
2. A request to a server root is sent both as `https://example.com/` and as `https://example.com`.
3. The trailing slash is preserved. PyPost neither adds nor removes one: `/api/users/` and
   `/api/users` each reach the server as written.
4. Every row of the [expected behaviour table](#expected-behaviour) holds.
5. A blank variable in the final path position is still refused before anything is sent. The
   existing GitHub and GitLab collection checks for blank path arguments pass unmodified.
6. Double slashes inside a path and whole `.` or `..` segments are still refused before anything is
   sent.
7. Refused requests keep the current error message, detail, error category, and log events.
8. The same rules apply to requests sent from the application and to those sent through MCP tools.
9. Developer documentation describes the new rules and no longer says that every trailing slash is
   rejected.

## Task Description

### Problem

Sending a request to an existing endpoint such as `https://example.com/api/users/` produces this
error instead of the response:

```json
{"error": "Rejected request URL path segment.", "detail": "retries_attempted: 0"}
```

### Relation to earlier decisions

- **PYPOST-1332** introduced the refusal of blank path segments. Its purpose stays in force. This
  task narrows its rule that *every* trailing slash is refused: only a trailing position left empty
  by a blank variable is refused.
- **PYPOST-1534** allowed addresses with no path (`https://example.com`) but documented that any
  trailing slash on a non-empty path stays rejected, which includes the server root
  `https://example.com/`. **This task supersedes that part of PYPOST-1534.** The rest of
  PYPOST-1534 is unchanged.
- **PYPOST-1346** introduced the refusal of `.` and `..` segments. It is unchanged.

### Main entities

- **Request URL**: the address as the user wrote it, possibly containing variables.
- **Final address**: the request URL after all variables are replaced by their values.
- **Variable**: any placeholder in the request URL, including one whose value is transformed (for
  example, URL-encoded) and an MCP tool argument.
- **Blank variable**: a variable that contributes no characters to the final address, because it is
  empty, undefined, or empty after transformation.
- **Deliberate trailing slash**: a final `/` of the path that the user typed, or that is the last
  character of a non-blank variable's value, with no blank variable following it in the path.
- **Refused request**: a request stopped locally with a clear error. Nothing is sent.

### Functional requirements

- **FR1**: Send requests whose path ends with a deliberate trailing slash, including the server
  root.
- **FR2**: Preserve the presence or absence of the trailing slash.
- **FR3**: Refuse a request when the path ends with `/` only because one or more blank variables
  left the position after that slash empty. This holds whether the slash was typed or came from
  another variable's value.
- **FR4**: Apply FR3 also when the blank variable is nested inside the value of another variable.
- **FR5**: Decide on the path alone. A query string or fragment after the path does not change the
  outcome, and blank variables inside them do not cause a refusal.
- **FR6**: Keep refusing double slashes inside or at the end of a path, whatever their origin.
- **FR7**: Keep refusing whole `.` and `..` segments, with or without a trailing slash after them.
- **FR8**: Leave the outcome unchanged for every address whose path does not end with `/`.

### Expected behaviour

`base` is `https://example.com/api/`, `host` is `https://example.com`, `id` is `42`, and `blank` is
an empty or undefined variable.

| #  | Request URL                                      | Outcome | Reason                      |
| -- | ------------------------------------------------ | ------- | --------------------------- |
| 1  | `https://example.com/api/users/`                 | Sent    | Typed trailing slash        |
| 2  | `https://example.com/api/users`                  | Sent    | No trailing slash           |
| 3  | `https://example.com/`                           | Sent    | Server root                 |
| 4  | `https://example.com`                            | Sent    | No path (PYPOST-1534)       |
| 5  | `{{host}}/users/{{id}}/`                         | Sent    | Typed slash after a value   |
| 6  | `{{base}}`                                       | Sent    | Slash from non-blank value  |
| 7  | `{{host}}/users/{{blank}}`                       | Refused | Blank after typed slash     |
| 8  | `{{host}}/{{blank}}`                             | Refused | Blank would reach the root  |
| 9  | `{{base}}{{blank}}`                              | Refused | Blank after a value's slash |
| 10 | `{{host}}/users/{{blank}}{{blank}}`              | Refused | Position still empty        |
| 11 | `{{host}}/users/{{blank}}{{id}}`                 | Sent    | Position holds `42`         |
| 12 | `{{host}}/users{{blank}}/`                       | Sent    | Slash typed after `users`   |
| 13 | `{{host}}/users/{{blank}}/`                      | Refused | Double slash                |
| 14 | `{{base}}/users`                                 | Refused | Double slash                |
| 15 | `https://example.com/api//users`                 | Refused | Double slash                |
| 16 | `https://example.com/api/users//`                | Refused | Double slash                |
| 17 | `https://example.com/api/users/?page=2`          | Sent    | Query does not matter       |
| 18 | `https://example.com/api/users/#top`             | Sent    | Fragment does not matter    |
| 19 | `{{host}}/users/?q={{blank}}`                    | Sent    | Blank is outside the path   |
| 20 | `{{host}}/users/{{blank}}?page=2`                | Refused | Blank ends the path         |
| 21 | `{{host}}/users/{{blank}}#top`                   | Refused | Blank ends the path         |
| 22 | `https://example.com/api/../users/`              | Refused | `..` segment                |
| 23 | `https://example.com/api/./`                     | Refused | `.` segment                 |
| 24 | `{{link}}`, `link` = `{{host}}/users/{{blank}}`  | Refused | Nested blank variable       |

### Non-functional requirements

- **NFR1 (security)**: When it cannot be established that a trailing slash is deliberate, the
  request is refused.
- **NFR2 (privacy)**: Refusals reveal no more of the address, variable values, or credentials in
  logs than they do today.
- **NFR3 (usability)**: The fix works without configuration and without editing saved requests.
- **NFR4 (testability)**: Checks need no external network access or credentials and have bounded
  running time.

### Scope

In scope: HTTP requests sent from the application or through MCP tools, automated checks for the
behaviour above, and alignment of developer documentation.

Out of scope:

- WebSocket and MCP Client connection addresses, which these safeguards do not cover today.
- Normalising addresses, such as merging double slashes or joining a base address to a path.
- Percent-encoded forms of `.` and `..`, and values made only of whitespace; both keep their
  current behaviour.
- New settings to disable the safeguards, and changes to the wording of the error.

### Constraints and assumptions

- A blank final variable and a deliberate trailing slash can give the same final address, so that
  address alone is not enough to decide the outcome.
- A user who wants the broader endpoint writes it explicitly, for example `/projects/`.
- A saved history entry holds the address that was sent. Sending it again treats its trailing slash
  as typed. Refused requests are never sent, so this does not bypass the safeguard.
- An existing check that expects a typed `/projects/` address to be refused describes the defect and
  must change. Checks that use blank variables must not.

## Q&A

The task ran without user interaction. These defaults follow from the acceptance criteria and the
earlier decisions.

- **Q: Why not simply allow every trailing slash?**
  A: A blank project or repository argument would again reach a broader endpoint with the
  operator's credentials. The issue requires existing safeguards to keep working.
- **Q: Does a server root ending in `/` stay rejected, as PYPOST-1534 documented?**
  A: No. The acceptance criteria name the root path, so this task supersedes that statement.
- **Q: Is a trailing slash from a variable's value deliberate?**
  A: Yes, if the value is not blank and no blank variable follows it. The user chose that value.
- **Q: What if a base address ending in `/` is followed by a typed `/`?**
  A: It stays refused as a double slash. Correcting it silently would change the address the user
  wrote, and some servers treat the two differently.
- **Q: What if an optional last path part is intentionally left blank?**
  A: It is refused, as today. PyPost cannot tell an intentional blank from a forgotten one, so the
  user writes a separate request for the shorter address.
- **Q: Why are nested blank variables covered?**
  A: They are refused today, and an MCP caller may be permitted to override an environment variable
  that other variables use. Allowing them would weaken the safeguard for agent-supplied input.
- **Q: Does a query string or fragment make a blank path variable acceptable?**
  A: No. The path still addresses the broader endpoint.

### References

- [PYPOST-1559](https://pypost.atlassian.net/browse/PYPOST-1559)
- [PYPOST-1332 requirements](../PYPOST-1332/10-requirements.md)
- [PYPOST-1346 requirements](../PYPOST-1346/10-requirements.md)
- [PYPOST-1534 requirements](../PYPOST-1534/10-requirements.md)
