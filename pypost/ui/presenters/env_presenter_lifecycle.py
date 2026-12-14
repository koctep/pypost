"""Lifecycle coordination helpers for environment presentation."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pypost.core.lifecycle import (
    TeardownResult,
    record_lifecycle_event,
    record_teardown_metrics,
    teardown_correlation_id,
)
from pypost.core.variable_name_validation import (
    validate_variable_name,
    validation_failure_reason,
)
from pypost.models.models import Environment

logger = logging.getLogger(__name__)
# Lines moved from EnvPresenter keep its logger name (PYPOST-1647).
presenter_logger = logging.getLogger("pypost.ui.presenters.env_presenter")

if TYPE_CHECKING:
    from pypost.ui.presenters.env_presenter import EnvPresenter


def begin_teardown(presenter: EnvPresenter) -> None:
    """Fence presenter callbacks and storage admission."""
    with presenter._lifecycle_lock:
        if presenter._teardown_result is None:
            presenter._teardown_started = True
            presenter._storage_gateway.begin_teardown()


def teardown(presenter: EnvPresenter, timeout_ms: int | None = None) -> TeardownResult:
    """Drain accepted gateway work under one bounded presenter deadline."""
    budget_ms = 5000 if timeout_ms is None else max(0, timeout_ms)
    with presenter._teardown_lock:
        if presenter._teardown_result is not None:
            return presenter._teardown_result
        started = time.monotonic()
        correlation_id = teardown_correlation_id(presenter)
        with presenter._lifecycle_lock:
            presenter._teardown_started = True
        logger.info(
            "lifecycle_teardown_started owner=env_presenter teardown_id=%s "
            "timeout_ms=%d",
            correlation_id,
            budget_ms,
        )
        gateway_result = presenter._storage_gateway.teardown(timeout_ms=budget_ms)
        presenter._teardown_result = TeardownResult(
            owner="env_presenter",
            outcome=gateway_result.outcome,
            elapsed_ms=int((time.monotonic() - started) * 1000),
            active_count=gateway_result.active_count,
            pending_count=gateway_result.pending_count,
            failure_kind=gateway_result.failure_kind,
            dispositions=gateway_result.dispositions,
        )
        logger.info(
            "lifecycle_teardown_completed owner=env_presenter teardown_id=%s "
            "outcome=%s elapsed_ms=%d deadline_ms=%d active_count=%d pending_count=%d",
            correlation_id,
            presenter._teardown_result.outcome,
            presenter._teardown_result.elapsed_ms,
            budget_ms,
            presenter._teardown_result.active_count,
            presenter._teardown_result.pending_count,
        )
        record_teardown_metrics(presenter, presenter._teardown_result, presenter._metrics)
        return presenter._teardown_result


@dataclass(frozen=True)
class _SavePlan:
    """An admitted environment save: a deep-copied snapshot, persisted with no lock held."""

    snapshot: list[Environment]
    update_sequences: tuple[int, ...]
    accepted_during_teardown: bool
    encrypted: bool
    count: int


@dataclass(frozen=True)
class _EnvUpdate:
    """What an admitted script update publishes after the presenter lock is released."""

    disposition: tuple[int, str] | None = None
    env_id: str | None = None
    plan: _SavePlan | None = None


def plan_save(
    presenter: EnvPresenter,
    update_sequences: tuple[int, ...],
    accepted_during_teardown: bool,
) -> _SavePlan | None:
    """Admit a save and snapshot what to persist; the caller holds the presenter lock.

    The snapshot holds deep copies because script updates mutate environments in place
    (PYPOST-1647 FR-E1).
    """
    if presenter._admission_closed() and not accepted_during_teardown:
        presenter_logger.info("environment_save_rejected reason=teardown")
        return None
    snapshot = [env.model_copy(deep=True) for env in presenter._environments]
    if presenter._staged_environment is not None:
        snapshot.append(presenter._staged_environment.model_copy(deep=True))
    return _SavePlan(
        snapshot=snapshot,
        update_sequences=update_sequences,
        accepted_during_teardown=accepted_during_teardown,
        encrypted=presenter._encryption_enabled(),
        count=len(presenter._environments),
    )


def execute_save(presenter: EnvPresenter, plan: _SavePlan) -> None:
    """Persist an admitted plan with no presenter lock held; emit its dispositions.

    The encrypted path only dispatches: the gateway reports dispositions later. A sync save
    failure emits ``failed`` dispositions and re-raises.
    """
    if plan.encrypted:
        presenter_logger.info("environment_storage_async_save_dispatched count=%d", plan.count)
        presenter._storage_gateway.save_async(
            plan.snapshot,
            update_sequences=plan.update_sequences,
            accepted_during_teardown=plan.accepted_during_teardown,
        )
        return
    try:
        presenter._storage.save_environments(plan.snapshot)
    except Exception:
        _emit_dispositions(presenter, plan.update_sequences, "failed")
        raise
    _emit_dispositions(presenter, plan.update_sequences, "persisted")


def _emit_dispositions(presenter: EnvPresenter, sequences: tuple[int, ...], outcome: str) -> None:
    """Emit one ``environment_update_disposition`` per sequence; call with no lock held."""
    for sequence in sequences:
        presenter.environment_update_disposition.emit(sequence, outcome)


def save_environments(
    presenter: EnvPresenter,
    update_sequences: tuple[int, ...] = (),
    accepted_during_teardown: bool = False,
) -> bool:
    """Plan the save under the presenter lock, then persist it after release."""
    with presenter._lifecycle_lock:
        plan = plan_save(presenter, update_sequences, accepted_during_teardown)
    if plan is None:
        return False
    execute_save(presenter, plan)
    return True


def load_environments(presenter: EnvPresenter) -> None:
    """Load from storage with no lock held, rebuild under it, then select and emit."""
    with presenter._lifecycle_lock:
        if presenter._admission_closed():
            presenter_logger.info("environment_load_rejected reason=teardown")
            return
        if presenter._encryption_enabled():
            presenter_logger.info("environment_storage_async_load_dispatched")
            presenter._storage_gateway.load_async()
            return
    environments = presenter._storage.load_environments()
    with presenter._lifecycle_lock:
        selected_index = rebuild_environments(presenter, environments)
    _select_loaded(presenter, selected_index)
    presenter.environments_loaded.emit()


def admit_env_update(
    presenter: EnvPresenter,
    variables: dict,
    sequence: int | None,
    accepted_during_teardown: bool,
) -> _EnvUpdate | None:
    """Decide and apply a script update; the caller holds the presenter lock."""
    if presenter._admission_closed() and not accepted_during_teardown:
        presenter_logger.info("environment_update_rejected reason=teardown")
        return None if sequence is None else _EnvUpdate((sequence, "rejected_after_cutoff"))
    selected = presenter._env_selector.currentData()
    if not isinstance(selected, Environment):
        return None if sequence is None else _EnvUpdate((sequence, "failed"))
    presenter_logger.info(
        "env_variables_updated_from_script env_id=%s env_name=%s var_count=%d",
        selected.id,
        selected.name,
        len(variables),
    )
    selected.variables.update(variables)
    plan = plan_save(
        presenter, () if sequence is None else (sequence,), accepted_during_teardown
    )
    return None if plan is None else _EnvUpdate(env_id=selected.id, plan=plan)


def publish_env_update(presenter: EnvPresenter, update: _EnvUpdate | None) -> None:
    """Persist and publish an admitted script update with no presenter lock held."""
    if update is None:
        return
    if update.plan is None or update.env_id is None:
        if update.disposition is not None:
            presenter.environment_update_disposition.emit(*update.disposition)
        return
    execute_save(presenter, update.plan)
    if update.plan.accepted_during_teardown:
        return
    presenter_logger.debug("environment_updated_emitted env_id=%s source=script", update.env_id)
    presenter.environment_updated.emit(update.env_id)
    presenter._on_env_changed(presenter._env_selector.currentIndex())


def on_env_update(
    presenter: EnvPresenter,
    variables: dict,
    sequence: int | None,
    accepted_during_teardown: bool,
) -> None:
    """Merge post-request variables: admit under the presenter lock, act after release."""
    with presenter._lifecycle_lock:
        update = admit_env_update(presenter, variables, sequence, accepted_during_teardown)
    publish_env_update(presenter, update)


def rebuild_environments(presenter: EnvPresenter, environments: list[Environment]) -> int:
    """Install ``environments`` and rebuild the selector; return the selected index.

    The selector's signals are blocked, so nothing is emitted; the caller selects the index
    (``_on_env_changed``) after the presenter lock is released (PYPOST-1647 FR-E2).
    """
    presenter._environments = environments
    logger.info("load_environments_completed count=%d", len(presenter._environments))
    presenter._env_selector.blockSignals(True)
    presenter._env_selector.clear()
    presenter._env_selector.addItem("No Environment", None)
    selected_index = 0
    for index, environment in enumerate(presenter._environments):
        presenter._env_selector.addItem(environment.name, environment)
        if presenter._settings.last_environment_id == environment.id:
            selected_index = index + 1
    presenter._env_selector.setCurrentIndex(selected_index)
    presenter._current_env_index = selected_index
    presenter._env_selector.blockSignals(False)
    return selected_index


def _select_loaded(presenter: EnvPresenter, selected_index: int) -> None:
    """Notify the selection of a rebuilt list; call with no presenter lock held."""
    if selected_index > 0:
        presenter._on_env_changed(selected_index)


def apply_loaded_environments(presenter: EnvPresenter, environments: list[Environment]) -> None:
    """Rebuild and select in one call (``EnvPresenter._apply_loaded_environments``)."""
    _select_loaded(presenter, rebuild_environments(presenter, environments))


def _ignore_late_delivery(presenter: EnvPresenter, kind: str) -> bool:
    """Log and count a storage signal delivered after the teardown cut-off."""
    if not presenter._admission_closed():
        return False
    logger.info(
        "lifecycle_late_delivery_ignored owner=env_presenter kind=%s teardown_id=%s",
        kind,
        teardown_correlation_id(presenter),
    )
    record_lifecycle_event(presenter, "late_signal_suppressed", metrics=presenter._metrics)
    return True


def on_storage_load_completed(presenter: EnvPresenter, environments: list[Environment]) -> None:
    with presenter._lifecycle_lock:
        if _ignore_late_delivery(presenter, "load_completed"):
            return
        selected_index = rebuild_environments(presenter, environments)
        refresh = presenter._pending_env_manager_refresh
        presenter._pending_env_manager_refresh = False
    _select_loaded(presenter, selected_index)
    if refresh:
        presenter._on_env_changed(presenter._env_selector.currentIndex())
    presenter.environments_loaded.emit()


def on_storage_save_outcome(presenter: EnvPresenter, sequence: object, outcome: str) -> None:
    if isinstance(sequence, int):
        presenter.environment_update_disposition.emit(sequence, outcome)


def on_storage_load_failed(presenter: EnvPresenter, error: object) -> None:
    with presenter._lifecycle_lock:
        if _ignore_late_delivery(presenter, "load_failed"):
            return
        logger.error("storage_load_failed error=%s", error)
        selected_index = rebuild_environments(presenter, [])
    _select_loaded(presenter, selected_index)
    presenter.environments_loaded.emit()


def on_storage_save_failed(presenter: EnvPresenter, error: object, show_error) -> None:
    with presenter._lifecycle_lock:
        if _ignore_late_delivery(presenter, "save_failed"):
            return
        message = str(error) if error else "Failed to save environments."
        logger.error("storage_save_failed error=%s", message)
    show_error(presenter._widget, message)


def validate_variable(presenter: EnvPresenter, name: str) -> tuple[bool, str]:
    """Validate a manual environment key and record its outcome."""
    is_valid, error_msg = validate_variable_name(name)
    if is_valid:
        presenter._metrics.track_variable_validation("valid")
        return True, ""
    reason = validation_failure_reason(name)
    if reason:
        presenter._metrics.track_variable_validation_failure(reason)
    presenter._metrics.track_variable_validation("invalid")
    presenter_logger.debug(
        "variable_name_validation_attempt name=%s valid=False error=%s",
        name,
        reason or "unknown",
    )
    return False, error_msg
