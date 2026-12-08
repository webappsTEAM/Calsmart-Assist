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


def suggested_questions(product, entry=None, evidence=None, knowledge=None, exclude=(), understanding=None,
                        context=None) -> List[str]:
    """Contextual questions drawn from what the documentation actually covers."""
    from apps.products.product_understanding import understand
    u = understanding or understand(product, knowledge=knowledge)
    name = u.name
    context = context or {}
    questions = []
    last = context.get('last_module') or ''
    caps = u.capabilities or u.components
    if last:
        questions.append(f'Give me an example of {last}')
    if caps:
        questions.append(f'Explain all {name} capabilities')
        questions.extend(f'Explain the {c.title} capability' for c in caps[:2] if c.title != last)
    if u.workflows:
        questions.append(f'How does the {name} workflow operate?')
    if u.technology or u.architecture or u.components:
        questions.append(f'What technology and architecture does {name} use?')
    if u.limitations:
        questions.append(f'What are the limitations of {name}?')
    questions.append(f'Can {name} solve my business problem?')
    seen, out = set(), []
    for q in questions:
        if q not in seen and q not in exclude:
            seen.add(q)
            out.append(q)
    return out[:MAX_SUGGESTIONS + 1]


def _bullets(items) -> str:
    return '\n'.join(f'- {item}' for item in items)


def _intro_sections(plan, name) -> List[dict]:
    keys = {f'What is {name}?': 'overview', 'What problems does it solve?': 'problems',
            'What can you do with it?': 'capabilities', 'How does it work?': 'workflow', 'Who can use it?': 'audience',
            'Good to know': 'limitations', 'Explore further': 'explore'}
    return [{'key': keys.get(heading, 'note'), 'title': heading, 'summary': body, 'detail': '', 'sources': []}
            for heading, body in plan.blocks if heading]


def introduction_payload(product) -> dict:
    """Consultant-style product introduction composed from published documentation; no provider call."""
    from apps.products.product_understanding import introduction_plan, render, safe_reply, speech_for, understand
    u = understand(product)
    plan = introduction_plan(u)
    greeting = f'Welcome to the **{product.name}** product chat.'
    header = ' · '.join(x for x in ((product.category or '').strip(), (product.tagline or '').strip()) if x)
    reply = safe_reply(render(plan, greeting + (f'\n\n_{header}_' if header else '')))
    questions = suggested_questions(product, understanding=u)
    note = (f'This chat covers {u.name} only. Pricing, timelines and fit with your specific systems need '
            f'confirmation from the CALDIM team{_booth_line()}.')
    sources = ['Approved CALDIM Product Catalog'] + [f'Doc: {t}' for t in plan.sources]
    return {
        'reply': reply, 'quick_replies': questions[:MAX_SUGGESTIONS], 'knowledge_sources': sources,
        'supporting_sources': plan.sources,
        'product_introduction': {'title': f'Welcome to the {product.name} product chat.', 'header': header,
                                 'sections': _intro_sections(plan, u.name), 'note': note},
        'speech_text': speech_for(plan, f'Welcome to the {product.name} product chat.'),
        'visual_representation': plan.visual,
        'product_context': {'listed_modules': plan.listed, 'last_module': '', 'last_topic': 'introduction'},
    }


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
    if (re.search(r'\b(that|this|the same|its) (module|one|component|feature|capability|function|tool)\b', low)
            or re.search(r'\b(explain|describe) (it|that)\b', low)) and context.get('last_module'):
        return by_title.get(context['last_module'])
    return None


def _shorten_md(text: str, limit: int) -> str:
    from apps.products.knowledge_structure import shorten_markdown
    if len(text) <= limit:
        return text
    return shorten_markdown(text, limit) + '\n\nAsk me to explain it in detail for the complete description.'


