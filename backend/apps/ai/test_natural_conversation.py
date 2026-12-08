"""Natural conversation, complete guidance and honest recommendations (scenarios S01 to S18).

Runs the real queue pipeline with no provider. Products are synthetic, so the checks are
about behaviour (matching, wording, continuity), not about any real catalog entry.
"""
import re

from apps.ai.service import ai_orchestrator, greeting_reply
from apps.ai.test_solution_consultation import MARKDOWN, SolutionFixture
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument
from apps.products.models import Product, ProductCapability

INTERNAL = re.compile(r'Candidate for evaluation|Not described|Documented \||not yet been reviewed|Partial fit|'
                      r'Confirmed fit', re.I)
ABSOLUTE = re.compile(r'\b(?:eliminat\w+|guarantee\w*|prevents? all|zero (?:errors?|stockouts?))\b|\d+\s?%|₹|\$\s?\d', re.I)
GROCERY = ('i have grocery store i want to manage employee and invemtory and also if low stock '
           'i want email trigers')

SHOP_DOC = ('# ShopBasket\n\n## Overview\nShopBasket is a retail commerce platform.\n\n## Key Modules\n'
            '### Store Inventory\n'
            '* Tracks inventory stock quantities for every item in the shop.\n'
            '### Store Analytics\n'
            '* Shows sales trends, top products and low-stock alerts.\n')


