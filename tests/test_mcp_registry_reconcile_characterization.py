"""Characterization tests for ``MCPServerRegistry.reconcile_references`` (PYPOST-1721, FR-12).

These tests pin the reference-reconciliation behaviour at ``117eeeb5`` before its per-kind
split. They PASS on the original code and must keep passing, unchanged, after Step 4: kind
order, the optional (proxy / bundled / library) and required (workspace) environment rules,
the bundled and library checks with their call order and counts, the three DEBUG logs, the
failure step (``stop`` then one ``failed`` status, signals, metrics, INFO logs), the return
value, exception propagation, and live iteration over ``_configurations``.

Only the public ``reconcile_references`` is called, on a thread-mode registry with recording
collaborators: lookups, ``FakeBuiltinView``, ``FakeLibraryService``, ``FakeMetrics``, a
per-instance ``_ordinary_library_collection_resolves`` recorder (real one in CH-6), a wrapped
``stop`` that calls the real bound method, a direct (synchronous) ``status_changed`` slot,
and a handler on the module logger. One shared ``events`` list records every step in order.
No server, port, thread, wait, or qapp. Case IDs CH-1..CH-11 follow
``ai-tasks/PYPOST-1721/20-architecture.md`` § Test plan.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any, Callable, Iterator

import pytest

from pypost.core.mcp_server_registry import MCPServerRegistry
from pypost.models.settings import McpServerConfiguration

pytestmark = pytest.mark.timeout(30)

LOGGER_NAME = "pypost.core.mcp_server_registry"
C_OK, C_GONE = "coll-ok", "coll-gone"
E_OK, E_GONE = "env-ok", "env-gone"
LIB = "lib-1"
CURATED = "examples/curated.json"
FOUND = object()
GET = ("get_connection", LIB)

Event = tuple[Any, ...]


class Boom(Exception):
    """Raised by a recording collaborator configured to fail."""


def counts(stopped: int = 0, failed: int = 0) -> dict[str, int]:
    """Expected ``set_mcp_server_instance_counts`` payload."""
    return {"stopped": stopped, "starting": 0, "running": 0, "failed": failed}


SOLO = (counts(stopped=1), counts(failed=1))


def fail_events(
    iid: str, port: int, missing: str, stopped: dict[str, int], failed: dict[str, int]
) -> list[Event]:
    """Every event of one failed row: wrapped ``stop`` then ``_set_status("failed")``."""
    return [
        ("stop", iid),
        ("log", "INFO", f"mcp_registry_stop_requested instance_id={iid} port={port}"),
        ("log", "INFO", f"mcp_registry_status instance_id={iid} state=stopped "
         "message_present=False"),
        ("metrics", stopped),
        ("status", iid, "stopped", ""),
        ("log", "INFO", f"mcp_registry_status instance_id={iid} state=failed "
         "message_present=True"),
        ("metrics", failed),
        ("status", iid, "failed", f"{iid} cannot run: missing {missing} for port {port}"),
    ]


def log_a(iid: str) -> Event:
    return ("log", "DEBUG", f"mcp_registry_reconcile_standalone_bundled_server "
            f"instance_id={iid} skipping_environment_check=True")


def log_b(iid: str) -> Event:
    return ("log", "DEBUG", f"mcp_registry_reconcile_standalone_library_server "
            f"instance_id={iid} library_id={LIB} skipping_environment_check=True")


def log_c(iid: str) -> Event:
    return ("log", "DEBUG", "mcp_registry_ordinary_library_collection_unresolved "
            f"instance_id={iid} library_id={LIB}")


def proxy(iid: str = "p1", port: int = 7001, env: str | None = None,
          **extra: Any) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=iid, port=port, server_type="proxy", upstream_url="http://127.0.0.1:9/mcp",
        environment_id=env, **extra,
    )


def bundled(iid: str = "b1", port: int = 7002, env: str | None = None,
            path: str = CURATED) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=iid, port=port, library_id="pypost-examples", manifest_id="pypost-examples",
        library_collection_path=path, bundled_library=True, environment_id=env,
    )


def library(iid: str = "l1", port: int = 7003, env: str | None = None,
            **extra: Any) -> McpServerConfiguration:
    return McpServerConfiguration(
        id=iid, port=port, library_id=LIB, manifest_id="manifest-1",
        library_collection_path="collections/api.json", environment_id=env, **extra,
    )


def workspace(iid: str = "w1", port: int = 7004, coll: str | None = C_OK,
              env: str | None = E_OK) -> McpServerConfiguration:
    """Workspace row; ``model_copy(update=...)`` allows validator-forbidden ``None`` / ``""``."""
    seed = McpServerConfiguration(id=iid, port=port, collection_id="seed", environment_id="seed")
    return seed.model_copy(update={"collection_id": coll, "environment_id": env})


class _LogRecorder(logging.Handler):
    def __init__(self, sink: Callable[[Event], None]) -> None:
        super().__init__(logging.DEBUG)
        self._sink = sink

    def emit(self, record: logging.LogRecord) -> None:
        self._sink(("log", record.levelname, record.getMessage()))


class FakeBuiltinView:
    _predefined = None  # read by _BundledLibraryAdapter in the registry constructor

    def __init__(self, h: "Harness") -> None:
        self._h = h

    def list_entries(self) -> list[SimpleNamespace]:
        self._h.record(("list_entries",))
        return [SimpleNamespace(collection_path=CURATED)]


class FakeLibraryService:
    """``get_connection`` only; no ``resolve_path`` (the real resolver reads ``local_path``)."""

    def __init__(self, h: "Harness", connected: bool) -> None:
        self._h = h
        self._connected = connected

    def get_connection(self, library_id: str) -> SimpleNamespace | None:
        self._h.record(("get_connection", library_id))
        return SimpleNamespace(local_path=None) if self._connected else None


class FakeMetrics:
    def __init__(self, h: "Harness", fail_at_failed: int | None) -> None:
        self._h = h
        self._fail_at = fail_at_failed

    def set_mcp_server_instance_counts(self, values: dict[str, int]) -> None:
        if self._fail_at is not None and values["failed"] >= self._fail_at:
            raise Boom("metrics")
        self._h.record(("metrics", dict(values)))


class Harness:
    """Thread-mode registry wired to recording collaborators."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        *,
        service: str = "ok",
        resolver: bool | None = True,
        metrics_fail_at: int | None = None,
    ) -> None:
        self.events: list[Event] = []
        self.raise_on: list[Event] = []
        services: dict[str, Any] = {
            "none": None,
            "no-attr": SimpleNamespace(),
            "not-callable": SimpleNamespace(get_connection=5),
            "missing": FakeLibraryService(self, connected=False),
            "ok": FakeLibraryService(self, connected=True),
        }
        self.registry = MCPServerRegistry(
            collection_lookup=self._collection,
            environment_lookup=self._environment,
            metrics=FakeMetrics(self, metrics_fail_at),  # type: ignore[arg-type]
            library_service=services[service],
            builtin_view=FakeBuiltinView(self),  # type: ignore[arg-type]
        )
        real_stop = self.registry.stop

        def stop(instance_id: str) -> None:
            self.record(("stop", instance_id))
            real_stop(instance_id)

        monkeypatch.setattr(self.registry, "stop", stop)
        if resolver is not None:
            def resolves(configuration: McpServerConfiguration) -> bool:
                self.record(("resolves", configuration.id))
                return resolver

            monkeypatch.setattr(self.registry, "_ordinary_library_collection_resolves", resolves)
        self.registry.status_changed.connect(self._on_status)
        self.handler = _LogRecorder(self.record)
        logging.getLogger(LOGGER_NAME).addHandler(self.handler)

    def record(self, event: Event) -> None:
        self.events.append(event)
        if event in self.raise_on:
            raise Boom(repr(event))

    def _collection(self, collection_id: str) -> object | None:
        self.record(("collection", collection_id))
        return FOUND if collection_id == C_OK else None

    def _environment(self, environment_id: str) -> object | None:
        self.record(("environment", environment_id))
        return FOUND if environment_id == E_OK else None

    def _on_status(self, instance_id: str, state: str, message: str) -> None:
        self.events.append(("status", instance_id, state, message))

    def run(self, coll_ids: set[str] | None = None, env_ids: set[str] | None = None) -> bool:
        return self.registry.reconcile_references(
            valid_collection_ids=coll_ids, valid_environment_ids=env_ids
        )

    def effects(self) -> list[Event]:
        return [e for e in self.events if e[0] in ("stop", "status", "metrics")]


