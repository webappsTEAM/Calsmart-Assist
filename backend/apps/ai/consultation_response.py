"""Customer-facing wording of a consultation turn (no provider call, no product facts).

Everything here is composed from the visitor's own requirements and general business
knowledge. Product statements are added separately from catalog and evidence records
(solution_recommendation). Examples are always labelled as illustrations.
"""
import re
import zlib
from typing import List, Sequence

from apps.ai.business_requirements import ALERT_IDS, SHOP_LIKE, Understanding

# How a visitor would say each need.
PLAIN = {
    'employee_management': 'managing your employees', 'timesheet': 'timesheets', 'attendance': 'attendance',
    'shift_scheduling': 'shift planning', 'leave': 'leave', 'payroll': 'payroll', 'recruitment': 'hiring',
    'inventory': 'keeping track of stock', 'expiry_tracking': 'batch and expiry tracking',
    'stock_alerts': 'low-stock email alerts', 'warehouse': 'warehouse operations',
    'transport': 'deliveries', 'procurement': 'purchasing', 'supplier': 'suppliers', 'asset_management': 'equipment records',
    'maintenance': 'maintenance', 'maintenance_alerts': 'maintenance reminders', 'notifications': 'automatic notifications',
    'steel_estimation': 'steel quantity and weight calculation', 'estimation': 'estimates and quotations',
    'project_management': 'project tracking', 'retail_commerce': 'selling online', 'interior_projects': 'interior projects',
    'appointments': 'appointments', 'ai_assistant': 'an AI assistant',
}
# What each working area means in everyday terms.
AREAS = {
    'employee_management': ('Your people', 'keep one record per employee with their role, contact details and joining date'),
    'timesheet': ('Timesheets', 'staff log their hours and a manager approves them'),
    'attendance': ('Attendance', 'record when people start and finish, and spot late or missed days'),
    'shift_scheduling': ('Shifts', 'plan who works when, so busy hours are covered'),
    'leave': ('Leave', 'staff request leave, a manager approves it, and balances stay up to date'),
    'payroll': ('Payroll', 'calculate pay from approved attendance, leave and your salary rules'),
    'recruitment': ('Hiring', 'follow each candidate from application to offer'),
    'inventory': ('Stock', 'keep an item list with current quantities, updated whenever goods come in or go out'),
    'expiry_tracking': ('Batch & expiry tracking', 'record batch and expiry dates at receiving so older stock is used first and nearing-expiry items are flagged early'),
    'stock_alerts': ('Low-stock emails', 'set a minimum quantity per item and get an email when it is reached'),
    'warehouse': ('Warehouse', 'record where each item is stored and follow receiving, picking and dispatch'),
    'transport': ('Deliveries', 'plan trips and see the status of each delivery'),
    'procurement': ('Purchasing', 'raise a request, compare quotations, approve and issue purchase orders'),
    'supplier': ('Suppliers', 'keep supplier details and note their price, quality and delivery record'),
    'asset_management': ('Equipment register', 'record each machine, where it is and who is responsible for it'),
    'maintenance': ('Maintenance', 'schedule servicing and log breakdowns until they are fixed'),
    'maintenance_alerts': ('Reminders', 'warn the right person before a service is due'),
    'notifications': ('Notifications', 'send a message when something needs attention'),
    'steel_estimation': ('Quantities and weights', 'work out members, lengths and steel weight from the drawings'),
    'estimation': ('Estimates', 'turn quantities, material rates and labour into a quotation'),
    'project_management': ('Projects', 'track milestones, owners and progress'),
    'retail_commerce': ('Online selling', 'publish products, take orders and follow them to delivery'),
    'interior_projects': ('Interior projects', 'follow design, quotation and site work'),
    'appointments': ('Bookings', "book appointments and keep each customer's history"),
    'ai_assistant': ('Assistant', 'answer routine questions and hand over to staff when needed'),
}
# Illustrative scenarios: one short story per need. {thing} adapts to the business.
STORIES = {
    'inventory': ['A delivery of {thing} arrives and the quantity is added to your stock list.',
                  'As {thing} is sold or used, the quantity goes down.'],
    'expiry_tracking': ['Each batch of {thing} is logged with its expiry date when received, and the earliest-expiring batch is used first.'],
    'stock_alerts': ['{Thing} drops to the minimum you set, say 10 units.',
                     'You get an email naming the item, you order from your supplier, and the new stock is added.'],
    'warehouse': ['A truck arrives, and the goods are checked and placed in a marked location.',
                  'When an order comes in, the picker is told where to collect each item.'],
    'employee_management': ['A new hire is added once, with their role and contact details.'],
    'shift_scheduling': ['An employee is put on the morning shift for the week.'],
    'attendance': ['They check in when they arrive, so a late arrival is visible the same day.'],
    'timesheet': ['At the end of the week their hours are totalled and you review the timesheet.'],
    'leave': ['Someone asks for two days off; you approve it and the balance updates.'],
    'payroll': ['At month end, approved attendance and leave feed the salary calculation, and you check it before paying.'],
    'procurement': ['A team asks for materials and the request is reviewed.',
                    'Quotations are collected, a purchase order is issued, and the goods are checked on arrival.'],
    'supplier': ['After delivery you note whether the supplier was on time and the quality was right.'],
    'asset_management': ['A new machine is registered and assigned to a department.'],
    'maintenance': ['Its service falls due, a technician does the work, and the history is saved against the machine.'],
    'steel_estimation': ['You enter the members from a drawing and get their lengths and total weight.'],
    'estimation': ['Material and labour rates are applied and you review the quotation before sending it.'],
}
THINGS = {'grocery store': 'cooking oil', 'fruit shop': 'fresh mangoes and apples', 'bakery': 'flour and butter',
          'pharmacy': 'paracetamol tablets', 'shop': 'a popular item', 'restaurant': 'rice', 'salon': 'shampoo',
          'clinic': 'a consumable', 'factory': 'a raw material', 'fabrication business': 'a steel section',
          'construction business': 'cement'}
