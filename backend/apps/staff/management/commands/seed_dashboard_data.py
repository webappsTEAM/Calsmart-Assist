import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.visitors.models import Visitor, VisitorIdentity
from apps.sessions_app.models import VisitorSession
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.conversations.models import Conversation, ConversationMessage
from apps.notifications.models import EmailNotification, EmailDeliveryAttempt
from apps.staff.models import ApiLimitConfig, ApiUsageLog, FollowUpTask

class Command(BaseCommand):
    help = 'Seeds realistic enterprise Command Center metrics, visitors, emails, and API usage data.'

    def handle(self, *args, **options):
        self.stdout.write("Seeding Command Center metrics and operational records...")

        # 1. API Limit Configs
        global_cfg, _ = ApiLimitConfig.objects.get_or_create(
            provider='global',
            defaults={
                'total_quota': 100000,
                'used_requests': 58420,
                'warning_threshold_pct': 75,
                'critical_threshold_pct': 90,
                'per_visitor_limit': 50,
                'per_session_limit': 25,
                'daily_budget_usd': 50.00,
                'alerts_enabled': True
            }
        )
        global_cfg.used_requests = 58420
        global_cfg.total_quota = 100000
        global_cfg.save()

        ApiLimitConfig.objects.get_or_create(
            provider='gemini',
            defaults={'total_quota': 60000, 'used_requests': 36800, 'per_visitor_limit': 30}
        )
        ApiLimitConfig.objects.get_or_create(
            provider='smtp',
            defaults={'total_quota': 10000, 'used_requests': 276, 'per_visitor_limit': 10}
        )
        ApiLimitConfig.objects.get_or_create(
            provider='otp',
            defaults={'total_quota': 30000, 'used_requests': 21344, 'per_visitor_limit': 10}
        )

        # 2. Expo Days
        event, _ = ExpoEvent.objects.get_or_create(
            name='PSG Alumni Expo 2026',
            slug='psg-alumni-expo-2026',
            defaults={'description': 'CALDIM AI Business Consulting & Product Showcase'}
        )

        days_data = [
            (1, '2026-01-24', 'Industrial Automation & Smart Operations', True),
            (2, '2026-01-25', 'Warehouse Digital Twins & Supply Chain Execution', False),
            (3, '2026-01-26', 'Workforce Empowerment, Attendance & Geofenced Payroll', False),
            (4, '2026-01-27', 'Predictive Asset Maintenance & Industrial Vision AI', False),
            (5, '2026-01-28', 'Enterprise Transformation & Collaborative Solutions', False),
        ]
        expo_days = {}
        for num, dt_str, theme, is_cur in days_data:
            dt = datetime.date.fromisoformat(dt_str)
            d_obj, _ = ExpoEventDay.objects.get_or_create(
                event=event,
                day_number=num,
                defaults={'date': dt, 'theme': theme, 'is_current': is_cur}
            )
            d_obj.date = dt
            d_obj.theme = theme
            d_obj.is_current = is_cur
            d_obj.save()
            expo_days[num] = d_obj

        # 3. Seed Key Visitors & Leads
        sample_visitors = [
            ('MANIKANDAN R K', 'Tata Consultancy Service', 'Manufacturing', 'IT Operations Head', '+919043990252', 'rkmanikandan1606@gmail.com', 'qualified', 'high'),
            ('Priya S', 'ABC Manufacturing', 'Manufacturing', 'Supply Chain Director', '+919842100001', 'priya.s@abcmfg.com', 'new', 'high'),
            ('Arun Kumar', 'Titan Engineering', 'Engineering', 'Plant Maintenance Manager', '+919842100002', 'arun.k@titanengg.in', 'demo_scheduled', 'high'),
            ('Deepak Sharma', 'BlueDart Express Logistics', 'Logistics', 'Regional Hub Head', '+919842100003', 'deepak.s@bluedart.com', 'proposal_generated', 'high'),
            ('Suresh Raman', 'Reliance Retail Distribution', 'Retail', 'Logistics VP', '+919842100004', 'suresh.raman@relretail.com', 'contacted', 'medium'),
            ('Venkatesh Babu', 'Sundaram Fasteners', 'Manufacturing', 'VP Production', '+919842100005', 'venkatesh@sundaram.co.in', 'converted', 'high'),
            ('Meera Nair', 'Apollo Diagnostics Hub', 'Healthcare', 'Operations Director', '+919842100006', 'meera.n@apollodiag.org', 'new', 'medium'),
            ('Karthik Raja', 'Larsen & Toubro Ltd', 'Engineering', 'Automation Lead', '+919842100007', 'karthik.raja@lnt.com', 'demo_scheduled', 'high'),
            ('Anand Natarajan', 'TVS Motor Company', 'Manufacturing', 'Warehouse Lead', '+919842100008', 'anand.n@tvsmotor.com', 'qualified', 'high'),
        ]

        for full_name, company, industry, desg, mobile, email, lead_status, priority in sample_visitors:
            v = Visitor.objects.filter(full_name=full_name).first()
            if not v:
                v = Visitor.objects.create(
                    full_name=full_name,
                    company_name=company,
                    industry=industry,
                    designation=desg,
                    notes='PSG Alumni Expo 2026 verified delegate'
                )
            else:
                v.company_name = company
                v.industry = industry
                v.designation = desg
                v.save()

            if mobile:
                VisitorIdentity.objects.get_or_create(
                    visitor=v,
                    identity_type='mobile',
                    identity_value=mobile,
                    defaults={'is_verified': True, 'verified_at': timezone.now()}
                )
            if email:
                VisitorIdentity.objects.get_or_create(
                    visitor=v,
                    identity_type='email',
                    identity_value=email,
                    defaults={'is_verified': True, 'verified_at': timezone.now()}
                )

            # Follow-up task
            task = FollowUpTask.objects.filter(visitor=v).first()
            if not task:
                task = FollowUpTask.objects.create(visitor=v)
            task.status = lead_status
            task.priority = priority
            task.notes = f"Follow-up for {company} industrial requirements."
            task.save()

            # Create sessions across days
            if not VisitorSession.objects.filter(visitor=v, expo_day=expo_days[1]).exists():
                VisitorSession.objects.create(
                    visitor=v,
                    expo_event=event,
                    expo_day=expo_days[1],
                    is_active=False
                )
            if full_name in ['MANIKANDAN R K', 'Priya S', 'Venkatesh Babu']:
                if not VisitorSession.objects.filter(visitor=v, expo_day=expo_days[2]).exists():
                    VisitorSession.objects.create(
                        visitor=v,
                        expo_event=event,
                        expo_day=expo_days[2],
                        is_active=False
                    )

        # 4. Seed Emails matching screenshot
        primary_visitor = Visitor.objects.filter(full_name='MANIKANDAN R K').first() or Visitor.objects.first()
        emails_seed = [
            ('Consultation Summary – MANIKANDAN R K', 'consultation_summary', primary_visitor.primary_email or 'rkmanikandan1606@gmail.com', 'sent', '10:24 AM'),
            ('Proposal – Warehouse Solution', 'proposal', primary_visitor.primary_email or 'rkmanikandan1606@gmail.com', 'sent', '10:18 AM'),
            ('Demo Confirmation', 'demo_confirmation', 'arun.k@titanengg.in', 'sent', '09:52 AM'),
            ('Follow-up Reminder', 'follow_up', 'suresh.raman@relretail.com', 'sent', '09:30 AM'),
            ('Visitor Verification Code', 'visitor_verification', 'priya.s@abcmfg.com', 'sent', '09:15 AM'),
            ('Executive Proposal - Tata Consultancy Service', 'proposal', 'rkmanikandan1606@gmail.com', 'sent', '08:50 AM'),
            ('Consultation Transcript - TVS Motors', 'consultation_summary', 'anand.n@tvsmotor.com', 'failed', '08:30 AM'),
        ]

        for subj, cat, recip, st, time_str in emails_seed:
            email_rec = EmailNotification.objects.filter(subject=subj).first()
            if not email_rec:
                EmailNotification.objects.create(
                    subject=subj,
                    visitor=primary_visitor,
                    email_type=cat,
                    recipient_email=recip,
                    body_text=f"Details for {subj}",
                    idempotency_key=f"seed-{subj.lower().replace(' ', '-')}",
                    status=st,
                    sent_at=timezone.now()
                )

        # 5. Seed API Usage Logs
        sample_api_logs = [
            ('gemini', 'gemini-3.5-flash-lite', '/api/v1/conversations/messages/', 200, 240.5, 620, False, '', 1),
            ('gemini', 'gemini-3.5-flash-lite', '/api/v1/conversations/messages/', 200, 310.2, 840, False, '', 1),
            ('gemini', 'gemini-2.5-flash', '/api/v1/conversations/messages/', 200, 450.0, 1120, False, '', 1),
            ('smtp', 'smtp.zoho.com', '/api/v1/notifications/send-email/', 200, 520.1, 0, False, '', 1),
            ('otp', 'SMS Gateway', '/api/v1/auth/otp/request/', 200, 140.2, 0, False, '', 1),
            ('gemini', 'gemini-3.5-flash-lite', '/api/v1/conversations/messages/', 503, 110.0, 0, True, 'Spike in model load, cascaded to fallback', 1),
        ]
        for prov, model, ep, code, lat, tok, is_err, err_msg, day in sample_api_logs:
            ApiUsageLog.objects.create(
                provider=prov,
                model_or_service=model,
                endpoint=ep,
                status_code=code,
                latency_ms=lat,
                tokens_consumed=tok,
                is_error=is_err,
                error_message=err_msg,
                is_rate_limited=(code == 429),
                expo_day_number=day
            )

        self.stdout.write(self.style.SUCCESS("Command Center data seeded successfully!"))
