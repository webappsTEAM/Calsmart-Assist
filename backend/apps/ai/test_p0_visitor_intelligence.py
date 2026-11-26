from django.test import TestCase, override_settings
from django.core.cache import cache
from rest_framework.test import APIClient
from apps.ai.visitor_intent_service import visitor_intent_classifier, VisitorIntentCategory
from apps.ai.service import ai_orchestrator
from apps.consultations.models import ExtractedBusinessField, IntentClassificationRecord
from apps.consultations.services import BusinessDiscoveryExtractor
from apps.conversations.models import Conversation
from apps.visitors.models import Visitor, VisitorIdentity, VisitorConsent, VisitorConsentEvent
from apps.visitors.privacy import record_consent_change, anonymize_visitor_data
from apps.notifications.models import EmailNotification
from apps.core.models import ActivityAuditLog


class StageP0VisitorIntentClassifierTests(TestCase):
    """Benchmark calibration & classifier separation verification for Stage P0."""

    def test_representative_dataset_separation(self):
        cases = [
            # (message, expected_intent, expected_category, min_conf)
            ("What is ERP?", VisitorIntentCategory.GENERAL_EXPLORATION, 'general_visitor', 0.75),
            ("I want to understand ERP and how manufacturing workflows connect.", VisitorIntentCategory.GENERAL_EXPLORATION, 'general_visitor', 0.70),
            ("What is ERP? I am a final year engineering student working on my college project.", VisitorIntentCategory.STUDENT_LEARNING, 'student_academic', 0.75),
            ("I am a professor looking for industrial case studies for my university curriculum.", VisitorIntentCategory.ACADEMIC_ENQUIRY, 'student_academic', 0.75),
            ("Are there internship openings or fresher careers at CALDIM?", VisitorIntentCategory.CAREER_OR_INTERNSHIP_ENQUIRY, 'student_academic', 0.75),
            ("Just browsing your booth overview.", VisitorIntentCategory.GENERAL_EXPLORATION, 'general_visitor', 0.70),
            ("automation", VisitorIntentCategory.UNCLEAR_INTENT, 'general_visitor', 0.0),
            (
                "We operate a 150-employee textile factory in Tirupur struggling with manual spreadsheets and fabric defects.",
                VisitorIntentCategory.BUSINESS_ENQUIRY,
                'business_prospect',
                0.75,
            ),
            (
                "Can we schedule a live demo of CAL Logistics for our warehouse team?",
                VisitorIntentCategory.DEMO_REQUEST,
                'business_prospect',
                0.75,
            ),
            (
                "Please share pricing and a proposal for our 3 plants on CALTIMS attendance.",
                VisitorIntentCategory.PRICING_OR_PROPOSAL_ENQUIRY,
                'business_prospect',
                0.75,
            ),
            (
                "We are a system integrator looking to partner with CALDIM across Tamil Nadu.",
                VisitorIntentCategory.PARTNERSHIP_ENQUIRY,
                'business_prospect',
                0.75,
            ),
        ]

        for msg, exp_intent, exp_cat, min_conf in cases:
            res = visitor_intent_classifier.classify(msg)
            self.assertEqual(res['visitor_intent'], exp_intent, f"Failed intent for: {msg} -> got {res}")
            self.assertEqual(res['visitor_category_suggestion'], exp_cat, f"Failed category for: {msg} -> got {res}")
            self.assertGreaterEqual(res['confidence_score'], min_conf, f"Low confidence for: {msg}")
            if exp_cat in ('general_visitor', 'student_academic') and exp_intent != VisitorIntentCategory.PRODUCT_EXPLORATION:
                self.assertLess(res['business_relevance_score'], 0.50, f"Unexpectedly high biz relevance for: {msg}")