@pytest.fixture
def make(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> Iterator[Callable[..., Harness]]:
    """Build a harness, ``upsert`` rows (distinct ports, no OS probe), clear the events."""
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    created: list[Harness] = []

    def factory(*rows: McpServerConfiguration, **kwargs: Any) -> Harness:
        h = Harness(monkeypatch, **kwargs)
        created.append(h)
        for row in rows:
            h.registry.upsert(row)
        h.events.clear()
        return h

    yield factory
    for h in created:
        logging.getLogger(LOGGER_NAME).removeHandler(h.handler)


# Optional environment rule (FR-4): (env, env_ids, environment calls, env valid).
OPTIONAL_ENV = [
    pytest.param(None, None, [], True, id="none-lookup"),
    pytest.param("", None, [], True, id="empty-lookup"),
    pytest.param(E_OK, None, [("environment", E_OK)], True, id="known-lookup"),
    pytest.param(E_GONE, None, [("environment", E_GONE)], False, id="unknown-lookup"),
    pytest.param(None, set(), [], True, id="none-ids"),
    pytest.param("", set(), [], True, id="empty-ids"),
    pytest.param(E_GONE, {E_GONE}, [], True, id="listed-ids"),
    pytest.param(E_OK, {E_GONE}, [], False, id="unlisted-ids"),
]


# CH-1 ---------------------------------------------------------------------------------------


def test_ch1_no_rows_returns_false(make: Callable[..., Harness]) -> None:
    h = make()

    assert h.run() is False
    assert h.events == []


def test_ch1_all_rows_kept_return_false_without_effects(make: Callable[..., Harness]) -> None:
    h = make(proxy(env=E_OK), bundled(env=E_OK), library(env=E_OK), workspace())

    assert h.run() is False
    assert h.effects() == []
    assert h.events == [
        ("environment", E_OK),
        ("environment", E_OK), ("list_entries",),
        ("environment", E_OK), GET, ("resolves", "l1"),
        ("collection", C_OK), ("environment", E_OK),
    ]


# CH-2 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("env", "env_ids", "env_calls", "env_valid"), OPTIONAL_ENV)
def test_ch2_proxy_optional_environment(
    make: Callable[..., Harness], env: str | None, env_ids: set[str] | None,
    env_calls: list[Event], env_valid: bool,
) -> None:
    row = proxy(env=env)
    h = make(row)

    result = h.run(coll_ids=set(), env_ids=env_ids)

    failure = [] if env_valid else fail_events(row.id, row.port, "environment", *SOLO)
    assert h.events == env_calls + failure
    assert result is (not env_valid)


# CH-3 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("curated", [True, False], ids=["curated", "removed"])
@pytest.mark.parametrize(("env", "env_ids", "env_calls", "env_valid"), OPTIONAL_ENV)
def test_ch3_bundled_environment_then_one_list_entries(
    make: Callable[..., Harness], caplog: pytest.LogCaptureFixture, curated: bool,
    env: str | None, env_ids: set[str] | None, env_calls: list[Event], env_valid: bool,
) -> None:
    row = bundled(env=env, path=CURATED if curated else "examples/removed.json")
    h = make(row)

    result = h.run(env_ids=env_ids)

    missing = "built-in collection" if not curated else None if env_valid else "environment"
    log = [log_a(row.id)] if env is None else []
    failure = [] if missing is None else fail_events(row.id, row.port, missing, *SOLO)
    assert h.events == log + env_calls + [("list_entries",)] + failure
    assert result is (missing is not None)
    assert all(r.exc_info is None for r in caplog.records if r.name == LOGGER_NAME)


# CH-4 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("service", "env", "calls"), [
    pytest.param("none", E_OK, [("environment", E_OK)], id="service-none"),
    pytest.param("no-attr", E_OK, [("environment", E_OK)], id="no-get-connection"),
    pytest.param("not-callable", E_OK, [("environment", E_OK)], id="not-callable"),
    pytest.param("missing", E_OK, [("environment", E_OK), GET], id="connection-none"),
    pytest.param("none", E_GONE, [("environment", E_GONE)], id="service-none-env-gone"),
    pytest.param("missing", E_GONE, [("environment", E_GONE), GET], id="conn-none-env-gone"),
])
def test_ch4_library_missing_library(
    make: Callable[..., Harness], service: str, env: str, calls: list[Event]
) -> None:
    row = library(env=env)
    h = make(row, service=service)

    assert h.run() is True
    assert h.events == calls + fail_events(row.id, row.port, "library", *SOLO)


