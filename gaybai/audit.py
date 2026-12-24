"""Jounal odit GAYB AI: chak aksyon anrejistre."""

from django.conf import settings


def log(user, action, arguments, status, detail=""):
    from .models import AuditLog
    AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        arguments=arguments[:1000],
        status=status,
        detail=detail[:1000],
    )
