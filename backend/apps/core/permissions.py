import hashlib
import logging
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework import permissions, authentication
from apps.sessions_app.models import VisitorSession

logger = logging.getLogger(__name__)


def hash_staff_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or '').encode('utf-8')).hexdigest()


def extract_staff_token_from_request(request) -> str:
    auth_header = request.headers.get('Authorization') or request.META.get('HTTP_AUTHORIZATION', '')
    if auth_header.lower().startswith('bearer '):
        bearer = auth_header[7:].strip()
        if bearer:
            return bearer
    return (request.headers.get('X-Staff-Token') or request.headers.get('x-staff-token') or '').strip()


def resolve_staff_context(request):
    """
    Resolves verified staff identity and role from:
    1. Already resolved request attributes
    2. Django session authenticated user (is_staff / is_superuser)
    3. Per-user StaffSession token (X-Staff-Token or Bearer)
    4. Explicitly configured non-empty env STAFF_API_KEY (service automation only, zero hardcoded default)
    Returns (is_staff_bool, role_str, assignment_or_none, actor_label).
    """
    if getattr(request, '_staff_ctx_resolved', False):
        return (
            getattr(request, '_is_staff_verified', False),
            getattr(request, 'staff_role', None),
            getattr(request, 'staff_assignment', None),
            getattr(request, 'staff_actor_label', 'anonymous'),
        )

    user = getattr(request, 'user', None)
    # 1. Authenticated Django User via SessionAuthentication or prior StaffTokenAuthentication
    if user and getattr(user, 'is_authenticated', False) and (getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False)):
        assignment = getattr(user, 'staff_profile', None)
        if assignment and not assignment.is_active:
            return False, None, None, 'inactive_staff'
        role = 'admin' if getattr(user, 'is_superuser', False) else (assignment.role if assignment else 'admin')
        actor = f"{user.username} ({role})"
        _attach_staff_attrs(request, True, role, assignment, None, actor)
        return True, role, assignment, actor

    # 2. Per-user StaffSession token lookup
    raw_token = extract_staff_token_from_request(request)
    if raw_token:
        from apps.staff.models import StaffSession
        tok_hash = hash_staff_token(raw_token)
        sess = (
            StaffSession.objects.select_related('staff_assignment__user')
            .filter(token_hash=tok_hash, is_active=True, revoked_at__isnull=True)
            .first()
        )
        if sess and sess.is_valid:
            assign = sess.staff_assignment
            u = assign.user
            if u.is_active and assign.is_active:
                now = timezone.now()
                if not sess.last_used_at or (now - sess.last_used_at) > timedelta(minutes=2):
                    StaffSession.objects.filter(id=sess.id).update(last_used_at=now)
                role = 'admin' if u.is_superuser else assign.role
                actor = f"{u.username} ({role})"
                _attach_staff_attrs(request, True, role, assign, sess, actor)
                return True, role, assign, actor

        # 3. Optional explicit env service key (ONLY if configured non-empty in env)
        configured_key = (getattr(settings, 'STAFF_API_KEY', '') or '').strip()
        if configured_key and raw_token == configured_key:
            actor = 'service_api_key (admin)'
            _attach_staff_attrs(request, True, 'admin', None, None, actor)
            return True, 'admin', None, actor

    _attach_staff_attrs(request, False, None, None, None, 'anonymous')
    return False, None, None, 'anonymous'


def _attach_staff_attrs(request, ok: bool, role, assignment, session_obj, actor: str):
    request._staff_ctx_resolved = True
    request._is_staff_verified = ok
    request.staff_role = role
    request.staff_assignment = assignment
    request.staff_session = session_obj
    request.staff_actor_label = actor


class StaffTokenAuthentication(authentication.BaseAuthentication):
    """Authenticates individual staff sessions via Bearer or X-Staff-Token."""

    def authenticate(self, request):
        raw_token = extract_staff_token_from_request(request)
        if not raw_token:
            return None

        from apps.staff.models import StaffSession
        tok_hash = hash_staff_token(raw_token)
        sess = (
            StaffSession.objects.select_related('staff_assignment__user')
            .filter(token_hash=tok_hash, is_active=True, revoked_at__isnull=True)
            .first()
        )
        if not sess or not sess.is_valid:
            return None

        assign = sess.staff_assignment
        user = assign.user
        if not user.is_active or not assign.is_active:
            return None

        role = 'admin' if user.is_superuser else assign.role
        actor = f"{user.username} ({role})"
        _attach_staff_attrs(request, True, role, assign, sess, actor)
        return (user, sess)


