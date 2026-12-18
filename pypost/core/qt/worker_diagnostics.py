"""Report request worker dependencies without logging request contents."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pypost.core.alert_manager import AlertManager
    from pypost.core.template_service import TemplateService
    from pypost.models.retry import RetryPolicy


def log_worker_dependencies(
    logger: logging.Logger,
    template_service: TemplateService | None,
    alert_manager: AlertManager | None,
    default_retry_policy: RetryPolicy | None,
) -> None:
    if template_service is not None:
        logger.debug("RequestWorker: propagating TemplateService id=%d", id(template_service))
    logger.debug(
        "RequestWorker: alert_manager_injected=%s id=%s",
        alert_manager is not None,
        id(alert_manager) if alert_manager is not None else "None",
    )
    logger.debug(
        "RequestWorker: default_retry_policy_injected=%s max_retries=%s",
        default_retry_policy is not None,
        default_retry_policy.max_retries if default_retry_policy is not None else "N/A",
    )
