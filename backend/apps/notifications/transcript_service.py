import html
import hashlib
import os
import time
import threading
import logging
from datetime import timedelta
from typing import Optional, Tuple

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.conversations.models import Conversation, QueuedMessage
from apps.core.models import ActivityAuditLog
from apps.expo.models import ExpoEvent
from apps.notifications.models import (
    ConsultationReportConfig,
    EmailDeliveryAttempt,
    EmailNotification,
    TranscriptEmailJob,
)
from apps.notifications.report_ai_service import (
    generate_structured_consultation_report,
    get_effective_report_config,
    is_meaningful_conversation,
    report_scope,
)
from apps.notifications.report_pdf_service import render_consultation_report_pdf_bytes
from apps.sessions_app.models import VisitorSession
from apps.staff.models import ApiLimitConfig, ApiUsageLog, EmailTemplate, KioskConfig, SystemNotification
from apps.uploads.models import UploadedDocument
from apps.visitors.models import VisitorIdentity

logger = logging.getLogger(__name__)

from apps.notifications.email_content import (REPORT_BODY_HTML_V2, REPORT_BODY_TEXT_V2, REPORT_SUBJECT_V2,
                                              REPORT_VARIABLES_V2, build_email_blocks)

# Legacy (v1) default, kept only to recognise an untouched default template.
LEGACY_REPORT_SUBJECT = 'Your Personalized CAL SmartAssist Consultation Report'
DEFAULT_REPORT_SUBJECT = LEGACY_REPORT_SUBJECT
DEFAULT_REPORT_BODY_TEXT = (
    "Dear {{visitor_name}},\n\n"
    "Thank you for connecting with CAL SmartAssist.\n\n"
    "Based on our recent conversation, we have prepared a personalized consultation report covering your business requirements, identified challenges, suggested solutions and relevant CALDIM products, where applicable.\n\n"
    "Please find your consultation report attached to this email.\n\n"
    "Explore our products and solutions:\n"
    "{{company_website}}\n\n"
    "If you have any queries, please contact us:\n"
    "{{support_email}}\n\n"
    "{{document_retention_block}}"
    "We look forward to supporting your business requirements.\n\n"
    "Best regards,\n"
    "CALDIM Team\n"
    "{{brand_name}}\n"
)
DEFAULT_REPORT_BODY_HTML = (
    "<div style=\"font-family: Arial, sans-serif; max-width: 640px; margin: 0 auto; color: #191D1B; border: 1px solid #DDE2DE; border-radius: 10px; overflow: hidden;\">"
    "<div style=\"background: #0B3D2E; color: #FFFFFF; padding: 20px 24px;\">"
    "<h2 style=\"margin: 0; font-size: 18px;\">{{brand_name}}</h2>"
    "<p style=\"margin: 4px 0 0 0; font-size: 12px; color: #CBE8D8;\">Business Consultation Report &bull; Ref: {{consultation_reference}}</p>"
    "</div>"
    "<div style=\"padding: 24px; font-size: 14px; line-height: 1.55;\">"
    "<p>Dear <strong>{{visitor_name}}</strong>,</p>"
    "<p>Thank you for connecting with CAL SmartAssist.</p>"
    "<p>Based on our recent conversation, we have prepared a personalized consultation report covering your business requirements, identified challenges, suggested solutions and relevant CALDIM products, where applicable.</p>"
    "<p>Please find your consultation report attached to this email.</p>"
    "<div style=\"background:#ECF7F2;border:1.5px solid #126D65;border-left:5px solid #0B3D2E;border-radius:8px;padding:14px 16px;margin:18px 0;\">"
    "<p style=\"margin:0 0 8px 0;font-weight:bold;color:#0B3D2E;font-size:13px;text-transform:uppercase;\">Connect With CALDIM Engineering</p>"
    "<p style=\"margin:0 0 8px 0;\">Explore our products and solutions: "
    "<a href=\"{{company_website}}\" style=\"display:inline-block;background:#0B3D2E;color:#FFFFFF;padding:4px 10px;border-radius:4px;font-weight:bold;text-decoration:none;\">{{company_website}}</a></p>"
    "<p style=\"margin:0;\">If you have any queries, please contact us: "
    "<a href=\"mailto:{{support_email}}\" style=\"display:inline-block;background:#FFFFFF;color:#0B3D2E;border:1px solid #126D65;padding:3px 9px;border-radius:4px;font-weight:bold;text-decoration:none;\">{{support_email}}</a></p>"
    "</div>"
    "{{document_retention_html}}"
    "<p>We look forward to supporting your business requirements.</p>"
    "<p>Best regards,<br/><strong>CALDIM Team</strong><br/>{{brand_name}}</p>"
    "</div></div>"
)


