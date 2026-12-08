import secrets
from datetime import timedelta
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import ActivityAuditLog
from apps.core.permissions import (
    IsStaffAdmin,
    IsStaffOrSuperAdmin,
    hash_staff_token,
    resolve_staff_context,
)
from apps.staff.models import StaffAssignment, StaffSession


ROLE_PERMISSIONS = {
    'admin': {
        'can_manage_config': True,
        'can_manage_staff': True,
        'can_export': True,
        'can_publish_knowledge': True,
        'can_view_diagnostics': True,
        'scoped_to_assigned_leads': False,
    },
    'manager': {
        'can_manage_config': False,
        'can_manage_staff': False,
        'can_export': True,
        'can_publish_knowledge': True,
        'can_view_diagnostics': True,
        'scoped_to_assigned_leads': False,
    },
    'sales': {
        'can_manage_config': False,
        'can_manage_staff': False,
        'can_export': False,
        'can_publish_knowledge': False,
        'can_view_diagnostics': False,
        'scoped_to_assigned_leads': True,
    },
}


def _client_ip(request) -> str:
    from apps.core.client_ip import client_ip
    return client_ip(request)


def issue_staff_session_for_user(user: User, ip_address: str = None, user_agent: str = '') -> tuple[str, StaffSession]:
    assignment, created = StaffAssignment.objects.get_or_create(
        user=user,
        defaults={'role': 'admin' if user.is_superuser else 'sales'},
    )
    raw_token = secrets.token_urlsafe(36)
    sess = StaffSession.objects.create(
        staff_assignment=assignment,
        token_hash=hash_staff_token(raw_token),
        expires_at=timezone.now() + timedelta(hours=12),
        ip_address=ip_address,
        user_agent=(user_agent or '')[:500],
    )
    return raw_token, sess


