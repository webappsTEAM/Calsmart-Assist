from typing import Dict, Any
from django.db import transaction
from django.utils import timezone
from apps.core.models import ActivityAuditLog
from apps.visitors.models import Visitor, VisitorIdentity, VisitorConsent, VisitorConsentEvent
from apps.consultations.models import BusinessProfile, ExtractedBusinessField


PRIVACY_RETENTION_POLICY = {
    'anonymous_session_ttl_hours': 24,
    'unverified_contact_retention_days': 7,
    'verified_business_lead_retention_days': 365,
    'audit_log_policy': 'retain_non_pii_structural_logs',
    'email_records_policy': 'redact_recipient_email_preserve_delivery_metrics',
    'attachment_policy': 'purge_uploaded_files_and_extracted_text_on_deletion_request',
    'conversation_policy': 'unlink_or_scrub_pii_preserve_anonymized_aggregates',
}


def record_consent_change(
    visitor: Visitor,
    consent_type: str,
    is_granted: bool,
    purpose: str = '',
    policy_version: str = 'v1.0_expo_2026',
    consent_source: str = 'consultation_ui',
    ip_address: str = None,
    notes: str = '',
) -> VisitorConsent:
    """
    Safeguard #3: Updates current effective consent AND appends an immutable VisitorConsentEvent record
    capturing consent purpose, notice version, timestamp, and withdrawal history.
    """
    now = timezone.now()
    default_purposes = {
        'data_storage': 'Session & consultation history storage across PSG Expo 2026',
        'email_summary': 'Delivery of requested consultation summary and technical proposal via email',
        'followup_contact': 'Business consultation follow-up by CALDIM specialists',
        'marketing': 'Optional product updates and industrial technology announcements',
        'privacy_notice': 'DPDP Act notice acknowledgement',
    }
    resolved_purpose = purpose or default_purposes.get(consent_type, consent_type)

    with transaction.atomic():
        from apps.visitors.coordination import lock_visitor_context
        lock_visitor_context(visitor.pk)  # STG-08 shared coordination lock
        consent, created = VisitorConsent.objects.update_or_create(
            visitor=visitor,
            consent_type=consent_type,
            defaults={
                'purpose': resolved_purpose,
                'is_granted': is_granted,
                'policy_version': policy_version,
                'consent_source': consent_source,
                'ip_address': ip_address,
                'withdrawn_at': None if is_granted else now,
            },
        )
        VisitorConsentEvent.objects.create(
            visitor=visitor,
            consent_type=consent_type,
            purpose=resolved_purpose,
            is_granted=is_granted,
            policy_version=policy_version,
            consent_source=consent_source,
            ip_address=ip_address,
            notes=notes,
        )
        ActivityAuditLog.objects.create(
            actor_type='visitor',
            actor_id=str(visitor.id),
            action='consent_granted' if is_granted else 'consent_withdrawn',
            resource_type='VisitorConsent',
            resource_id=str(consent.id),
            details={
                'consent_type': consent_type,
                'purpose': resolved_purpose,
                'policy_version': policy_version,
                'consent_source': consent_source,
            },
            ip_address=ip_address,
        )
    return consent