BENEFITS = {
    'inventory': 'less manual counting', 'expiry_tracking': 'lower spoilage and waste', 'stock_alerts': 'a lower risk of running out',
    'employee_management': 'staff details in one place', 'shift_scheduling': 'simpler scheduling',
    'attendance': 'less manual reconciliation', 'timesheet': 'quicker approval of hours', 'payroll': 'less re-entry at month end',
    'leave': 'fewer disputes about leave balances', 'procurement': 'purchases you can trace from request to receipt',
    'supplier': 'better-informed supplier choices', 'asset_management': 'a clear view of what you own and where it is',
    'maintenance': 'fewer surprises from breakdowns', 'warehouse': 'items that are easier to find and dispatch',
    'estimation': 'more consistent quotations', 'steel_estimation': 'less rework on quantities',
}
OPENINGS = ('Happy to help with this.', 'Good one to sort out. Here is how I would approach it.',
            'Sure, let us work through it.', 'That is very manageable. Here is a practical way to go about it.')
_ORDER = ('inventory', 'expiry_tracking', 'warehouse', 'stock_alerts', 'employee_management', 'shift_scheduling', 'attendance', 'timesheet',
          'leave', 'payroll', 'procurement', 'supplier', 'asset_management', 'maintenance', 'steel_estimation', 'estimation')
_GREET_PREFIX = re.compile(r'^\s*(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|vanakkam)\b', re.I)