def _get_branding_and_policy():
    event = ExpoEvent.objects.filter(is_active=True).order_by('created_at').first()
    from apps.expo.branding import event_branding
    expo = event_branding(event)
    kiosk = KioskConfig.objects.filter(is_active=True).first()
    report_cfg = get_effective_report_config()
    from apps.uploads.lifecycle import get_effective_retention_policy
    policy = get_effective_retention_policy()
    return {
        'brand_name': report_cfg.company_branding or (kiosk.brand_name if (kiosk and kiosk.brand_name) else 'CAL SmartAssist'),
        'report_title': report_cfg.report_title or 'Business Consultation Report',
        'company_website': report_cfg.company_website or 'https://caldimproducts.com/',
        'event_name': expo.event_name,
        'booth_number': expo.booth_number,
        'event_company': expo.company_name,
        'event': expo,
        'support_email': report_cfg.support_contact or (kiosk.support_email if (kiosk and kiosk.support_email) else getattr(settings, 'EMAIL_HOST_USER', 'support@caldimengg.in')),
        'retention_hours': int(policy.retention_hours or 120),
        'retention_days': policy.retention_days,
        'retention_notice': policy.notice_text,
        'report_config': report_cfg,
    }


def ensure_default_transcript_template() -> EmailTemplate:
    """
    Ensures default consultation report email template exists.
    Upgrades unmodified v1 legacy template safely while strictly preserving admin-customized templates (Â§7).
    """
    vars_list = [
        'brand_name',
        'event_name',
        'visitor_name',
        'company_name',
        'consultation_reference',
        'company_website',
        'session_date',
        'session_duration',
        'retention_notice',
        'document_retention_block',
        'document_retention_html',
        'support_email',
    ]
    tpl, created = EmailTemplate.objects.get_or_create(
        name='consultation_transcript_report',
        defaults={
            'category': 'consultation_report',
            'subject': REPORT_SUBJECT_V2,
            'body_text': REPORT_BODY_TEXT_V2,
            'body_html': REPORT_BODY_HTML_V2,
            'variables': REPORT_VARIABLES_V2,
            'is_active': True,
            'version': 1,
        },
    )
    # Safely upgrade untouched v1 default template without touching admin customizations (version > 1 or edited subject)
    if not created and tpl.version == 1 and (
        tpl.subject.strip() in (
            'Your consultation report â€” {{brand_name}}',
            'Your consultation report - {{brand_name}}',
        )
        or (tpl.subject.strip() == LEGACY_REPORT_SUBJECT and '{{support_email}}' not in (tpl.body_html or ''))
        # The untouched v1 default (subject and bodies exactly as shipped).
        or (tpl.subject.strip() == LEGACY_REPORT_SUBJECT and (tpl.body_html or '') == DEFAULT_REPORT_BODY_HTML
            and (tpl.body_text or '') == DEFAULT_REPORT_BODY_TEXT)
    ):
        tpl.category = 'consultation_report'
        tpl.subject = REPORT_SUBJECT_V2
        tpl.body_text = REPORT_BODY_TEXT_V2
        tpl.body_html = REPORT_BODY_HTML_V2
        tpl.variables = REPORT_VARIABLES_V2
        tpl.save(update_fields=['category', 'subject', 'body_text', 'body_html', 'variables', 'updated_at'])
    return tpl


def mask_email(email: str) -> str:
    if not email or '@' not in email:
        return ''
    local, domain = email.split('@', 1)
    if len(local) <= 2:
        masked_local = local[0] + '***'
    else:
        masked_local = local[:2] + '***' + local[-1]
    return f"{masked_local}@{domain}"


