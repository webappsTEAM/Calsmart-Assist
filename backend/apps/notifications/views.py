import hashlib
import os
import time
from datetime import datetime, timezone
from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from apps.conversations.models import Conversation
from apps.conversations.views import check_conversation_ownership
from apps.proposals.models import GeneratedProposal
from apps.notifications.models import EmailNotification, EmailDeliveryAttempt
from apps.core.models import ActivityAuditLog
from apps.visitors.privacy import record_consent_change


class SendProposalEmailView(APIView):
    def post(self, request):
        t0 = time.perf_counter()
        conversation_id = request.data.get('conversation_id')
        recipient_email = request.data.get('email', '').strip().lower()

        if not conversation_id or not recipient_email:
            return Response({'error': 'conversation_id and recipient email are required'}, status=status.HTTP_400_BAD_REQUEST)

        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized access to this conversation.'}, status=status.HTTP_403_FORBIDDEN)
        visitor = conv.visitor

        # Check explicit consent or explicit opt-in flag
        consent = visitor.consents.filter(consent_type='email_summary', is_granted=True).first()
        if not consent:
            if not request.data.get('explicit_consent', False):
                return Response({'error': 'Email delivery consent is required before sending this proposal.'}, status=status.HTTP_403_FORBIDDEN)
            consent = record_consent_change(
                visitor=visitor,
                consent_type='email_summary',
                is_granted=True,
                consent_source='proposal_email_action',
                ip_address=request.META.get('REMOTE_ADDR'),
            )

        proposal = conv.proposals.order_by('-created_at').first()

        # Idempotency check: hash of conversation + recipient email
        idempotency_key = hashlib.sha256(f"{conv.id}:{recipient_email}".encode()).hexdigest()
        existing_email = EmailNotification.objects.filter(idempotency_key=idempotency_key, status='sent').first()
        if existing_email:
            return Response({
                'success': True,
                'message': f'Consultation proposal was already delivered to {recipient_email}.',
                'tracking_id': str(existing_email.id)
            })

        subject = f"CALDIM Solution Architecture & Consultation Summary — {visitor.company_name}"
        body_text = f"""Dear {visitor.full_name},

Thank you for consulting with CALDIM IntelliSolve AI during the PSG Alumni Expo 2026.

Based on our interactive discovery session, we have analyzed the operational requirements for {visitor.company_name} ({visitor.industry}):

Summary of Findings:
- Core Challenge: {proposal.business_problem if proposal else 'Operational Process Optimization'}
- Proposed Solution: {proposal.proposed_solution if proposal else 'CALDIM Integrated Industrial Suite'}
- Estimated Timeline: 4 - 6 Weeks Deployment

Our engineering team will be delighted to coordinate a technical follow-up or dedicated demonstration.

Warm regards,
CALDIM Engineering Team
support@caldimengg.in | www.caldimengg.in
"""

        body_html = f"""
<div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; color: #1e293b; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden;">
    <div style="background-color: #0b192c; padding: 24px; text-align: center;">
        <h2 style="color: #ffffff; margin: 0; font-size: 20px;">CALDIM IntelliSolve AI</h2>
        <p style="color: #38bdf8; margin: 4px 0 0 0; font-size: 13px;">PSG Alumni Expo 2026 Consultation Summary</p>
    </div>
    <div style="padding: 24px;">
        <p>Dear <strong>{visitor.full_name}</strong>,</p>
        <p>Thank you for visiting the CALDIM booth at the PSG Alumni Expo. Here is the executive summary of our consultation for <strong>{visitor.company_name}</strong>:</p>
        
        <div style="background-color: #f8fafc; border-left: 4px solid #1477f0; padding: 12px 16px; margin: 16px 0;">
            <p style="margin: 0; font-weight: bold; color: #0f172a;">Operational Bottleneck Identified:</p>
            <p style="margin: 4px 0 0 0; color: #475569;">{proposal.business_problem if proposal else 'Process optimization and automation'}</p>
        </div>

        <div style="background-color: #f8fafc; border-left: 4px solid #ff6500; padding: 12px 16px; margin: 16px 0;">
            <p style="margin: 0; font-weight: bold; color: #0f172a;">Recommended CALDIM Platform:</p>
            <p style="margin: 4px 0 0 0; color: #475569;">{proposal.proposed_solution if proposal else 'CALDIM Integrated Software Suite'}</p>
        </div>

        <p>Attached to this email is your tailored PDF roadmap. Our engineering team will review the diagnostic state and follow up for next steps.</p>
        <br/>
        <p style="margin: 0; font-size: 13px; color: #64748b;">CALDIM Engineering & Technology<br/>support@caldimengg.in</p>
    </div>
</div>
"""

        notification = EmailNotification.objects.create(
            visitor=visitor,
            proposal=proposal,
            email_type='consultation_summary',
            recipient_email=recipient_email,
            subject=subject,
            body_text=body_text,
            body_html=body_html,
            idempotency_key=idempotency_key,
            status='sending'
        )

        # Attempt SMTP Dispatch
        attempt = EmailDeliveryAttempt(notification=notification, attempt_number=1)
        try:
            msg = EmailMultiAlternatives(
                subject=subject,
                body=body_text,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[recipient_email]
            )
            msg.attach_alternative(body_html, "text/html")

            # Attach PDF if available
            if proposal and proposal.pdf_file and os.path.exists(proposal.pdf_file.path):
                msg.attach_file(proposal.pdf_file.path)

            msg.send(fail_silently=False)

            notification.status = 'sent'
            notification.sent_at = datetime.now(timezone.utc)
            notification.save()

            attempt.status = 'success'
            attempt.provider_response = 'Zoho SMTP message accepted for delivery'
            attempt.save()

            ActivityAuditLog.objects.create(
                actor_type='system',
                action='email_sent',
                resource_type='EmailNotification',
                resource_id=str(notification.id),
                details={'recipient': recipient_email}
            )

            # Record real SMTP API telemetry
            try:
                from apps.staff.models import ApiUsageLog, ApiLimitConfig
                from django.db import models
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                ApiUsageLog.objects.create(
                    provider='smtp',
                    model_or_service='Transactional Proposal Email Gateway',
                    endpoint='/api/v1/notifications/send-email/',
                    status_code=200,
                    latency_ms=elapsed_ms
                )
                ApiLimitConfig.objects.filter(provider__in=['smtp', 'global']).update(used_requests=models.F('used_requests') + 1)
            except Exception:
                pass

            return Response({
                'success': True,
                'message': f'Consultation summary and PDF proposal successfully emailed to {recipient_email}.',
                'tracking_id': str(notification.id)
            })

        except Exception as e:
            notification.status = 'failed'
            notification.save()
            attempt.status = 'failed'
            attempt.error_message = str(e)
            attempt.save()
            # If Zoho fails due to external port/auth block in local sandbox, return informative error
            return Response({
                'success': False,
                'error': f"Email delivery encountered an error: {str(e)}",
                'tracking_id': str(notification.id)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