_DOMAIN_USE = {
    'fruit shop': {
        'inventory': 'Track daily fresh produce stock by crate or kilogram as deliveries arrive and counter sales go out, so you always know what is on the shelf.',
        'expiry_tracking': 'Record arrival dates and freshness windows for perishable fruits so older crates are sold first (FEFO) and spoiled stock is logged as wastage.',
        'stock_alerts': 'Set minimum stock thresholds per fruit so you receive an automatic email when fast-moving items need restocking from your suppliers.',
        'employee_management': 'Keep one roster for your shop floor, billing counter, and delivery staff with roles, contact details, and shift timings.',
        'shift_scheduling': 'Schedule morning receiving shifts and peak evening counter hours so the shop is covered without overstaffing.',
    },
    'bakery': {
        'inventory': 'Track raw ingredients (like flour, butter, yeast, and sugar) separately from finished baked goods so daily baking deductions and counter sales stay accurate.',
        'expiry_tracking': 'Log batch dates on perishable ingredients and finished items so older batches are used first (FEFO) and wastage is recorded before spoilage.',
        'stock_alerts': 'Set minimum reorder levels for key ingredients so you receive an automatic email in time to reorder from suppliers before morning production runs short.',
        'employee_management': 'Keep one roster for your bakers, kitchen helpers, and counter staff with roles, contact details, and shift assignments.',
        'shift_scheduling': 'Plan early-morning baking shifts and evening counter coverage in one place so busy weekends are properly staffed.',
    },
    'pharmacy': {
        'inventory': 'Track medicines and consumables by unit and pack size, updating stock automatically as prescriptions and counter bills are issued.',
        'expiry_tracking': 'Record batch numbers and expiry dates at purchase entry, dispense earliest-expiring stock first (FEFO), and flag near-expiry batches early.',
        'stock_alerts': 'Trigger low-stock email alerts for fast-moving or critical medicines before shelves run empty.',
    },
}


def join(items: Sequence[str]) -> str:
    items = list(items)
    if not items:
        return ''
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def pick(options: Sequence[str], seed: str) -> str:
    return options[zlib.crc32((seed or '').encode('utf-8')) % len(options)]


def plain(ids) -> List[str]:
    return [PLAIN.get(i, i.replace('_', ' ')) for i in ids]


def ordered_ids(u: Understanding) -> List[str]:
    ids = [r.id for r in u.requirements]
    return sorted(ids, key=lambda i: _ORDER.index(i) if i in _ORDER else len(_ORDER))


def _simple(u: Understanding) -> bool:
    return u.facts.get('business') in SHOP_LIKE or bool(u.facts.get('small'))


def business_phrase(u: Understanding) -> str:
    business = u.facts.get('business')
    if not business:
        return 'your business'
    return f'your {"small " if u.facts.get("small") else ""}{business}'


def summary(u: Understanding) -> str:
    people = f' with {u.facts["employees"]} employees' if u.facts.get('employees') else ''
    return (f'For {business_phrase(u)}{people}, you need help with {join(plain(ordered_ids(u)))}'
            + (f', connected to {join(u.integrations)}' if u.integrations else '') + '.')


