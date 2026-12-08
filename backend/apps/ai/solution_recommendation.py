"""Evidence-based CALDIM product recommendations for general consultation.

Pipeline (deterministic, no provider call, no hardcoded product mapping):
    visitor requirements (business_requirements) -> candidate products from the live catalog
    -> per-requirement evidence from three layers -> suitability -> controlled text, cards,
    suggestions, speech and a proposed (not product) workflow diagram.

Evidence layers, strongest first:
    approved   capability passages accepted by load_approved_catalog (administrator-approved
               DATA-01 evidence, or verified capabilities quoted verbatim in a published document)
    documented published product documents, read through apps.products.product_understanding
    catalog    the approved catalog entry (category, tagline, description, catalogued modules)

Suitability:
    confirmed_fit  every stated requirement is covered by approved evidence
    partial_fit    some stated requirements are covered by approved evidence
    candidate      related only through documented or catalog information (to be evaluated)
    (none)         no product relates meaningfully: a general solution is given instead

This text is the "controlled product renderer" of STG-02B: product statements come only from
these records, never from provider prose.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from apps.ai.business_requirements import BY_ID, Concept, Understanding, concepts_in, workflow_steps

LEVEL_WEIGHT = {'approved': 3.0, 'documented': 2.0, 'catalog': 1.0}
LEVEL_LABEL = {'approved': 'Approved evidence', 'documented': 'Documented', 'catalog': 'Catalog only'}
SUITABILITY_LABEL = {'confirmed_fit': 'Confirmed fit', 'partial_fit': 'Partial fit',
                     'candidate': 'Candidate for evaluation', 'no_supported_fit': 'No supported fit'}
# Persistence uses the existing recommendation vocabulary (apps.recommendations).
PERSISTED_CLASS = {'confirmed_fit': 'direct_fit', 'partial_fit': 'partial_fit', 'candidate': 'insufficient_documentation'}
MAX_PRODUCTS = 3


@dataclass
class Coverage:
    requirement: str
    label: str
    level: str
    score: float
    features: List[str] = field(default_factory=list)


@dataclass
class ProductFit:
    product_id: str
    name: str
    slug: str
    category: str
    overview: str
    coverage: Dict[str, Coverage] = field(default_factory=dict)
    approved_points: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    suitability: str = 'candidate'
    domain: bool = False

    @property
    def score(self) -> float:
        return sum(c.score for c in self.coverage.values())

    def card(self) -> dict:
        features, seen = [], set()
        for cov in self.coverage.values():
            for f in (_feature_title(x) for x in cov.features):
                if f.casefold() not in seen:
                    seen.add(f.casefold())
                    features.append({'title': f, 'level': cov.level})
        return {
            'product_id': self.product_id, 'product_name': self.name, 'slug': self.slug, 'category': self.category,
            'overview': self.overview, 'suitability': self.suitability,
            'suitability_label': SUITABILITY_LABEL[self.suitability],
            'requirements': [{'id': c.requirement, 'label': c.label, 'level': c.level,
                              'level_label': LEVEL_LABEL[c.level]} for c in self.coverage.values()],
            'features': features[:6], 'missing': self.missing[:5], 'approved_evidence': self.approved_points[:4],
        }


@dataclass
class SolutionPlan:
    understanding: Understanding
    products: List[ProductFit] = field(default_factory=list)
    composition: str = ''
    named_products: List[str] = field(default_factory=list)
    change_note: str = ''

    def as_dict(self):
        return {**self.understanding.as_dict(), 'products': [p.name for p in self.products],
                'suitability': {p.name: p.suitability for p in self.products}}


def _feature_title(title: str) -> str:
    """Documented feature name without code lists such as '(project, timesheet, dailyPlan)'."""
    def keep(m):
        inner = m.group(1)
        codey = re.search(r'[a-z][A-Z]|_|\b\w+(?:Page|Module)\b', inner) or inner == inner.lower()
        return '' if codey else m.group(0)
    return re.sub(r'\s*\(([^()]*)\)', keep, title or '').strip()


# --- product information ----------------------------------------------------------------------

def _hit(term: str, text: str) -> bool:
    return bool(re.search(r'(?<![a-z])' + re.escape(term) + r'(?:s|es)?(?![a-z])', text))


def _terms_in(terms: Sequence[str], text: str) -> List[str]:
    low = (text or '').casefold()
    return [t for t in terms if _hit(t, low)]


_PROFILE_CACHE: Dict[Tuple, dict] = {}


def _profile(product, approved_caps) -> dict:
    """Searchable product information by evidence layer. Cached until the product or its documents change."""
    from apps.knowledge.models import KnowledgeDocument
    from apps.products.models import ProductCapability
    docs = KnowledgeDocument.objects.filter(product=product, is_active=True, status__in=('approved', 'published'))
    stamp = (str(product.id), str(product.updated_at), str(max((d for d in docs.values_list('updated_at', flat=True)),
                                                            default='')), tuple(c.id for c in approved_caps))
    if stamp in _PROFILE_CACHE:
        return _PROFILE_CACHE[stamp]
    names = dict(ProductCapability.objects.filter(product=product, is_active=True).values_list('id', 'name'))
    approved = [(names.get(_as_uuid(c.id), '') or c.description[:60], c.description, c.limitations) for c in approved_caps]
    documented = []
    try:
        from apps.products.product_understanding import understand
        u = understand(product)
        for cap in u.capabilities:
            documented.append((cap.title, ' '.join([cap.description] + cap.points)))
        for wf in u.workflows:
            documented.append((wf.title, ' '.join(wf.steps)))
        overview = ' '.join(u.what_is[:2])
        limitations = [x if isinstance(x, str) else ' '.join(map(str, x)) for x in (u.limitations or [])]
    except Exception:  # unreadable documents fall back to the catalog layer
        overview, limitations = '', []
    catalog_head = ' '.join([product.category or '', product.tagline or '', ' '.join(product.supported_problems or [])])
    catalog_caps = list(ProductCapability.objects.filter(product=product, is_active=True).values_list('name', 'description'))
    profile = {'approved': approved, 'documented': documented, 'overview': overview,
               'catalog_head': catalog_head, 'catalog_description': product.description or '',
               'catalog_caps': catalog_caps, 'limitations': [str(x) for x in limitations][:4]}
    if len(_PROFILE_CACHE) > 64:
        _PROFILE_CACHE.clear()
    _PROFILE_CACHE[stamp] = profile
    return profile


def _as_uuid(value):
    import uuid
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return value


def _coverage(concept: Concept, profile: dict) -> Optional[Coverage]:
    terms = concept.match_terms
    # 1. Approved evidence.
    feats = [title for title, text, _ in profile['approved'] if _terms_in(terms, title + ' ' + text)]
    if feats:
        return Coverage(concept.id, concept.label, 'approved', LEVEL_WEIGHT['approved'] + 0.2 * len(feats), feats)
    # 2. Published documentation: a documented capability or workflow whose title names the need.
    named = []
    for title, text in profile['documented']:
        in_title = set(_terms_in(terms, title))
        if in_title:
            named.append((len(in_title) + 0.1 * len(set(_terms_in(terms, text))), title))
    if named:
        named.sort(key=lambda x: -x[0])
        feats = [t for _, t in named]
        return Coverage(concept.id, concept.label, 'documented',
                        LEVEL_WEIGHT['documented'] + min(len(feats), 3) * 0.3, feats)
    # The product overview names the need and the catalog entry places the product in that area.
    if _terms_in(terms, profile['overview']) and _terms_in(terms, profile['catalog_head']):
        return Coverage(concept.id, concept.label, 'documented', LEVEL_WEIGHT['documented'], [])
    # 3. Catalog entry.
    feats = [name for name, desc in profile['catalog_caps'] if _terms_in(terms, name)]
    head = _terms_in(terms, profile['catalog_head'])
    desc = set(_terms_in(terms, profile['catalog_description']))
    if feats or head or len(desc) >= 2:
        return Coverage(concept.id, concept.label, 'catalog', LEVEL_WEIGHT['catalog'] + 0.2 * len(feats), feats)
    return None


def _named_products(text: str, products) -> List:
    low = (text or '').casefold()
    out = []
    for p in products:
        short = re.split(r'\s*\(', p.name)[0].strip().casefold()
        if short and re.search(r'(?<![a-z])' + re.escape(short) + r'(?![a-z])', low):
            out.append(p)
    return out


def evaluate(understanding: Understanding, message: str = '', previous_products: Sequence[str] = ()) -> SolutionPlan:
    """Evaluate every approved product against the visitor's requirements."""
    from apps.ai.recommendation_planning import load_approved_catalog
    from apps.products.models import Product
    plan = SolutionPlan(understanding)
    products = list(Product.objects.filter(status='approved', is_active=True).order_by('name'))
    approved = {p.id: p.capabilities for p in load_approved_catalog()}
    concepts = understanding.concepts
    named = _named_products(message, products)
    plan.named_products = [p.name for p in named]
    fits: List[ProductFit] = []
    for product in products:
        profile = _profile(product, approved.get(str(product.id), ()))
        fit = ProductFit(str(product.id), product.name, product.slug, product.category or '',
                         (product.tagline or product.description or '')[:220])
        for concept in concepts:
            cov = _coverage(concept, profile)
            if cov is not None:
                fit.coverage[concept.id] = cov
        fit.approved_points = [text for _, text, _ in profile['approved']
                               if any(_terms_in(c.match_terms, text) for c in concepts)]
        fit.limitations = [lim for _, _, lim in profile['approved'] if lim][:3]
        # Domain relevance: the catalog entry itself places the product in the area of a stated need.
        fit.domain = any(_terms_in(c.match_terms, profile['catalog_head']) for c in concepts if c.id in fit.coverage)
        if fit.coverage or product in named:
            fits.append(fit)
    if fits and concepts:
        rank = lambda f: f.score + (1.0 if f.domain else 0.0)
        top = max(rank(f) for f in fits)
        substantive = lambda f: any(c.level != 'catalog' or c.features for c in f.coverage.values())
        # The strongest product for each individual requirement, so that a multi-need
        # request is not answered only by the product covering the most needs.
        best = {}
        for f in fits:
            for cid, cov in f.coverage.items():
                best[cid] = max(best.get(cid, 0.0), cov.score)
        leads = lambda f: any(cov.score >= best[cid] and cov.score >= 2.0 for cid, cov in f.coverage.items())
        # A product must relate to the stated needs, not merely mention one word of them.
        fits = [f for f in fits if ((rank(f) >= max(2.0, 0.6 * top) or leads(f)) and substantive(f))
                or f.name in plan.named_products]
    fits.sort(key=lambda f: (f.name not in plan.named_products, -len(f.coverage), -(f.score + f.domain), f.name))
    fits = fits[:MAX_PRODUCTS] if not plan.named_products else fits[:max(MAX_PRODUCTS, len(plan.named_products))]
    req_ids = [r.id for r in understanding.requirements]
    for fit in fits:
        covered = [rid for rid in req_ids if rid in fit.coverage]
        approved_reqs = [rid for rid in covered if fit.coverage[rid].level == 'approved']
        fit.missing = [f'{BY_ID[rid].label} is not described in the available product information'
                       for rid in req_ids if rid not in fit.coverage]
        for name in understanding.integrations:
            fit.missing.append(f'Integration with {name} is not documented')
        if req_ids and len(approved_reqs) == len(req_ids) and not understanding.integrations:
            fit.suitability = 'confirmed_fit'
        elif approved_reqs:
            fit.suitability = 'partial_fit'
        else:
            fit.suitability = 'candidate'
            fit.missing.append('Capabilities have not yet been reviewed and approved by CALDIM')
    plan.products = fits
    plan.composition = _composition(plan)
    if previous_products and [f.name for f in fits] != list(previous_products) and understanding.changed:
        added = [f.name for f in fits if f.name not in previous_products]
        dropped = [n for n in previous_products if n not in [f.name for f in fits]]
        parts = []
        if added:
            parts.append(f'{_join(added)} now relate{"s" if len(added) == 1 else ""} to your updated requirements')
        if dropped:
            parts.append(f'{_join(dropped)} no longer match{"es" if len(dropped) == 1 else ""} them')
        if parts:
            plan.change_note = 'Updated recommendation: ' + '; '.join(parts) + '.'
    return plan