# CH-5 ---------------------------------------------------------------------------------------


RES = ("resolves", "l1")


@pytest.mark.parametrize(("env", "env_ids", "resolves", "calls", "missing"), [
    pytest.param(E_OK, None, False, [("environment", E_OK), GET, RES, log_c("l1")],
                 "library collection", id="collection-gone-env-ok"),
    pytest.param(E_GONE, None, False, [("environment", E_GONE), GET, RES, log_c("l1")],
                 "library collection", id="collection-gone-env-gone"),
    pytest.param(E_GONE, None, True, [("environment", E_GONE), GET, RES],
                 "environment", id="env-gone"),
    pytest.param(E_OK, {E_GONE}, True, [GET, RES], "environment", id="env-unlisted"),
    pytest.param(E_OK, None, True, [("environment", E_OK), GET, RES], None, id="all-ok"),
    pytest.param(E_GONE, {E_GONE}, True, [GET, RES], None, id="env-listed"),
    pytest.param(None, None, True, [log_b("l1"), GET, RES], None, id="env-none"),
    pytest.param(None, None, False, [log_b("l1"), GET, RES, log_c("l1")],
                 "library collection", id="env-none-collection-gone"),
    pytest.param("", None, True, [GET, RES], None, id="env-empty"),
])
def test_ch5_library_collection_and_environment(
    make: Callable[..., Harness], env: str | None, env_ids: set[str] | None, resolves: bool,
    calls: list[Event], missing: str | None,
) -> None:
    row = library(env=env)
    h = make(row, resolver=resolves)

    result = h.run(env_ids=env_ids)

    failure = [] if missing is None else fail_events(row.id, row.port, missing, *SOLO)
    assert h.events == calls + failure
    assert result is (missing is not None)