class Conversation18(SolutionFixture):
    def setUp(self):
        super().setUp()
        self.shop = self.product('ShopBasket', 'Digital Retail & Commerce', SHOP_DOC,
                                 'Retail commerce with inventory for shops.', ['Overselling stock'])
        self.shop.tagline = 'Retail commerce and inventory engine'
        self.shop.save()
        # Mentions "inventory", but means equipment.
        self.plant = Product.objects.create(
            name='PlantTag', slug='planttag', category='Asset Management', tagline='Equipment lifecycle and tagging',
            description='Equipment asset tracking.', supported_problems=['Physical equipment inventory mismatches'])
        ProductCapability.objects.create(product=self.plant, name='Equipment Inventory', description='Asset tags.')

    def check_style(self, reply):
        self.assertNotRegex(reply.content, INTERNAL)
        self.assertNotRegex(reply.content, ABSOLUTE)

    def test_s01_greeting_is_natural_and_never_invents_a_name(self):
        reply = self.ask('Hi.')
        self.assertEqual(self.cards(reply), {})
        self.assertLess(len(reply.content), 160)
        self.assertNotIn('###', reply.content)
        self.assertNotIn('Expo', greeting_reply('hi', 'Expo Visitor ()'))
        self.assertIn('Priya', greeting_reply('hi', 'Priya Raman'))

    def test_s02_grocery_stock_alerts_and_staff(self):
        reply = self.ask(GROCERY)
        self.check_style(reply)
        self.assertEqual(set(self.requirements(reply)), {'inventory', 'stock_alerts', 'employee_management'})
        cards = self.cards(reply)
        self.assertIn('ShopBasket', cards)
        self.assertNotIn('PlantTag', cards)                      # equipment is not shop stock
        self.assertNotIn('KeepTrack', cards)
        self.assertNotIn('payroll', ' '.join(self.requirements(reply)))
        # Alerts are mentioned by the product information; email delivery is not.
        self.assertIn('does not say they are sent by email', cards['ShopBasket']['limitation'])
        self.assertNotIn('email alerts', cards['ShopBasket']['why'])
        staff = cards['PeopleDesk']
        self.assertEqual([r['id'] for r in staff['requirements']], ['employee_management'])
        self.assertIn('low-stock email alerts', staff['limitation'])
        for part in ('your grocery store', 'Low-stock emails', 'an illustration', 'can be evaluated'):
            self.assertIn(part, reply.content)
        self.assertNotIn('Where CALDIM can help', reply.content)
        self.assertNotIn('I have not seen anything saying they connect with each other', reply.content)
        self.assertNotRegex(reply.content, r'(?i)billing|expiry|barcode billing|full HR')
        self.assertNotIn('|', reply.content)
        # One rendering: the text names the products, the reasons live only on the cards.
        self.assertEqual(reply.content.count('ShopBasket'), 1)
        self.assertNotIn(cards['ShopBasket']['limitation'], reply.content)
        question = reply.metadata['follow_up_question']
        self.assertTrue(question.endswith('?'))
        self.assertTrue(reply.content.endswith(question))
        self.assertEqual(reply.content.count('?'), 1)

    def test_s03_employees_and_timesheets(self):
        reply = self.ask('I want to manage my employees and timesheets.')
        self.check_style(reply)
        self.assertIn('PeopleDesk', self.cards(reply))
        self.assertNotIn('ShopBasket', self.cards(reply))

    def test_s04_machines_and_maintenance(self):
        cards = self.cards(self.ask('I need software to track machines and maintenance.'))
        self.assertIn('KeepTrack', cards)
        self.assertNotIn('ShopBasket', cards)

    def test_s05_purchase_orders_and_suppliers(self):
        self.assertIn('TenderBuy', self.cards(self.ask('I want to manage purchase orders and suppliers.')))

    def test_s06_warehouse(self):
        cards = self.cards(self.ask('I need software for my warehouse.'))
        self.assertIn('StockFlow', cards)
        self.assertNotIn('PlantTag', cards)

    def test_s07_steel_fabrication(self):
        cards = self.cards(self.ask('I want to estimate steel fabrication work.'))
        self.assertEqual(list(cards), ['BeamCount'])

    def test_s08_explain_payroll_in_detail_without_selling(self):
        reply = self.ask('Explain payroll in detail.')
        self.check_style(reply)
        self.assertEqual(self.cards(reply), {})
        for part in ('How it usually runs', 'For example', 'Things to watch'):
            self.assertIn(part, reply.content)

    def test_s09_real_life_example_in_context(self):
        self.ask(GROCERY)
        reply = self.ask('Can you give me a real-life example?')
        self.assertIn('an illustration, not your data', reply.content)
        self.assertEqual(self.cards(reply), {})                  # no repeated recommendation
        self.assertNotIn('CALDIM solutions', reply.content)

    def test_s10_cost_gives_factors_not_prices(self):
        self.ask(GROCERY)
        reply = self.ask('How much does it cost?')
        self.check_style(reply)
        self.assertIn('will not quote a figure', reply.content)
        self.assertIn('your grocery store', reply.content)
        self.assertEqual(self.cards(reply), {})
        self.assertIsNone(reply.metadata.get('cost_comparison'))

    def test_s11_suitability_without_context_asks_about_the_business(self):
        reply = self.ask('Which CALDIM product is suitable for my business?')
        self.assertEqual(self.cards(reply), {})
        self.assertIn('What kind of business', reply.content)

    def test_context_dependent_openers_ask_instead_of_guessing(self):
        for message, expected in (('How much does it cost?', 'will not quote a figure'),
                                  ('Compare these two products.', 'Which two products'),
                                  ('We have 6 employees', 'make easier for your team')):
            self.conversation.messages.all().delete()
            reply = self.ask(message)
            self.assertIn(expected, reply.content, message)
            self.assertLess(len(reply.content), 250)
            self.check_style(reply)

    def test_suggested_follow_up_is_answered_in_context(self):
        first = self.ask(GROCERY)
        suggestion = next(q for q in first.metadata['quick_replies'] if q.startswith('Show me how'))
        reply = self.ask(suggestion)
        self.assertIn('your grocery store', reply.content)
        self.assertNotRegex(reply.content, r'(?i)payroll|biometric|plant-floor|manufacturing')
        self.check_style(reply)

    def test_s12_compare_these_two(self):
        self.ask(GROCERY)
        reply = self.ask('Compare these two products.')
        self.assertEqual(set(self.cards(reply)), {'ShopBasket', 'PeopleDesk'})
        self.assertEqual(reply.content.count('| What you need |'), 1)
        self.assertTrue(all(not c['why'] and not c['limitation'] for c in self.cards(reply).values()))

    def test_s13_unsupported_business_still_gets_guidance(self):
        reply = self.ask('We need a solution for our hospital patient appointments')
        self.assertEqual(self.cards(reply), {})
        self.assertIn('What would help is', reply.content)
        self.assertIn('I do not see one', reply.content)

    def test_s14_indian_english_phrasing(self):
        reply = self.ask('Myself running one kirana shop, kindly suggest for stock maintaining only')
        self.assertIn('inventory', self.requirements(reply))
        self.assertNotIn('maintenance', self.requirements(reply))
        self.assertNotIn('KeepTrack', self.cards(reply))

    def test_s15_mixed_tamil_english(self):
        reply = self.ask('என் grocery shop-ku stock manage பண்ண வேண்டும்')
        self.assertIn('inventory', self.requirements(reply))
        self.assertNotIn('PlantTag', self.cards(reply))

    def test_s16_correcting_a_requirement(self):
        self.ask('We need attendance, leave and payroll for our employees')
        reply = self.ask("Actually we don't need payroll, but add timesheets")
        self.assertNotIn('payroll', self.requirements(reply))
        self.assertEqual(self.cards(reply)['PeopleDesk']['suitability'], 'confirmed_fit')

    def test_s17_follow_up_keeps_context_without_restarting(self):
        self.ask(GROCERY)
        reply = self.ask('We have 6 employees')
        self.assertIn('6 employees', reply.content)
        self.assertIn('grocery store', reply.content)
        self.assertEqual(self.cards(reply), {})
        self.assertFalse(reply.content.startswith(('Hello', 'Hi', 'Happy to help')))
        self.assertEqual(set(self.requirements(reply)), {'inventory', 'stock_alerts', 'employee_management'})

    def test_s18_explicit_comprehensive_explanation(self):
        short = self.ask('I want to manage my employees and timesheets.')
        self.conversation.messages.all().delete()
        long = self.ask('Give me full details of how to manage employees and timesheets')
        self.assertGreater(len(long.content), len(short.content))
        for part in ('The parts you would need', 'Who does what', 'How the process runs'):
            self.assertIn(part, long.content)

    def test_speech_is_a_plain_summary(self):
        reply = self.ask(GROCERY)
        text = reply.metadata['speech_text']
        self.assertIsNone(MARKDOWN.search(text))
        self.assertNotRegex(text, INTERNAL)
        self.assertNotIn('manage employee management', text)
        self.assertLess(len(text), len(reply.content))

    def test_provider_stays_unused(self):
        self.assertIsNone(ai_orchestrator.client)
