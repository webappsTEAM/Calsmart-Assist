import logging
from django.conf import settings
from rest_framework import permissions, authentication
from rest_framework.exceptions import AuthenticationFailed
from apps.sessions_app.models import VisitorSession

logger = logging.getLogger(__name__)

class VisitorSessionAuthentication(authentication.BaseAuthentication):
    """
    Authenticates requests using the X-Session-Token header.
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

        # Try to find active session by token or session id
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

class HasValidVisitorSession(permissions.BasePermission):
    """
    Requires the request to have a verified, active visitor session.
    """
    message = "A valid, active visitor session token is required to access this resource."

    def has_permission(self, request, view):
        # Allow staff or superusers to inspect
        if is_staff_user(request.user):
            return True
        staff_key = getattr(settings, 'STAFF_API_KEY', None)
        if staff_key and request.headers.get('X-Staff-Token') == staff_key:
            return True

        # Check for visitor attached by VisitorSessionAuthentication or resolve here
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
    """
    Ensures that only the visitor who owns the conversation (or authorized staff) can view, modify, or delete it.
    """
    message = "You do not have permission to access or modify this conversation."

    def has_object_permission(self, request, view, obj):
        # Staff bypass
        if is_staff_user(request.user):
            return True
        staff_key = getattr(settings, 'STAFF_API_KEY', None)
        if staff_key and request.headers.get('X-Staff-Token') == staff_key:
            return True

        visitor = getattr(request, 'visitor', None)
        if not visitor:
            # Try to resolve from token
            token = request.headers.get('X-Session-Token') or request.query_params.get('session_token')
            if token:
                session = VisitorSession.objects.filter(session_token=token, is_active=True).first()
                if session:
                    visitor = session.visitor
                    request.visitor = visitor

        if not visitor:
            return False

        # Conversation model has visitor FK
        conv_visitor = getattr(obj, 'visitor', None)
        if conv_visitor:
            return conv_visitor.id == visitor.id

        return False


class IsDocumentOwner(permissions.BasePermission):
    """
    Ensures that only the visitor who owns the uploaded document (or authorized staff) can view, download, or delete it.
    """
    message = "You do not have permission to access or delete this document."

    def has_object_permission(self, request, view, obj):
        if is_staff_user(request.user):
            return True
        staff_key = getattr(settings, 'STAFF_API_KEY', None)
        if staff_key and request.headers.get('X-Staff-Token') == staff_key:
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
        if doc_visitor:
            return doc_visitor.id == visitor.id

        return False


class IsStaffOrSuperAdmin(permissions.BasePermission):
    """
    Restricts access to Super Admin or authorized Staff members.
    Supports session authentication, Django admin login, and X-Staff-Token header.
    """
    message = "Administrative privilege required. Only authorized staff and administrators may access this endpoint."

    def has_permission(self, request, view):
        # 1. Django authenticated staff / superuser
        if is_staff_user(request.user):
            return True

        # 2. X-Staff-Token header validation against settings.STAFF_API_KEY
        staff_key = getattr(settings, 'STAFF_API_KEY', None)
        if staff_key:
            token = request.headers.get('X-Staff-Token') or request.headers.get('x-staff-token')
            if token and token.strip() == staff_key.strip():
                return True

        return False
