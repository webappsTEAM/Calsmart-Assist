from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasValidVisitorSession, IsStaffManagerOrAdmin, resolve_staff_context
from apps.visitors.models import PrivacyErasureRequest, VisitorConsentEvent
from apps.visitors.privacy import PRIVACY_RETENTION_POLICY, anonymize_visitor_data, record_consent_change


class VisitorPrivacyConsentsView(APIView):
    """GET / POST /api/v1/visitors/privacy/consents/ — Manage visitor privacy consents and history."""
    permission_classes = [HasValidVisitorSession]

    def get(self, request):
        visitor = getattr(request, 'visitor', None)
        if not visitor:
            return Response({'error': 'Active visitor session required.'}, status=status.HTTP_401_UNAUTHORIZED)

        consents = [
            {
                'consent_type': c.consent_type,
                'purpose': c.purpose,
                'is_granted': c.is_granted,
                'policy_version': c.policy_version,
                'granted_at': c.granted_at.isoformat() if c.granted_at else None,
                'withdrawn_at': c.withdrawn_at.isoformat() if c.withdrawn_at else None,
            }
            for c in visitor.consents.order_by('consent_type')
        ]
        events = [
            {
                'consent_type': ev.consent_type,
                'is_granted': ev.is_granted,
                'policy_version': ev.policy_version,
                'consent_source': ev.consent_source,
                'timestamp': ev.event_timestamp.isoformat(),
            }
            for ev in VisitorConsentEvent.objects.filter(visitor=visitor)[:25]
        ]
        return Response({
            'visitor_id': str(visitor.id),
            'is_anonymized': visitor.is_anonymized,
            'consents': consents,
            'consent_events': events,
            'retention_policy': PRIVACY_RETENTION_POLICY,
        })

    def post(self, request):
        visitor = getattr(request, 'visitor', None)
        if not visitor:
            return Response({'error': 'Active visitor session required.'}, status=status.HTTP_401_UNAUTHORIZED)

        consent_type = (request.data.get('consent_type') or '').strip()
        valid_types = {'data_storage', 'email_summary', 'followup_contact', 'marketing', 'privacy_notice'}
        if consent_type not in valid_types:
            return Response({'error': f"Invalid consent_type '{consent_type}'."}, status=status.HTTP_400_BAD_REQUEST)
        if 'is_granted' not in request.data:
            return Response({'error': 'is_granted boolean is required.'}, status=status.HTTP_400_BAD_REQUEST)

        is_granted = bool(request.data.get('is_granted'))
        ip_addr = request.META.get('REMOTE_ADDR')
        consent = record_consent_change(
            visitor=visitor,
            consent_type=consent_type,
            is_granted=is_granted,
            consent_source='privacy_portal',
            ip_address=ip_addr,
            notes=str(request.data.get('notes') or ''),
        )

        # Cancel queued transcript jobs if visitor withdraws email_summary consent before dispatch
        cancelled_jobs = 0
        if consent_type == 'email_summary' and not is_granted:
            from apps.notifications.models import TranscriptEmailJob
            cancelled_jobs = TranscriptEmailJob.objects.filter(
                visitor=visitor,
                status__in=['queued', 'retry_scheduled'],
            ).update(status='cancelled', last_error='Withdrawn by visitor prior to dispatch')

        return Response({
            'success': True,
            'consent_type': consent.consent_type,
            'is_granted': consent.is_granted,
            'policy_version': consent.policy_version,
            'cancelled_queued_jobs': cancelled_jobs,
        })


class VisitorErasureRequestView(APIView):
    """POST /api/v1/visitors/privacy/erasure-request/ — Executes authenticated DPDP erasure & file purge."""
    permission_classes = [HasValidVisitorSession]

    def post(self, request):
        ok, role, _, actor = resolve_staff_context(request)
        if ok:
            if role != 'admin':
                return Response({'error': 'Administrator role required for staff-initiated erasure.'}, status=status.HTTP_403_FORBIDDEN)
            visitor_id = request.data.get('visitor_id')
            from apps.visitors.models import Visitor
            visitor = Visitor.objects.filter(id=visitor_id).first()
            if not visitor:
                return Response({'error': 'Visitor not found.'}, status=status.HTTP_404_NOT_FOUND)
            requested_by = actor
        else:
            visitor = getattr(request, 'visitor', None)
            if not visitor:
                return Response({'error': 'Authenticated session required.'}, status=status.HTTP_401_UNAUTHORIZED)
            requested_by = f"visitor:{visitor.id}"

        reason = (request.data.get('reason') or 'visitor_erasure_request').strip()
        erasure_req = PrivacyErasureRequest.objects.create(
            visitor=visitor,
            requested_by=requested_by,
            reason=reason,
            status='requested',
        )
        summary = anonymize_visitor_data(visitor, reason=reason, actor_id=requested_by)
        erasure_req.status = 'failed' if summary.get('attachments_failed') else 'completed'
        erasure_req.summary = summary
        erasure_req.completed_at = timezone.now() if erasure_req.status == 'completed' else None
        erasure_req.save(update_fields=['status', 'summary', 'completed_at', 'updated_at'])

        return Response({
            'success': erasure_req.status == 'completed',
            'request_id': str(erasure_req.id),
            'status': erasure_req.status,
            'summary': summary,
        }, status=status.HTTP_200_OK if erasure_req.status == 'completed' else status.HTTP_500_INTERNAL_SERVER_ERROR)


class DashboardPrivacyRequestsView(APIView):
    """GET /api/v1/dashboard/privacy-requests/ — Staff view of privacy erasure compliance records."""
    permission_classes = [IsStaffManagerOrAdmin]

    def get(self, request):
        reqs = PrivacyErasureRequest.objects.select_related('visitor').order_by('-created_at')[:100]
        return Response([
            {
                'id': str(r.id),
                'visitor_id': str(r.visitor_id),
                'requested_by': r.requested_by,
                'reason': r.reason,
                'status': r.status,
                'summary': r.summary,
                'completed_at': r.completed_at.isoformat() if r.completed_at else None,
                'created_at': r.created_at.isoformat(),
            }
            for r in reqs
        ])