def anonymize_visitor_data(
    visitor: Visitor,
    reason: str = 'visitor_privacy_request',
    actor_id: str = 'visitor',
) -> Dict[str, Any]:
    """
    Safeguard #5: Safe retention, anonymization and deletion across conversations, attachments,
    email records, extracted fields and audit logs. Preserves non-PII structural audit logs & telemetry.
    """
    now = timezone.now()
    summary = {
        'visitor_id': str(visitor.id),
        'identities_scrubbed': 0,
        'attachments_purged': 0,
        'attachments_failed': 0,
        'emails_redacted': 0,
        'sessions_revoked': 0,
        'fields_scrubbed': 0,
    }

    with transaction.atomic():
        # 1. Scrub direct PII on Visitor record
        visitor.full_name = f"Anonymized Visitor ({str(visitor.id)[:8]})"
        visitor.company_name = ''
        visitor.designation = ''
        visitor.company_size = ''
        visitor.operational_scale = ''
        visitor.notes = '[Redacted per privacy/retention policy]'
        visitor.email_verification_status = 'NOT_PROVIDED'
        visitor.email_verified_at = None
        visitor.is_anonymized = True
        visitor.anonymized_at = now
        visitor.save(update_fields=[
            'full_name', 'company_name', 'designation', 'company_size',
            'operational_scale', 'notes', 'email_verification_status',
            'email_verified_at', 'is_anonymized', 'anonymized_at', 'updated_at',
        ])

        # 2. Scrub VisitorIdentity values & OTP secrets
        for ident in visitor.identities.all():
            ident.identity_value = f"anon-{str(ident.id)[:12]}"
            ident.is_verified = False
            ident.validation_status = 'NOT_PROVIDED'
            ident.otp_code = None
            ident.suggested_email = ''
            ident.is_active = False
            ident.save()
            summary['identities_scrubbed'] += 1

        # 3. Withdraw active consents with audit event
        for consent in visitor.consents.filter(is_granted=True):
            record_consent_change(
                visitor,
                consent.consent_type,
                is_granted=False,
                purpose=consent.purpose,
                policy_version=consent.policy_version,
                consent_source='anonymization_workflow',
                notes=f'Auto-withdrawn during data anonymization ({reason})',
            )

        # 4. Scrub BusinessProfile & personal extracted fields while keeping non-PII domain tags
        BusinessProfile.objects.filter(visitor=visitor).update(
            company_details='[Redacted]',
            primary_workflow='[Redacted]',
        )
        for field in ExtractedBusinessField.objects.filter(visitor=visitor, field_name__in=['company_name', 'contact_email', 'phone_number']):
            field.field_value = '[Redacted]'
            field.evidence_excerpt = '[Redacted]'
            field.save(update_fields=['field_value', 'evidence_excerpt', 'updated_at'])
            summary['fields_scrubbed'] += 1

        # 5. Purge uploaded attachments physically + derived text + artifacts
        from apps.uploads.models import UploadedDocument
        from apps.uploads.lifecycle import delete_document_and_artifacts
        for doc in UploadedDocument.objects.filter(visitor=visitor):
            deleted = delete_document_and_artifacts(doc, actor='privacy_erasure', soft_fail=True)
            doc.original_filename = 'redacted-attachment'
            doc.extracted_text = ''
            doc.text_summary = '[Attachment deleted per privacy request]' if deleted else '[Attachment removal pending]'
            doc.save(update_fields=['original_filename', 'extracted_text', 'text_summary', 'updated_at'])
            summary['attachments_purged' if deleted else 'attachments_failed'] += 1

        # 6. Redact EmailNotification PII & cancel pending transcript jobs
        from apps.notifications.models import EmailNotification, TranscriptEmailJob
        TranscriptEmailJob.objects.filter(
            visitor=visitor,
            status__in=['queued', 'retry_scheduled', 'processing'],
        ).update(status='cancelled', last_error='Cancelled by visitor privacy erasure request')
        for em in EmailNotification.objects.filter(visitor=visitor):
            em.recipient_email = f"redacted+{str(em.id)[:8]}@anonymized.local"
            em.body_text = '[Email content redacted per retention policy]'
            em.body_html = ''
            em.save(update_fields=['recipient_email', 'body_text', 'body_html', 'updated_at'])
            summary['emails_redacted'] += 1

        # 7. Revoke active sessions
        summary['sessions_revoked'] = visitor.sessions.filter(is_active=True).update(
            is_active=False,
            is_kiosk_cleared=True,
            ended_at=now,
        )

        # 8. Scrub queued message text and conversation topic summaries
        from apps.conversations.models import QueuedMessage
        QueuedMessage.objects.filter(visitor=visitor).update(content='[Redacted per privacy policy]', attachments=[])
        visitor.conversations.update(topic_summary='[Redacted per privacy policy]')

        # 9. Preserve non-PII audit log entry
        ActivityAuditLog.objects.create(
            actor_type='system',
            actor_id=actor_id,
            action='visitor_data_anonymized',
            resource_type='Visitor',
            resource_id=str(visitor.id),
            details={'reason': reason, **summary},
        )

    return summary

