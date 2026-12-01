from .models import AuditEvent

def record_event(*, actor=None, action, request=None, organisation_id=None, target=None, metadata=None):
    # REMOTE_ADDR is the immediate peer. Only add proxy-aware parsing after
    # explicitly configuring and validating trusted reverse-proxy addresses.
    ip_address = request.META.get("REMOTE_ADDR") if request else None
    user_agent = request.META.get("HTTP_USER_AGENT", "")[:500] if request else ""
    return AuditEvent.objects.create(
        actor=actor,
        organisation_id=organisation_id,
        action=action,
        target_type=target.__class__.__name__ if target is not None else "",
        target_id=str(getattr(target, "pk", "")) if target is not None else "",
        ip_address=ip_address or None,
        user_agent=user_agent,
        metadata=metadata or {},
    )