def _join(names: Sequence[str]) -> str:
    names = list(names)
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1] if names else ''


def _composition(plan: SolutionPlan) -> str:
    req = plan.understanding.requirements
    if not plan.products or not req:
        return ''
    full = [p for p in plan.products if all(r.id in p.coverage for r in req)]
    if len(full) == 1:
        return f'{full[0].name} relates to all of your stated requirements.'
    if len(full) > 1:
        return (f'{_join([p.name for p in full])} each relate to all of your stated requirements, so they should be '
                'compared against your detailed needs.')
    parts = []
    for r in req:
        owners = [p.name for p in plan.products if r.id in p.coverage]
        parts.append(f'{r.label.lower()}: {_join(owners)}' if owners else f'{r.label.lower()}: no matching product')
    return ('No single product covers every requirement in the available information (' + '; '.join(parts) + '). '
            'Whether these products work together is not documented and needs confirmation.')


# --- presentation ------------------------------------------------------------------------------

def _booth() -> str:
    from apps.products.product_chat import _booth_line
    return _booth_line()


def render_solution(plan: SolutionPlan) -> str:
    """General solution explanation (sections A-G) from the requirement vocabulary; no product claims."""
    u, cs = plan.understanding, plan.understanding.concepts
    if not cs:
        return ''
    if u.informational:
        return cs[0].definition + ('\n\n' + 'It usually involves ' + ', '.join(m[0].lower() for m in cs[0].modules[:3]) + '.'
                                   if cs[0].modules else '')
    labels = [c.label.lower() for c in cs]
    blocks = [f'### Understanding your requirement\n\nYou want to put {_join(labels)} on a proper system'
              + (f', with integration to {_join(u.integrations)}' if u.integrations else '') + '.']
    if u.optional:
        blocks[-1] += (' Related areas you may also need, if they apply to you: '
                       + _join([r.label.lower() for r in u.optional]) + '.')
    challenges = [ch for c in cs for ch in c.challenges[:2]]
    blocks.append('### Common challenges this addresses\n\n' + '\n'.join(f'- {ch}' for ch in challenges[:5]))
    blocks.append('### Recommended Solution Overview\n\nOne integrated system covering:\n\n'
                  + '\n'.join(f'- **{c.label}:** {c.solution[0].upper()}{c.solution[1:]}' for c in cs))
    rows = [(name, purpose) for c in cs for name, purpose in c.modules]
    blocks.append('### Required modules\n\n| Module | Purpose |\n|---|---|\n'
                  + '\n'.join(f'| {n} | {p} |' for n, p in rows[:10]))
    functions = [f for c in cs for f in c.functions[:4]]
    blocks.append('### What users can do\n\n' + '\n'.join(f'- {f}' for f in functions[:10]))
    steps = workflow_steps(cs)
    if len(steps) >= 2:
        blocks.append('### How the process works\n\n' + '\n'.join(f'{i}. {s}' for i, s in enumerate(steps, 1))
                      + '\n\n_This is a proposed business workflow, not the documented workflow of a specific product._')
    benefits = [b for c in cs for b in c.benefits[:2]]
    blocks.append('### Benefits\n\n' + '\n'.join(f'- {b}' for b in benefits[:6]))
    blocks.append('### Implementation considerations\n\n'
                  '- Security: role-based access so each user sees and approves only what their role allows\n'
                  '- Data: clean existing records before moving them into the new system\n'
                  '- Rollout: validate the core workflow with one team first, then extend')
    return '\n\n'.join(blocks)


