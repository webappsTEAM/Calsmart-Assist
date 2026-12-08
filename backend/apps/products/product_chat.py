"""Product-specific chat: scope resolution, deterministic introduction and
out-of-scope detection.

Nothing here contains product knowledge. Every product statement is read from,
and labelled with, one of three sources: published knowledge documents associated
with the product by ID (``knowledge_structure``), capabilities whose evidence an
administrator approved (DATA-01, labelled verified), or the approved catalog row
and its capability records (labelled as catalog). Nothing is approved here.
"""
import re
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple

MAX_INTRO_CAPABILITIES = 5
MAX_SUGGESTIONS = 4


@dataclass(frozen=True)
class ProductScope:
    id: str
    name: str
    slug: str
    category: str

    def as_dict(self) -> dict:
        return {'id': self.id, 'name': self.name, 'slug': self.slug, 'category': self.category}


def chat_product(product_id):
    """The approved, active product a chat may be scoped to, or None."""
    from django.core.exceptions import ValidationError
    from apps.products.models import Product
    try:
        return Product.objects.filter(id=product_id, status='approved', is_active=True).first()
    except (ValidationError, ValueError, TypeError):
        return None


def scope_of(product) -> ProductScope:
    return ProductScope(str(product.id), product.name, product.slug, product.category or '')


def scope_for_conversation(conversation) -> Optional[ProductScope]:
    """Product scope of an ORM conversation or of a snapshot adapter."""
    product_id = getattr(conversation, 'product_id', None)
    if product_id is None and getattr(conversation, '_snapshot_only', False):
        product_id = getattr(conversation, 'product', None)
    if not product_id:
        return None
    from apps.products.models import Product
    product = Product.objects.filter(id=product_id).first()
    return scope_of(product) if product else None


def scope_available(scope: Optional[ProductScope]) -> bool:
    if scope is None:
        return True
    from apps.products.models import Product
    return Product.objects.filter(id=scope.id, status='approved', is_active=True).exists()


def short_name(name: str) -> str:
    """'CALems (Enterprise Management Suite)' -> 'CALems'."""
    return (name or '').split(' (', 1)[0].strip()


def _aliases(name: str, slug: str) -> Tuple[str, ...]:
    aliases = {(name or '').strip().casefold(), short_name(name).casefold()}
    slug = (slug or '').strip().casefold()
    # Only distinctive brand slugs; generic slugs such as "asset-management"
    # would match ordinary questions.
    if slug.startswith('cal'):
        aliases.add(slug)
        aliases.add(slug.replace('-', ' '))
    return tuple(a for a in aliases if len(a) >= 4)


def _mentions(text: str, alias: str) -> bool:
    return re.search(r'(?<![\w])' + re.escape(alias) + r'(?![\w])', text) is not None


def other_product_mentioned(text: str, scope: ProductScope, products: Iterable) -> Optional[ProductScope]:
    """An approved product, other than the scoped one, named in the visitor's text."""
    low = (text or '').casefold()
    scoped_aliases = set(_aliases(scope.name, scope.slug))
    for product in products:
        if str(product.id) == scope.id:
            continue
        for alias in _aliases(product.name, product.slug):
            if alias in scoped_aliases:
                continue
            if _mentions(low, alias):
                return scope_of(product)
    return None


def out_of_scope_response(scope: ProductScope, other: ProductScope) -> dict:
    """Deterministic redirect: no provider call and no product claims."""
    reply = (f"This conversation is focused on {short_name(scope.name)}. "
             f"To explore {short_name(other.name)}, please open its dedicated product chat. "
             f"I'm happy to keep answering questions about {short_name(scope.name)} here.")
    return {
        'reply': reply,
        'stage': 'discovery',
        'intent': 'product_scope_redirect',
        'context_state': {},
        'quick_replies': [],
        'roadmap': None,
        'knowledge_sources': [],
        'product_fit': {'status': 'not_applicable', 'title': 'Different product requested',
                        'message': 'The visitor asked about a different product.'},
        'product_scope': scope.as_dict(),
        'product_switch': other.as_dict(),
    }


def unavailable_response(scope: ProductScope) -> dict:
    return {
        'reply': (f"{short_name(scope.name)} information is not currently available for product chat. "
                  "You can continue in the general consultation."),
        'stage': 'discovery', 'intent': 'product_scope_unavailable', 'context_state': {},
        'quick_replies': [], 'roadmap': None, 'knowledge_sources': [],
        'product_fit': {'status': 'not_applicable', 'title': 'Product unavailable', 'message': ''},
        'product_scope': scope.as_dict(),
    }


def approved_documents(product) -> List:
    from apps.knowledge.models import KnowledgeDocument
    return list(KnowledgeDocument.objects.filter(product=product, is_active=True,
                                                 status__in=('approved', 'published')).order_by('title'))


def _first_clause(text: str, limit: int = 70) -> str:
    text = re.split(r'(?<=[.;:])\s', (text or '').strip(), maxsplit=1)[0].rstrip('.;:')
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(' ', 1)[0] + '…'


_LATEX = {'rightarrow': '→', 'to': '→', 'ge': '≥', 'geq': '≥', 'le': '≤', 'leq': '≤', 'times': '×', 'pm': '±'}