class VisitorSessionAuthentication(authentication.BaseAuthentication):
    """
    Authenticates visitor requests using X-Session-Token header.
    Attaches request.visitor and request.visitor_session to the request.
    """
    def authenticate(self, request):
        token = (
            request.headers.get('X-Session-Token') or
            request.headers.get('x-session-token') or
            request.query_params.get('session_token') or
            request.query_params.get('session_id')
        )
        if not token:
            return None

        session = VisitorSession.objects.filter(session_token=token, is_active=True).select_related('visitor').first()
        if not session:
            session = VisitorSession.objects.filter(id=token, is_active=True).select_related('visitor').first()

        if not session:
            return None

        request.visitor_session = session
        request.visitor = session.visitor
        return (session.visitor, session)


def is_staff_user(user) -> bool:
    if not user:
        return False
    return bool(getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False))


def is_staff_request(request) -> bool:
    ok, _, _, _ = resolve_staff_context(request)
    return ok


class HasValidVisitorSession(permissions.BasePermission):
    """Requires a verified active visitor session or verified staff session."""
    message = "A valid, active visitor session token is required to access this resource."

    def has_permission(self, request, view):
        if is_staff_request(request):
            return True

        if hasattr(request, 'visitor') and request.visitor:
            return True

        token = (
            request.headers.get('X-Session-Token') or
            request.headers.get('x-session-token') or
            request.query_params.get('session_token') or
            request.query_params.get('session_id')
        )
        if not token:
            return False

        session = VisitorSession.objects.filter(session_token=token, is_active=True).select_related('visitor').first()
        if not session:
            session = VisitorSession.objects.filter(id=token, is_active=True).select_related('visitor').first()

        if session:
            request.visitor_session = session
            request.visitor = session.visitor
            return True

        return False


class IsConversationOwner(permissions.BasePermission):
    """Ensures only the conversation owner (or authorized staff) can access/modify it."""
    message = "You do not have permission to access or modify this conversation."

    def has_object_permission(self, request, view, obj):
        if is_staff_request(request):
            return True

        visitor = getattr(request, 'visitor', None)
        if not visitor:
            token = request.headers.get('X-Session-Token') or request.query_params.get('session_token')
            if token:
                session = VisitorSession.objects.filter(session_token=token, is_active=True).first()
                if session:
                    visitor = session.visitor
                    request.visitor = visitor

        if not visitor:
            return False

        conv_visitor = getattr(obj, 'visitor', None)
        return bool(conv_visitor and conv_visitor.id == visitor.id)


class IsDocumentOwner(permissions.BasePermission):
    """Ensures only the document owner (or authorized staff) can view, download, or delete it."""
    message = "You do not have permission to access or delete this document."

    def has_object_permission(self, request, view, obj):
        if is_staff_request(request):
            return True

        visitor = getattr(request, 'visitor', None)
        if not visitor:
            token = request.headers.get('X-Session-Token') or request.query_params.get('session_token')
            if token:
                session = VisitorSession.objects.filter(session_token=token, is_active=True).first()
                if session:
                    visitor = session.visitor
                    request.visitor = visitor

        if not visitor:
            return False

        doc_visitor = getattr(obj, 'visitor', None)
        return bool(doc_visitor and doc_visitor.id == visitor.id)


class IsStaffOrSuperAdmin(permissions.BasePermission):
    """Restricts access to authenticated staff sessions or staff Django users."""
    message = "Administrative privilege required. Please sign in with a valid staff account."

    def has_permission(self, request, view):
        ok, _, _, _ = resolve_staff_context(request)
        return ok


class IsStaffAdmin(permissions.BasePermission):
    """Restricts administrative configuration, user management, and diagnostics mutations to admin role."""
    message = "Administrator role required for this operation."

    def has_permission(self, request, view):
        ok, role, _, _ = resolve_staff_context(request)
        return ok and role == 'admin'


class IsStaffManagerOrAdmin(permissions.BasePermission):
    """Restricts exports, knowledge approvals, and email operations to manager or admin roles."""
    message = "Solutions Manager or Administrator role required for this operation."

    def has_permission(self, request, view):
        ok, role, _, _ = resolve_staff_context(request)
        return ok and role in ('admin', 'manager')