def example(u: Understanding) -> str:
    thing = THINGS.get(u.facts.get('business', ''), 'an item')
    steps = [line.replace('{thing}', thing).replace('{Thing}', thing[0].upper() + thing[1:])
             for cid in ordered_ids(u) for line in STORIES.get(cid, [])]
    if not steps:
        return ''
    biz = u.facts.get('business', '')
    ids = {r.id for r in u.requirements}
    where = f' in your {biz}' if biz else ''
    out = [f'**For example**{where} (an illustration, not your data):\n\n'
           + '\n'.join(f'{i}. {s}' for i, s in enumerate(steps[:5], 1))]
    if biz == 'fruit shop' and ({'inventory', 'expiry_tracking', 'stock_alerts'} & ids):
        out.append(
            'Illustrative fruit shop stock & freshness view (sample numbers only):\n\n'
            '| Product | Available Qty | Minimum Qty | Freshness / Expiry | Status |\n'
            '|---|---|---|---|---|\n'
            '| Fresh Apples | 8 kg | 15 kg | 6 days left | Low-stock email sent |\n'
            '| Alphonso Mangoes | 14 kg | 10 kg | 2 days left | Sell first (FEFO) |\n'
            '| Bananas | 22 kg | 12 kg | 3 days left | Healthy stock |'
        )
        if 'stock_alerts' in ids:
            out.append(
                'Illustrative low-stock email preview:\n\n'
                '> **Subject:** Low Stock Alert — Fresh Apples\n'
                '> **Message:** Available stock is **8 kg** (below your **15 kg** minimum). '
                'Suggested action: reorder from your produce supplier.'
            )
    elif biz == 'bakery' and ({'inventory', 'expiry_tracking', 'stock_alerts'} & ids):
        out.append(
            'Illustrative bakery stock & reorder view (sample numbers only):\n\n'
            '| Ingredient / Item | Available Qty | Minimum Qty | Earliest Expiry | Status |\n'
            '|---|---|---|---|---|\n'
            '| Bread Flour | 18 kg | 20 kg | 28 days | Low-stock email sent |\n'
            '| Unsalted Butter | 12 kg | 8 kg | 5 days | Use first (FEFO) |\n'
            '| Fresh Cream | 4 L | 5 L | 2 days | Reorder & prioritize |'
        )
        if 'stock_alerts' in ids:
            out.append(
                'Illustrative low-stock email preview:\n\n'
                '> **Subject:** Low Stock Alert — Bread Flour\n'
                '> **Message:** Available stock is **18 kg** (below your **20 kg** minimum). '
                'Suggested action: place a supplier reorder before morning baking.'
            )
    elif biz == 'pharmacy' and ({'inventory', 'expiry_tracking'} & ids):
        out.append(
            'Illustrative pharmacy batch & expiry view (sample numbers only):\n\n'
            '| Medicine | Batch | Available Qty | Minimum Qty | Expiry | Action |\n'
            '|---|---|---|---|---|---|\n'
            '| Paracetamol 500mg | B-204 | 45 strips | 50 strips | 45 days | Reorder alert |\n'
            '| Amoxicillin Syrup | A-118 | 18 bottles | 10 bottles | 12 days | Dispense first (FEFO) |'
        )
    elif biz == 'factory' and ({'inventory', 'procurement', 'supplier'} & ids):
        out.append(
            'Illustrative procurement & stock flow (sample numbers only):\n\n'
            '| Stage | What happens | Owner |\n'
            '|---|---|---|\n'
            '| 1. Low stock detected | Raw material drops below reorder point | Inventory team |\n'
            '| 2. Purchase request & quotes | Request raised and supplier quotes compared | Procurement |\n'
            '| 3. PO & goods receipt | Approved PO issued and delivery checked into stock | Storekeeper |'
        )
    elif (biz and biz != 'grocery store' or u.detail) and 'timesheet' in ids and 'employee_management' in ids:
        out.append(
            'Illustrative weekly timesheet summary (sample numbers only):\n\n'
            '| Employee | Assigned Project / Shift | Logged Hours | Approval Status |\n'
            '|---|---|---|---|\n'
            '| Anita R. | Morning Operations | 40 hrs | Approved by manager |\n'
            '| Karthik S. | Client Delivery Support | 38 hrs | Pending review |'
        )
    return '\n\n'.join(out)


def areas(u: Understanding) -> str:
    biz = u.facts.get('business', '')
    domain_map = _DOMAIN_USE.get(biz, {})
    ids = [c for c in ordered_ids(u) if c in AREAS]
    if len(ids) >= 2 and (domain_map or u.detail):
        lines = []
        for c in ids:
            title, base_desc = AREAS[c]
            extra = domain_map.get(c, '')
            if extra:
                lines.append(f'- **{title}:** {base_desc}. {extra}')
            else:
                lines.append(f'- **{title}:** {base_desc}.')
        return '\n'.join(lines)
    return '\n'.join(f'- **{AREAS[c][0]}:** {AREAS[c][1]}.' for c in ids)


def benefits(u: Understanding) -> str:
    items = [BENEFITS[c] for c in ordered_ids(u) if c in BENEFITS][:3]
    return f'Done well, this can give you {join(items)}.' if items else ''