def _latex_text(expr: str) -> str:
    expr = re.sub(r'\\text\{([^}]*)\}', r'\1', expr)
    expr = re.sub(r'\\([a-z]+)', lambda m: _LATEX.get(m.group(1), ''), expr)
    return re.sub(r'\s+', ' ', expr.replace('{', '').replace('}', '').replace('--', '–')).strip()


def plain(text: str) -> str:
    """Display form of a verbatim passage: markup removed, wording unchanged."""
    text = re.sub(r'\$([^$]{1,60})\$', lambda m: _latex_text(m.group(1)), text or '')
    text = re.sub(r'[*`]+', '', text)
    text = re.sub(r'^\s*(?:[-•]|\|)\s*', '', text, flags=re.M)
    text = re.sub(r'\s*\|\s*', ' — ', text).strip(' —')
    return re.sub(r'\s+', ' ', text).strip()


def _shorten(text: str, limit: int) -> str:
    text = plain(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    sentence = cut.rfind('. ')
    return (cut[:sentence + 1] if sentence > limit // 2 else cut.rsplit(' ', 1)[0] + '…')


@dataclass(frozen=True)
class _Named:
    name: str = ''
    title: str = ''


@dataclass(frozen=True)
class EvidenceView:
    """Uniform view of one reviewed capability passage, whichever DATA-01 route validated it."""
    id: str
    capability_id: str
    capability: _Named
    document: _Named
    section: str
    excerpt: str
    limitations: str


def reviewed_evidence(product) -> List[EvidenceView]:
    """Every capability of one product that passes DATA-01 now, one passage each.

    Uses ``load_approved_catalog``: administrator-approved evidence records and
    records meeting the original strict rule (document reference plus verbatim text).
    """
    from apps.ai.recommendation_planning import load_approved_catalog
    from apps.products.models import CapabilityEvidence, ProductCapability
    entry = next(iter(load_approved_catalog(product_ids=[product.id])), None)
    if entry is None:
        return []
    names = dict(ProductCapability.objects.filter(id__in=[c.id for c in entry.capabilities]).values_list('id', 'name'))
    sections = {}
    for ev in CapabilityEvidence.objects.filter(capability_id__in=list(names), status='approved', is_active=True):
        sections.setdefault((str(ev.capability_id), ev.excerpt.strip()), ev.section)
    views = []
    for cap in entry.capabilities:
        name = next((n for pk, n in names.items() if str(pk) == cap.id), '')
        views.append(EvidenceView(id=cap.id, capability_id=cap.id, capability=_Named(name=name),
                                  document=_Named(title=cap.document_title),
                                  section=sections.get((cap.id, cap.description), ''),
                                  excerpt=cap.description, limitations=cap.limitations or ''))
    return views


def capability_count(product) -> int:
    return product.capabilities.filter(is_active=True).count()


_WORKFLOW_HINTS = ('→', '->', 'stage', 'workflow', 'lifecycle', 'pipeline', 'wizard')


# --- Document-derived product knowledge for product chat -----------------------------------
#
# Customer-facing content comes from three labelled sources only:
#   documented - published CALDIM product documents associated with the product;
#   verified   - capabilities whose evidence an administrator approved (DATA-01);
#   catalog    - the approved product catalog record.
# Nothing is generated by a provider, and nothing undocumented is filled in.

_CODE_TOKEN = re.compile(r'[a-z]+\.[a-z]+|/|_|\([a-z][\w./ ,]*\)')
_DETAIL_CUES = ('detail', 'in depth', 'in-depth', 'elaborate', 'complete', 'everything', 'fully', 'thorough',
                'step by step', 'step-by-step', 'explain all', 'all modules', 'each module', 'every module', 'full')
_VISUAL_CUES = ('diagram', 'visual', 'draw', 'chart', 'flowchart', 'map', 'show the', 'show me')
_ORDINALS = {'first': 1, '1st': 1, 'second': 2, '2nd': 2, 'third': 3, '3rd': 3, 'fourth': 4, '4th': 4,
             'fifth': 5, '5th': 5, 'sixth': 6, '6th': 6, 'seventh': 7, '7th': 7, 'eighth': 8, '8th': 8,
             'ninth': 9, '9th': 9, 'tenth': 10, '10th': 10, 'last': -1, 'final': -1}


def _knowledge(product):
    from apps.products.knowledge_structure import product_knowledge
    return product_knowledge(product)


CATALOG_SOURCE = 'CALDIM product catalog'


def module_groups(knowledge, product=None) -> List[Tuple[str, list]]:
    """Modules grouped by source document, functional descriptions before code-level references.

    When no published document describes modules, the catalog's module *names* are used and
    labelled as catalog information. Unreviewed catalog descriptions are never repeated; a
    module's text comes only from an administrator-approved evidence excerpt.
    """
    from apps.products.knowledge_structure import ModuleItem
    if not knowledge.modules and product is not None:
        from apps.products.evidence import eligible_evidence
        approved = eligible_evidence([product.id])
        caps = list(product.capabilities.filter(is_active=True).order_by('name'))
        items = []
        for c in caps:
            ev = (approved.get(c.id) or [None])[0]
            text = ev.excerpt.strip() if ev is not None else ''
            items.append(ModuleItem(title=c.name, summary=text, detail=text,
                                    source=ev.document.title if ev is not None else CATALOG_SOURCE,
                                    document_title=CATALOG_SOURCE))
        return [(CATALOG_SOURCE, items)] if items else []
    groups = {}
    for item in knowledge.modules:
        groups.setdefault(item.document_title, []).append(item)

    def code_share(items):
        return sum(1 for i in items if _CODE_TOKEN.search(i.title)) / max(1, len(items))
    return sorted(groups.items(), key=lambda g: (code_share(g[1]), -len(g[1])))


def ordered_modules(knowledge, product=None) -> list:
    return [item for _, items in module_groups(knowledge, product) for item in items]


def _booth_line() -> str:
    try:
        from apps.expo.branding import event_branding
        booth = event_branding().booth_number
        if booth:
            return f' at Booth {booth}'
    except Exception:  # branding is optional for the answer
        pass
    return ''


def _mermaid_label(text: str, limit: int = 58) -> str:
    from apps.products.knowledge_structure import plain_text
    text = re.sub(r'[\[\]{}()<>|"`;#&\\]', ' ', plain_text(text))
    text = re.sub(r'\s+', ' ', text).strip()
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0] + '…'


def workflow_visual(product_name: str, section, steps) -> Optional[dict]:
    """Mermaid flow of documented, ordered steps only; no invented branches."""
    labels = [label for label in (_mermaid_label(s) for s in steps) if label]
    if len(labels) < 3:
        return None
    nodes = '\n'.join(f'  S{i}["{label}"]' for i, label in enumerate(labels, 1))
    edges = '\n'.join(f'  S{i} --> S{i + 1}' for i in range(1, len(labels)))
    return {
        'should_generate': True, 'type': 'workflow', 'format': 'mermaid',
        'title': f'{product_name}: {section.title}', 'subtitle': 'Documented workflow',
        'description': f'Steps in the order documented in {section.document_title}.',
        'mermaid_code': f'flowchart TD\n{nodes}\n{edges}', 'evidence_badge': 'From CALDIM product documentation',
        'is_verified': False, 'key_takeaways': [], 'follow_up_questions': [], 'metrics': [],
    }


def components_visual(product_name: str, sections) -> Optional[dict]:
    """Documented technology layers and their named components; connections are not drawn."""
    from apps.products.knowledge_structure import list_items
    blocks = []
    for n, s in enumerate(sections[:6], 1):
        names = [_mermaid_label(item, 40) for item, _ in list_items(s.body)][:6]
        names = names or [_mermaid_label(c.title, 40) for c in s.children if not c.excluded_reason][:6]
        names = [x for x in names if x] or [_mermaid_label(s.title, 40)]
        inner = '\n'.join(f'    L{n}C{i}["{label}"]' for i, label in enumerate(names, 1))
        blocks.append(f'  subgraph L{n}["{_mermaid_label(s.title, 40)}"]\n{inner}\n  end')
    if len(blocks) < 2:
        return None
    return {
        'should_generate': True, 'type': 'architecture', 'format': 'mermaid',
        'title': f'{product_name}: documented technology layers', 'subtitle': 'Components as documented',
        'description': 'Layers and components named in the product documentation. Connections between them are '
                       'not drawn because the documentation does not specify them here.',
        'mermaid_code': 'flowchart TB\n' + '\n'.join(blocks), 'evidence_badge': 'From CALDIM product documentation',
        'is_verified': False, 'key_takeaways': [], 'follow_up_questions': [], 'metrics': [],
    }


def _source(section) -> str:
    return f'_Source: {section.document_title} — {section.raw_title}_'


def _first_with_steps(sections):
    from apps.products.knowledge_structure import steps_of
    for s in sections:
        steps = steps_of(s)
        if len(steps) >= 3:
            return s, steps
    return (sections[0], []) if sections else (None, [])


def suggested_questions(product, entry=None, evidence=None, knowledge=None, exclude=()) -> List[str]:
    """Product-specific questions drawn from what the documentation actually covers."""
    name = short_name(product.name)
    k = _knowledge(product) if knowledge is None else knowledge
    modules = ordered_modules(k, product)
    questions = []
    if modules:
        questions.append(f'Explain all {name} modules')
        questions.append(f'Explain the {modules[0].title} module')
    if k.of_kind('workflow'):
        questions.append(f'How does the {name} workflow operate?')
    if k.of_kind('technology') or k.of_kind('architecture'):
        questions.append(f'What technology and architecture does {name} use?')
    if len(modules) > 1:
        questions.append(f'Explain the {modules[1].title} module')
    questions.append(f'What problems does {name} solve?')
    questions.append(f'Can {name} integrate with my existing systems?')
    seen, out = set(), []
    for q in questions:
        if q not in seen and q not in exclude:
            seen.add(q)
            out.append(q)
    return out[:MAX_SUGGESTIONS + 1]


def _bullets(items) -> str:
    return '\n'.join(f'- {item}' for item in items)


def introduction_payload(product) -> dict:
    """Structured product introduction with no provider call."""
    from apps.products.knowledge_structure import list_items
    name = short_name(product.name)
    k = _knowledge(product)
    evidence = reviewed_evidence(product)
    sections = []

    def add(key, title, summary, detail='', sources=()):
        if (summary or '').strip() or (detail or '').strip():
            sections.append({'key': key, 'title': title, 'summary': (summary or '').strip(),
                             'detail': (detail or '').strip(), 'sources': sorted(set(sources))})

    # A document's own opening text (under its title) is overview material too.
    overview_docs = [s for s in k.of_kind('overview') + k.of_kind('document') if s.body.strip()]
    overview = _shorten(product.description, 420) if (product.description or '').strip() else ''
    if overview:
        detail = '\n\n'.join(f'{s.summary(600)}\n{_source(s)}' for s in overview_docs[:2])
    elif overview_docs:
        overview = overview_docs[0].summary(420)
        detail = '\n\n'.join(f'{s.summary(600)}\n{_source(s)}' for s in overview_docs[1:3])
    else:
        detail = ''
    add('overview', 'Product overview', overview, detail, [s.document_title for s in overview_docs[:2]])

    problems = [p.strip() for p in (product.supported_problems or []) if isinstance(p, str) and p.strip()]
    problem_docs = [s for s in k.of_kind('problems') if s.body.strip() or s.children]
    industries = [i for i in (product.industries or []) if isinstance(i, str) and i.strip()]
    summary = _bullets(problems) if problems else (problem_docs[0].summary(400) if problem_docs else '')
    detail = '\n\n'.join(f'{s.summary(700)}\n{_source(s)}' for s in problem_docs[:2])
    if industries:
        detail = (detail + '\n\n' if detail else '') + '**Target industries:** ' + ', '.join(industries)
    add('problems', 'Problems addressed', summary, detail, [s.document_title for s in problem_docs[:2]])

    groups = module_groups(k, product)
    listed = []
    catalog_caps = list(product.capabilities.filter(is_active=True).order_by('name'))
    if groups:
        first_doc, first = groups[0]
        listed = [m.title for m in first]
        lead = (f'The {name} documentation describes {len(first)} modules:' if first_doc != CATALOG_SOURCE
                else f'The {name} product catalog lists {len(first)} modules:')
        summary = (lead + '\n' + _bullets(
            [f'**{m.title}** — {_shorten(m.summary, 170)}' if m.summary else f'**{m.title}**' for m in first]))
        detail_parts = [f'_Source: {first_doc}_']
        for doc, items in groups[1:]:
            detail_parts.append(f'**Also documented in {doc}:**\n' + _bullets(
                [f'**{m.title}** — {_shorten(m.summary, 150)}' if m.summary else f'**{m.title}**' for m in items]))
            listed += [m.title for m in items]
        add('modules', 'Main modules', summary, '\n\n'.join(detail_parts), [doc for doc, _ in groups])

    cap_lines = [f'**{ev.capability.name}** — {_shorten(ev.excerpt, 200)} _(verified against reviewed documentation)_'
                 for ev in evidence]
    feature_docs = [s for s in k.of_kind('features') if s.body.strip() or s.children]
    for s in feature_docs[:3]:
        named = list_items(s.body)
        if named:
            cap_lines += [f'**{n}** — {_shorten(d, 160)}' if d else f'**{n}**' for n, d in named[:8]]
        else:
            cap_lines.append(f'**{s.title}** — {s.summary(220)}')
    catalog_lines = ([f'**{c.name}** — {_shorten(c.description, 160)}' for c in catalog_caps]
                     if groups and groups[0][0] != CATALOG_SOURCE else [])
    if cap_lines:
        add('capabilities', 'Key capabilities', _bullets(cap_lines),
            ('**From the product catalog:**\n' + _bullets(catalog_lines)) if catalog_lines else '',
            [s.document_title for s in feature_docs[:3]])
    elif catalog_lines:
        add('capabilities', 'Key capabilities', _bullets(catalog_lines), '_Source: CALDIM product catalog_',
            ['CALDIM product catalog'])

    workflow_sections = k.of_kind('workflow')
    flow, steps = _first_with_steps(workflow_sections)
    visual = None
    if flow is not None:
        if steps:
            summary = f'**{flow.title}**\n' + '\n'.join(f'{i}. {_shorten(st, 200)}' for i, st in enumerate(steps, 1))
            visual = workflow_visual(name, flow, steps)
        else:
            summary = f'**{flow.title}** — {flow.summary(400)}'
        others = [s for s in workflow_sections if s is not flow][:6]
        detail = _source(flow) + ('\n\n**Other documented workflows:**\n' + _bullets(
            [f'**{s.title}** — {s.summary(160)}' for s in others]) if others else '')
        add('workflow', 'How the product works', summary, detail, [s.document_title for s in [flow] + others])

    arch = [s for s in k.of_kind('architecture') if s.body.strip() or s.children]
    tech = k.of_kind('technology')
    if arch or tech:
        summary = arch[0].summary(420) if arch else ''
        tech_lines = []
        for t in tech[:2]:
            kids = [c for c in t.children if not c.excluded_reason]
            if kids:
                tech_lines += [f'**{c.title}** — {c.summary(200)}' for c in kids[:8]]
            else:
                named = list_items(t.body)
                tech_lines += ([f'**{n}** — {_shorten(d, 180)}' for n, d in named[:8]] or [t.summary(300)])
        if not summary and tech_lines:
            summary, tech_lines = _bullets(tech_lines[:4]), tech_lines[4:]
        add('architecture', 'Architecture and technologies', summary, _bullets(tech_lines) if tech_lines else '',
            [s.document_title for s in (arch[:1] + tech[:2])])

    for key, kinds, title in (('use_cases', ('use_cases',), 'Business use cases'),
                              ('io', ('inputs', 'outputs'), 'Inputs and outputs'),
                              ('benefits', ('benefits',), 'Business benefits')):
        found = [s for kind in kinds for s in k.of_kind(kind) if s.body.strip() or s.children]
        if found:
            add(key, title, found[0].display(420), '\n\n'.join(
                [_source(found[0])] + [f'**{s.title}** — {s.display(260)}\n{_source(s)}' for s in found[1:4]]),
                [s.document_title for s in found[:4]])
            if key == 'use_cases':
                sections[-1]['summary'] += ('\n\n_Examples as described in CALDIM documentation, '
                                            'not named customer implementations._')

    limit_lines = [f'{s.summary(260)} ({s.document_title})' for s in k.of_kind('limitations')[:3]]
    limit_lines += [ev.limitations.strip() for ev in evidence if (ev.limitations or '').strip()][:3]
    if limit_lines:
        add('limitations', 'Documented limitations', _bullets(limit_lines), '')

    questions = suggested_questions(product, knowledge=k)
    add('explore', 'Explore further', _bullets(questions), '')

    note = (f'This chat covers {name} only. Information comes from CALDIM\'s published {name} documentation and '
            'product catalog; capabilities marked as verified have been checked against reviewed documentation. '
            f'Pricing, timelines and fit with your specific systems need confirmation from the CALDIM team{_booth_line()}.')
    if not k.documents:
        note = (f'Detailed {name} documentation has not been published yet, so this introduction uses the product '
                f'catalog. The CALDIM team can share more{_booth_line()}. ') + note
    header = ' · '.join(x for x in ((product.category or '').strip(), (product.tagline or '').strip()) if x)
    parts = [f'Welcome to the **{product.name}** product chat.'] + ([header] if header else [])
    for s in sections:
        parts.append(f'### {s["title"]}\n\n{s["summary"]}' + (f'\n\n{s["detail"]}' if s['detail'] else ''))
    parts.append(note)
    sources = ['Approved CALDIM Product Catalog'] + sorted({f'Doc: {t}' for _, t in k.documents} |
                                                           {f'Doc: {ev.document.title}' for ev in evidence})
    return {
        'reply': '\n\n'.join(parts), 'quick_replies': questions[:MAX_SUGGESTIONS], 'knowledge_sources': sources,
        'product_introduction': {'title': f'Welcome to the {product.name} product chat.', 'header': header, 'sections': sections, 'note': note},
        'speech_text': _intro_speech(product, sections, k),
        'visual_representation': visual,
        'product_context': {'listed_modules': listed, 'last_module': '', 'last_topic': 'introduction'},
    }


def _intro_speech(product, sections, knowledge) -> str:
    """Natural narration of the displayed introduction: no markdown, sources or table cells."""
    from apps.products.knowledge_structure import plain_text, summarize
    parts = [f'Welcome to the {product.name} product chat.']
    overview = next((s for s in sections if s['key'] == 'overview'), None)
    if overview:
        parts.append(summarize(overview['summary'], 320))
    problems = [p.strip() for p in (product.supported_problems or []) if isinstance(p, str) and p.strip()][:3]
    if len(problems) > 1:
        parts.append(f'It is designed to address {", ".join(problems[:-1])} and {problems[-1]}.')
    elif problems:
        parts.append(f'It is designed to address {problems[0]}.')
    modules = ordered_modules(knowledge, product)
    if len(modules) > 1:
        first = [m.title for m in modules[:3]]
        parts.append(f'The documentation describes {len(modules)} modules, including {", ".join(first[:-1])} and {first[-1]}.')
    elif modules:
        parts.append(f'The documentation describes the {modules[0].title} module.')
    parts.append('You can open each section on screen to read more, or ask me about any module, the workflow or the technology.')
    return plain_text(' '.join(parts))


def build_introduction(product, entry=None, documents=None, evidence=None) -> Tuple[str, List[str], List[str]]:
    """Backward-compatible (reply, suggested questions, knowledge sources)."""
    payload = introduction_payload(product)
    return payload['reply'], payload['quick_replies'], payload['knowledge_sources']


# --- Follow-up answers -------------------------------------------------------------------------

_TOPICS = (
    ('financial', ('price', 'pricing', 'cost', 'costs', 'roi', 'payback', 'saving', 'savings', 'budget',
                   'licence', 'license', 'timeline', 'how long', 'duration', 'weeks', 'months')),
    ('integration', ('integrat', ' api', 'erp', 'sap', 'connect', 'sync', 'webhook', 'existing system')),
    ('limitations', ('limitation', 'limits', 'cannot', "can't", 'not support', 'drawback', 'weakness', 'gap')),
    ('compare', ('compare', 'comparison', 'difference between', 'versus', ' vs ')),
    ('technology', ('technology', 'technologies', 'tech stack', 'stack', 'framework', 'database', 'language',
                    'built with', 'built on')),
    ('architecture', ('architecture', 'infrastructure', 'deploy', 'cloud', 'on-prem', 'hosting', 'security',
                      'components', 'system design')),
    ('workflow', ('workflow', 'how does it work', 'how it works', 'how does', 'process', 'approval', 'flow',
                  'steps', 'stage', 'lifecycle', 'pipeline', 'operate')),
    ('roles', ('role', 'who uses', 'users', 'permission', 'access control')),
    ('reports', ('report', 'dashboard', 'analytics', 'kpi')),
    ('io', ('input', 'output', 'produce', 'generate', 'export')),
    ('use_cases', ('use case', 'practical example', 'example', 'scenario', 'real world', 'real-world')),
    ('benefits', ('benefit', 'advantage', 'value', 'why choose', 'why should')),
    ('modules', ('module', 'feature', 'capabilit', 'function', 'what can')),
    ('suitability', ('solve my', 'suitable', 'fit for', 'right for', 'my business', 'my problem', 'industry',
                     'industries', 'will this', 'would this', 'customi')),
    ('overview', ('what is', 'overview', 'about', 'problem', 'why', 'complete product', 'everything about')),
)
_TOPIC_KINDS = {
    'technology': ('technology',), 'architecture': ('architecture', 'technology'),
    'roles': ('roles',), 'reports': ('reports',), 'io': ('inputs', 'outputs'), 'use_cases': ('use_cases',),
    'benefits': ('benefits',), 'limitations': ('limitations',), 'integration': ('integrations',),
}
_TOPIC_NAMES = {
    'technology': 'the technology stack', 'architecture': 'the system architecture', 'roles': 'user roles',
    'reports': 'reports and analytics', 'io': 'inputs and outputs', 'use_cases': 'practical use cases',
    'benefits': 'business benefits', 'limitations': 'specific limitations', 'integration': 'integrations',
}
_STOP = set('what does do the and for with this that how can are is it its of to in a an my me our your about you '
            'show tell explain please which there their have has will would could should module modules detail '
            'detailed'.split())


def question_topic(question: str) -> str:
    low = ' ' + (question or '').casefold() + ' '
    for topic, cues in _TOPICS:
        if any(cue in low for cue in cues):
            return topic
    return 'general'


def _words(text: str) -> set:
    return {w for w in re.findall(r'[a-z0-9]+', (text or '').casefold()) if len(w) > 2 and w not in _STOP}


def rank_evidence(evidence, question: str, topic: str, limit: int = 3) -> List:
    wanted = _words(question)
    scored = []
    for index, ev in enumerate(evidence):
        score = len(wanted & _words(f'{ev.capability.name} {ev.section} {ev.excerpt}'))
        if topic == 'workflow' and any(h in ev.excerpt.lower() for h in _WORKFLOW_HINTS):
            score += 2
        scored.append((score, -index, ev))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [ev for score, _, ev in scored if score > 0][:limit]


def _evidence_block(ev, limit: int = 420) -> str:
    source = ev.document.title + (f' — {ev.section}' if ev.section else '')
    lines = [f'- **{ev.capability.name}** _(verified)_: {_shorten(ev.excerpt, limit)}', f'  _Source: {source}_']
    if (ev.limitations or '').strip():
        lines.append(f'  _Documented limitation: {ev.limitations.strip()}_')
    return '\n'.join(lines)


def referenced_module(question: str, modules, context=None):
    """The module a follow-up refers to: by ordinal, by number, by name, or 'that module'."""
    if not modules:
        return None
    low = (question or '').casefold()
    context = context or {}
    by_title = {m.title: m for m in modules}
    listed = [by_title[t] for t in context.get('listed_modules') or [] if t in by_title] or list(modules)
    index = None
    m = re.search(r'\b(?:module|number|no\.?|item)\s*#?\s*(\d{1,2})\b', low)
    if m:
        index = int(m.group(1))
    else:
        for word, value in _ORDINALS.items():
            if re.search(rf'\b{word}\b', low) and re.search(r'\b(module|one|item|component)\b', low):
                index = value
                break
    if index is not None:
        if index == -1:
            return listed[-1]
        if 1 <= index <= len(listed):
            return listed[index - 1]
    wanted = _words(question)
    best, best_score = None, 0
    for item in modules:
        words = _words(item.title)
        overlap = len(wanted & words)
        if words and (overlap >= 2 or overlap / len(words) >= 0.6) and overlap > best_score:
            best, best_score = item, overlap
    if best is not None:
        return best
    if re.search(r'\b(that|this|the same) (module|one|component)\b', low) and context.get('last_module'):
        return by_title.get(context['last_module'])
    return None


def _shorten_md(text: str, limit: int) -> str:
    from apps.products.knowledge_structure import shorten_markdown
    if len(text) <= limit:
        return text
    return shorten_markdown(text, limit) + '\n\nAsk me to explain it in detail for the complete description.'


def answer_product_question(product, question: str, evidence=None, preferred_ids=(), context=None) -> dict:
    """Customer-facing answer from published documentation, verified evidence and the catalog only.

    No provider prose is shown. Pricing, timelines and financial benefits are never
    stated because the documentation does not record them.
    """
    from apps.products.knowledge_structure import plain_text, search_sections, steps_of, summarize
    name = short_name(product.name)
    k = _knowledge(product)
    evidence = reviewed_evidence(product) if evidence is None else list(evidence)
    topic = question_topic(question)
    low = (question or '').casefold()
    detailed = any(cue in low for cue in _DETAIL_CUES)
    wants_visual = any(cue in low for cue in _VISUAL_CUES)
    modules = ordered_modules(k, product)
    context = dict(context or {})
    lines, used, visual = [], [], None
    listed, last_module, next_module = list(context.get('listed_modules') or []), context.get('last_module', ''), ''
    unavailable = (f'The published {name} documentation does not describe {{what}}. '
                   f'The CALDIM team can confirm this for your requirement{_booth_line()}.')
    target = None if topic in ('financial', 'compare') else referenced_module(question, modules, context)
    if target is not None and topic in ('workflow', 'technology', 'architecture', 'integration') \
            and not re.search(r'\b(module|component|one)\b', low):
        target = None

    if topic == 'financial':
        lines.append(f'Pricing, implementation timelines and financial returns for {name} are not part of the '
                     'published product documentation, so I will not estimate them. CALDIM\'s team can prepare '
                     f'them for your specific scope{_booth_line()}.')
    elif target is not None:
        lines.append(f'### {target.title}')
        if target.detail:
            lines.append(target.detail if detailed else _shorten_md(target.detail, 1800))
            lines.append(f'_Source: {target.source}_')
        if target.document_title == CATALOG_SOURCE:
            related_docs = search_sections(k, target.title, limit=2)
            if not target.detail:
                lines.append(f'{target.title} is listed as a {name} module in the CALDIM product catalog.' +
                             ('' if related_docs else ' Its detailed description is not yet part of the published '
                              f'documentation; the CALDIM team can explain it{_booth_line()}.'))
            for s in related_docs:
                lines.append(f'**Related documentation — {s.title}:** {s.display(500)}\n{_source(s)}')
                used.append(s)
        related = [s for s in k.of_kind('workflow') if len(_words(target.title) & _words(s.full_text())) >= 2][:2]
        if related:
            lines.append('It is referred to in these documented workflows: ' +
                         ', '.join(f'**{s.title}**' for s in related) + '.')
        last_module = target.title
        position = next((i for i, m in enumerate(modules) if m.title == target.title), -1)
        if 0 <= position < len(modules) - 1:
            next_module = modules[position + 1].title
        picked = rank_evidence(evidence, target.title, 'modules', limit=2)
        if picked:
            lines.append('**Verified capabilities:**')
            lines.extend(_evidence_block(ev) for ev in picked)
    elif topic in ('modules', 'compare') and modules:
        groups = module_groups(k, product)
        listed = []
        if topic == 'compare':
            lines.append(f'Here is how the documented {name} modules compare:')
            for doc, items in groups:
                lines.append('| Module | What it covers |\n| --- | --- |\n' + '\n'.join(
                    f'| {m.title} | {_shorten(m.summary, 180).replace("|", "/")} |' for m in items))
                lines.append(f'_Source: {doc}_')
                listed += [m.title for m in items]
        else:
            total = sum(len(items) for _, items in groups)
            lines.append(f'The {name} {"product catalog lists" if groups[0][0] == CATALOG_SOURCE else "documentation describes"} {total} modules' +
                         (' across the following references.' if len(groups) > 1 else '.'))
            for doc, items in groups:
                if len(groups) > 1:
                    lines.append(f'**{doc}**')
                start = len(listed) + 1
                if detailed:
                    lines.append('\n\n'.join(f'#### {i}. {m.title}\n{m.summary if len(m.detail) > 900 else m.detail}'
                                             for i, m in enumerate(items, start)))
                else:
                    lines.append('\n'.join(f'{i}. **{m.title}** — {_shorten(m.summary, 150)}' if m.summary
                                           else f'{i}. **{m.title}**' for i, m in enumerate(items, start)))
                verified_sources = sorted({m.source for m in items if m.source and m.source != doc})
                lines.append(f'_Source: {"; ".join(verified_sources) if verified_sources else doc}_')
                listed += [m.title for m in items]
            lines.append('Ask about any module by name or number for its full documented description.')
        picked = rank_evidence(evidence, question, topic)
        if picked:
            lines.append('**Verified capabilities:**')
            lines.extend(_evidence_block(ev) for ev in picked)
    elif topic == 'workflow':
        flows = k.of_kind('workflow')
        specific = _words(question) - {'workflow', 'work', 'works', 'process', 'operate', 'flow', 'product'}
        chosen = search_sections(k, question, kinds=('workflow',), limit=1) if specific else []
        flow, steps = (chosen[0], steps_of(chosen[0])) if chosen else _first_with_steps(flows)
        picked = rank_evidence(evidence, question, topic) if flow is None else []
        if flow is None and picked:
            lines.append('**Verified capabilities:**')
            lines.extend(_evidence_block(ev) for ev in picked)
        elif flow is None:
            lines.append(unavailable.format(what='an end-to-end workflow'))
        else:
            lines.append(f'### {flow.title}')
            if steps:
                lines.append('\n'.join(f'{i}. {_shorten(st, 260 if detailed else 200)}' for i, st in enumerate(steps, 1)))
                visual = workflow_visual(name, flow, steps)
            if detailed or not steps:
                lines.append(flow.full_text(3500) if detailed else flow.summary(600))
            lines.append(_source(flow))
            others = [s for s in flows if s is not flow][:6]
            if others:
                lines.append('Other documented workflows: ' + ', '.join(f'**{s.title}**' for s in others) + '.')
            used.append(flow)
    elif topic in _TOPIC_KINDS:
        found = [s for kind in _TOPIC_KINDS[topic] for s in k.of_kind(kind) if s.body.strip() or s.children]
        for s in found[:3 if detailed else 2]:
            lines.append(f'### {s.title}')
            if topic in ('technology', 'architecture'):
                lines.append(s.full_text(2500 if detailed else 1100))
            else:
                lines.append(s.full_text(2000) if detailed else s.display(500))
            lines.append(_source(s))
        if topic == 'architecture' or (topic == 'technology' and wants_visual):
            visual = components_visual(name, k.of_kind('technology') or found)
        picked = rank_evidence(evidence, question, topic)
        if picked:
            lines.append('**Verified capabilities:**')
            lines.extend(_evidence_block(ev) for ev in picked)
        if not found and not picked:
            lines.append(unavailable.format(what=_TOPIC_NAMES[topic]))
        if topic == 'integration':
            lines.append(f'Whether {name} can connect to your specific systems needs a feasibility review by '
                         'CALDIM engineering; tell me which systems you use and the team can assess them.')
        if topic == 'limitations':
            limits = [ev for ev in evidence if (ev.limitations or '').strip()]
            if limits:
                lines.append('Limitations recorded during documentation review:\n' + '\n'.join(
                    f'- **{ev.capability.name}:** {ev.limitations.strip()}' for ev in limits[:5]))
        used += found[:3]
    elif topic == 'suitability':
        problems = [p for p in (product.supported_problems or []) if isinstance(p, str) and p.strip()]
        industries = [i for i in (product.industries or []) if isinstance(i, str) and i.strip()]
        lines.append(f'To judge whether {name} fits, I need to understand your situation: which process you want '
                     'to improve, the volumes involved, and which systems you use today.')
        if problems:
            lines.append(f'{name} is designed for problems such as:\n' + _bullets(problems[:5]))
        if industries:
            lines.append('Documented target industries: ' + ', '.join(industries) + '.')
        relevant = [m for m in modules if len(_words(m.title + ' ' + m.summary) & _words(question)) >= 2][:4]
        if relevant:
            lines.append('Modules that relate to what you described:\n' + _bullets(
                [f'**{m.title}** — {_shorten(m.summary, 160)}' for m in relevant]))
        lines.append(f'A final fit assessment needs CALDIM\'s team{_booth_line()}.')
    else:
        if topic == 'overview' or not _words(question):
            if (product.description or '').strip():
                lines.append(f'**{name} overview:** ' + _shorten(product.description, 500))
            for s in [s for s in k.of_kind('overview') if s.body.strip()][:2 if detailed else 1]:
                lines.append(s.full_text(2000) if detailed else s.display(600))
                lines.append(_source(s))
                used.append(s)
            problems = [p for p in (product.supported_problems or []) if isinstance(p, str) and p.strip()]
            if problems:
                lines.append('**Business problems it addresses:**\n' + _bullets(problems[:5]))
            if detailed and modules:
                lines.append(f'**Modules ({len(modules)}):** ' + ', '.join(m.title for m in modules))
                listed = [m.title for m in modules]
        else:
            found = search_sections(k, question, limit=3 if detailed else 2)
            for s in found:
                lines.append(f'### {s.title}')
                lines.append(s.full_text(2000) if detailed else s.display(600))
                lines.append(_source(s))
            used += found
            picked = rank_evidence(evidence, question, topic)
            if picked:
                lines.append('**Verified capabilities:**')
                lines.extend(_evidence_block(ev) for ev in picked)
            if not found and not picked:
                lines.append(unavailable.format(what='this specific point'))
    if not k.documents and topic != 'financial':
        lines.append(f'Detailed {name} documentation has not been published yet, so I can only share the catalog '
                     f'overview. The CALDIM team can provide details{_booth_line()}.')

    reply = '\n\n'.join(line for line in lines if line and line.strip())
    sources = sorted({f'Doc: {s.document_title}' for s in used} |
                     ({f'Doc: {target.document_title}'} if target is not None and topic != 'financial' else set()))
    if not sources:
        sources = ['Approved CALDIM Product Catalog']
    follow = [f'Explain the {next_module} module'] if next_module else []
    follow += [q for q in suggested_questions(product, knowledge=k, exclude=(question,)) if q not in follow]
    speech = summarize(plain_text(re.sub(r'_Source:[^\n]*_', '', reply)), 700)
    return {'reply': reply, 'knowledge_sources': sources, 'quick_replies': follow[:MAX_SUGGESTIONS],
            'answer_topic': topic,
            'evidence_ids': [str(ev.id) for ev in evidence if str(ev.capability_id) in set(preferred_ids)],
            'visual_representation': visual, 'speech_text': speech,
            'product_context': {'listed_modules': listed, 'last_module': last_module, 'last_topic': topic}}


def introduction_metadata(product, quick_replies, sources, payload=None) -> dict:
    meta = {
        'quick_replies': quick_replies, 'sequence_number': 1, 'is_initial_greeting': True,
        'is_product_introduction': True, 'product_scope': scope_of(product).as_dict(),
        'knowledge_sources': sources, 'intent': 'caldim_product_inquiry',
    }
    if payload:
        for key in ('product_introduction', 'speech_text', 'product_context', 'visual_representation'):
            if payload.get(key):
                meta[key] = payload[key]
    return meta