# CH-6 ---------------------------------------------------------------------------------------


def test_ch6_real_resolver_calls_get_connection_twice(make: Callable[..., Harness]) -> None:
    row = library(env=E_OK)
    h = make(row, resolver=None)

    assert h.run() is True
    assert h.events == [("environment", E_OK), GET, GET, log_c(row.id)] + fail_events(
        row.id, row.port, "library collection", *SOLO
    )


# CH-7 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(("coll", "env", "coll_ids", "env_ids", "calls", "missing"), [
    pytest.param(C_OK, E_OK, None, None, [("collection", C_OK), ("environment", E_OK)],
                 None, id="lookup-ok"),
    pytest.param(C_GONE, E_OK, None, None, [("collection", C_GONE), ("environment", E_OK)],
                 "collection", id="lookup-collection-gone"),
    pytest.param(C_OK, E_GONE, None, None, [("collection", C_OK), ("environment", E_GONE)],
                 "environment", id="lookup-env-gone"),
    pytest.param(C_GONE, E_GONE, None, None,
                 [("collection", C_GONE), ("environment", E_GONE)],
                 "collection", id="lookup-both-gone"),
    pytest.param(C_GONE, E_GONE, {C_GONE}, {E_GONE}, [], None, id="ids-listed"),
    pytest.param(C_OK, E_OK, {"other"}, {E_OK}, [], "collection", id="ids-collection-gone"),
    pytest.param(C_OK, E_OK, {C_OK}, {"other"}, [], "environment", id="ids-env-gone"),
    pytest.param(C_OK, E_OK, set(), set(), [], "collection", id="ids-both-gone"),
    pytest.param(C_OK, E_GONE, {C_OK}, None, [("environment", E_GONE)], "environment",
                 id="mixed-collection-ids"),
    pytest.param(C_GONE, E_OK, None, {E_OK}, [("collection", C_GONE)], "collection",
                 id="mixed-env-ids"),
    pytest.param(None, E_OK, None, None, [("environment", E_OK)], "collection",
                 id="collection-none"),
    pytest.param(None, E_OK, {"x"}, {E_OK}, [], "collection", id="collection-none-ids"),
    pytest.param(C_OK, None, None, None, [("collection", C_OK)], "environment",
                 id="env-none"),
    pytest.param(C_OK, None, {C_OK}, {"x"}, [], "environment", id="env-none-ids"),
    pytest.param(C_OK, "", None, None, [("collection", C_OK), ("environment", "")],
                 "environment", id="env-empty-lookup"),
    pytest.param(C_OK, "", {C_OK}, {""}, [], None, id="env-empty-listed"),
])
def test_ch7_workspace_required_references(
    make: Callable[..., Harness], coll: str | None, env: str | None,
    coll_ids: set[str] | None, env_ids: set[str] | None, calls: list[Event],
    missing: str | None,
) -> None:
    row = workspace(coll=coll, env=env)
    h = make(row)

    result = h.run(coll_ids=coll_ids, env_ids=env_ids)

    failure = [] if missing is None else fail_events(row.id, row.port, missing, *SOLO)
    assert h.events == calls + failure
    assert result is (missing is not None)