def render_products(plan: SolutionPlan) -> str:
    u = plan.understanding
    if not u.requirements or u.informational:
        return ''
    if not plan.products:
        return ('### Relevant CALDIM products\n\nNo CALDIM product with sufficient published information matches '
                f'{_join([r.label.lower() for r in u.requirements])} yet, so the solution above is a general '
                f'approach. The CALDIM team can advise on a custom or partner solution{_booth()}.')
    lines = ['### Relevant CALDIM products', '']
    confirmed = [p for p in plan.products if p.suitability == 'confirmed_fit']
    if not confirmed and all(p.suitability == 'candidate' for p in plan.products):
        lines.append('Based on the published CALDIM product information, these products relate to your requirements. '
                     'Their capabilities have not yet been reviewed against approved evidence, so they are candidates '
                     'for evaluation, not confirmed fits.')
    else:
        lines.append('Based on approved CALDIM product evidence and published product information:')
    lines.append('')
    if len(u.requirements) >= 1 and plan.products:
        header = '| Requirement | ' + ' | '.join(p.name for p in plan.products) + ' |'
        lines += [header, '|---' * (len(plan.products) + 1) + '|']
        for r in u.requirements:
            cells = [LEVEL_LABEL[p.coverage[r.id].level] if r.id in p.coverage else 'Not described'
                     for p in plan.products]
            lines.append(f'| {r.label} | ' + ' | '.join(cells) + ' |')
        lines.append('')
    for p in plan.products:
        feats = p.card()['features']
        line = f'- **{p.name}** ({p.category}) — **{SUITABILITY_LABEL[p.suitability]}**.'
        if feats:
            line += ' Related features: ' + ', '.join(f['title'] for f in feats[:4]) + '.'
        real_missing = [m for m in p.missing if 'not yet been reviewed' not in m]
        if real_missing:
            line += ' Still to confirm: ' + '; '.join(m[0].lower() + m[1:] for m in real_missing[:3]) + '.'
        lines.append(line)
    if plan.composition:
        lines += ['', plan.composition]
    lines += ['', f'Use **Explore product chat** on a card to see what each product\'s documentation describes. '
                  f'The CALDIM team can confirm suitability for your exact requirements{_booth()}.']
    if plan.change_note:
        lines = [plan.change_note, ''] + lines
    return '\n'.join(lines)