def _format_duration(started_at, ended_at) -> str:
    if not started_at or not ended_at:
        return 'N/A'
    secs = max(0, int((ended_at - started_at).total_seconds()))
    mins, rem = divmod(secs, 60)
    hrs, mins = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs}h {mins}m"
    if mins > 0:
        return f"{mins}m {rem}s"
    return f"{rem}s"


def _compute_consultation_reference(session: VisitorSession) -> str:
    date_part = (session.started_at or timezone.now()).strftime('%Y%m%d')
    short_id = str(session.id).replace('-', '').upper()[:8]
    return f"CAL-{date_part}-{short_id}"


def enqueue_transcript_report_job(
    session: VisitorSession,
    closure_reason: str = 'visitor_logout',
) -> Tuple[Optional[TranscriptEmailJob], str]:
    """
    Atomically checks report configuration, verified email, explicit consent,
    non-anonymous eligibility, and conversation substance, creating at most ONE
    report job per VisitorSession.
    """
    report_cfg = get_effective_report_config()
    if not report_cfg.auto_reports_enabled:
        return None, 'reports_disabled'

    visitor = session.visitor
    if not visitor or visitor.is_anonymized or visitor.visitor_mode == 'anonymous':
        return None, 'not_eligible_anonymous'

    verified_email_ident = VisitorIdentity.objects.filter(
        visitor=visitor,
        identity_type='email',
        is_verified=True,
    ).first()
    if not verified_email_ident or '@' not in verified_email_ident.identity_value:
        return None, 'not_eligible_unverified_email'

    profile_consent = visitor.consents.filter(consent_type='email_summary', is_granted=True).first()
    has_explicit_consent = bool(session.report_consent_granted if session.report_consent_at else profile_consent)
    if not has_explicit_consent:
        return None, 'not_requested'

    conv = Conversation.objects.filter(session=session).order_by('-updated_at').first()

    meaningful, _, _scope = report_scope(conv)
    if not meaningful:
        return None, 'skipped_empty_conversation'

    consent_ts = session.report_consent_at or (profile_consent.granted_at if profile_consent else timezone.now())
    consent_ver = session.report_consent_version or (profile_consent.policy_version if profile_consent else 'v1.0_expo_2026')

    has_pending = QueuedMessage.objects.filter(
        conversation__session=session,
        status__in=['pending', 'queued', 'processing'],
    ).exists()

    idemp_key = f"consultation_report:{session.id}"
    consult_ref = _compute_consultation_reference(session)
    report_exp = timezone.now() + timedelta(days=int(report_cfg.report_retention_days or 30))

    with transaction.atomic():
        job, created = TranscriptEmailJob.objects.get_or_create(
            session=session,
            defaults={
                'visitor': visitor,
                'conversation': conv,
                'job_type': 'consultation_report',
                'consultation_reference': consult_ref,
                'recipient_email': verified_email_ident.identity_value,
                'idempotency_key': idemp_key,
                'consent_verified_at': consent_ts,
                'consent_policy_version': consent_ver,
                'report_generation_status': 'pending',
                'report_expires_at': report_exp,
                'status': 'queued',
                'has_pending_ai_turns': has_pending,
                'next_attempt_at': timezone.now(),
            },
        )

    ActivityAuditLog.objects.create(
        actor_type='system',
        actor_id=f"visitor:{visitor.id}",
        action='consultation_report_queued' if created else 'consultation_report_deduplicated',
        resource_type='TranscriptEmailJob',
        resource_id=str(job.id),
        details={'session_id': str(session.id), 'reference': consult_ref, 'closure_reason': closure_reason, 'created': created},
    )

    if created and getattr(settings, 'BACKGROUND_WORKER_MODE', 'inline') == 'inline':
        t = threading.Thread(
            target=process_transcript_email_job,
            args=(str(job.id),),
            daemon=True,
            name=f"ConsultReportJob-{str(job.id)[:8]}",
        )
        t.start()

    return job, 'queued'


def _get_session_uploaded_docs(job: TranscriptEmailJob):
    if not job.conversation:
        return []
    from apps.notifications.report_ai_service import session_report_conversations
    return list(
        UploadedDocument.objects.filter(
            conversation__in=session_report_conversations(job.conversation),
            visitor=job.visitor,
        ).exclude(status='deleted').order_by('created_at')
    )


