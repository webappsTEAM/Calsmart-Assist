"""Mandatory acceptance scenarios A-I for consultation quality and customer experience."""
from apps.ai.test_solution_consultation import SolutionFixture
from apps.ai.solution_recommendation import speech, SolutionPlan
from apps.ai.business_requirements import understand_message


class AcceptanceScenariosAtoI(SolutionFixture):
    def _assert_no_jargon_or_internal(self, text: str):
        for bad in (
            'cron job',
            'database synchronization',
            'api orchestration',
            'Where CALDIM can help',
            'I have not seen anything saying they connect with each other',
            'Candidate for evaluation',
            'not yet been reviewed',
        ):
            self.assertNotIn(bad.lower(), text.lower(), f'Unexpected phrasing: {bad}')

    def test_fruit_shop_stock_expiry_alerts_employees(self):
        reply = self.ask(
            'Hi, I have a fruit shop and need inventory, expiry alerts, '
            'automatic restock emails, and employee management.'
        )
        self._assert_no_jargon_or_internal(reply.content)
        self.assertRegex(reply.content, r'(?i)^(?:hi|hello)')
        self.assertIn('your fruit shop', reply.content.lower())
        self.assertIn('| Fresh Apples |', reply.content)
        self.assertIn('Low Stock Alert — Fresh Apples', reply.content)
        cards = self.cards(reply)
        self.assertIn('StockFlow', cards)
        self.assertIn('PeopleDesk', cards)
        self.assertTrue(cards['StockFlow'].get('features'))
        self.assertTrue(cards['PeopleDesk'].get('features'))
        spoken = reply.metadata.get('speech_text') or ''
        self.assertIn('StockFlow', spoken)
        self.assertIn('PeopleDesk', spoken)
        self.assertNotIn('|', spoken)

    def test_a_bakery_owner_stock_expiry_alerts_employees(self):
        reply = self.ask(
            'Hi, I run a bakery and need to manage raw ingredients, expiry tracking, '
            'automatic low-stock emails, and employee shifts.'
        )
        self._assert_no_jargon_or_internal(reply.content)
        self.assertRegex(reply.content, r'(?i)^(?:hi|hello)')
        self.assertIn('your bakery', reply.content.lower())
        self.assertIn('raw ingredients', reply.content.lower())
        self.assertIn('fefo', reply.content.lower())
        self.assertIn('illustrative bakery stock', reply.content.lower())
        self.assertIn('| Bread Flour |', reply.content)
        # General solution precedes CALDIM recommendations
        sol_idx = reply.content.lower().find('raw ingredients')
        rec_idx = reply.content.lower().find('caldim')
        self.assertGreater(rec_idx, sol_idx)
        # Meaningful follow-up about in-house baking vs resale
        self.assertIn('in-house', reply.content.lower())
        # Voice narration omits markdown pipes and headings
        spoken = reply.metadata.get('speech_text') or ''
        self.assertNotIn('|', spoken)
        self.assertNotIn('**', spoken)

    def test_b_grocery_store_inventory_and_alerts(self):
        reply = self.ask('I have a grocery store and need inventory and low-stock email alerts.')
        self._assert_no_jargon_or_internal(reply.content)
        self.assertIn('your grocery store', reply.content.lower())
        self.assertIn('an illustration', reply.content.lower())

    def test_c_manufacturing_inventory_procurement_and_production(self):
        reply = self.ask('We are a manufacturing factory needing inventory, purchase orders, and supplier tracking.')
        self._assert_no_jargon_or_internal(reply.content)
        self.assertIn('your factory', reply.content.lower())
        cards = self.cards(reply)
        self.assertIn('StockFlow', cards)
        self.assertIn('TenderBuy', cards)
        self.assertIn('Integration between these solutions would need to be confirmed', reply.content)

    def test_d_pharmacy_batch_expiry_and_billing(self):
        reply = self.ask('I run a pharmacy and need batch tracking, expiry management, and low-stock alerts.')
        self._assert_no_jargon_or_internal(reply.content)
        self.assertIn('your pharmacy', reply.content.lower())
        self.assertIn('fefo', reply.content.lower())
        self.assertIn('illustrative pharmacy batch', reply.content.lower())

    def test_e_employee_management_and_timesheets(self):
        reply = self.ask('We need employee management and timesheets for our team.')
        self._assert_no_jargon_or_internal(reply.content)
        self.assertIn('PeopleDesk', self.cards(reply))
        self.assertIn('projects or tasks', reply.content.lower())

    def test_f_simple_factual_question(self):
        reply = self.ask('What is attendance tracking?')
        self._assert_no_jargon_or_internal(reply.content)
        self.assertEqual(self.cards(reply), {})
        self.assertNotIn('|', reply.content)

    def test_g_detailed_explanation_request(self):
        reply = self.ask('Explain payroll in detail.')
        self._assert_no_jargon_or_internal(reply.content)
        self.assertEqual(self.cards(reply), {})
        self.assertIn('How it usually runs', reply.content)
        self.assertIn('Things to watch', reply.content)

    def test_h_greeting_then_requirement_no_repeated_greeting(self):
        r1 = self.ask('Hello!')
        self.assertEqual(self.cards(r1), {})
        self.assertLess(len(r1.content), 160)
        r2 = self.ask('I need inventory and employee management for my shop.')
        self._assert_no_jargon_or_internal(r2.content)
        self.assertNotRegex(r2.content, r'^(?:Hello|Hi there)!')

    def test_i_unsupported_requirement_honest_guidance(self):
        reply = self.ask('We run a veterinary clinic and need pet vaccination scheduling.')
        self._assert_no_jargon_or_internal(reply.content)
        self.assertEqual(self.cards(reply), {})
        self.assertNotIn('PeopleDesk', reply.content)
        self.assertNotIn('StockFlow', reply.content)