def follow_up_question(plan: SolutionPlan) -> str:
    cs = plan.understanding.concepts
    for c in cs:
        for q in c.questions:
            return q
    return 'Could you tell me more about how this works in your organisation today?'


def suggestions(plan: SolutionPlan) -> List[str]:
    u, cs = plan.understanding, plan.understanding.concepts
    out: List[str] = []
    for c in cs[:2]:
        if c.workflow and len(c.workflow) > 1:
            out.append(f'How should the {c.label.lower()} approval workflow work?')
            break
    for r in u.optional[:1]:
        out.append(f'Should I include {r.label.lower()} as well?')
    if len(plan.products) >= 2:
        out.append(f'Compare {plan.products[0].name} and {plan.products[1].name} for my requirements')
    elif plan.products:
        out.append(f'What does {plan.products[0].name} cover for {cs[0].label.lower()}?')
    if cs:
        out.append(f'What modules do I need for {cs[0].label.lower()}?')
    if len(workflow_steps(cs)) >= 3:
        out.append('Visualize the workflow')
    if u.integrations:
        out.append(f'How could integration with {u.integrations[0]} be approached?')
    seen, result = set(), []
    for q in out:
        if q.casefold() not in seen:
            seen.add(q.casefold())
            result.append(q)
    return result[:4]