# CH-8 ---------------------------------------------------------------------------------------


def test_ch8_proxy_rule_wins_over_bundled_and_library(make: Callable[..., Harness]) -> None:
    row = proxy(env=None, library_id=LIB, manifest_id="manifest-1",
                library_collection_path="examples/removed.json", bundled_library=True)
    h = make(row, service="missing")

    assert h.run() is False
    assert h.events == []


def test_ch8_bundled_rule_wins_over_library(make: Callable[..., Harness]) -> None:
    row = bundled(env=None)
    h = make(row, service="missing")

    assert h.run() is False
    assert h.events == [log_a(row.id), ("list_entries",)]


def test_ch8_library_rule_wins_over_workspace(make: Callable[..., Harness]) -> None:
    row = library(env=E_OK, collection_id=C_GONE)
    h = make(row)

    assert h.run() is False
    assert h.events == [("environment", E_OK), GET, RES]


# CH-9 ---------------------------------------------------------------------------------------


def test_ch9_rows_in_insertion_order_with_failure_steps(make: Callable[..., Harness]) -> None:
    rows = [
        workspace("k1", 7101),
        proxy("f1", 7102, env=E_GONE),
        bundled("k2", 7103, env=E_OK),
        library("f2", 7104, env=E_OK),
    ]
    h = make(*rows, service="none")

    assert h.run() is True
    assert h.events == (
        [("collection", C_OK), ("environment", E_OK)]
        + [("environment", E_GONE)]
        + fail_events("f1", 7102, "environment", counts(stopped=4), counts(3, 1))
        + [("environment", E_OK), ("list_entries",)]
        + [("environment", E_OK)]
        + fail_events("f2", 7104, "library", counts(3, 1), counts(2, 2))
    )


# CH-10 --------------------------------------------------------------------------------------


R1_EVENTS = [("environment", E_GONE)] + fail_events(
    "r1", 7001, "environment", counts(stopped=3), counts(2, 1)
)
STOPPING_R2 = [
    ("stop", "r2"),
    ("log", "INFO", "mcp_registry_stop_requested instance_id=r2 port=7002"),
    ("log", "INFO", "mcp_registry_status instance_id=r2 state=stopped message_present=False"),
    ("metrics", counts(2, 1)),
    ("status", "r2", "stopped", ""),
    ("log", "INFO", "mcp_registry_status instance_id=r2 state=failed message_present=True"),
]


