"""Helpers for writing audit entries."""

from __future__ import annotations

from typing import Any

from django.contrib.contenttypes.models import ContentType

from .middleware import get_current_request
from .models import AuditLog


def _client_ip(request) -> str | None:
    if not request:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record(request, action: str, target: Any = None, metadata: dict | None = None, matter=None) -> AuditLog:
    """Write an audit entry. ``request`` may be None for system actions."""

    request = request or get_current_request()
    actor = getattr(request, "user", None)
    if actor is not None and not getattr(actor, "is_authenticated", False):
        actor = None

    entry = AuditLog(
        action=action,
        actor=actor,
        actor_label=str(actor) if actor else "system",
        ip_address=_client_ip(request),
        metadata=metadata or {},
    )

    if target is not None and getattr(target, "pk", None) is not None:
        entry.target_type = ContentType.objects.get_for_model(target.__class__)
        entry.target_id = str(target.pk)
        entry.target_label = str(target)[:255]

    if matter is None:
        matter = getattr(target, "matter", None)
    # A Matter is its own matter for filtering purposes.
    if matter is None and target.__class__.__name__ == "Matter":
        matter = target
    if matter is not None and matter.__class__.__name__ == "Matter":
        entry.matter = matter

    entry.save()
    return entry