def speech(plan: SolutionPlan) -> str:
    u, cs = plan.understanding, plan.understanding.concepts
    if not cs:
        return ''
    if u.informational:
        return cs[0].definition
    parts = [f'You want to manage {_join([c.label.lower() for c in cs])}.',
             'A suitable solution brings together ' + _join([m[0].lower() for c in cs for m in c.modules[:2]][:5]) + '.']
    if plan.products:
        labels = {p.suitability for p in plan.products}
        parts.append(f'{len(plan.products)} CALDIM product{"s" if len(plan.products) > 1 else ""} relate'
                     f'{"" if len(plan.products) > 1 else "s"} to this: {_join([p.name for p in plan.products])}.')
        if labels == {'candidate'}:
            parts.append('They are candidates for evaluation, because their capabilities still need review against '
                         'your requirements.' if len(plan.products) > 1 else
                         'It is a candidate for evaluation, because its capabilities still need review against your '
                         'requirements.')
        elif 'confirmed_fit' in labels:
            parts.append(f'{_join([p.name for p in plan.products if p.suitability == "confirmed_fit"])} is a confirmed '
                         f'fit based on approved evidence.')
    else:
        parts.append('No CALDIM product with sufficient published information matches this yet, so I have outlined a '
                     'general approach.')
    parts.append(follow_up_question(plan))
    return ' '.join(parts)


def proposed_workflow_visual(plan: SolutionPlan) -> Optional[dict]:
    from apps.products.product_chat import _mermaid_label
    steps = [s for s in (_mermaid_label(s) for s in workflow_steps(plan.understanding.concepts)) if s]
    if len(steps) < 3 or plan.understanding.informational:
        return None
    nodes = '\n'.join(f'  S{i}["{label}"]' for i, label in enumerate(steps, 1))
    edges = '\n'.join(f'  S{i} --> S{i + 1}' for i in range(1, len(steps)))
    return {
        'should_generate': True, 'type': 'workflow', 'format': 'mermaid',
        'title': 'Proposed workflow: ' + _join([c.label for c in plan.understanding.concepts]),
        'subtitle': 'Proposed business workflow',
        # Product-free wording: the visual grounding at commit rejects any offering reference.
        'description': 'A typical end-to-end process for these requirements, proposed for discussion. '
                       'It is not taken from product documentation.',
        'mermaid_code': f'flowchart TD\n{nodes}\n{edges}', 'evidence_badge': 'Proposed business workflow',
        'is_verified': False, 'key_takeaways': [], 'follow_up_questions': [], 'metrics': [],
    }