def generate_consultation_report_pdf(job: TranscriptEmailJob) -> bytes:
    """
    Generates a validated Business Consultation Report (via AI synthesis + deterministic fallback)
    and renders a branded A4 PDF. Refuses empty conversations cleanly.
    """
    branding = _get_branding_and_policy()
    report_cfg = branding['report_config']
    session = job.session
    visitor = job.visitor
    if job.conversation_id and (job.conversation.session_id != job.session_id or job.conversation.visitor_id != job.visitor_id):
        job.status = 'cancelled'
        job.last_error = 'Cancelled: report conversation does not belong to this session.'
        job.completed_at = timezone.now()
        job.save(update_fields=['status', 'last_error', 'completed_at', 'updated_at'])
        return False
    conv = job.conversation

    if not job.consultation_reference:
        job.consultation_reference = _compute_consultation_reference(session)
        job.save(update_fields=['consultation_reference', 'updated_at'])

    if not job.structured_report_json or job.report_generation_status in ('pending', 'generating'):
        job.report_generation_status = 'generating'
        job.save(update_fields=['report_generation_status', 'updated_at'])
        gen_status, report_data, gen_err = generate_structured_consultation_report(
            conversation=conv,
            visitor=visitor,
            config=report_cfg,
        )
        job.report_generation_status = gen_status
        job.report_error = gen_err
        job.structured_report_json = report_data
        job.save(update_fields=['report_generation_status', 'report_error', 'structured_report_json', 'updated_at'])

        if gen_status in ('skipped_empty', 'failed') or not report_data:
            raise ValueError(gen_err or f"Report generation did not produce content (status={gen_status}).")

    active_docs = _get_session_uploaded_docs(job)
    sess_date = (session.started_at or job.created_at).strftime('%Y-%m-%d %H:%M UTC')
    duration = _format_duration(session.started_at, session.ended_at or timezone.now())
    meta = {
        'visitor_name': visitor.full_name or 'Visitor',
        'company_name': visitor.company_name or '',
        'session_date': sess_date,
        'duration': duration,
        'consultation_reference': job.consultation_reference,
        'event_name': branding['event_name'],
        'booth_number': branding['booth_number'],
        'event_company': branding['event_company'],
    }
    return render_consultation_report_pdf_bytes(
        report=job.structured_report_json,
        meta=meta,
        uploaded_docs=active_docs,
        config=report_cfg,
        retention_notice=branding['retention_notice'],
    )


# Backward-compatible symbol alias for callers/tests importing previous function name
generate_consultation_transcript_pdf = generate_consultation_report_pdf


def _render_template_str(raw: str, ctx: dict) -> str:
    out = raw or ''
    for k, v in ctx.items():
        out = out.replace(f"{{{{{k}}}}}", str(v or ''))
    return out


def recover_stale_report_jobs(stale_minutes: int = 10) -> int:
    """Recovers TranscriptEmailJobs stuck in 'processing' due to crashed workers."""
    cutoff = timezone.now() - timedelta(minutes=stale_minutes)
    stale_qs = TranscriptEmailJob.objects.filter(
        status='processing',
        worker_claimed_at__lt=cutoff,
    )
    # A worker that crashed after starting SMTP transmission may already have
    # delivered the email. Retrying could send a duplicate, so the outcome is
    # recorded as unknown and left for staff review instead.
    in_flight = stale_qs.filter(
        notification__delivery_attempts__status='dispatching').values_list('id', flat=True).distinct()
    unknown_ids = list(in_flight)
    if unknown_ids:
        now = timezone.now()
        TranscriptEmailJob.objects.filter(id__in=unknown_ids, status='processing').update(
            status='failed', completed_at=now, updated_at=now,
            last_error='Delivery outcome unknown: worker stopped during SMTP dispatch. Not retried automatically to avoid a duplicate email; staff review required.')
        EmailDeliveryAttempt.objects.filter(notification__transcript_jobs__id__in=unknown_ids,
                                            status='dispatching').update(status='outcome_unknown')
        for job_id in unknown_ids:
            SystemNotification.objects.create(
                category='email_failure', title='Consultation Report Delivery Outcome Unknown',
                message='A report worker stopped during SMTP dispatch. Verify delivery before any manual resend.',
                related_resource_type='TranscriptEmailJob', related_resource_id=str(job_id))
        stale_qs = stale_qs.exclude(id__in=unknown_ids)
    count = stale_qs.update(
        status='retry_scheduled',
        next_attempt_at=timezone.now(),
        last_error='Recovered from stale worker claim after timeout.',
        updated_at=timezone.now(),
    )
    return count


