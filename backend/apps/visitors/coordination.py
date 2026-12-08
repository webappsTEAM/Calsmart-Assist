"""STG-08 coordination protocol for visitor-context writers.

A turn commit locks the visitor row, re-prepares its snapshot and compares
fingerprints before writing. Independent writers of visitor-scoped context
(identities, consents) take the same row lock for their write, so each write
either precedes the commit's re-snapshot (and is detected) or follows the
commit. Lock order: session row (if any) -> visitor row.
"""
from django.db import transaction


def lock_visitor_context(visitor_id):
    """Take the shared visitor coordination lock. Call inside transaction.atomic()."""
    from apps.visitors.models import Visitor
    return Visitor.objects.select_for_update().filter(pk=visitor_id).first()


def coordinated(visitor_id, write, *args, **kwargs):
    """Run one visitor-context write while holding the coordination lock."""
    with transaction.atomic():
        lock_visitor_context(visitor_id)
        return write(*args, **kwargs)