def product_fit_record(plan: SolutionPlan) -> dict:
    """Validated product_fit for the existing recommendation planner (ProductRecommendation, reports)."""
    items = []
    for p in plan.products:
        gaps = list(p.missing)
        cls = PERSISTED_CLASS[p.suitability]
        if cls == 'direct_fit' and gaps:
            cls = 'partial_fit'
        items.append({
            'product_name': p.name, 'fit_classification': cls,
            'rationale': ('Relates to: ' + ', '.join(c.label for c in p.coverage.values())
                          + f' ({SUITABILITY_LABEL[p.suitability].lower()}).'),
            'evidence_points': p.approved_points[:4], 'gaps': gaps[:5],
            'requires_staff_review': p.suitability != 'confirmed_fit' or bool(gaps),
        })
    return {'status': 'evaluating' if items else 'not_applicable',
            'title': 'Relevant CALDIM products' if items else 'No supported CALDIM fit',
            'message': plan.composition or ('Suitability by requirement, from approved evidence and published '
                                            'product information.' if items else 'General solution provided.'),
            'matched_products': items}


def _thaw_mapping(value):
    """Queued turns read history from frozen snapshots, where a dict is a tuple of (key, value) pairs."""
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, tuple) and all(isinstance(x, tuple) and len(x) == 2 and isinstance(x[0], str) for x in value):
        return dict(value)
    return None


def previous_solution(recent_msgs) -> Tuple[Optional[dict], List[str]]:
    for m in reversed(list(recent_msgs or [])):
        md = _thaw_mapping(getattr(m, 'metadata', None))
        if getattr(m, 'role', '') != 'assistant' or not md:
            continue
        sp = _thaw_mapping(md.get('solution_plan'))
        if sp is None:
            continue
        plan = {'requirements': [r for r in (_thaw_mapping(x) for x in (sp.get('requirements') or ())) if r],
                'integrations': list(sp.get('integrations') or ()), 'products': list(sp.get('products') or ())}
        return plan, plan['products']
    return None, []


# --- integration with the consultation turn ------------------------------------------------------

_PRODUCT_ASK = re.compile(r'\b(?:products?|caldim|recommend\w*|suggest\w*|which (?:one|software|system|tool|solution)|'
                          r'compar\w*|options?|vendors? to use|what should i (?:use|buy))\b', re.I)


def solution_directive(u: Understanding) -> str:
    """Prompt addition for a substantive business requirement (general guidance only)."""
    if not u.solution_intent or not u.requirements:
        return ''
    explicit = '; '.join(r.label for r in u.requirements)
    lines = ['', '=== SOLUTION CONSULTATION FOR THIS TURN (overrides earlier length limits) ===',
             f'Visitor requirements understood from the conversation: {explicit}.']
    if u.optional:
        lines.append('Related areas to mention only as optional, never as assumed requirements: '
                     + ', '.join(r.label.lower() for r in u.optional) + '.')
    if u.integrations:
        lines.append('Integrations the visitor asked about: ' + ', '.join(u.integrations) + '.')
    lines += [
        'Give a complete, practical answer now. Do not reply with only clarifying questions.',
        'Use short headed sections where they help: Understanding your requirement; Common challenges (typical ones '
        'only, do not invent the visitor\'s problems); Proposed solution; Required modules (a table of module and '
        'purpose); What users can do; How the process works (numbered steps); Benefits (no figures, savings, ROI or '
        'percentages). End with ONE useful follow-up question.',
        'Do not assume payroll, devices, GPS or integrations the visitor did not mention.',
        'Do not name or describe CALDIM products: a separate section built from approved product evidence is added '
        'to your answer.',
    ]
    return '\n'.join(lines) + '\n'


# Offline only: explanation requests and open follow-ups stay with the consulting engine's own
# answers; the composer answers new or changed requirements and questions about their process.
_EXPLAIN_REQUEST = re.compile(r'^\s*(?:explain|describe|how does|how do|walk me through)\b', re.I)
_PROCESS_FOLLOW_UP = re.compile(r'\b(?:approv\w*|workflow|process|modules?|steps?|features?)\b', re.I)


# The offline engine has detailed templates for two areas. They are used only when what the
# visitor asked for is that area and nothing outside it (anchor requirement + related ones).
_ENGINE_TEMPLATES = (
    ('warehouse', frozenset({'warehouse', 'inventory', 'transport'})),
    ('payroll', frozenset({'payroll', 'timesheet', 'attendance', 'leave', 'employee_management'})),
)