class StaffLoginView(APIView):
    """POST /api/v1/staff/auth/login/ — Individual staff login issuing a revocable StaffSession token."""

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        if not username or not password:
            return Response(
                {'error': 'Username and password are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Brute-force protection (shared, atomic: apps/core/rate_limit.py).
        # Every attempt takes a slot per account and per trusted client
        # address before the password is checked, so concurrent guesses
        # cannot overshoot the limit across workers. Failed attempts keep
        # their slots; a successful sign-in clears the account counter and
        # returns its address slot.
        from django.conf import settings
        from apps.core import rate_limit
        window = int(getattr(settings, 'STAFF_LOGIN_WINDOW_SECONDS', 900))
        limit = int(getattr(settings, 'STAFF_LOGIN_MAX_FAILURES', 10))
        account_key = rate_limit.key('staff_login:account', username)
        address_key = rate_limit.key('staff_login:address', _client_ip(request))
        try:
            decision = rate_limit.consume((account_key, address_key), limit, window)
        except rate_limit.RateLimitUnavailable:
            return rate_limit.unavailable_response()
        if not decision.allowed:
            return Response(
                {'error': 'Too many failed sign-in attempts. Please wait before trying again.',
                 'retry_after_seconds': decision.retry_after_seconds},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={'Retry-After': str(decision.retry_after_seconds)},
            )

        user = authenticate(request, username=username, password=password)
        if not user or not user.is_active:
            return Response(
                {'error': 'Invalid username or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            rate_limit.reset((account_key,))
            rate_limit.refund((address_key,))
        except rate_limit.RateLimitUnavailable:
            return rate_limit.unavailable_response()

        assignment = getattr(user, 'staff_profile', None)
        if not assignment and not (user.is_staff or user.is_superuser):
            return Response(
                {'error': 'Account is not authorized for Command Center access.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        if assignment and not assignment.is_active:
            return Response(
                {'error': 'Staff assignment has been deactivated.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        ip_addr = _client_ip(request)
        raw_token, sess = issue_staff_session_for_user(
            user,
            ip_address=ip_addr,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
        )
        role = 'admin' if user.is_superuser else sess.staff_assignment.role

        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=f"{user.username} ({role})",
            action='staff_login',
            resource_type='StaffSession',
            resource_id=str(sess.id),
            details={'username': user.username, 'role': role},
            ip_address=ip_addr,
        )

        return Response({
            'success': True,
            'token': raw_token,
            'expires_at': sess.expires_at.isoformat(),
            'session_id': str(sess.id),
            'user': {
                'id': user.id,
                'username': user.username,
                'full_name': user.get_full_name() or user.username,
                'email': user.email or '',
                'role': role,
                'assignment_id': str(sess.staff_assignment.id),
                'permissions': ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS['sales']),
            },
        }, status=status.HTTP_200_OK)


class StaffLogoutView(APIView):
    """POST /api/v1/staff/auth/logout/ — Revokes the current StaffSession immediately."""
    permission_classes = [IsStaffOrSuperAdmin]

    def post(self, request):
        _, role, _, actor = resolve_staff_context(request)
        sess = getattr(request, 'staff_session', None)
        if sess:
            sess.revoke()
            ActivityAuditLog.objects.create(
                actor_type='staff',
                actor_id=actor,
                action='staff_logout',
                resource_type='StaffSession',
                resource_id=str(sess.id),
                details={'role': role},
                ip_address=_client_ip(request),
            )
        return Response({'success': True, 'message': 'Staff session logged out and revoked.'})


class StaffMeView(APIView):
    """GET /api/v1/staff/auth/me/ — Returns authenticated staff identity and effective permissions."""
    permission_classes = [IsStaffOrSuperAdmin]

    def get(self, request):
        ok, role, assign, actor = resolve_staff_context(request)
        user = getattr(request, 'user', None)
        username = getattr(user, 'username', None) or actor
        full_name = user.get_full_name() if user and hasattr(user, 'get_full_name') else username
        return Response({
            'authenticated': ok,
            'username': username,
            'full_name': full_name or username,
            'email': getattr(user, 'email', '') if user else '',
            'role': role or 'sales',
            'assignment_id': str(assign.id) if assign else None,
            'permissions': ROLE_PERMISSIONS.get(role or 'sales', ROLE_PERMISSIONS['sales']),
        })


class StaffAccountListCreateView(APIView):
    """GET/POST /api/v1/staff/accounts/ — Admin-only staff user & role provisioning."""
    permission_classes = [IsStaffAdmin]

    def get(self, request):
        assignments = StaffAssignment.objects.select_related('user').order_by('user__username')
        return Response([
            {
                'id': str(a.id),
                'user_id': a.user.id,
                'username': a.user.username,
                'full_name': a.user.get_full_name() or a.user.username,
                'email': a.user.email,
                'role': a.role,
                'phone': a.phone,
                'is_active': a.is_active and a.user.is_active,
                'active_sessions': a.sessions.filter(is_active=True, revoked_at__isnull=True, expires_at__gt=timezone.now()).count(),
            }
            for a in assignments
        ])

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        email = (request.data.get('email') or '').strip().lower()
        full_name = (request.data.get('full_name') or '').strip()
        role = (request.data.get('role') or 'sales').strip().lower()

        if not username or len(password) < 8:
            return Response(
                {'error': 'Username and password (minimum 8 characters) are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if role not in dict(StaffAssignment.ROLE_CHOICES):
            return Response(
                {'error': f"Invalid role '{role}'. Must be admin, manager, or sales."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(username=username).exists():
            return Response({'error': 'Username already exists.'}, status=status.HTTP_409_CONFLICT)

        parts = full_name.split(' ', 1) if full_name else [username, '']
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=parts[0],
            last_name=parts[1] if len(parts) > 1 else '',
            is_staff=True,
            is_superuser=(role == 'admin'),
        )
        assign = StaffAssignment.objects.create(
            user=user,
            role=role,
            phone=(request.data.get('phone') or '').strip(),
        )
        _, _, _, actor = resolve_staff_context(request)
        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=actor,
            action='staff_account_created',
            resource_type='StaffAssignment',
            resource_id=str(assign.id),
            details={'username': username, 'role': role},
            ip_address=_client_ip(request),
        )
        return Response({
            'success': True,
            'id': str(assign.id),
            'username': user.username,
            'role': assign.role,
        }, status=status.HTTP_201_CREATED)


class StaffSessionRevokeView(APIView):
    """POST /api/v1/staff/accounts/<uuid:assignment_id>/revoke/ — Admin-only revocation of all sessions for a staff account."""
    permission_classes = [IsStaffAdmin]

    def post(self, request, assignment_id):
        assign = StaffAssignment.objects.filter(id=assignment_id).first()
        if not assign:
            return Response({'error': 'Staff account not found.'}, status=status.HTTP_404_NOT_FOUND)
        now = timezone.now()
        revoked = assign.sessions.filter(revoked_at__isnull=True).update(revoked_at=now, is_active=False)
        if request.data.get('deactivate_user'):
            assign.is_active = False
            assign.save(update_fields=['is_active', 'updated_at'])
            assign.user.is_active = False
            assign.user.save(update_fields=['is_active'])

        _, _, _, actor = resolve_staff_context(request)
        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=actor,
            action='staff_sessions_revoked',
            resource_type='StaffAssignment',
            resource_id=str(assign.id),
            details={'revoked_count': revoked, 'deactivated': bool(request.data.get('deactivate_user'))},
            ip_address=_client_ip(request),
        )
        return Response({'success': True, 'revoked_sessions': revoked})
