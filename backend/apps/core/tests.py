from django.test import TestCase, Client
from apps.products.models import Product
from apps.visitors.models import Visitor, VisitorIdentity
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.conversations.models import Conversation

class CaldimPlatformIntegrationTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.event = ExpoEvent.objects.create(name='PSG Alumni Expo 2026', slug='psg-alumni-expo-2026', is_active=True)
        self.day1 = ExpoEventDay.objects.create(event=self.event, day_number=1, is_current=True)
        self.product = Product.objects.create(
            name='CAL Logistics (WMS + TMS)',
            slug='cal-logistics',
            description='Warehouse and transportation platform with 3D digital twin',
            status='approved',
            industries=['Manufacturing', 'Logistics']
        )

    def test_health_check(self):
        response = self.client.get('/api/v1/health/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'healthy')

    def test_product_catalogue(self):
        response = self.client.get('/api/v1/products/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(len(response.json()) >= 1)

    def test_visitor_registration_and_consultation_flow(self):
        reg_payload = {
            'full_name': 'Subramanian R',
            'company_name': 'Coimbatore Tech Fabricators',
            'industry': 'Manufacturing',
            'designation': 'General Manager',
            'mobile': '+91 98421 99999',
            'email': 'subbu@techfab.in',
            'consent_storage': True,
            'consent_email': True
        }
        reg_resp = self.client.post('/api/v1/visitors/register/', data=reg_payload, content_type='application/json')
        self.assertEqual(reg_resp.status_code, 201)
        reg_data = reg_resp.json()
        self.assertTrue(reg_data['success'])
        self.assertIn('session_token', reg_data['session'])
        conv_id = reg_data['conversation_id']

        # Send consultation message
        msg_payload = {'message': 'We are losing hours tracking warehouse pallet locations and inbound QC.'}
        msg_resp = self.client.post(f'/api/v1/conversations/{conv_id}/messages/', data=msg_payload, content_type='application/json')
        self.assertIn(msg_resp.status_code, [201, 202])
        msg_data = msg_resp.json()
        if msg_resp.status_code == 201:
            self.assertIn('content', msg_data)
            self.assertEqual(msg_data['role'], 'assistant')
        else:
            self.assertIn('queued_id', msg_data)

        # Generate proposal
        prop_resp = self.client.post(f'/api/v1/proposals/{conv_id}/generate/')
        self.assertEqual(prop_resp.status_code, 201)
        prop_data = prop_resp.json()
        self.assertIn('access_token', prop_data)

        # Returning visitor continuity check
        ret_payload = {'identifier': '9842199999', 'otp': '123456'}
        ret_resp = self.client.post('/api/v1/sessions/restore/', data=ret_payload, content_type='application/json')
        self.assertEqual(ret_resp.status_code, 200)
        ret_data = ret_resp.json()
        self.assertTrue(ret_data['success'])
        self.assertIn('Welcome back', ret_data['greeting'])

    def test_dashboard_metrics(self):
        response = self.client.get('/api/v1/dashboard/metrics/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('total_unique_visitors', data)
        self.assertIn('industry_distribution', data)