def getting_started(u: Understanding) -> str:
    if _simple(u):
        return ('You may not need a large system. Start with your item list and staff list, try it for a couple of '
                'weeks, then switch on the extras.') if {'inventory', 'warehouse'} & {r.id for r in u.requirements} \
            else 'You may not need a large system; start with the basics and add to it once the team is used to it.'
    return ('To get started, tidy up the records you already have, decide who may see and approve what, and try it '
            'with one team before rolling it out.')


def solution(u: Understanding, first: bool, seed: str) -> str:
    """The general answer; useful on its own, whether or not any product fits."""
    greeted = first and bool(_GREET_PREFIX.search(seed or ''))
    if greeted:
        opener = pick(
            ('Hello! Glad to help you work through this.',
             'Hi there — happy to help you plan this.',
             'Hello! Let us walk through how to set this up smoothly.'),
            seed,
        )
        blocks = [f'{opener} {summary(u)}']
    elif first:
        blocks = [f'{pick(OPENINGS, seed)} {summary(u)}']
    else:
        blocks = [summary(u)]
    needed = join([AREAS[c][0].lower() for c in ordered_ids(u) if c in AREAS])
    blocks.append(f'What would help is {"one simple system" if _simple(u) else "one connected system"} covering {needed}:')
    blocks.append(areas(u))
    if u.detail:
        parts = [f'- **{name}:** {purpose}.' for c in u.concepts for name, purpose in c.modules]
        blocks.append('### The parts you would need\n\n' + '\n'.join(parts))
        blocks.append('### Who does what\n\n' + '\n'.join(f'- {f}.' for c in u.concepts for f in c.functions))
        steps = [s for c in sorted(u.concepts, key=lambda c: c.order) for s in c.workflow]
        if len(steps) >= 2:
            blocks.append('### How the process runs\n\n' + '\n'.join(f'{i}. {s}.' for i, s in enumerate(steps, 1)))
    blocks.append(example(u))
    if 'payroll' in {r.id for r in u.requirements} and not u.detail:
        blocks.append('The usual workflow is: hours are recorded, a manager approves them, pay is calculated, and '
                      'you check it before paying. For security, limit who can see salary details.')
    blocks.append(' '.join(x for x in (benefits(u), getting_started(u)) if x))
    optional = plain(r.id for r in u.optional[:2])
    if optional and u.detail:
        blocks.append(f'If it applies to you, you could also look at {join(optional)}.')
    return '\n\n'.join(b for b in blocks if b)


def explanation(u: Understanding) -> str:
    """A topic explanation ("explain payroll in detail"): no business system is assumed."""
    c = u.concepts[0]
    blocks = [c.definition]
    if c.modules:
        blocks.append('**What it involves**\n\n' + '\n'.join(f'- **{n}:** {p}.' for n, p in c.modules))
    if u.detail and len(c.workflow) > 1:
        blocks.append('**How it usually runs**\n\n' + '\n'.join(f'{i}. {s}.' for i, s in enumerate(c.workflow, 1)))
    if u.detail and c.functions:
        blocks.append('**Day to day**\n\n' + '\n'.join(f'- {f}.' for f in c.functions))
    if c.id in STORIES:
        story = ' '.join(STORIES[c.id]).replace('{thing}', 'an item').replace('{Thing}', 'An item')
        blocks.append(f'**For example** (an illustration): {story}')
    if u.detail and c.challenges:
        blocks.append('**Things to watch:** ' + '; '.join(ch[0].lower() + ch[1:] for ch in c.challenges) + '.')
    return '\n\n'.join(blocks)