def _engine_template_applies(ids) -> bool:
    ids = set(ids)
    return any(anchor in ids and ids <= family for anchor, family in _ENGINE_TEMPLATES)


def _focused_follow_up(plan: SolutionPlan, message: str) -> str:
    stems = {w[:5] for w in re.findall(r'[a-z]{5,}', (message or '').casefold())}
    items = []
    for c in plan.understanding.concepts:
        for text in list(c.workflow) + list(c.functions) + [f'{n}: {p}' for n, p in c.modules]:
            if stems & {w[:5] for w in re.findall(r'[a-z]{5,}', text.casefold())} and text not in items:
                items.append(text)
    labels = _join([c.label.lower() for c in plan.understanding.concepts])
    if not items:
        items = [f'{n}: {p}' for c in plan.understanding.concepts for n, p in c.modules[:2]]
    return f'Building on your requirements for {labels}:\n\n' + '\n'.join(f'- {i}' for i in items[:8])


def _replace_engine_assumptions(parsed_data: dict, plan: SolutionPlan) -> None:
    """The offline engine's templates assume features and figures the visitor never stated. When the
    composer answers, keep its domain state and roadmap but not those assumptions."""
    cs = plan.understanding.concepts
    labels = _join([c.label for c in cs])
    state = dict(parsed_data.get('context_state') or {})
    state.update({'current_focus': labels,
                  'primary_problem': cs[0].challenges[0] if cs and cs[0].challenges else labels,
                  'proposed_solution': 'An integrated system for ' + labels.lower(),
                  'known_so_far': 'Requirements: ' + labels.lower(),
                  'still_to_clarify': follow_up_question(plan)})
    parsed_data['context_state'] = state
    parsed_data['conversation_title'] = labels[:60]
    parsed_data['diagram'] = {}
    parsed_data['cost_comparison'] = None


def apply_to_response(parsed_data: dict, u: Understanding, message: str, recent_msgs, provider_prose: bool,
                      visual_request: str = '', keep_offline_body: bool = False) -> dict:
    """Add the evidence-based recommendation (controlled renderer) to a grounded general response."""
    if not u.requirements:
        return parsed_data
    prev_plan, prev_products = previous_solution(recent_msgs)
    offline = not provider_prose
    if u.informational:
        from apps.products.models import Product
        plan = SolutionPlan(u)
        if offline and not _named_products(message, list(Product.objects.filter(status='approved', is_active=True))):
            parsed_data['reply'] = render_solution(plan)
            parsed_data['speech_text'] = speech(plan)
        return parsed_data
    if not u.solution_intent:
        return parsed_data
    plan = evaluate(u, message, prev_products)
    show_products = prev_plan is None or u.changed or bool(plan.named_products) or bool(_PRODUCT_ASK.search(message or ''))
    engine_body = (parsed_data.get('reply') or '').strip()
    follow_up = prev_plan is not None and not show_products
    stated = [c for c in concepts_in(message) if c in {r.id for r in u.requirements}]
    keep_engine = offline and bool(engine_body) and (
        keep_offline_body or bool(_EXPLAIN_REQUEST.match(message or ''))
        or (u.changed and _engine_template_applies(stated))
        or (follow_up and not _PROCESS_FOLLOW_UP.search(message or '')))
    if keep_engine:
        body = engine_body
    elif offline:
        body = _focused_follow_up(plan, message) if follow_up else render_solution(plan)
        _replace_engine_assumptions(parsed_data, plan)
    else:
        from apps.ai.narrative_grounding import CONTROLLED_GENERAL_GUIDANCE, CONTROLLED_PRODUCT_NOTE
        body = (parsed_data.get('reply') or '').replace(CONTROLLED_PRODUCT_NOTE, '').strip()
        if not body or body == CONTROLLED_GENERAL_GUIDANCE:
            # STG-02B removed the provider prose: use the deterministic, product-free solution instead
            # of generic guidance. Product statements still come only from the controlled renderer.
            body = (render_solution(plan) if prev_plan is None or show_products
                    else _focused_follow_up(plan, message))
    sections = [body] if body else []
    if show_products:
        sections.append(render_products(plan))
    if offline and not keep_engine:
        sections.append('### Next step\n\n' + follow_up_question(plan))
    parsed_data['reply'] = '\n\n'.join(s for s in sections if s)
    parsed_data['solution_plan'] = plan.as_dict()
    quick = suggestions(plan) + [q for q in (parsed_data.get('quick_replies') or []) if isinstance(q, str)]
    seen, merged = set(), []
    for q in quick:
        if q.casefold() not in seen:
            seen.add(q.casefold())
            merged.append(q)
    if not (keep_engine and parsed_data.get('quick_replies')):
        parsed_data['quick_replies'] = merged[:4]
    if show_products:
        parsed_data['solution_recommendations'] = [p.card() for p in plan.products]
        parsed_data['product_fit'] = product_fit_record(plan)
        parsed_data['speech_text'] = speech(plan)
        grounding = parsed_data.get('narrative_grounding')
        if isinstance(grounding, dict):
            grounding['product_claims'] = 'controlled_renderer'
        parsed_data['stage'] = 'recommendations'
    elif offline:
        parsed_data['speech_text'] = ''
    if visual_request == 'workflow':
        # Explicit request only (existing visualization rule): the proposed process for the stated
        # requirements, labelled as proposed rather than a documented product workflow.
        visual = proposed_workflow_visual(plan)
        current = parsed_data.get('visual_representation')
        engine_visual_fits = _engine_template_applies([r.id for r in u.requirements])
        if visual and (not (isinstance(current, dict) and current.get('mermaid_code'))
                       or (offline and not engine_visual_fits)):
            parsed_data['visual_representation'] = visual
    return parsed_data


