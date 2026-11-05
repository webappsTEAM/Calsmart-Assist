from django.core.management.base import BaseCommand
from apps.staff.models import EmailTemplate, KioskConfig, SystemNotification, ApiLimitConfig

class Command(BaseCommand):
    help = 'Seeds initial Command Center baseline configuration, email templates, and notifications'

    def handle(self, *args, **options):
        # 1. Kiosk Config
        kiosk, created = KioskConfig.objects.get_or_create(
            kiosk_identifier='KIOSK-HALL-1-A',
            defaults={
                'idle_timeout_seconds': 60,
                'session_reset_seconds': 120,
                'auto_cleanup_visitor': True,
                'qr_upload_enabled': True,
                'active_gemini_model': 'gemini-3.5-flash-lite',
                'max_upload_size_mb': 25,
                'image_analysis_enabled': True,
                'multimodal_vision_enabled': True
            }
        )
        self.stdout.write(self.style.SUCCESS(f"Kiosk Config: {kiosk.kiosk_identifier} (created={created})"))

        # 2. Email Templates
        templates = [
            {
                'name': 'Consultation Summary & Implementation Roadmap',
                'category': 'consultation_summary',
                'subject': 'Your CALDIM IntelliSolve AI Advisory Consultation Summary — PSG Alumni Expo 2026',
                'body_html': '<h2>Dear {{visitor_name}},</h2><p>Thank you for consulting CALDIM IntelliSolve AI at PSG Alumni Expo 2026. Here is the operational summary of your session regarding <strong>{{focus_area}}</strong>.</p><p>Explore your 4-phase implementation roadmap and recommended architecture.</p><p>Regards,<br>CALDIM Engineering Team</p>',
                'body_text': 'Dear {{visitor_name}},\n\nThank you for consulting CALDIM IntelliSolve AI at PSG Alumni Expo 2026 regarding {{focus_area}}.\n\nRegards,\nCALDIM Engineering Team',
                'variables': ['visitor_name', 'company_name', 'focus_area', 'industry', 'roadmap_summary']
            },
            {
                'name': 'Executive Solution Proposal Delivery',
                'category': 'proposal_delivery',
                'subject': 'Executive Solution Proposal: Industrial Technology Implementation — {{company_name}}',
                'body_html': '<h2>Executive Proposal for {{company_name}}</h2><p>Dear {{visitor_name}},</p><p>Following your active consultation, our AI system has generated your tailored solution proposal.</p><p><a href="{{proposal_download_url}}">Download Official PDF Proposal</a></p>',
                'body_text': 'Dear {{visitor_name}},\n\nYour executive proposal is ready: {{proposal_download_url}}\n\nCALDIM Engineering',
                'variables': ['visitor_name', 'company_name', 'proposal_id', 'proposal_download_url', 'estimated_benefits']
            },
            {
                'name': 'Industrial Technology Demonstration Confirmation',
                'category': 'demo_confirmation',
                'subject': 'Confirmed: Technology Demonstration Session for {{product_name}}',
                'body_html': '<h2>Technology Demo Confirmed</h2><p>Dear {{visitor_name}}, your demonstration session for <strong>{{product_name}}</strong> has been scheduled with our solutions engineering team.</p>',
                'body_text': 'Dear {{visitor_name}},\n\nDemo confirmed for {{product_name}}.\n\nCALDIM Engineering',
                'variables': ['visitor_name', 'company_name', 'product_name', 'preferred_time', 'specialist_name']
            },
            {
                'name': 'CALDIM Kiosk Security Verification Code',
                'category': 'otp_verification',
                'subject': 'Your CALDIM Kiosk One-Time Access Code: {{otp_code}}',
                'body_html': '<p>Your one-time authentication code for CALDIM IntelliSolve AI is: <strong>{{otp_code}}</strong>. Valid for 5 minutes.</p>',
                'body_text': 'Your CALDIM one-time code is: {{otp_code}}',
                'variables': ['visitor_name', 'otp_code', 'expiry_minutes']
            },
            {
                'name': 'Industrial Advisory Follow-up & Next Steps',
                'category': 'follow_up_advisory',
                'subject': 'Next Steps Following PSG Alumni Expo: Operational Automation Roadmaps',
                'body_html': '<p>Dear {{visitor_name}}, our senior enterprise team would like to review the next steps from your expo consultation regarding {{company_name}}.</p>',
                'body_text': 'Dear {{visitor_name}},\n\nNext steps following PSG Alumni Expo for {{company_name}}.\n\nCALDIM Engineering',
                'variables': ['visitor_name', 'company_name', 'assigned_staff', 'meeting_link']
            }
        ]

        for t in templates:
            tpl, c = EmailTemplate.objects.get_or_create(
                name=t['name'],
                defaults=t
            )
            self.stdout.write(self.style.SUCCESS(f"Template: {tpl.name} (created={c})"))

        # 3. System Notifications
        notifs = [
            {
                'category': 'api_threshold',
                'title': 'API Quota Health Advisory',
                'message': 'Gemini API has consumed 58% of the allocated 100,000 monthly quota. Warning threshold is set at 75%.',
                'is_read': False
            },
            {
                'category': 'high_priority_lead',
                'title': 'High Intent Lead Flagged',
                'message': 'Decision-maker Manikandan rk (tata consultancy service) completed consultation with custom WMS solution requirements.',
                'is_read': False
            },
            {
                'category': 'email_failure',
                'title': 'SMTP Dispatch Notice',
                'message': '6 transactional emails were flagged for retry due to destination mail server rate limits. Auto-retry worker is active.',
                'is_read': True
            }
        ]

        for n in notifs:
            notif, c = SystemNotification.objects.get_or_create(
                title=n['title'],
                defaults=n
            )
            self.stdout.write(self.style.SUCCESS(f"Notification: {notif.title} (created={c})"))

        self.stdout.write(self.style.SUCCESS("All baseline command center configurations successfully seeded."))