def process_transcript_email_job(job_id: str, worker_id: str = 'inline-worker') -> bool:
    """
    Atomically claims and delivers a Business Consultation Report PDF email
    with live consent verification, duplicate prevention, and bounded retries.
    """
    t0 = time.perf_counter()
    job = TranscriptEmailJob.objects.select_related('session', 'visitor', 'conversation').filter(id=job_id).first()
    if not job:
        return False

    if job.status in ('sent', 'accepted_by_provider', 'cancelled'):
        return True

    visitor = job.visitor
    # Validate verified email, anonymization, and consent before work
    consent_withdrawn = visitor.consents.filter(consent_type='email_summary', is_granted=False).exists()
    session_declined = bool(job.session.report_consent_at and not job.session.report_consent_granted)
    if visitor.is_anonymized or consent_withdrawn or session_declined or not VisitorIdentity.objects.filter(
        visitor=visitor, identity_type='email', identity_value=job.recipient_email, is_verified=True
    ).exists():
        job.status = 'cancelled'
        job.last_error = 'Cancelled: visitor anonymized, unverified, or email consent withdrawn prior to dispatch.'
        job.completed_at = timezone.now()
        job.save(update_fields=['status', 'last_error', 'completed_at', 'updated_at'])
        return False

    meaningful, _, _scope = report_scope(job.conversation)
    if not meaningful:
        job.report_generation_status = 'skipped_empty'
        job.status = 'cancelled'
        job.last_error = 'Skipped: session has no substantive conversation to report.'
        job.completed_at = timezone.now()
        job.save(update_fields=['report_generation_status', 'status', 'last_error', 'completed_at', 'updated_at'])
        return False

    now = timezone.now()
    with transaction.atomic():
        claimed = TranscriptEmailJob.objects.filter(
            id=job.id,
            status__in=['queued', 'retry_scheduled', 'failed'],
        ).update(
            status='processing',
            worker_id=worker_id[:100],
            worker_claimed_at=now,
            updated_at=now,
        )
    if not claimed:
        return False

    job.refresh_from_db()
    pending = QueuedMessage.objects.filter(conversation__session=job.session, status__in=['pending', 'queued', 'processing']).exists()
    if pending:
        now = timezone.now()
        deadline = (job.session.ended_at or now) + timedelta(seconds=120)
        job.has_pending_ai_turns = True
        job.status = 'retry_scheduled' if now < deadline else 'failed'
        job.next_attempt_at = now + timedelta(seconds=15) if now < deadline else None
        job.last_error = 'Waiting for consultation responses.' if now < deadline else 'Pending consultation responses exceeded the report deadline.'
        job.save(update_fields=['has_pending_ai_turns', 'status', 'next_attempt_at', 'last_error', 'updated_at'])
        return False
    if job.has_pending_ai_turns:
        job.has_pending_ai_turns = False
        job.save(update_fields=['has_pending_ai_turns', 'updated_at'])
    if not job.consultation_reference:
        job.consultation_reference = _compute_consultation_reference(job.session)
    job.attempt_count += 1
    job.save(update_fields=['consultation_reference', 'attempt_count', 'updated_at'])

    branding = _get_branding_and_policy()
    tpl = ensure_default_transcript_template()
    sess = job.session

    try:
        if job.pdf_file and os.path.isfile(job.pdf_file.path):
            with open(job.pdf_file.path, 'rb') as pf:
                pdf_bytes = pf.read()
        else:
            pdf_bytes = generate_consultation_report_pdf(job)
            pdf_filename = f"CALDIM_Consultation_Report_{job.consultation_reference}.pdf"
            job.pdf_file.save(pdf_filename, ContentFile(pdf_bytes), save=True)
    except Exception as pdf_exc:
        err_msg = f"Report/PDF generation error: {str(pdf_exc)[:350]}"
        logger.error(err_msg)
        if job.report_generation_status not in ('skipped_empty', 'failed'):
            job.report_generation_status = 'failed'
        job.report_error = err_msg
        if job.attempt_count < job.max_attempts:
            delay_secs = min(600, 30 * (2 ** (job.attempt_count - 1)))
            job.status = 'retry_scheduled'
            job.next_attempt_at = timezone.now() + timedelta(seconds=delay_secs)
        else:
            job.status = 'failed'
            job.completed_at = timezone.now()
            SystemNotification.objects.create(
                category='email_failure',
                title='Consultation Report Generation Failed',
                message=f"Failed generating PDF report for reference {job.consultation_reference}: {err_msg}",
                related_resource_type='TranscriptEmailJob',
                related_resource_id=str(job.id),
            )
        job.last_error = err_msg
        job.save(update_fields=['report_generation_status', 'report_error', 'status', 'next_attempt_at', 'last_error', 'completed_at', 'updated_at'])
        return False

    uploaded_docs = _get_session_uploaded_docs(job)
    has_uploads = len(uploaded_docs) > 0
    doc_notice_copy = (
        "Documents uploaded during your consultation are temporarily stored for five days "
        "from their respective upload times and will be automatically deleted after the retention period.\n\n"
        if has_uploads else ""
    )
    doc_notice_html = (
        "<div style=\"background:#F4F8F5;border-left:3px solid #126D65;padding:12px 14px;margin:16px 0;font-size:12px;\">"
        "<strong>Document Privacy &amp; Retention:</strong> Documents uploaded during your consultation are temporarily stored for five days "
        "from their respective upload times and will be automatically deleted after the retention period."
        "</div>"
        if has_uploads else ""
    )

    render_ctx = {
        'brand_name': branding['brand_name'],
        'event_name': branding['event_name'],
        'visitor_name': html.escape(visitor.full_name or 'Visitor'),
        'company_name': html.escape(visitor.company_name or 'Your Organization'),
        'consultation_reference': job.consultation_reference,
        'company_website': branding['company_website'],
        'session_date': (sess.started_at or job.created_at).strftime('%Y-%m-%d %H:%M UTC'),
        'session_duration': _format_duration(sess.started_at, sess.ended_at or timezone.now()),
        'retention_notice': branding['retention_notice'],
        'document_retention_block': doc_notice_copy,
        'document_retention_html': doc_notice_html,
        'support_email': branding['support_email'],
        'booth_number': branding['booth_number'],
        'event_company': html.escape(branding['event_company']),
        'event_subject_suffix': f" | {branding['event_name']}" if branding['event_name'] else '',
    }
    # The email carries exactly one attachment (the PDF); the logo is shown
    # only from the configured public HTTPS logo URL, else a CALDIM wordmark.
    logo_url = (getattr(branding['report_config'], 'logo_url', '') or '').strip()
    blocks = build_email_blocks(job.structured_report_json or {}, visitor, branding['event'],
                                branding['company_website'], logo_url if logo_url.startswith('https://') else '',
                                show_next_steps=(branding['report_config'].section_visibility or {}).get('next_steps', False))
    text_ctx = {k: v for k, v in blocks.items() if k.endswith('_text')}
    render_ctx.update({k: v for k, v in blocks.items() if not k.endswith('_text')})
    render_ctx['event_name'] = html.escape(branding['event_name'])
    render_ctx['company_website'] = html.escape(branding['company_website'])
    subject = _render_template_str(
        tpl.subject,
        {**render_ctx, 'visitor_name': visitor.full_name or 'Visitor', 'company_name': visitor.company_name or '',
         'event_name': branding['event_name'], 'event_subject_suffix': render_ctx['event_subject_suffix']},
    )
    body_text = _render_template_str(
        tpl.body_text,
        {**render_ctx, **text_ctx, 'visitor_name': visitor.full_name or 'Visitor',
         'company_name': visitor.company_name or 'Your Organization', 'event_name': branding['event_name'],
         'event_company': branding['event_company'], 'company_website': branding['company_website']},
    )
    body_html = _render_template_str(tpl.body_html, render_ctx)

    pdf_filename = f"CALDIM_Consultation_Report_{job.consultation_reference}.pdf"

    notif = job.notification
    if not notif:
        notif = EmailNotification.objects.create(
            visitor=visitor,
            email_type='consultation_report',
            template_key=tpl.name,
            recipient_email=job.recipient_email,
            subject=subject,
            body_text=f"Business consultation report queued (Ref: {job.consultation_reference}).",
            body_html='',
            idempotency_key=f"notif:{job.idempotency_key}",
            status='sending',
            email_delivery_status='queued',
            consent_verified_at=job.consent_verified_at,
        )
        job.notification = notif
        job.save(update_fields=['notification', 'updated_at'])

    attempt = EmailDeliveryAttempt(notification=notif, attempt_number=job.attempt_count, status='failed')
    try:
        # Final pre-send consent re-check immediately prior to SMTP transmission
        visitor.refresh_from_db(fields=['is_anonymized'])
        job.session.refresh_from_db(fields=['report_consent_at', 'report_consent_granted'])
        session_declined = bool(job.session.report_consent_at and not job.session.report_consent_granted)
        email_still_verified = VisitorIdentity.objects.filter(
            visitor=visitor, identity_type='email', identity_value=job.recipient_email, is_verified=True
        ).exists()
        if visitor.consents.filter(consent_type='email_summary', is_granted=False).exists() or visitor.is_anonymized or session_declined or not email_still_verified:
            job.status = 'cancelled'
            job.last_error = 'Cancelled: visitor revoked consent or requested erasure immediately prior to SMTP send.'
            job.completed_at = timezone.now()
            job.save(update_fields=['status', 'last_error', 'completed_at', 'updated_at'])
            return False

        msg = EmailMultiAlternatives(
            subject=subject,
            body=body_text,
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', branding['support_email']),
            to=[job.recipient_email],
        )
        msg.attach_alternative(body_html, 'text/html')
        msg.attach(pdf_filename, pdf_bytes, 'application/pdf')
        # Durable in-flight marker, committed before transmission (duplicate-dispatch guard).
        attempt.status = 'dispatching'
        attempt.save()
        msg.send(fail_silently=False)

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        sent_now = timezone.now()
        msg_id = ''
        try:
            msg_id = str(msg.extra_headers.get('Message-ID', '')) if getattr(msg, 'extra_headers', None) else ''
        except Exception:
            msg_id = ''
        if not msg_id:
            msg_id = f"smtp-{hashlib.sha256(f'{job.id}:{job.attempt_count}'.encode()).hexdigest()[:16]}"

        # Honest status: SMTP accepted for delivery (unless verified webhook confirms final inbox delivery)
        job.status = 'accepted_by_provider'
        job.provider_message_id = msg_id
        job.last_error = ''
        job.sent_at = sent_now
        job.completed_at = sent_now
        job.save(update_fields=['status', 'provider_message_id', 'last_error', 'sent_at', 'completed_at', 'updated_at'])

        notif.status = 'sent'
        notif.email_delivery_status = 'accepted_by_provider'
        notif.sent_at = sent_now
        notif.failure_reason = ''
        notif.save(update_fields=['status', 'email_delivery_status', 'sent_at', 'failure_reason', 'updated_at'])

        attempt.status = 'success'
        attempt.provider_response = f"Accepted by SMTP provider ({msg_id})"
        attempt.save()

        ApiUsageLog.objects.create(
            provider='smtp',
            model_or_service='Business Consultation Report Worker',
            endpoint='worker/consultation-report',
            status_code=200,
            latency_ms=elapsed_ms,
            is_error=False,
        )
        ApiLimitConfig.objects.filter(provider__in=['smtp', 'global']).update(used_requests=F('used_requests') + 1)

        ActivityAuditLog.objects.create(
            actor_type='system',
            actor_id=worker_id,
            action='consultation_report_accepted_by_provider',
            resource_type='TranscriptEmailJob',
            resource_id=str(job.id),
            details={'session_id': str(sess.id), 'reference': job.consultation_reference, 'attempts': job.attempt_count, 'provider_message_id': msg_id},
        )
        return True

    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        err_str = str(exc)[:400]
        fail_now = timezone.now()
        attempt.status = 'failed'
        attempt.error_message = err_str
        attempt.save()

        if job.attempt_count < job.max_attempts:
            delay_secs = min(600, 30 * (2 ** (job.attempt_count - 1)))
            job.status = 'retry_scheduled'
            job.next_attempt_at = fail_now + timedelta(seconds=delay_secs)
            job.last_error = err_str
            job.save(update_fields=['status', 'next_attempt_at', 'last_error', 'updated_at'])
            notif.status = 'queued'
            notif.email_delivery_status = 'queued'
            notif.failure_reason = err_str
            notif.save(update_fields=['status', 'email_delivery_status', 'failure_reason', 'updated_at'])
        else:
            job.status = 'failed'
            job.last_error = err_str
            job.completed_at = fail_now
            job.save(update_fields=['status', 'last_error', 'completed_at', 'updated_at'])
            notif.status = 'failed'
            notif.email_delivery_status = 'failed'
            notif.failure_reason = err_str
            notif.save(update_fields=['status', 'email_delivery_status', 'failure_reason', 'updated_at'])
            SystemNotification.objects.create(
                category='email_failure',
                title='Consultation Report Email Delivery Failed',
                message=f"Report delivery failed after {job.attempt_count} attempts for {job.consultation_reference}.",
                related_resource_type='TranscriptEmailJob',
                related_resource_id=str(job.id),
            )
        try:
            ApiUsageLog.objects.create(
                provider='smtp',
                model_or_service='Business Consultation Report Worker',
                endpoint='worker/consultation-report',
                status_code=502,
                latency_ms=elapsed_ms,
                is_error=True,
                error_message=err_str,
            )
        except Exception:
            pass
        return False