@pytest.mark.parametrize(("row2", "kwargs", "raise_on", "row2_events"), [
    pytest.param(proxy("r2", 7002, env="env-boom"), {}, ("environment", "env-boom"),
                 [("environment", "env-boom")], id="environment-lookup"),
    pytest.param(bundled("r2", 7002, env=E_OK), {}, ("list_entries",),
                 [("environment", E_OK), ("list_entries",)], id="list-entries"),
    pytest.param(library("r2", 7002, env=E_OK), {}, GET, [("environment", E_OK), GET],
                 id="get-connection"),
    pytest.param(library("r2", 7002, env=E_OK), {}, ("resolves", "r2"),
                 [("environment", E_OK), GET, ("resolves", "r2")], id="resolver"),
    pytest.param(workspace("r2", 7002, coll=C_GONE), {}, ("stop", "r2"),
                 [("collection", C_GONE), ("environment", E_OK), ("stop", "r2")], id="stop"),
    pytest.param(workspace("r2", 7002, coll=C_GONE), {"metrics_fail_at": 2}, None,
                 [("collection", C_GONE), ("environment", E_OK)] + STOPPING_R2,
                 id="set-status-metrics"),
])
def test_ch10_exception_propagates_and_stops_the_pass(
    make: Callable[..., Harness], row2: McpServerConfiguration, kwargs: dict[str, Any],
    raise_on: Event | None, row2_events: list[Event],
) -> None:
    h = make(proxy("r1", 7001, env=E_GONE), row2, workspace("r3", 7003, coll=C_GONE), **kwargs)
    if raise_on is not None:
        h.raise_on.append(raise_on)

    with pytest.raises(Boom):
        h.run()

    assert h.events == R1_EVENTS + row2_events
    assert ("status", "r2", "failed") not in [e[:3] for e in h.events]


# CH-11 --------------------------------------------------------------------------------------


def test_ch11_failed_slot_adding_a_row_breaks_the_live_loop(
    make: Callable[..., Harness],
) -> None:
    h = make(proxy("r1", 7001, env=E_GONE), workspace("r2", 7002, coll=C_GONE))
    added = workspace("added", 7009)

    def add_row(instance_id: str, state: str, _message: str) -> None:
        if (instance_id, state) == ("r1", "failed"):
            h.registry._configurations[added.id] = added

    h.registry.status_changed.connect(add_row)

    with pytest.raises(RuntimeError, match="changed size during iteration"):
        h.run()

    assert h.events == [("environment", E_GONE)] + fail_events(
        "r1", 7001, "environment", counts(stopped=2), counts(1, 1)
    )


def test_ch11_failed_slot_replacing_a_later_row_is_seen(make: Callable[..., Harness]) -> None:
    h = make(proxy("r1", 7001, env=E_GONE), workspace("r2", 7002),
             workspace("r3", 7003, coll=C_GONE))
    replacement = workspace("r3", 7033, coll=C_GONE)

    def replace_row(instance_id: str, state: str, _message: str) -> None:
        if (instance_id, state) == ("r1", "failed"):
            h.registry._configurations["r3"] = replacement

    h.registry.status_changed.connect(replace_row)

    assert h.run() is True
    assert h.events == (
        [("environment", E_GONE)]
        + fail_events("r1", 7001, "environment", counts(stopped=3), counts(2, 1))
        + [("collection", C_OK), ("environment", E_OK)]
        + [("collection", C_GONE), ("environment", E_OK)]
        + fail_events("r3", 7033, "collection", counts(2, 1), counts(1, 2))
    )


def test_ch11_status_text_uses_the_loop_row_not_a_re_read(make: Callable[..., Harness]) -> None:
    h = make(proxy("r1", 7001, env=E_GONE))

    def replace_self(instance_id: str, state: str, _message: str) -> None:
        if (instance_id, state) == ("r1", "stopped"):
            h.registry._configurations["r1"] = proxy("r1", 7011, env=E_GONE)

    h.registry.status_changed.connect(replace_self)

    assert h.run() is True
    assert h.events == [("environment", E_GONE)] + fail_events("r1", 7001, "environment", *SOLO)