def _attach_product_tabs(visual: Optional[dict], u) -> Optional[dict]:
    """Populate real sub-tab data (Workflow, Architecture, Modules, Features) from documented Understanding."""
    if not visual or not isinstance(visual, dict):
        return visual
    tabs: Dict[str, dict] = {}
    vtype = visual.get('type') or 'workflow'
    if vtype == 'workflow':
        tabs['workflow'] = dict(visual)
    elif u.workflows:
        wf = u.workflows[0]
        wf_vis = workflow_visual(u.name, wf.section, wf.steps) if wf.section else None
        if wf_vis:
            tabs['workflow'] = wf_vis

    if vtype == 'architecture':
        tabs['architecture'] = dict(visual)
    else:
        arch_blocks = []
        for idx, (heading, items) in enumerate(list(u.architecture or [])[:5], 1):
            clean_h = _mermaid_label(heading, 40)
            clean_items = [_mermaid_label(x, 38) for x in items[:5] if _mermaid_label(x, 38)]
            if clean_h and clean_items:
                inner = '\n'.join(f'    A{idx}N{j}["{lbl}"]' for j, lbl in enumerate(clean_items, 1))
                arch_blocks.append(f'  subgraph A{idx}["{clean_h}"]\n{inner}\n  end')
        if not arch_blocks and u.technology:
            for idx, (heading, _tbl, stmts) in enumerate(list(u.technology)[:5], 1):
                clean_h = _mermaid_label(heading, 40)
                clean_items = [_mermaid_label(x, 38) for x in stmts[:4] if _mermaid_label(x, 38)] or [clean_h]
                if clean_h:
                    inner = '\n'.join(f'    T{idx}N{j}["{lbl}"]' for j, lbl in enumerate(clean_items, 1))
                    arch_blocks.append(f'  subgraph T{idx}["{clean_h}"]\n{inner}\n  end')
        if len(arch_blocks) >= 2:
            tabs['architecture'] = {
                'type': 'architecture',
                'format': 'mermaid',
                'title': f'{u.name}: Documented Architecture & Layers',
                'subtitle': 'Components as documented',
                'description': 'Architecture layers and components from the published product documentation.',
                'mermaid_code': 'flowchart TB\n' + '\n'.join(arch_blocks),
                'evidence_badge': 'From CALDIM product documentation',
                'is_verified': False,
            }

    pillars = []
    if u.capabilities:
        pillars.append({
            'id': 'functional-modules',
            'name': f'{u.name} Functional Modules',
            'description': 'Documented functional modules and capabilities.',
            'submodules': [
                {
                    'id': f'cap-{idx}',
                    'name': cap.title,
                    'details': cap.description or ('; '.join(cap.points[:3]) if cap.points else 'Documented module'),
                    'outputs': cap.points[:3],
                }
                for idx, cap in enumerate(u.capabilities[:16], 1)
            ],
        })
    if u.components:
        pillars.append({
            'id': 'technical-components',
            'name': 'Platform & Technical Components',
            'description': 'Documented technical and platform components.',
            'submodules': [
                {
                    'id': f'comp-{idx}',
                    'name': comp.title,
                    'details': comp.description or ('; '.join(comp.points[:3]) if comp.points else 'Documented component'),
                }
                for idx, comp in enumerate(u.components[:12], 1)
            ],
        })
    if pillars:
        tabs['modules'] = {
            'type': 'modules',
            'format': 'structured',
            'title': f'{u.name}: Documented Modules ({sum(len(p["submodules"]) for p in pillars)})',
            'subtitle': 'Product module breakdown',
            'description': 'Modules and components extracted from the published product documentation.',
            'pillars': pillars,
            'evidence_badge': 'From CALDIM product documentation',
            'is_verified': False,
        }

    if u.capabilities:
        tabs['features'] = {
            'type': 'features',
            'format': 'structured',
            'title': f'{u.name}: Documented Features ({len(u.capabilities)})',
            'subtitle': 'Key capabilities & outputs',
            'description': 'Documented features and what each module provides.',
            'feature_groups': [
                {
                    'category': f'{u.name} Capabilities',
                    'features': [
                        {
                            'name': cap.title,
                            'module': cap.role or u.name,
                            'purpose': cap.description or (cap.points[0] if cap.points else 'Documented capability'),
                            'outputs': cap.points[:3],
                        }
                        for cap in u.capabilities[:12]
                    ],
                }
            ],
            'evidence_badge': 'From CALDIM product documentation',
            'is_verified': False,
        }

    enriched = dict(visual)
    enriched['active_tab'] = vtype if vtype in tabs else next(iter(tabs), vtype)
    if tabs:
        enriched['tabs_data'] = tabs
    return enriched


def answer_product_question(product, question: str, evidence=None, preferred_ids=(), context=None) -> dict:
    """Customer-facing answer planned from the product's functional understanding.

    Published documentation, approved evidence and the catalog only; no provider prose.
    Pricing, timelines and financial benefits are never stated because the
    documentation does not record them.
    """
    from apps.products.product_understanding import plan_answer, render, safe_reply, speech_for, understand
    evidence = reviewed_evidence(product) if evidence is None else list(evidence)
    u = understand(product, evidence=evidence)
    plan, topic = plan_answer(product, u, question, context=context, evidence=evidence)
    reply = safe_reply(render(plan))
    context_out = {'listed_modules': plan.listed, 'last_module': plan.last_module, 'last_topic': topic}
    follow = [f'Explain the {plan.next_module} capability'] if plan.next_module else []
    follow += [q for q in suggested_questions(product, understanding=u, exclude=(question,), context=context_out)
               if q not in follow]
    sources = [f'Doc: {t}' for t in plan.sources] or ['Approved CALDIM Product Catalog']
    return {'reply': reply, 'knowledge_sources': sources, 'supporting_sources': plan.sources,
            'quick_replies': follow[:MAX_SUGGESTIONS], 'answer_topic': topic,
            'evidence_ids': [str(ev.id) for ev in evidence if str(ev.capability_id) in set(preferred_ids)],
            'visual_representation': _attach_product_tabs(plan.visual, u), 'speech_text': speech_for(plan),
            'product_context': context_out}


def introduction_metadata(product, quick_replies, sources, payload=None) -> dict:
    meta = {
        'quick_replies': quick_replies, 'sequence_number': 1, 'is_initial_greeting': True,
        'is_product_introduction': True, 'product_scope': scope_of(product).as_dict(),
        'knowledge_sources': sources, 'intent': 'caldim_product_inquiry',
    }
    if payload:
        for key in ('product_introduction', 'speech_text', 'product_context', 'visual_representation',
                    'supporting_sources'):
            if payload.get(key):
                meta[key] = payload[key]
    return meta