def dispatch_due_transcript_jobs(batch_size: int = 20, worker_id: str = 'background-worker') -> int:
    recover_stale_report_jobs()
    now = timezone.now()
    due_ids = list(
        TranscriptEmailJob.objects.filter(
            status__in=['queued', 'retry_scheduled'],
        ).exclude(next_attempt_at__gt=now).order_by('created_at')[:batch_size].values_list('id', flat=True)
    )
    processed = 0
    for jid in due_ids:
        process_transcript_email_job(str(jid), worker_id=worker_id)
        processed += 1
    return processed


def cleanup_expired_consultation_reports(batch_size: int = 50) -> int:
    """Enforces separate report retention expiry on PDF files and stored report snapshots (Â§6)."""
    now = timezone.now()
    expired_jobs = list(
        TranscriptEmailJob.objects.filter(
            report_expires_at__lte=now,
        ).exclude(structured_report_json={})[:batch_size]
    )
    purged = 0
    for j in expired_jobs:
        if j.pdf_file:
            try:
                j.pdf_file.close()
            except Exception:
                pass
            try:
                j.pdf_file.delete(save=False)
            except Exception:
                pass
        j.structured_report_json = {}
        j.save(update_fields=['pdf_file', 'structured_report_json', 'updated_at'])
        purged += 1
    return purged