def report_section(msgs) -> Optional[dict]:
    """Consultation-report view of the general consultation(s): the latest requirement set of each
    conversation, merged, re-evaluated against the catalog and evidence as they are now."""
    latest = {}
    for m in msgs or []:
        if getattr(m, 'role', '') != 'assistant':
            continue
        md = _thaw_mapping(getattr(m, 'metadata', None)) or {}
        sp = _thaw_mapping(md.get('solution_plan'))
        if sp and sp.get('requirements'):
            latest[str(getattr(m, 'conversation_id', ''))] = sp      # later messages replace earlier ones
    if not latest:
        return None
    ids, integrations, optional = [], [], []
    for sp in latest.values():
        for r in sp.get('requirements') or ():
            r = _thaw_mapping(r) or {}
            if r.get('id') in BY_ID and r['id'] not in ids:
                ids.append(r['id'])
        for r in sp.get('optional') or ():
            r = _thaw_mapping(r) or {}
            if r.get('id') in BY_ID and r['id'] not in optional:
                optional.append(r['id'])
        integrations += [i for i in sp.get('integrations') or () if isinstance(i, str) and i not in integrations]
    if not ids:
        return None
    from apps.ai.business_requirements import Requirement
    u = Understanding(requirements=[Requirement(cid, BY_ID[cid].label, True) for cid in ids],
                      optional=[Requirement(cid, BY_ID[cid].label, False) for cid in optional if cid not in ids][:3],
                      integrations=integrations, solution_intent=True)
    plan = evaluate(u)
    concepts = u.concepts
    products = []
    for p in plan.products:
        card = p.card()
        products.append({
            'product_id': card['product_id'], 'product_name': card['product_name'],
            'suitability': card['suitability'], 'suitability_label': card['suitability_label'],
            'confirmed': card['suitability'] == 'confirmed_fit',
            'requirements_addressed': [f"{r['label']} ({r['level_label']})" for r in card['requirements']],
            'missing': card['missing'],
        })
    next_steps = []
    if any(not p['confirmed'] for p in products):
        next_steps.append('Confirm the candidate products against your exact requirements with the CALDIM team; '
                          'their capabilities are not yet confirmed by reviewed evidence.')
    if integrations:
        next_steps.append('Assess integration with ' + _join(integrations) + ' with CALDIM engineering.')
    if not products:
        next_steps.append('Discuss a custom or partner solution with the CALDIM team.')
    return {
        'requirements': [BY_ID[cid].label for cid in ids],
        'optional_areas': [r.label for r in u.optional],
        'integrations': integrations,
        'problems': [ch for c in concepts for ch in c.challenges][:6],
        'proposed_solution': 'An integrated system with ' + _join([c.solution for c in concepts]) + '.',
        'modules': [f'{name} — {purpose}' for c in concepts for name, purpose in c.modules][:12],
        'proposed_workflow': workflow_steps(concepts)[:8],
        'products': products,
        'composition': plan.composition,
        'next_steps': next_steps,
    }
