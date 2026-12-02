import uuid
from django.test import TestCase
from rest_framework.test import APIClient
from django.utils import timezone
from datetime import timedelta
from apps.staff.models import ApiUsageLog, ApiLimitConfig
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.visitors.models import Visitor, VisitorIdentity
from apps.sessions_app.models import VisitorSession
from apps.notifications.models import EmailNotification
from apps.staff.analytics_service import CommandCenterAnalyticsService


class CommandCenterAnalyticsTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from apps.staff.models import StaffAssignment, StaffSession
        import hashlib, secrets

        self.client = APIClient()
        self.staff_user = User.objects.create_user(username='analytics_admin', password='AnalyticsPassword123!')
        assignment = StaffAssignment.objects.create(user=self.staff_user, role='admin', is_active=True)
        raw_token = secrets.token_urlsafe(32)
        StaffSession.objects.create(
            staff_assignment=assignment,
            token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(hours=8),
            is_active=True,
        )
        self.client.credentials(HTTP_X_STAFF_TOKEN=raw_token)
        # Setup Expo Event & Days
        today = timezone.now().date()
        self.event = ExpoEvent.objects.create(
            name="PSG Alumni Expo 2026",
            slug="psg-alumni-expo-2026-test",
            start_date=today,
            end_date=today + timedelta(days=4),
            is_active=True
        )
        self.day1 = ExpoEventDay.objects.create(event=self.event, day_number=1, date=today, is_current=False)
        self.day2 = ExpoEventDay.objects.create(event=self.event, day_number=2, date=today + timedelta(days=1), is_current=False)
        self.day3 = ExpoEventDay.objects.create(event=self.event, day_number=3, date=today + timedelta(days=2), is_current=False)
        self.day4 = ExpoEventDay.objects.create(event=self.event, day_number=4, date=today + timedelta(days=3), is_current=False)
        self.day5 = ExpoEventDay.objects.create(event=self.event, day_number=5, date=today + timedelta(days=4), is_current=False)

        # Create 3 Visitors
        self.v1 = Visitor.objects.create(
            full_name="Alice Smith",
            company_name="Acme Corp",
            industry="Manufacturing"
        )
        VisitorIdentity.objects.create(visitor=self.v1, identity_type='mobile', identity_value='+919876543210', is_verified=True)
        VisitorIdentity.objects.create(visitor=self.v1, identity_type='email', identity_value='alice@example.com', is_verified=True)

        self.v2 = Visitor.objects.create(
            full_name="Bob Jones",
            company_name="Beta Logistics",
            industry="Logistics"
        )
        VisitorIdentity.objects.create(visitor=self.v2, identity_type='mobile', identity_value='+919876543211', is_verified=True)
        VisitorIdentity.objects.create(visitor=self.v2, identity_type='email', identity_value='bob@example.com', is_verified=True)

        self.v3 = Visitor.objects.create(
            full_name="Carol White",
            company_name="Gamma Tech",
            industry="Manufacturing"
        )
        VisitorIdentity.objects.create(visitor=self.v3, identity_type='mobile', identity_value='+919876543212', is_verified=True)
        VisitorIdentity.objects.create(visitor=self.v3, identity_type='email', identity_value='carol@example.com', is_verified=True)

        # Day 1: Alice and Bob visit
        self.s1 = VisitorSession.objects.create(
            visitor=self.v1,
            expo_event=self.event,
            expo_day=self.day1,
            session_token=uuid.uuid4(),
            is_active=False
        )
        self.s2 = VisitorSession.objects.create(
            visitor=self.v2,
            expo_event=self.event,
            expo_day=self.day1,
            session_token=uuid.uuid4(),
            is_active=False
        )

        # Day 2: Alice returns, and Carol visits for the first time
        self.s3 = VisitorSession.objects.create(
            visitor=self.v1,
            expo_event=self.event,
            expo_day=self.day2,
            session_token=uuid.uuid4(),
            is_active=False
        )
        self.s4 = VisitorSession.objects.create(
            visitor=self.v3,
            expo_event=self.event,
            expo_day=self.day2,
            session_token=uuid.uuid4(),
            is_active=False
        )

        # Emails
        EmailNotification.objects.create(
            visitor=self.v1,
            recipient_email="alice@example.com",
            subject="Consultation Summary - Alice",
            status="sent",
            idempotency_key="idem_1",
            sent_at=timezone.now()
        )
        EmailNotification.objects.create(
            visitor=self.v2,
            recipient_email="bob@example.com",
            subject="Proposal - Bob",
            status="failed",
            idempotency_key="idem_2"
        )

        # API Usage Logs
        ApiUsageLog.objects.create(
            provider="gemini",
            endpoint="/api/v1/ai/chat/",
            status_code=200,
            latency_ms=250.0,
            prompt_tokens=100,
            completion_tokens=50,
            expo_day_number=1
        )
        ApiUsageLog.objects.create(
            provider="smtp",
            endpoint="smtp.zoho.com",
            status_code=200,
            latency_ms=300.0,
            expo_day_number=1
        )

        self.service = CommandCenterAnalyticsService()

    def test_day_1_metrics_accuracy(self):
        """Test Day 1 metrics: Alice & Bob are both new, 0 returning, 2 unique."""
        data = self.service.get_overview_data("1")
        kpis = data["kpis"]

        self.assertEqual(kpis["unique_users"]["value"], 2)
        self.assertEqual(kpis["new_users"]["value"], 2)
        self.assertEqual(kpis["returning_users"]["value"], 0)
        self.assertEqual(kpis["total_sessions"]["value"], 2)

        # Donut composition
        comp = data["user_composition"]
        self.assertEqual(comp["unique_users"], 2)
        self.assertEqual(comp["new_users"], 2)
        self.assertEqual(comp["returning_users"], 0)
        self.assertEqual(comp["new_users_pct"], 100)
        self.assertEqual(comp["returning_users_pct"], 0)

    def test_day_2_metrics_and_returning_users(self):
        """Test Day 2 metrics: Alice returns (returning), Carol is new. Total unique = 2."""
        data = self.service.get_overview_data("2")
        kpis = data["kpis"]

        self.assertEqual(kpis["unique_users"]["value"], 2)
        self.assertEqual(kpis["new_users"]["value"], 1)       # Carol
        self.assertEqual(kpis["returning_users"]["value"], 1) # Alice
        self.assertEqual(kpis["total_sessions"]["value"], 2)

        comp = data["user_composition"]
        self.assertEqual(comp["unique_users"], 2)
        self.assertEqual(comp["new_users"], 1)
        self.assertEqual(comp["returning_users"], 1)
        self.assertEqual(comp["new_users_pct"], 50)
        self.assertEqual(comp["returning_users_pct"], 50)

    def test_all_days_cumulative_metrics(self):
        """Test cumulative 'all' scope: 3 unique visitors total, 4 sessions."""
        data = self.service.get_overview_data("all")
        kpis = data["kpis"]

        self.assertEqual(kpis["unique_users"]["value"], 3)
        self.assertEqual(kpis["total_users"]["value"], 3)
        self.assertEqual(kpis["total_sessions"]["value"], 4)

        # Alice visited in 2 sessions, Bob & Carol in 1 session each
        # Single-session visitors = 2 (Bob, Carol), Multi-session/repeat = 1 (Alice)
        comp = data["user_composition"]
        self.assertEqual(comp["unique_users"], 3)
        self.assertEqual(comp["new_users"], 2)
        self.assertEqual(comp["returning_users"], 1)

    def test_empty_day_metrics(self):
        """Test Day 4 with 0 visitors returns safe 0s without DivisionByZero error."""
        data = self.service.get_overview_data("4")
        kpis = data["kpis"]

        self.assertEqual(kpis["unique_users"]["value"], 0)
        self.assertEqual(kpis["new_users"]["value"], 0)
        self.assertEqual(kpis["returning_users"]["value"], 0)
        self.assertEqual(kpis["total_sessions"]["value"], 0)

        comp = data["user_composition"]
        self.assertEqual(comp["unique_users"], 0)
        self.assertEqual(comp["new_users_pct"], 0)
        self.assertEqual(comp["returning_users_pct"], 0)
        self.assertEqual(data["industry_distribution"], [])

    def test_email_communication_and_api_provider_details(self):
        """Test email communication statistics and API limit details."""
        data = self.service.get_overview_data("all")
        email_stat = data["email_communication"]

        self.assertEqual(email_stat["total_sent"], 2) # 2 dispatched in total
        self.assertEqual(email_stat["delivered"], 1)  # 1 delivered
        self.assertEqual(email_stat["failed"], 1)     # 1 failed
        self.assertEqual(email_stat["delivered_pct"], 50.0)
        self.assertEqual(email_stat["failed_pct"], 50.0)

        # Provider details
        providers = self.service.get_provider_details()
        self.assertIn("gemini", providers)
        self.assertIn("smtp", providers)
        self.assertIn("otp", providers)
        self.assertEqual(providers["gemini"]["used_requests"], 1)
        self.assertEqual(providers["gemini"]["avg_latency_ms"], 250)
        self.assertEqual(providers["gemini"]["total_tokens"], 150)

    def test_dashboard_metrics_view_endpoint(self):
        """Test GET /api/v1/dashboard/metrics/ HTTP endpoint."""
        # Query day 1
        resp = self.client.get("/api/v1/dashboard/metrics/?day=1")
        self.assertEqual(resp.status_code, 200)
        json_data = resp.json()
        self.assertEqual(json_data["kpis"]["unique_users"]["value"], 2)
        self.assertEqual(json_data["user_composition"]["new_users_pct"], 100)

        # Query all days
        resp_all = self.client.get("/api/v1/dashboard/metrics/?day=all")
        self.assertEqual(resp_all.status_code, 200)
        json_all = resp_all.json()
        self.assertEqual(json_all["kpis"]["unique_users"]["value"], 3)

    def test_dashboard_api_limits_view_endpoint(self):
        """Test GET and POST /api/v1/dashboard/api-limits/ HTTP endpoint."""
        resp = self.client.get("/api/v1/dashboard/api-limits/")
        self.assertEqual(resp.status_code, 200)
        limits_data = resp.json()
        self.assertIn("gemini", limits_data)
        self.assertIn("smtp", limits_data)

        # Update quota limit
        post_resp = self.client.post(
            "/api/v1/dashboard/api-limits/",
            {"provider": "gemini", "total_quota": 75000, "warning_threshold_pct": 80},
            content_type="application/json"
        )
        self.assertEqual(post_resp.status_code, 200)
        updated_data = post_resp.json()
        self.assertEqual(updated_data["total_quota"], 75000)

    def test_dashboard_api_limits_validation(self):
        """Test server-side validation on API Limits."""
        # 1. Invalid provider
        resp1 = self.client.post(
            "/api/v1/dashboard/api-limits/",
            {"provider": "invalid_service", "total_quota": 50000},
            content_type="application/json"
        )
        self.assertEqual(resp1.status_code, 400)

        # 2. Negative quota
        resp2 = self.client.post(
            "/api/v1/dashboard/api-limits/",
            {"provider": "gemini", "total_quota": -100},
            content_type="application/json"
        )
        self.assertEqual(resp2.status_code, 400)

        # 3. Invalid warning threshold
        resp3 = self.client.post(
            "/api/v1/dashboard/api-limits/",
            {"provider": "gemini", "warning_threshold_pct": 105},
            content_type="application/json"
        )
        self.assertEqual(resp3.status_code, 400)

        # 4. Critical threshold lower than warning threshold
        resp4 = self.client.post(
            "/api/v1/dashboard/api-limits/",
            {"provider": "gemini", "warning_threshold_pct": 85, "critical_threshold_pct": 70},
            content_type="application/json"
        )
        self.assertEqual(resp4.status_code, 400)

    def test_visitor_status_toggle_and_api_consumption(self):
        """Test toggling visitor is_active and inspecting visitor API consumption."""
        resp = self.client.get(f"/api/v1/dashboard/visitors/{self.v1.id}/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["is_active"])
        self.assertIn("api_consumption", data)

        # Disable visitor account
        patch_resp = self.client.patch(
            f"/api/v1/dashboard/visitors/{self.v1.id}/",
            {"is_active": False},
            content_type="application/json"
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.v1.refresh_from_db()
        self.assertFalse(self.v1.is_active)

    def test_all_nine_reports_preview_and_export(self):
        """Test that all 9 report types generate valid previews and exports."""
        report_types = [
            'visitors',
            'user_engagement',
            'industry_distribution',
            'conversations',
            'api',
            'api_cost',
            'emails',
            'leads',
            'expo_performance'
        ]

        for r_type in report_types:
            # Preview
            p_resp = self.client.get(f"/api/v1/dashboard/reports/preview/?type={r_type}")
            self.assertEqual(p_resp.status_code, 200, f"Preview failed for {r_type}")
            p_data = p_resp.json()
            self.assertIn("columns", p_data)
            self.assertIn("rows", p_data)
            self.assertIn("summary", p_data)

            # CSV Export
            csv_resp = self.client.get(f"/api/v1/dashboard/export/?type={r_type}&format=csv")
            self.assertEqual(csv_resp.status_code, 200, f"CSV export failed for {r_type}")
            self.assertIn('text/csv', csv_resp['Content-Type'])

            # JSON Export
            json_resp = self.client.get(f"/api/v1/dashboard/export/?type={r_type}&format=json")
            self.assertEqual(json_resp.status_code, 200, f"JSON export failed for {r_type}")
            j_data = json_resp.json()
            self.assertEqual(j_data["report_type"], r_type)
            self.assertIn("records", j_data)