class StageP0WorkflowIntegrationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self._orig_ai_client = ai_orchestrator.client
        ai_orchestrator.client = None

    def tearDown(self):
        ai_orchestrator.client = self._orig_ai_client
        cache.clear()

    def test_anonymous_session_creation_and_rate_limiting(self):
        with override_settings(ANONYMOUS_SESSION_RATE_LIMIT=2, ANONYMOUS_SESSION_WINDOW_SECONDS=60):
            r1 = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.40')
            self.assertEqual(r1.status_code, 201)
            d1 = r1.json()
            self.assertTrue(d1['success'])
            self.assertEqual(d1['visitor']['visitor_mode'], 'anonymous')
            self.assertEqual(d1['visitor']['email_verification_status'], 'NOT_PROVIDED')

            r2 = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.40')
            self.assertEqual(r2.status_code, 201)

            r3 = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.40')
            self.assertEqual(r3.status_code, 429)

    def test_extraction_history_preserved_on_correction(self):
        res = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.41').json()
        conv = Conversation.objects.get(id=res['conversation_id'])
        visitor = conv.visitor

        f1 = BusinessDiscoveryExtractor.upsert_extracted_field(
            conv, visitor, 'operational_scale', '50 employees', provenance='CONFIRMED', confidence=0.90, evidence_excerpt='We have 50 employees'
        )
        f2 = BusinessDiscoveryExtractor.upsert_extracted_field(
            conv, visitor, 'operational_scale', '180 employees across 2 plants', provenance='CONFIRMED', confidence=0.95, evidence_excerpt='Actually we have 180 employees across 2 plants'
        )
        f1.refresh_from_db()
        self.assertFalse(f1.is_current)
        self.assertEqual(f1.superseded_by_id, f2.id)
        self.assertTrue(f2.is_current)
        self.assertEqual(f2.version, 2)
        self.assertEqual(
            ExtractedBusinessField.objects.filter(conversation=conv, field_name='operational_scale').count(),
            2,
        )

        # Inferred cannot overwrite Confirmed
        f3 = BusinessDiscoveryExtractor.upsert_extracted_field(
            conv, visitor, 'operational_scale', 'approx 100 staff', provenance='INFERRED', confidence=0.60
        )
        self.assertEqual(f3.id, f2.id)

    def test_academic_visitor_not_offered_followup_and_completes_cleanly(self):
        start = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.42').json()
        token = start['session']['session_token']
        conv_id = start['conversation_id']
        conv = Conversation.objects.get(id=conv_id)

        turn = ai_orchestrator.process_turn(conv, "What is ERP? I am a college student working on a semester project.")
        conv.refresh_from_db()
        conv.visitor.refresh_from_db()

        self.assertEqual(conv.visitor.visitor_category, 'student_academic')
        self.assertEqual(conv.follow_up_offer_state, 'not_offered')
        self.assertEqual(turn.get('visitor_intent', {}).get('visitor_intent'), VisitorIntentCategory.STUDENT_LEARNING)
        self.assertTrue(IntentClassificationRecord.objects.filter(conversation=conv, visitor_intent=VisitorIntentCategory.STUDENT_LEARNING).exists())

        comp = self.client.post(
            f'/api/v1/conversations/{conv_id}/complete/',
            {},
            format='json',
            HTTP_X_SESSION_TOKEN=token,
        )
        self.assertEqual(comp.status_code, 200)
        self.assertEqual(comp.json()['completion_state'], 'completed_academic')

    def test_business_progressive_followup_upgrade_consent_and_completion_states(self):
        # 1. Start anonymous session -> turn expresses business pain -> offer unlocked -> upgrade contact preserves same visitor
        start = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.43').json()
        token = start['session']['session_token']
        conv_id = start['conversation_id']
        visitor_id = start['visitor']['id']
        conv = Conversation.objects.get(id=conv_id)

        ai_orchestrator.process_turn(
            conv,
            "We operate a manufacturing plant with 200 workers at Kovai Precision Ltd and struggle with Excel attendance and downtime tracking."
        )
        conv.refresh_from_db()
        conv.visitor.refresh_from_db()
        self.assertEqual(conv.visitor.visitor_category, 'business_prospect')
        self.assertEqual(conv.follow_up_offer_state, 'offered')

        # Upgrade contact without duplicating Visitor
        upg = self.client.post(
            '/api/v1/visitors/upgrade-contact/',
            {
                'full_name': 'Suresh Kumar',
                'company_name': 'Kovai Precision Ltd',
                'industry': 'Manufacturing',
                'designation': 'Plant Head',
                'email': 'suresh@kovaiprecision.com',
                'conversation_id': conv_id,
                'consent_followup': True,
                'consent_email': True,
                'consent_marketing': False,
                'policy_version': 'v1.0_expo_2026',
            },
            format='json',
            HTTP_X_SESSION_TOKEN=token,
        )
        self.assertEqual(upg.status_code, 200)
        self.assertEqual(upg.json()['visitor']['id'], visitor_id)
        # Ownership stays PENDING_VERIFICATION until P1 OTP verification!
        self.assertEqual(upg.json()['email_verification_status'], 'PENDING_VERIFICATION')

        # Verify consent purpose, version & history logged
        visitor = Visitor.objects.get(id=visitor_id)
        followup_consent = VisitorConsent.objects.get(visitor=visitor, consent_type='followup_contact')
        self.assertTrue(followup_consent.is_granted)
        self.assertEqual(followup_consent.policy_version, 'v1.0_expo_2026')
        self.assertTrue(VisitorConsentEvent.objects.filter(visitor=visitor, consent_type='followup_contact', is_granted=True).exists())

        # Withdrawal adds history event & sets withdrawn_at
        record_consent_change(visitor, 'marketing', False, consent_source='visitor_preference', notes='Opted out')
        mkt_events = VisitorConsentEvent.objects.filter(visitor=visitor, consent_type='marketing')
        self.assertEqual(mkt_events.count(), 2)

        comp = self.client.post(f'/api/v1/conversations/{conv_id}/complete/', {}, format='json', HTTP_X_SESSION_TOKEN=token)
        self.assertEqual(comp.status_code, 200)
        self.assertEqual(comp.json()['completion_state'], 'completed_business_verified')

        # 2. Decline branch -> completed_business_no_followup
        start2 = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.44').json()
        t2 = start2['session']['session_token']
        c2 = start2['conversation_id']
        dec = self.client.post(
            f'/api/v1/conversations/{c2}/followup-decision/',
            {'decision': 'decline'},
            format='json',
            HTTP_X_SESSION_TOKEN=t2,
        )
        self.assertEqual(dec.status_code, 200)
        comp2 = self.client.post(f'/api/v1/conversations/{c2}/complete/', {}, format='json', HTTP_X_SESSION_TOKEN=t2)
        self.assertEqual(comp2.json()['completion_state'], 'completed_business_no_followup')

        # 3. General anonymous completion -> completed_anonymous + cross-visitor state isolation check
        start3 = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.45').json()
        cross_state = self.client.get(
            f"/api/v1/consultations/{c2}/state/",
            HTTP_X_SESSION_TOKEN=start3['session']['session_token'],
        )
        self.assertEqual(cross_state.status_code, 403)
        comp3 = self.client.post(
            f"/api/v1/conversations/{start3['conversation_id']}/complete/",
            {},
            format='json',
            HTTP_X_SESSION_TOKEN=start3['session']['session_token'],
        )
        self.assertEqual(comp3.json()['completion_state'], 'completed_anonymous')

    def test_safe_anonymization_and_retention_preserves_audit_logs(self):
        start = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.46').json()
        token = start['session']['session_token']
        conv_id = start['conversation_id']
        self.client.post(
            '/api/v1/visitors/upgrade-contact/',
            {
                'full_name': 'Meera Nair',
                'company_name': 'Nair Engineering',
                'email': 'meera@nairengg.com',
                'conversation_id': conv_id,
                'consent_followup': True,
            },
            format='json',
            HTTP_X_SESSION_TOKEN=token,
        )
        visitor = Visitor.objects.get(id=start['visitor']['id'])
        EmailNotification.objects.create(
            visitor=visitor,
            email_type='consultation_summary',
            recipient_email='meera@nairengg.com',
            subject='Test Summary',
            body_text='Summary body for Meera',
            idempotency_key='test-anon-idem-1',
            status='sent',
            email_delivery_status='accepted_by_provider',
        )

        summary = anonymize_visitor_data(visitor, reason='test_dpdp_erasure')
        visitor.refresh_from_db()
        self.assertTrue(visitor.is_anonymized)
        self.assertEqual(visitor.email_verification_status, 'NOT_PROVIDED')
        self.assertEqual(summary['emails_redacted'], 1)
        self.assertEqual(summary['identities_scrubbed'], 1)
        self.assertFalse(VisitorIdentity.objects.filter(identity_value='meera@nairengg.com').exists())
        em = EmailNotification.objects.get(idempotency_key='test-anon-idem-1')
        self.assertTrue(em.recipient_email.endswith('@anonymized.local'))
        self.assertEqual(em.email_delivery_status, 'accepted_by_provider')
        self.assertTrue(ActivityAuditLog.objects.filter(resource_id=str(visitor.id), action='visitor_data_anonymized').exists())

    def test_psg_college_student_detection_and_no_lead_capture(self):
        """Ensures students at PSG College conference are never prompted for business lead info."""
        psg_student_queries = [
            "I am a student at PSG Tech attending the business conference.",
            "Can you explain how supply chain optimization works? I'm studying at PSG College for a class project.",
            "What is WMS? I am a final year engineering student exploring this for my studies.",
        ]
        for query in psg_student_queries:
            res = visitor_intent_classifier.classify(query)
            self.assertEqual(res['visitor_category_suggestion'], 'student_academic')
            self.assertIn(res['visitor_intent'], [VisitorIntentCategory.STUDENT_LEARNING, VisitorIntentCategory.ACADEMIC_ENQUIRY])
            self.assertLess(res['business_relevance_score'], 0.50)

    def test_in_chat_business_lead_extraction_and_followup_acceptance(self):
        """Tests that when a business user shares their contact details directly in chat, they are extracted and saved."""
        start = self.client.post('/api/v1/sessions/anonymous/', {}, format='json', REMOTE_ADDR='10.20.30.99').json()
        conv_id = start['conversation_id']
        conv = Conversation.objects.get(id=conv_id)

        # 1. Business enquiry expresses requirement -> offer unlocked
        ai_orchestrator.process_turn(
            conv,
            "We run Apex Logistics with 120 trucks and need a software solution for dispatch tracking and automated POD reconciliation."
        )
        conv.refresh_from_db()
        self.assertEqual(conv.follow_up_offer_state, 'offered')

        # 2. User shares contact details directly in chat message
        ai_orchestrator.process_turn(
            conv,
            "My name is Rajesh Sharma from Apex Logistics. Please email me the proposal at rajesh@apexlogistics.in or call 9840123456."
        )
        conv.refresh_from_db()
        conv.visitor.refresh_from_db()

        # Follow-up state should be accepted automatically
        self.assertEqual(conv.follow_up_offer_state, 'accepted')
        self.assertEqual(conv.visitor.visitor_category, 'business_prospect')

        # Identities should be created
        self.assertTrue(VisitorIdentity.objects.filter(visitor=conv.visitor, identity_type='email', identity_value='rajesh@apexlogistics.in').exists())
        self.assertTrue(VisitorIdentity.objects.filter(visitor=conv.visitor, identity_type='mobile', identity_value='9840123456').exists())

        # Extracted fields should be recorded
        self.assertTrue(ExtractedBusinessField.objects.filter(conversation=conv, field_name='contact_email', is_current=True).exists())
        self.assertTrue(ExtractedBusinessField.objects.filter(conversation=conv, field_name='contact_mobile', is_current=True).exists())


