"""Lock-discipline probes for ``EnvPresenter`` L3 and the storage gateway L4 (PYPOST-1647).

E1-E4 probe ``presenter._lifecycle_lock`` and G1-G2 probe ``gateway._lifecycle_lock``: a
probe runs ``acquire(timeout=0.5)`` on a helper thread (``join(2.0)``) from inside a storage /
config / dialog / worker double or a signal slot, and records whether it acquired. G3 pins
the FR-E4 finish gap (one worker start). Red at HEAD ``87f3c970`` except the E5 green guard.
Fixture shape follows ``tests/test_env_presenter.py``. Design:
``ai-tasks/PYPOST-1647/20-architecture.md`` § Step 3.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Iterator
from unittest.mock import MagicMock

import pytest

import pypost.ui.presenters.env_presenter as env_presenter_module
from pypost.core.qt.environment_storage_gateway import EnvironmentStorageGateway
from pypost.models.models import Environment
from pypost.models.settings import AppSettings
from pypost.ui.presenters.env_presenter import EnvPresenter
from tests.test_env_presenter import _make_mcp_manager

pytestmark = pytest.mark.timeout(30)

PROBE_TIMEOUT_S = 0.5
JOIN_S = 2.0
LIFECYCLE_LOGGER = "pypost.ui.presenters.env_presenter_lifecycle"
ENV_SLOTS = ["env_variables_changed", "env_keys_changed", "env_hidden_keys_changed"]
SELECTION_SITES = ["save_config", *ENV_SLOTS, "environment_selected"]


class LockProbe:
    """Bounded acquire of ``lock`` from another thread; one ``(site, acquired)`` per call."""

    def __init__(self, lock: Any) -> None:
        self._lock = lock
        self.results: list[tuple[str, bool]] = []

    def __call__(self, site: str) -> None:
        got: list[bool] = []

        def run() -> None:
            ok = self._lock.acquire(timeout=PROBE_TIMEOUT_S)
            if ok:
                self._lock.release()
            got.append(ok)

        thread = threading.Thread(target=run, name=f"lock-probe-{site}", daemon=True)
        thread.start()
        thread.join(JOIN_S)
        self.results.append((site, got == [True]))

    @property
    def sites(self) -> list[str]:
        return [site for site, _ in self.results]

    def held_at(self) -> list[str]:
        return [site for site, ok in self.results if not ok]


class ProbedStorage:
    def __init__(self, environments: list[Environment]) -> None:
        self.environments = environments
        self.saved: list[list[Environment]] = []
        self.save_error: Exception | None = None
        self.probe: Callable[[str], None] = lambda site: None

    def load_environments(self) -> list[Environment]:
        self.probe("storage.load_environments")
        return list(self.environments)

    def save_environments(self, environments: list[Environment]) -> None:
        self.probe("storage.save_environments")
        if self.save_error is not None:
            raise self.save_error
        self.saved.append(list(environments))


class ProbedConfig:
    def __init__(self) -> None:
        self.probe: Callable[[str], None] = lambda site: None

    def save_config(self, settings: AppSettings) -> None:
        self.probe("save_config")


class Rig:
    def __init__(self, presenter: EnvPresenter, storage: ProbedStorage, config: ProbedConfig):
        self.p = presenter
        self.storage = storage
        self.config = config
        self.probe = LockProbe(presenter._lifecycle_lock)
        self.dispositions: list[tuple[int, str]] = []
        presenter.environment_update_disposition.connect(
            lambda seq, outcome: self.dispositions.append((seq, outcome))
        )

    def arm(self) -> LockProbe:
        """Attach the L3 probe to every double and presenter signal."""
        self.storage.probe = self.probe
        self.config.probe = self.probe
        p, probe = self.p, self.probe
        p.environments_loaded.connect(lambda: probe("environments_loaded"))
        p.env_variables_changed.connect(lambda v: probe("env_variables_changed"))
        p.env_keys_changed.connect(lambda k: probe("env_keys_changed"))
        p.env_hidden_keys_changed.connect(lambda k: probe("env_hidden_keys_changed"))
        p.environment_selected.connect(lambda e: probe("environment_selected"))
        p.environment_updated.connect(lambda i: probe("environment_updated"))
        p.environment_update_disposition.connect(lambda s, o: probe(f"disposition:{o}"))
        return probe


def dev_env() -> Environment:
    return Environment(id="e1", name="Dev", variables={"K": "1"})


@pytest.fixture
def make_rig(qapp: Any) -> Iterator[Callable[..., Rig]]:
    def factory(*, selected: bool = True, encrypted: bool = False) -> Rig:
        storage = ProbedStorage([dev_env()])
        config = ProbedConfig()
        settings = AppSettings(
            env_encryption_enabled=encrypted,
            last_environment_id="e1" if selected else None,
        )
        presenter = EnvPresenter(
            storage, config, _make_mcp_manager(), settings, lambda: [], MagicMock()  # type: ignore
        )
        if not encrypted:
            presenter.load_environments()
        return Rig(presenter, storage, config)

    yield factory


# ------------------------------------------------------------------------- E1-E4 (L3)


def test_e1_sync_load_runs_io_and_emits_after_release(make_rig: Callable[..., Rig]) -> None:
    """E1 (FR-E1, FR-E2): sync ``load_environments``."""
    rig = make_rig()
    probe = rig.arm()

    rig.p.load_environments()

    assert [e.id for e in rig.p._environments] == ["e1"]
    assert rig.p.current_environment_index() == 1
    assert probe.sites == [
        "storage.load_environments", *SELECTION_SITES, "environments_loaded"
    ]
    assert probe.held_at() == [], "load ran storage I/O or an emit under the presenter lock"


@pytest.mark.parametrize("encrypted", [False, True], ids=["sync", "async"])
def test_e2_save_environments_runs_io_and_emits_after_release(
    make_rig: Callable[..., Rig], encrypted: bool
) -> None:
    """E2 (FR-E1, FR-E2): ``_save_environments`` sync save + disposition; async dispatch."""
    rig = make_rig(encrypted=encrypted)
    rig.p._environments = [dev_env()]
    probe = rig.arm()
    dispatched: list[tuple[list[str], tuple[int, ...]]] = []

    def save_async(snapshot: list[Environment], **kw: Any) -> None:
        dispatched.append(([e.id for e in snapshot], kw["update_sequences"]))
        probe("gateway.save_async")

    rig.p._storage_gateway.save_async = save_async  # type: ignore[method-assign]

    assert rig.p._save_environments(update_sequences=(5,)) is True

    if encrypted:
        assert dispatched == [(["e1"], (5,))]
        assert probe.sites == ["gateway.save_async"]
    else:
        assert [e.id for e in rig.storage.saved[-1]] == ["e1"]
        assert rig.dispositions == [(5, "persisted")]
        assert probe.sites == ["storage.save_environments", "disposition:persisted"]
    assert probe.held_at() == [], "save ran I/O or an emit under the presenter lock"


def test_e2_env_update_persisted_runs_io_and_emits_after_release(
    make_rig: Callable[..., Rig],
) -> None:
    """E2: ``on_env_update`` persisted: save, disposition, ``environment_updated``, env emits."""
    rig = make_rig()
    probe = rig.arm()

    rig.p.on_env_update({"K": "2"}, 9)

    assert [e.variables for e in rig.storage.saved[-1]] == [{"K": "2"}]
    assert rig.dispositions == [(9, "persisted")]
    assert probe.sites == [
        "storage.save_environments", "disposition:persisted", "environment_updated",
        *SELECTION_SITES,
    ]
    assert probe.held_at() == [], "env update ran I/O or an emit under the presenter lock"


def test_e2_env_update_failed_save_reraises_after_release(
    make_rig: Callable[..., Rig],
) -> None:
    """E2: failed sync save: ``failed`` disposition, then the error is re-raised."""
    rig = make_rig()
    probe = rig.arm()
    rig.storage.save_error = OSError("disk full")

    with pytest.raises(OSError, match="disk full"):
        rig.p.on_env_update({"K": "2"}, 9)

    assert rig.storage.saved == []
    assert rig.dispositions == [(9, "failed")]
    assert probe.sites == ["storage.save_environments", "disposition:failed"]
    assert probe.held_at() == [], "failed save emitted under the presenter lock"


@pytest.mark.parametrize("case", ["no-selection", "rejected-after-cutoff"])
def test_e2_env_update_dispositions_emit_after_release(
    make_rig: Callable[..., Rig], case: str
) -> None:
    """E2: no selected environment / request after the teardown cut-off."""
    rig = make_rig(selected=case != "no-selection")
    if case == "rejected-after-cutoff":
        rig.p.begin_root_teardown()
    probe = rig.arm()

    rig.p.on_env_update({"K": "2"}, 9)

    outcome = "failed" if case == "no-selection" else "rejected_after_cutoff"
    assert rig.dispositions == [(9, outcome)]
    assert probe.sites == [f"disposition:{outcome}"]
    assert probe.held_at() == [], "disposition emitted under the presenter lock"


def test_e3_storage_load_completed_emits_after_release(make_rig: Callable[..., Rig]) -> None:
    """E3 (FR-E2): ``on_storage_load_completed`` apply + selection + ``environments_loaded``."""
    rig = make_rig(selected=True, encrypted=True)
    probe = rig.arm()

    rig.p._on_storage_load_completed([dev_env()])

    assert [e.id for e in rig.p._environments] == ["e1"]
    assert rig.p.current_environment_index() == 1
    assert probe.sites == [*SELECTION_SITES, "environments_loaded"]
    assert probe.held_at() == [], "load completion emitted under the presenter lock"


def test_e3_storage_load_failed_emits_after_release(
    make_rig: Callable[..., Rig], caplog: pytest.LogCaptureFixture
) -> None:
    """E3 (FR-E2): ``on_storage_load_failed`` emits ``environments_loaded`` outside L3."""
    rig = make_rig(encrypted=True)
    probe = rig.arm()

    with caplog.at_level(logging.ERROR, logger=LIFECYCLE_LOGGER):
        rig.p._on_storage_load_failed(RuntimeError("key missing"))

    assert "storage_load_failed error=key missing" in caplog.messages
    assert probe.sites == ["environments_loaded"]
    assert probe.held_at() == [], "load failure emitted under the presenter lock"


def test_e3_storage_save_failed_dialog_after_release(
    make_rig: Callable[..., Rig],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """E3 (FR-E1): the modal ``show_error`` dialog does not run under L3."""
    rig = make_rig(encrypted=True)
    probe = rig.arm()
    shown: list[str] = []

    def show_error(parent: Any, message: str) -> None:
        shown.append(message)
        probe("show_error")

    monkeypatch.setattr(env_presenter_module, "show_env_save_failed", show_error)
    with caplog.at_level(logging.ERROR, logger=LIFECYCLE_LOGGER):
        rig.p._on_storage_save_failed(RuntimeError("disk full"))

    assert "storage_save_failed error=disk full" in caplog.messages
    assert shown == ["disk full"]
    assert probe.sites == ["show_error"]
    assert probe.held_at() == [], "save-failure dialog ran under the presenter lock"


@pytest.mark.parametrize("fails", [False, True], ids=["persisted", "failed"])
def test_e4_create_workspace_environment_saves_and_completes_after_release(
    make_rig: Callable[..., Rig], fails: bool
) -> None:
    """E4 (FR-E1, FR-E2): creation sync save and ``completion`` callback outside L3."""
    rig = make_rig()
    probe = rig.arm()
    if fails:
        rig.storage.save_error = OSError("disk full")
    completed: list[tuple[Any, Any]] = []

    def completion(env: Environment | None, error: str | None) -> None:
        completed.append((env.name if env else None, error))
        probe("completion")

    created = rig.p.create_workspace_environment(Environment(name="Paired"), completion)

    assert created is True
    expected = (None, "Could not save the paired environment. Please retry.") if fails else (
        "Paired", None
    )
    assert completed == [expected]
    names = [e.name for e in rig.p._environments]
    if fails:
        assert rig.storage.saved == []
        assert names == ["Dev"]
    else:
        assert [e.name for e in rig.storage.saved[-1]] == ["Dev", "Paired"]
        assert names == ["Dev", "Paired"]
    assert rig.p._staged_environment is None
    assert probe.sites == ["storage.save_environments", "completion"]
    assert probe.held_at() == [], "creation ran I/O or its completion under the presenter lock"


def test_e5_environment_updated_slot_sees_new_variables(make_rig: Callable[..., Rig]) -> None:
    """E5 (FR-E6) green guard: a slot reading ``environment_by_id`` sees the update."""
    rig = make_rig()
    seen: list[dict[str, str]] = []

    def on_updated(env_id: str) -> None:
        env = rig.p.environment_by_id(env_id)
        assert env is not None
        seen.append(dict(env.variables))

    rig.p.environment_updated.connect(on_updated)
    rig.p.on_env_update({"K": "2", "N": "3"}, 9)

    assert seen == [{"K": "2", "N": "3"}]


# ------------------------------------------------------------------------- G1-G3 (L4)


class FakeWorker:
    """Running / finished storage worker double; ``wait`` runs an optional hook."""

    def __init__(self, on_wait: Callable[[], None] | None = None) -> None:
        self.on_wait = on_wait
        self.waits: list[int] = []

    def isRunning(self) -> bool:  # noqa: N802
        return True

    def deleteLater(self) -> None:  # noqa: N802
        pass

    def wait(self, ms: int) -> bool:
        self.waits.append(ms)
        if self.on_wait is not None:
            self.on_wait()
        return True


class GatewayRig:
    def __init__(self) -> None:
        self.gw = EnvironmentStorageGateway(MagicMock())
        self.probe = LockProbe(self.gw._lifecycle_lock)
        self.outcomes: list[tuple[Any, str]] = []
        self.starts: list[tuple[str, list[str], tuple[int, ...]]] = []
        self.gw.save_outcome.connect(lambda seq, outcome: self.outcomes.append((seq, outcome)))
        self.gw._start_operation = self._record_start  # type: ignore[method-assign]

    def _record_start(
        self,
        operation: str,
        environments: list[Environment] | None = None,
        update_sequences: tuple[int, ...] = (),
    ) -> None:
        names = [env.name for env in environments or []]
        self.starts.append((operation, names, tuple(update_sequences)))
        self.gw._worker = FakeWorker()  # type: ignore[assignment]

    def busy_with_pending(self, worker: FakeWorker, *, sequence: int) -> None:
        self.gw._worker = worker  # type: ignore[assignment]
        self.gw.save_async([Environment(name="Older")], update_sequences=(sequence,))
        assert self.gw._pending_save is not None


def test_g1_coalesced_outcome_emits_after_gateway_release(qapp: Any) -> None:
    """G1 (FR-E3): ``save_async`` emits ``coalesced_into_newer_save`` outside L4."""
    rig = GatewayRig()
    rig.busy_with_pending(FakeWorker(), sequence=1)
    rig.gw.save_outcome.connect(lambda seq, outcome: rig.probe(f"save_outcome:{outcome}"))

    rig.gw.save_async([Environment(name="Newer")], update_sequences=(2,))

    assert rig.outcomes == [(1, "coalesced_into_newer_save")]
    assert rig.probe.sites == ["save_outcome:coalesced_into_newer_save"]
    assert rig.probe.held_at() == [], "coalesced outcome emitted under the gateway lock"


def test_g2_worker_finish_wait_runs_after_gateway_release(qapp: Any) -> None:
    """G2 (FR-E4): ``finished.wait`` with L4 free; the queued save starts once."""
    rig = GatewayRig()
    pending_seen: list[bool] = []

    def on_wait() -> None:
        rig.probe("worker.wait")
        pending_seen.append(rig.gw.has_pending_work())

    finished = FakeWorker(on_wait)
    rig.busy_with_pending(finished, sequence=7)

    rig.gw._on_worker_finished()

    assert finished.waits == [100]
    assert pending_seen == [True], "gateway reported idle while a save was queued"
    assert rig.starts == [("save", ["Older"], (7,))]
    assert rig.probe.sites == ["worker.wait"]
    assert rig.probe.held_at() == [], "finish wait ran under the gateway lock"


def test_g2_queued_load_finish_wait_runs_after_gateway_release(qapp: Any) -> None:
    """G2 (FR-E4) pending-load branch: wait with L4 free; the queued load starts once."""
    rig = GatewayRig()
    pending_seen: list[bool] = []

    def on_wait() -> None:
        rig.probe("worker.wait")
        pending_seen.append(rig.gw.has_pending_work())

    rig.gw._worker = FakeWorker(on_wait)  # type: ignore[assignment]
    rig.gw.load_async()
    assert rig.gw._pending_load is True

    rig.gw._on_worker_finished()

    assert pending_seen == [True], "gateway reported idle while a load was queued"
    assert rig.starts == [("load", [], ())]
    assert rig.probe.sites == ["worker.wait"]
    assert rig.probe.held_at() == [], "finish wait ran under the gateway lock"


def test_g3_save_during_finish_gap_coalesces_into_one_worker(qapp: Any) -> None:
    """G3 (FR-E4): a save requested during the finish wait coalesces; one worker starts."""
    rig = GatewayRig()

    def on_wait() -> None:
        rig.gw.save_async([Environment(name="Newer")], update_sequences=(2,))

    rig.busy_with_pending(FakeWorker(on_wait), sequence=1)

    rig.gw._on_worker_finished()

    assert rig.starts == [("save", ["Newer"], (2,))], (
        "finish gap started a second worker instead of coalescing"
    )
    assert rig.outcomes == [(1, "coalesced_into_newer_save")]
    assert rig.gw._pending_save is None