def close_inactive_sessions(idle_minutes: Optional[int] = None) -> int:
    """
    Server-side session expiry sweep for abandoned browsers/kiosks.
    Closes active sessions idle past threshold and queues consultation reports ONLY if valid prior consent exists.
    """
    if idle_minutes is None:
        reset_secs = int(getattr(settings, 'SHOWCASE_INACTIVITY_RESET_SECONDS', 120))
        idle_minutes = max(5, int(os.getenv('SERVER_SESSION_IDLE_TIMEOUT_MINUTES', max(30, reset_secs // 60))))

    cutoff = timezone.now() - timedelta(minutes=idle_minutes)
    stale_sessions = list(
        VisitorSession.objects.filter(is_active=True, updated_at__lt=cutoff).select_related('visitor')[:50]
    )
    closed_count = 0
    for sess in stale_sessions:
        with transaction.atomic():
            locked = VisitorSession.objects.select_for_update().filter(id=sess.id, is_active=True).first()
            if not locked:
                continue
            locked.is_active = False
            locked.is_kiosk_cleared = True
            locked.ended_at = timezone.now()
            locked.closure_reason = 'inactivity_timeout'
            locked.save(update_fields=['is_active', 'is_kiosk_cleared', 'ended_at', 'closure_reason', 'updated_at'])
            closed_count += 1
        enqueue_transcript_report_job(locked, closure_reason='inactivity_timeout')
    return closed_count
