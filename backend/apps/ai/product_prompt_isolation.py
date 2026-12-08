"""Prompt isolation for product-specific chat.

The general master prompt names every CALDIM product and uses product- and
domain-specific examples (a Cal Cart suitability example, a CALRIMS benchmark,
warehouse and workforce schema samples). In a product chat these would put
another product's terminology in front of the model. ``scope_master_prompt``
replaces those passages with neutral text, keeping the shared behaviour rules,
and ``isolation_findings`` is a fail-closed check of the remaining
system-authored instructions: if any other product's name, alias or capability
name is still present, the caller must not send the prompt.
"""
import re

_NEUTRAL_SUITABILITY = ('(For example: a product that lacks documented, essential industry-specific controls is '
                        'not suitable as the primary solution for that industry.)')

# (start marker, end marker or None for end of line, replacement). Markers are
# matched in the rendered prompt; a missing marker leaves text for the guard.
_BLOCKS = (
    ('(For example: Cal Cart is a digital retail', None, _NEUTRAL_SUITABILITY),
    ('- Search the relevant product knowledge base before recommending any product:',
     '- Retrieve the exact modules and their descriptions.',
     '- Use only the selected product\'s approved knowledge provided below.\n'
     '- Retrieve the exact modules and their descriptions.'),
    ('# 3. RECRUITMENT & CALRIMS EXAMPLE AS BENCHMARK', '# 4. FINAL QUALITY CHECK', '# 4. FINAL QUALITY CHECK'),
    ('   - You have access to multiple verified product knowledge bases:',
     '   - Always retrieve and base answers strictly',
     '   - You have access only to the selected product\'s approved knowledge.\n'
     '   - Always retrieve and base answers strictly'),
    ('6. RECRUITMENT AND CALRIMS CONTEXT:', '7. ABSOLUTE ZERO-HARDCODING', '7. ABSOLUTE ZERO-HARDCODING'),
    ('(e.g. checkout counter vs warehouse vs audits)', None, '(e.g. which part of the workflow matters most).'),
    ('written as a natural visitor question or action (e.g.,', None,
     'written as a natural visitor question or action about the selected product.'),
)

_SCHEMA_SAMPLES = (
    ('"e.g. Workforce & payroll (or Warehouse & inventory, etc.)"', '"e.g. the visitor\'s current focus"'),
    ('"e.g. Requires automated employee shift hours capture and ERP payroll sync"', '"e.g. what the visitor has confirmed"'),
    ('"e.g. Shop-floor time capture method (kiosk vs mobile) and approval hierarchy"', '"e.g. what still needs clarification"'),
    ('{"id": "A", "label": "Goods Receipt", "sublabel": "Dock scan", "type": "process"}',
     '{"id": "A", "label": "Step 1", "sublabel": "Details", "type": "process"}'),
    ('{"label": "Pick Accuracy", "value": "99.8%", "change": "+14%"},', '{"label": "Metric", "value": "documented value", "change": ""},'),
    ('{"label": "Cycle Time", "value": "2.5 hrs", "change": "-60%"}', '{"label": "Metric", "value": "documented value", "change": ""}'),
    ('"Real-time ERP synchronization eliminates double-entry",', '"Takeaway supported by approved evidence",'),
    ('"Directed putaway maximizes vertical space"', '"Second supported takeaway"'),
    ('{"parameter": "Inventory Tracking", "current_manual": "Manual ledger / spreadsheets", '
     '"caldim_proposed": "Handheld RFID/Barcode scanner with WMS", "impact": "Zero latency & 99.8% accuracy"}',
     '{"parameter": "Parameter", "current_manual": "Current approach", "caldim_proposed": "Documented approach", '
     '"impact": "Documented impact only"}'),
    ('"Deep-dive into Inward QC step",', '"Explain a documented step",'),
    ('"How does offline scanning work?",', '"Show the documented workflow",'),
    ('"Show ERP sync architecture"', '"Show the documented architecture"'),
)


def scope_master_prompt(prompt, scope):
    """Neutralize product-specific examples and catalogs for a product chat."""
    for start, end, replacement in _BLOCKS:
        i = prompt.find(start)
        if i < 0:
            continue
        if end is None:
            j = prompt.find('\n', i)
            j = len(prompt) if j < 0 else j
        else:
            j = prompt.find(end, i)
            if j < 0:
                continue
            j += len(end)
        prompt = prompt[:i] + replacement + prompt[j:]
    for old, new in _SCHEMA_SAMPLES:
        prompt = prompt.replace(old, new)
    # The rendered schema carries the mermaid sample with literal newlines and quotes.
    prompt = _MERMAID_SAMPLE.sub(lambda _m: '"mermaid_code": "flowchart TD; A[Step 1] --> B[Step 2]",', prompt)
    prompt = prompt.replace('"product_name": "CAL Logistics (WMS + TMS)"', f'"product_name": "{scope.name}"')
    return prompt


_MERMAID_SAMPLE = re.compile(r'"mermaid_code": "flowchart TD.*?\bend",', re.S)


def _terms_for_other_products(scope):
    from apps.products.models import Product, ProductCapability
    from apps.products.product_chat import _aliases
    scoped = {a for a in _aliases(scope.name, scope.slug)}
    scoped_caps = {n.casefold() for n in ProductCapability.objects.filter(product_id=scope.id).values_list('name', flat=True)}
    names, caps = set(), set()
    for product in Product.objects.exclude(id=scope.id):
        names.update(a for a in _aliases(product.name, product.slug) if a not in scoped)
    for name in ProductCapability.objects.exclude(product_id=scope.id).values_list('name', flat=True):
        key = name.strip().casefold()
        if len(key) >= 8 and key not in scoped_caps:
            caps.add(key)
    return names, caps


def isolation_findings(instruction_text, scope):
    """Other products' names, aliases or capability names in system-authored instructions."""
    low = (instruction_text or '').casefold()
    names, caps = _terms_for_other_products(scope)
    found = [n for n in sorted(names) if re.search(r'(?<![\w])' + re.escape(n) + r'(?![\w])', low)]
    found += [c for c in sorted(caps) if c in low]
    return found