def cost_answer(u: Understanding) -> str:
    factors = ['how many people will use it', 'how many locations you run']
    ids = {r.id for r in u.requirements}
    if {'inventory', 'warehouse'} & ids:
        factors.append('how many items you track and whether you need barcode scanners')
    if set(ALERT_IDS) & ids:
        factors.append('whether emails go through your own email service')
    if u.integrations:
        factors.append(f'connecting it to {join(u.integrations)}')
    factors.append('whether you use a ready-made tool or need something built for you')
    ask = f'With about {u.facts["employees"]} employees, ask' if u.facts.get('employees') else 'Ask'
    return (f'I do not have an approved price list, so I will not quote a figure. For {business_phrase(u)}, the cost '
            'mainly depends on:\n\n' + '\n'.join(f'- {f}' for f in factors) +
            f'\n\n{ask} for a quote that lists setup, subscription and support separately, so you can compare fairly.')


def focused(u: Understanding, ids: Sequence[str]) -> str:
    """A follow-up about particular needs, answered inside the existing context."""
    ids = [i for i in ids if i in ALERT_IDS] or ids     # an alert question is about the alert
    chosen = [c for c in u.concepts if c.id in ids] or u.concepts[:1]
    return '\n\n'.join(f'{c.definition} For {business_phrase(u)} it would work like this:\n\n'
                       + '\n'.join(f'{i}. {s}.' for i, s in enumerate(c.workflow, 1)) for c in chosen)


def acknowledge(u: Understanding) -> str:
    known = []
    if u.facts.get('employees'):
        known.append(f'{u.facts["employees"]} employees')
    if u.facts.get('business'):
        known.append(f'a {"small " if u.facts.get("small") else ""}{u.facts["business"]}')
    return (f'Thanks, that helps: {join(known)}. ' if known else 'Thanks, that helps. ') + getting_started(u)


def question(u: Understanding) -> str:
    """One question about something not yet known."""
    ids = {r.id for r in u.requirements}
    biz = u.facts.get('business', '')
    if biz == 'fruit shop' and {'inventory', 'expiry_tracking', 'stock_alerts'} & ids:
        return 'Do you track produce by daily crates or batches with wastage logging, and how many staff work in your shop?'
    if biz == 'bakery' and {'inventory', 'expiry_tracking'} & ids:
        return 'Do you bake items in-house from raw ingredients and recipes, or mainly buy finished items for resale?'
    if biz == 'pharmacy' and {'inventory', 'expiry_tracking'} & ids:
        return 'Do you need batch-level expiry alerts and prescription billing alongside daily stock tracking?'
    if 'timesheet' in ids and 'employee_management' in ids:
        return 'Do your staff need to log hours against specific projects or tasks, or only daily shift attendance?'
    if ids & {'employee_management', 'attendance', 'shift_scheduling'} and not u.facts.get('employees'):
        return 'How many people work for you, and do they work in shifts?'
    if 'inventory' in ids:
        return 'Roughly how many different items do you stock, and do you scan barcodes when selling?'
    for c in u.concepts:
        for q in c.questions:
            return q
    return 'What would you like to improve first?'


_CLAIMS = (
    (r'\bEliminat(?:es|e|ing)\b(?: all)?', 'Helps reduce'), (r'\beliminat(?:es|e|ing)\b(?: all)?', 'helps reduce'),
    (r'\bPrevents? all\b', 'Helps prevent'), (r'\bprevents? all\b', 'helps prevent'),
    (r'\bGuarantee(?:s|d)?\b', 'Aims for'), (r'\bguarantee(?:s|d)?\b', 'aims for'),
)


def soften(text: str) -> str:
    """Replace absolute outcome claims; never adds a claim."""
    for pattern, replacement in _CLAIMS:
        text = re.sub(pattern, replacement, text or '')
    return text


def split_question(text: str):
    """(body, closing question) so recommendations can sit before the question."""
    parts = (text or '').rstrip().rsplit('\n\n', 1)
    if len(parts) == 2 and parts[1].rstrip().endswith('?') and len(parts[1]) <= 320 \
            and not parts[1].lstrip().startswith(('-', '#', '|', '1.')):
        return parts[0], parts[1].strip()
    return text, ''
