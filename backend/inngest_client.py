"""Inngest client and fail-safe event emitter for NyayaVoice durable SLA workflows."""

from __future__ import annotations

from datetime import timedelta
import logging
import os
from typing import Any

import inngest

logger = logging.getLogger(__name__)

EVENT_COMPLAINT_CREATED = "nyayavoice/complaint.created"
EVENT_COMPLAINT_SIGNED = "nyayavoice/complaint.signed"
EVENT_COMPLAINT_RESOLVED = "nyayavoice/complaint.resolved"
EVENT_OFFICER_REFUSED = "nyayavoice/officer.refused"

inngest_client = inngest.Inngest(
    app_id="nyayavoice",
    is_production=False,
    request_timeout=timedelta(seconds=2),
)


def _is_dispatch_enabled() -> bool:
    """Return True when live Inngest event dispatch should be attempted."""
    enabled_env = os.getenv("INNGEST_ENABLED", "").strip()
    if enabled_env == "0":
        return False

    explicitly_enabled = enabled_env == "1"
    if not explicitly_enabled:
        if os.getenv("PYTEST_CURRENT_TEST"):
            return False
        if os.getenv("MOCK_ASR", "0").strip().lower() in {"1", "true", "yes", "on"}:
            return False
    return True


def emit_workflow_event(name: str, data: dict[str, Any]) -> str | None:
    """Send a domain event to Inngest without ever crashing API intake.

    Returns the first queued event ID string on success, or ``None`` when
    dispatch is disabled (offline/test mode) or the Inngest server is unreachable.
    """
    if not _is_dispatch_enabled():
        return None

    try:
        event_obj = inngest.Event(name=name, data=data)
        event_ids = inngest_client.send_sync(event_obj)
        if isinstance(event_ids, list) and event_ids:
            return str(event_ids[0])
        if isinstance(event_ids, str) and event_ids:
            return event_ids
        return None
    except Exception as exc:
        logger.warning("Inngest event %s could not be delivered (fail-safe): %s", name, exc)
        return None
