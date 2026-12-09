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

from apps.ai import consultation_response as say
from apps.ai.business_requirements import (ALERT_IDS, BY_ID, SHOP_LIKE, Concept, Understanding, concepts_in,
                                           facts_in, workflow_steps)

LEVEL_WEIGHT = {'approved': 3.0, 'documented': 2.0, 'catalog': 1.0}
LEVEL_LABEL = {'approved': 'Approved evidence', 'documented': 'Documented', 'catalog': 'Catalog only'}
SUITABILITY_LABEL = {'confirmed_fit': 'Confirmed fit', 'partial_fit': 'Partial fit',
                     'candidate': 'Candidate for evaluation', 'no_supported_fit': 'No supported fit',
                     'custom_development': 'Custom Solution Evaluation'}
# Persistence uses the existing recommendation vocabulary (apps.recommendations).
PERSISTED_CLASS = {'confirmed_fit': 'direct_fit', 'partial_fit': 'partial_fit', 'candidate': 'insufficient_documentation'}
MAX_PRODUCTS = 3
# Customer wording; the labels above stay internal (administrator view, persisted records).
CUSTOMER_FIT = {'confirmed_fit': 'A confirmed match', 'partial_fit': 'Covers part of what you need',
                'candidate': 'Worth reviewing with our team',
                'custom_development': 'Tailored custom software evaluation'}

# Specialised lines of business, read from a product's own catalog category and tagline. Such a
# product is only relevant when the visitor needs that speciality (or runs that kind of business),
# so a shared word such as "inventory" is never enough.
_DOMAINS = {
    'interior': r'interior', 'steel': r'steel|stair|structural', 'asset': r'asset|equipment lifecycle',
    'warehouse': r'warehouse|logistics|supply chain|transport', 'commerce': r'commerce|retail',
    'recruitment': r'recruit|talent acquisition', 'project': r'project portfolio',
}
_DOMAIN_NEEDS = {
    'interior': {'interior_projects'}, 'steel': {'steel_estimation'},
    'asset': {'asset_management', 'maintenance', 'maintenance_alerts'}, 'warehouse': {'warehouse', 'transport'},
    'commerce': {'retail_commerce'}, 'recruitment': {'recruitment'}, 'project': {'project_management'},
}


def _domains(product) -> set:
    head = f'{product.category or ""} {product.tagline or ""}'.casefold()
    return {name for name, pattern in _DOMAINS.items() if re.search(pattern, head)}


def _speciality_fits(domain: str, u: Understanding) -> bool:
    ids = {r.id for r in u.requirements}
    business = u.facts.get('business')
    if ids & _DOMAIN_NEEDS[domain]:
        return True
    if domain == 'commerce':
        return business in SHOP_LIKE and bool(ids & {'inventory', 'stock_alerts'})
    if domain == 'warehouse':
        return 'inventory' in ids and business not in SHOP_LIKE
    return False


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
    aimed_large: bool = False
    core: set = field(default_factory=set)      # needs the product is actually built around
    why: str = ''
    limitation: str = ''
    designed_for: str = ''
    catalog_features: List[dict] = field(default_factory=list)

    @property
    def score(self) -> float:
        return sum(c.score for c in self.coverage.values())

    def card(self) -> dict:
        features, seen = [], set()
        for cov in self.coverage.values():
            for f in (_feature_title(x) for x in cov.features):
                if f and f.casefold() not in seen:
                    seen.add(f.casefold())
                    features.append({'title': f, 'level': cov.level})
        for cf in self.catalog_features:
            title = _feature_title(cf.get('title', ''))
            if title and title.casefold() not in seen:
                seen.add(title.casefold())
                features.append({'title': title, 'level': cf.get('level', 'catalog'),
                                 'description': cf.get('description', '')})
        return {
            'product_id': self.product_id, 'product_name': self.name, 'slug': self.slug, 'category': self.category,
            'overview': self.overview, 'designed_for': self.designed_for, 'suitability': self.suitability,
            'why': self.why, 'limitation': self.limitation,
            'suitability_label': SUITABILITY_LABEL[self.suitability],
            'requirements': [{'id': c.requirement, 'label': c.label, 'level': c.level,
                              'level_label': LEVEL_LABEL[c.level]} for c in self.coverage.values()],
            'features': features[:5], 'additional_features': features[5:12],
            'missing': self.missing[:5], 'approved_evidence': self.approved_points[:4],
        }


@dataclass
class SolutionPlan:
    understanding: Understanding
    products: List[ProductFit] = field(default_factory=list)
    composition: str = ''
    named_products: List[str] = field(default_factory=list)
    change_note: str = ''
    solution_approach: str = 'existing_product'
    custom_development_proposal: Optional[dict] = None

    def as_dict(self):
        return {**self.understanding.as_dict(), 'products': [p.name for p in self.products],
                'suitability': {p.name: p.suitability for p in self.products},
                'solution_approach': self.solution_approach}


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
    profile = {'key': str(product.id), 'approved': approved, 'documented': documented, 'overview': overview,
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


_EMAIL_SHOWN: dict = {}
_ALERT_WORDS = re.compile(r'alert|notif|e-?mail|remind', re.I)


def _alert_coverage(concept: Concept, profile: dict) -> Optional[Coverage]:
    """An alert requirement counts only where one sentence names both the event and the alert."""
    layers = (('approved', [(t, d) for t, d, _ in profile['approved']]), ('documented', profile['documented']),
              ('catalog', profile['catalog_caps']))
    for level, rows in layers:
        hits = [(title, sentence) for title, text in rows
                for sentence in re.split(r'(?<=[.;])\s', f'{title}. {text}')
                if _terms_in(concept.match_terms, sentence) and _ALERT_WORDS.search(sentence)]
        if hits:
            _EMAIL_SHOWN[(concept.id, profile['key'])] = any(re.search(r'e-?mail', s, re.I) for _, s in hits)
            return Coverage(concept.id, concept.label, level, LEVEL_WEIGHT[level],
                            list(dict.fromkeys(t for t, _ in hits))[:3])
    return None


def _coverage(concept: Concept, profile: dict, exclude: str = '') -> Optional[Coverage]:
    if concept.id in ALERT_IDS:
        return _alert_coverage(concept, profile)
    if exclude:
        profile = {**profile, **{k: [row for row in profile[k] if not re.search(exclude, row[0], re.I)]
                                 for k in ('approved', 'documented', 'catalog_caps')}}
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
    ids = {r.id for r in understanding.requirements}
    business = understanding.facts.get('business')
    small = (business in SHOP_LIKE or bool(understanding.facts.get('small'))
             or 0 < understanding.facts.get('employees', 0) <= 25)
    for product in products:
        profile = _profile(product, approved.get(str(product.id), ()))
        desc = (product.description or '').strip()
        tagline = (product.tagline or '').strip()
        overview_text = (tagline or desc)[:220]
        designed_for = desc if (desc and desc.casefold() != overview_text.casefold()) else ''
        if len(designed_for) > 260:
            cut = designed_for.rfind('. ', 0, 260)
            designed_for = designed_for[:cut + 1] if cut > 80 else designed_for[:257].rstrip() + '...'
        fit = ProductFit(str(product.id), product.name, product.slug, product.category or '',
                         overview_text, designed_for=designed_for)
        cap_list = []
        for cname, cdesc in profile['catalog_caps']:
            if cname:
                cap_list.append({'title': cname, 'description': (cdesc or '')[:140], 'level': 'catalog'})
        for dtitle, _ in profile['documented']:
            if dtitle and not any(dtitle.casefold() == x['title'].casefold() for x in cap_list):
                cap_list.append({'title': dtitle, 'description': '', 'level': 'documented'})
        fit.catalog_features = cap_list[:12]
        domains = _domains(product)
        own = ' '.join([product.name, profile['catalog_head']] + [name for name, _ in profile['catalog_caps']]
                       + [title for title, _ in profile['documented']])
        for concept in concepts:
            # Goods stock is not an equipment register unless equipment was asked for.
            exclude = r'equipment|asset' if concept.id == 'inventory' and not ids & _DOMAIN_NEEDS['asset'] else ''
            cov = _coverage(concept, profile, exclude)
            if cov is None:
                continue
            fit.coverage[concept.id] = cov
            if concept.id in ALERT_IDS or cov.level == 'approved' or _terms_in(concept.match_terms, own.casefold()):
                fit.core.add(concept.id)
        fit.approved_points = [text for _, text, _ in profile['approved']
                               if any(_terms_in(c.match_terms, text) for c in concepts)]
        fit.limitations = [lim for _, _, lim in profile['approved'] if lim][:3]
        fit.domain = bool(fit.core - set(ALERT_IDS))
        specialised_ok = not domains or any(_speciality_fits(d, understanding) for d in domains)
        # Relevant only if built around a stated need (an alert feature alone is not enough) and
        # not a speciality the visitor has no use for. A product named by the visitor is always shown.
        if product in named or (fit.domain and specialised_ok):
            # Needs the product merely mentions are not counted as covered.
            fit.coverage = {k: v for k, v in fit.coverage.items() if k in fit.core or product in named}
            fit.aimed_large = bool(re.search(r'enterprise|government', f'{product.category} {product.tagline}', re.I))
            fits.append(fit)
    fits.sort(key=lambda f: (f.name not in plan.named_products, -len(f.core), small and f.aimed_large,
                             -f.score, f.name))
    if not plan.named_products:
        kept, covered_so_far = [], set()
        for fit in fits:
            # A small business gets one suggestion per need, not a row of overlapping systems.
            if kept and small and not (fit.core - covered_so_far):
                continue
            kept.append(fit)
            covered_so_far |= fit.core
        fits = kept[:MAX_PRODUCTS]
    else:
        fits = fits[:max(MAX_PRODUCTS, len(plan.named_products))]
    req_ids = [r.id for r in understanding.requirements]
    for fit in fits:
        covered = [rid for rid in req_ids if rid in fit.coverage]
        approved_reqs = [rid for rid in covered if fit.coverage[rid].level == 'approved']
        gaps = [rid for rid in req_ids if rid not in fit.coverage]
        fit.missing = [f'{BY_ID[rid].label} is not described in the available product information' for rid in gaps]
        for name in understanding.integrations:
            fit.missing.append(f'Integration with {name} is not documented')
        if req_ids and len(approved_reqs) == len(req_ids) and not understanding.integrations:
            fit.suitability = 'confirmed_fit'
        elif approved_reqs:
            fit.suitability = 'partial_fit'
        else:
            fit.suitability = 'candidate'
            fit.missing.append('Capabilities have not yet been reviewed and approved by CALDIM')
        unsent = [rid for rid in covered if rid in ALERT_IDS and not _EMAIL_SHOWN.get((rid, fit.product_id))]
        wording = [say.PLAIN[rid].replace(' email', '') if rid in unsent else say.PLAIN.get(rid, rid) for rid in covered]
        fit.why = f'Relevant to your needs for {say.join(wording)}.' if covered else 'You asked about this one.'
        notes = []
        if unsent:
            fit.missing.append('Sending these alerts by email is not described')
            notes.append('It mentions alerts, but our published information does not say they are sent by email.')
        if gaps:
            notes.append(f'Our published information does not show it handling {say.join(say.plain(gaps))}.')
        for name in understanding.integrations:
            notes.append(f'Integration with {name} is not documented.')
        if small and fit.aimed_large:
            notes.append('It is aimed at larger organisations, so check it is not more than you need.')
        if fit.suitability != 'confirmed_fit' and not notes:
            notes.append('Our team can confirm whether it supports your exact requirements.')
        fit.limitation = ' '.join(notes)
    plan.products = fits
    plan.composition = _composition(plan)
    plan.solution_approach = classify_solution_approach(plan, message)
    plan.custom_development_proposal = build_custom_development_proposal(plan)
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


def classify_solution_approach(plan: SolutionPlan, message: str = '') -> str:
    """Dynamically classifies the recommended solution approach from live catalog fit and gaps."""
    u = plan.understanding
    if not plan.products:
        return 'custom_software_development'
    req_ids = [r.id for r in u.requirements]
    covered = set().union(*[set(p.coverage) for p in plan.products])
    uncovered = [rid for rid in req_ids if rid not in covered]
    cost_or_timeline = bool(_COST.search(message or '') or re.search(r'\b(timeline|how long|budget|cost|price|quote)\b', message or '', re.I))
    if len(plan.products) > 1 and not any(all(r in p.coverage for r in req_ids) for p in plan.products):
        return 'multiple_products'
    if all(p.suitability == 'confirmed_fit' for p in plan.products) and not uncovered and not u.integrations:
        return 'technical_feasibility' if cost_or_timeline else 'existing_product'
    if uncovered or u.integrations or any(p.suitability in ('partial_fit', 'candidate') for p in plan.products):
        return 'existing_with_customization'
    return 'existing_product'


def build_custom_development_proposal(plan: SolutionPlan) -> Optional[dict]:
    """Builds a dynamic custom software development / customization proposal from actual requirements."""
    u = plan.understanding
    if not u.requirements or u.informational:
        return None
    req_ids = [r.id for r in u.requirements]
    covered = set().union(*[set(p.coverage) for p in plan.products])
    uncovered_ids = [rid for rid in req_ids if rid not in covered]
    needs_custom = (not plan.products) or bool(uncovered_ids) or bool(u.integrations)
    if not needs_custom:
        return None

    concepts = u.concepts
    req_labels = [BY_ID[rid].label for rid in (uncovered_ids if plan.products else req_ids) if rid in BY_ID]
    req_phrase = say.join([lbl.lower() for lbl in req_labels[:4]]) if req_labels else 'your operational workflow'
    modules = [
        {'module': name, 'purpose': purpose}
        for c in concepts
        for name, purpose in c.modules
    ][:8]
    automation = [
        f"Automated validation, routing, and notifications across {c.label.lower()}"
        for c in concepts[:4]
    ]
    benefits = [
        f"Streamlined {c.label.lower()} with consistent audit traceability"
        for c in concepts[:4]
    ]
    integrations = list(u.integrations)
    considerations = [
        "Detailed business requirements, user roles, and approval rules",
        "Technical complexity, existing systems, and data migration scope",
        "Security controls, user concurrency, deployment environment, and ongoing support",
    ]
    if integrations:
        considerations.insert(1, f"API and data-exchange feasibility with {', '.join(integrations)}")

    is_full_custom = not plan.products
    overview = (
        f"A tailored software solution designed around {req_phrase}, structured into modular workflows "
        "that match your exact operational rules. CALDIM's engineering team can evaluate your requirements "
        "and confirm technical feasibility, architecture, and delivery scope."
        if is_full_custom else
        f"Targeted customization or integration around {req_phrase} alongside existing CALDIM platform capabilities, "
        "subject to technical feasibility review with CALDIM engineering."
    )
    return {
        'mode': 'custom_software_development' if is_full_custom else 'customization_and_integration',
        'title': 'Custom Software Development' if is_full_custom else 'Proposed Customization & Integration',
        'overview': overview,
        'target_requirements': req_labels,
        'proposed_modules': modules,
        'automation_opportunities': automation,
        'potential_integrations': integrations,
        'expected_benefits': benefits,
        'feasibility_considerations': considerations,
        'feasibility_note': 'Scope, timeline, and commercial effort will be confirmed by CALDIM engineering after reviewing your requirements.',
        'action_label': 'Discuss Your Requirements',
    }


def custom_development_card(plan: SolutionPlan) -> dict:
    """Builds a dynamic SolutionRecommendation-compatible card for Custom Software Development."""
    prop = plan.custom_development_proposal or build_custom_development_proposal(plan) or {}
    u = plan.understanding
    features = [
        {'title': m['module'], 'level': 'custom', 'description': m.get('purpose', '')}
        for m in (prop.get('proposed_modules') or [])[:5]
    ]
    additional = [
        {'title': m['module'], 'level': 'custom', 'description': m.get('purpose', '')}
        for m in (prop.get('proposed_modules') or [])[5:10]
    ]
    return {
        'product_id': 'custom-software-development',
        'product_name': prop.get('title', 'Custom Software Development'),
        'slug': 'custom-software-development',
        'category': 'Custom Engineering',
        'overview': prop.get('overview', ''),
        'designed_for': 'Tailored to your specific workflow, integrations, and operational constraints.',
        'why': 'Built specifically around ' + say.join([r.label.lower() for r in u.requirements[:3]]) + '.' if u.requirements else '',
        'limitation': prop.get('feasibility_note', ''),
        'suitability': 'custom_development',
        'suitability_label': SUITABILITY_LABEL['custom_development'],
        'is_custom_development': True,
        'requirements': [{'id': r.id, 'label': r.label, 'level': 'custom', 'level_label': 'Custom scope'} for r in u.requirements],
        'features': features,
        'additional_features': additional,
        'missing': prop.get('feasibility_considerations', []),
        'approved_evidence': [],
        'automation_opportunities': prop.get('automation_opportunities', []),
        'potential_integrations': prop.get('potential_integrations', []),
        'expected_benefits': prop.get('expected_benefits', []),
        'feasibility_considerations': prop.get('feasibility_considerations', []),
        'action_label': prop.get('action_label', 'Discuss Your Requirements'),
    }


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


def render_solution(plan: SolutionPlan, first: bool = True, seed: str = '') -> str:
    """General solution explanation from the visitor's requirements; no product claims."""
    u = plan.understanding
    if not u.concepts:
        return ''
    return say.explanation(u) if u.informational else say.solution(u, first, seed)


def comparison_table(plan: SolutionPlan) -> str:
    words = {'approved': 'Confirmed', 'documented': 'Mentioned', 'catalog': 'Mentioned'}
    lines = ['| What you need | ' + ' | '.join(p.name for p in plan.products) + ' |',
             '|---' * (len(plan.products) + 1) + '|']
    for r in plan.understanding.requirements:
        cells = [words[p.coverage[r.id].level] if r.id in p.coverage else 'Not mentioned' for p in plan.products]
        lines.append(f'| {r.label} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def render_products(plan: SolutionPlan, compare: bool = False) -> str:
    """One short transition. Each product's reasons and limits appear once, on its card."""
    u = plan.understanding
    if not u.requirements or u.informational:
        return ''
    if not plan.products:
        req_phrase = say.join(say.plain(r.id for r in u.requirements))
        msg = say.pick(
            (
                f'I do not see one in our published information that covers all of {req_phrase}. '
                f'Your requirements may be better addressed through a customized software solution — CALDIM\'s engineering team can evaluate your needs and discuss developing a solution tailored to your business{_booth()}.',
                f'I do not see one in our published information for {req_phrase}. '
                f'The workflow above can be built as a custom software solution — CALDIM\'s engineering team can evaluate your requirements and walk through the architecture with you{_booth()}.',
            ),
            req_phrase,
        )
        return msg
    names = say.join([p.name for p in plan.products])
    several = len(plan.products) > 1
    covered = set().union(*[set(p.coverage) for p in plan.products])
    gaps = say.plain(r.id for r in u.requirements if r.id not in covered)
    parts = [plan.change_note] if plan.change_note else []
    if compare and several:
        parts.append(f'Here is how {names} compare against what you asked for. "Mentioned" means our product '
                     'information refers to it; our team still needs to confirm the details.')
        parts.append(comparison_table(plan))
    else:
        req_phrase = say.join(say.plain(r.id for r in u.requirements[:3]))
        if several:
            transition = say.pick(
                (f'Based on the {req_phrase} requirements you have described, {names} are CALDIM solutions we could evaluate for different parts of your workflow.',
                 f'For the {req_phrase} needs you outlined, {names} cover separate parts of the workflow and can be evaluated together.',
                 f'To support your {req_phrase} requirements, {names} are relevant CALDIM solutions to consider.'),
                names,
            )
        else:
            transition = say.pick(
                (f'Based on the {req_phrase} requirements you have described, {names} is a CALDIM solution we could evaluate.',
                 f'For the {req_phrase} needs you outlined, {names} is a relevant CALDIM solution to consider.'),
                names,
            )
        parts.append(transition)
    notes = []
    if gaps:
        notes.append(f'The available product information does not confirm coverage for {say.join(gaps)}, '
                     'so those requirements would need to be verified or handled separately.')
    if several and not any(all(r.id in p.coverage for r in u.requirements) for p in plan.products):
        notes.append('Integration between these solutions would need to be confirmed based on your requirements.')
    if not all(p.suitability == 'confirmed_fit' for p in plan.products):
        notes.append('Our team can confirm the details against your exact needs before you decide.')
    if notes:
        parts.append(' '.join(notes))
    return '\n\n'.join(parts)


def follow_up_question(plan: SolutionPlan) -> str:
    return say.question(plan.understanding)


def suggestions(plan: SolutionPlan) -> List[str]:
    u, cs = plan.understanding, plan.understanding.concepts
    out: List[str] = []
    for c in cs[:2]:
        if c.workflow and len(c.workflow) > 1:
            out.append(f'Show me how {say.PLAIN.get(c.id, c.label.lower())} would work day to day')
            break
    out.append('Can you give me a real-life example?')
    if len(plan.products) >= 2:
        out.append(f'Compare {plan.products[0].name} and {plan.products[1].name} for my requirements')
    elif plan.products:
        out.append(f'What does {plan.products[0].name} cover for {cs[0].label.lower()}?')
    out.append('What affects the cost?')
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


def speech(plan: SolutionPlan, question: str = '') -> str:
    """A short spoken explanation built from the same result as the text and cards."""
    u, cs = plan.understanding, plan.understanding.concepts
    if not cs:
        return ''
    if u.informational:
        return cs[0].definition
    parts = [say.summary(u), 'I would set up ' + say.join(
        [say.AREAS[c][0].lower() for c in say.ordered_ids(u) if c in say.AREAS]) + ', starting simple.']
    if plan.products:
        for p in plan.products:
            why_txt = (p.why or f'{p.name} relates to your workflow.').rstrip('.')
            parts.append(f'{p.name}: {why_txt}.')
        if several := len(plan.products) > 1:
            if not any(all(r.id in p.coverage for r in u.requirements) for p in plan.products):
                parts.append('Integration between these solutions would need to be confirmed for your setup.')
        if not all(p.suitability == 'confirmed_fit' for p in plan.products):
            parts.append('Our team can confirm the exact details before you decide.')
    else:
        parts.append('Your requirements may be better addressed through a customized software solution tailored to your workflow. Our engineering team can evaluate your needs and discuss developing this with you.')
    parts.append(question or follow_up_question(plan))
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
                'integrations': list(sp.get('integrations') or ()), 'products': list(sp.get('products') or ()),
                'facts': _thaw_mapping(sp.get('facts')) or {}}
        return plan, plan['products']
    return None, []


# --- integration with the consultation turn ------------------------------------------------------

_PRODUCT_ASK = re.compile(r'\b(?:products?|caldim|recommend\w*|suggest\w*|which (?:one|software|system|tool|solution)|'
                          r'compar\w*|options?|vendors? to use|what should i (?:use|buy))\b', re.I)


def solution_directive(u: Understanding, first_turn: bool = True) -> str:
    """Prompt addition for a business requirement (general guidance only)."""
    if not u.requirements:
        return ''
    lines = ['', '=== HOW TO ANSWER THIS TURN (replaces every earlier instruction about sections, headings, '
             'report structure and length) ===',
             'Talk like a friendly, experienced business consultant in plain language. No corporate jargon, no '
             'marketing phrases, no report layout.']
    lines.append('If the visitor greeted you (e.g. Hi, Hello), begin with a warm, natural greeting before explaining '
                 'their requirements; vary your opening and keep it to one short sentence.' if first_turn else
                 'This is a follow-up: do not greet again and do not restate everything. Answer what was asked, in context.')
    facts = ', '.join(f'{k}: {v}' for k, v in u.facts.items())
    lines.append('The visitor needs: ' + '; '.join(r.label for r in u.requirements) + (f' ({facts})' if facts else '')
                 + '. Address every one of these. Assume nothing else (no payroll, devices, GPS, fleet or enterprise '
                   'system unless asked).')
    if u.integrations:
        lines.append('Integrations asked about: ' + ', '.join(u.integrations) + '.')
    if first_turn and u.solution_intent:
        lines.append('Explain each major requirement separately with short paragraphs and clear headings/bullets '
                     '(what it means, what the system should do, and how the customer uses it). '
                     'Include a concise, structured example tailored to their industry (such as a small table '
                     'and/or a short 2-3 line email alert preview) clearly marked as illustrative, rather than a long paragraph.')
    lines.append('Give full detail, with clear headings and structured tables where helpful.' if u.detail else
                 'Keep it readable and scannable: short paragraphs, clear headings, and small illustrative tables where '
                 'they communicate faster than long paragraphs; always place any Markdown table on its own lines with '
                 'a blank line before and after (never inline inside a bullet point), and avoid horizontal rules.')
    lines += [
        'Never promise outcomes ("eliminates", "guarantees", "prevents all"); say "can help reduce". Give no prices, '
        'savings, ROI or percentages. Mark any example quantity as illustrative.',
        'Do not name or describe CALDIM products: suggestions from approved product information are added separately.',
        'Finish with ONE useful question as its own last paragraph, only if you still need information.',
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


def _replace_engine_assumptions(parsed_data: dict, plan: SolutionPlan) -> None:
    """The offline engine's templates assume features and figures the visitor never stated. When the
    composer answers, keep its domain state and roadmap but not those assumptions."""
    cs = plan.understanding.concepts
    labels = _join([c.label for c in cs])
    state = dict(parsed_data.get('context_state') or {})
    state.update({'current_focus': labels,
                  'primary_problem': cs[0].challenges[0] if cs and cs[0].challenges else labels,
                  'proposed_solution': 'A system covering ' + labels.lower(),
                  'known_so_far': 'Requirements: ' + labels.lower(),
                  'still_to_clarify': follow_up_question(plan)})
    parsed_data['context_state'] = state
    parsed_data['conversation_title'] = labels[:60]
    parsed_data['diagram'] = {}
    parsed_data['cost_comparison'] = None


_DAY_TO_DAY = re.compile(r'\bday[- ]to[- ]day\b|\bshow me how\b', re.I)
_COMBINE = re.compile(r'\b(?:integrat\w*|connect\w*|combin\w*|sync\w*|link\w*)\b', re.I)
_COST = re.compile(r'\b(?:how much|cost\w*|price\w*|pricing|budget|charges?)\b|விலை|எவ்வளவு', re.I)
_EXAMPLE = re.compile(r'\b(?:real[- ]life|practical|an?)\s+example\b|\bfor instance\b|உதாரணம்', re.I)
_COMPARE = re.compile(r'\b(?:compar\w*|versus|vs\.?|difference between|which is better)\b', re.I)
_SUITABLE = re.compile(r'\bwhich\b.*\b(?:product|software|system|solution|one)\b|\bsuitable\b|\brecommend\b', re.I)
_BARE_ASK = re.compile(r'^\W*(?:so\s+|and\s+)?which\s+(?:caldim\s+)?(?:product|software|system|solution)\s+(?:is|would be|will be)\s+'
                       r'(?:suitable|right|best|good)(?:\s+for\s+(?:me|us|my (?:business|company)|our (?:business|company)))?\W*$',
                       re.I)
_NEEDS_BUSINESS = ('Happy to point you the right way. What kind of business do you run, and what would you most like '
                   'to improve?')


_BARE_COST = re.compile(r'^\W*(?:so\s+|and\s+)?(?:how much\b.{0,30}|what (?:is|will be|would be) the (?:cost|price)\b.{0,30}|'
                        r'what affects the cost)\W*$', re.I)
_BARE_COMPARE = re.compile(r'^\W*compare\s+(?:these|those|the|them)(?:\s+(?:two|both))?(?:\s+(?:products?|options?))?\W*$', re.I)
_BARE_FACT = re.compile(r'^\W*(?:we|i)\s+(?:have|employ|are)\s+(?:about\s+|around\s+)?\d+\s+'
                        r'(?:employees?|staff|people|workers?)\W*$', re.I)


def _opening_reply(message: str) -> str:
    text = message or ''
    if _BARE_ASK.search(text):
        return _NEEDS_BUSINESS
    if _BARE_COST.search(text):
        return ('I do not have an approved price list, so I will not quote a figure. What would you like the system '
                'to do, and for what kind of business? Then I can tell you what affects the cost.')
    if _BARE_COMPARE.search(text):
        return 'Happy to compare. Which two products do you mean, or what do you need them to do?'
    if _BARE_FACT.search(text):
        return 'Thanks, that helps. What would you like to make easier for your team?'
    return ''


def _named(message: str):
    from apps.products.models import Product
    return _named_products(message, list(Product.objects.filter(status='approved', is_active=True)))


def apply_to_response(parsed_data: dict, u: Understanding, message: str, recent_msgs, provider_prose: bool,
                      visual_request: str = '', keep_offline_body: bool = False) -> dict:
    """Compose one answer: general guidance, then (when useful) one product suggestion, then one question."""
    from apps.ai.narrative_grounding import CONTROLLED_GENERAL_GUIDANCE, CONTROLLED_PRODUCT_NOTE
    prev_plan, prev_products = previous_solution(recent_msgs)
    offline = not provider_prose
    # Nothing is known yet and the message only makes sense with context: ask, do not guess.
    opening = _opening_reply(message) if offline and prev_plan is None else ''
    if opening and not _named(message) \
            and not (parsed_data.get('product_fit') or {}).get('matched_products') \
            and not any(getattr(m, 'sender', '') == 'user' and m.content != message for m in recent_msgs):
        parsed_data.pop('product_fit', None)
        parsed_data.update({'reply': opening, 'speech_text': opening,
                            'cost_comparison': None, 'visual_representation': None, 'quick_replies': []})
        return parsed_data
    if not u.requirements:
        return parsed_data
    if u.informational:
        if offline and not _named(message):
            parsed_data['reply'] = say.explanation(u)
            parsed_data['speech_text'] = speech(SolutionPlan(u))
            parsed_data['cost_comparison'] = None
        return parsed_data
    cost = bool(_COST.search(message or '')) and not re.search(r'\d', message or '')
    wants_example = bool(_EXAMPLE.search(message or ''))
    new_facts = bool(prev_plan) and bool(facts_in(message)) and not u.changed
    if not u.solution_intent and not (prev_plan and (cost or wants_example or new_facts)):
        return parsed_data

    first = prev_plan is None
    compare = bool(_COMPARE.search(message or '')) and not cost
    asked = compare or bool(_SUITABLE.search(message or '')) or bool(_PRODUCT_ASK.search(message or ''))
    plan = evaluate(u, message, prev_products)
    if compare and prev_products and not plan.named_products:
        plan = evaluate(u, ' '.join(prev_products), prev_products)      # "compare these two"
    if compare and len(plan.named_products) >= 2:       # compare exactly the products in question
        plan.products = [p for p in plan.products if p.name in plan.named_products]
    ids = [r.id for r in u.requirements]
    stated = [c for c in concepts_in(message) if c in ids]
    added = [i for i in ids if prev_plan and i not in {x['id'] for x in prev_plan['requirements']}]
    changed_products = bool(prev_plan) and [p.name for p in plan.products] != list(prev_products)
    corrected = bool(u.removed) and not first      # a correction can change how well each product fits
    show_products = not (cost or wants_example) and (
        first or asked or corrected or bool(plan.named_products) or changed_products)

    engine_body = (parsed_data.get('reply') or '').strip()
    keep_engine = offline and bool(engine_body) and not (cost or wants_example or new_facts or asked or added) and (
        (u.changed and _engine_template_applies(stated))
        or (keep_offline_body and bool(_COMBINE.search(message or '')))
        or (not first and _engine_template_applies(ids) and not _DAY_TO_DAY.search(message or '')
            and (keep_offline_body or bool(_EXPLAIN_REQUEST.match(message or ''))
                 or not _PROCESS_FOLLOW_UP.search(message or ''))))
    question = ''
    if keep_engine:
        body = engine_body
    elif offline:
        if cost:
            body = say.cost_answer(u)
        elif wants_example:
            body = say.example(u) or say.areas(u)
        elif first or u.detail:
            body = say.solution(u, first, message)
            question = say.question(u)
        elif new_facts:
            body = say.acknowledge(u)
        elif asked:
            body = say.summary(u)
        else:
            body = say.focused(u, added or stated)
        _replace_engine_assumptions(parsed_data, plan)
    else:
        body = (parsed_data.get('reply') or '').replace(CONTROLLED_PRODUCT_NOTE, '').strip()
        if not body or body == CONTROLLED_GENERAL_GUIDANCE:
            # STG-02B removed the provider prose: use the product-free composition instead of generic
            # guidance. Product statements still come only from the controlled renderer.
            body = (say.cost_answer(u) if cost else say.example(u) if wants_example
                    else say.solution(u, first, message) if first or show_products else say.focused(u, added or stated))
        body, question = say.split_question(say.soften(body))
        if first and not question:
            question = say.question(u)

    sections = [body] if body else []
    if show_products:
        sections.append(render_products(plan, compare))
    elif added and plan.products:
        uncovered = say.plain(i for i in added if not any(i in p.coverage for p in plan.products))
        if uncovered:
            sections.append(f'The available product information does not confirm whether {say.join([p.name for p in plan.products])} '
                            f'covers {say.join(uncovered)}, so we would need to verify that.')
    if question:
        sections.append(question)
    parsed_data['reply'] = '\n\n'.join(s for s in sections if s)
    parsed_data['follow_up_question'] = question
    parsed_data['solution_plan'] = plan.as_dict()
    quick = suggestions(plan) + [q for q in (parsed_data.get('quick_replies') or []) if isinstance(q, str)]
    seen, merged = set(), []
    for q in quick:
        if q.casefold() not in seen:
            seen.add(q.casefold())
            merged.append(q)
    if not (keep_engine and parsed_data.get('quick_replies')):
        parsed_data['quick_replies'] = merged[:4]
    if cost:
        parsed_data['cost_comparison'] = None
    if show_products:
        cards = [p.card() for p in plan.products]
        if compare and len(cards) > 1:
            for card in cards:      # the table already says it; the card keeps only the actions
                card.update({'why': '', 'limitation': '', 'overview': ''})
        parsed_data['solution_recommendations'] = cards
        if not cards and plan.custom_development_proposal:
            parsed_data['custom_development_recommendation'] = custom_development_card(plan)
        parsed_data['product_fit'] = product_fit_record(plan)
        parsed_data['speech_text'] = speech(plan, question)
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
        engine_visual_fits = _engine_template_applies(ids)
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
    ids, integrations, optional, facts = [], [], [], {}
    for sp in latest.values():
        facts.update(_thaw_mapping(sp.get('facts')) or {})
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
                      integrations=integrations, solution_intent=True, facts=facts)
    plan = evaluate(u)
    concepts = u.concepts
    products = []
    for p in plan.products:
        card = p.card()
        products.append({
            'product_id': card['product_id'], 'product_name': card['product_name'],
            'suitability': card['suitability'], 'suitability_label': CUSTOMER_FIT[card['suitability']],
            'confirmed': card['suitability'] == 'confirmed_fit',
            'requirements_addressed': [r['label'] for r in card['requirements']],
            'missing': [card['limitation']] if card['limitation'] else [],
        })
    next_steps = []
    if any(not p['confirmed'] for p in products):
        next_steps.append('Ask the CALDIM team to confirm the suggested solutions against your exact requirements.')
    if integrations:
        next_steps.append('Assess integration with ' + _join(integrations) + ' with CALDIM engineering.')
    if not products:
        next_steps.append('Discuss a custom or other option with the CALDIM team.')
    return {
        'requirements': [BY_ID[cid].label for cid in ids],
        'optional_areas': [r.label for r in u.optional],
        'integrations': integrations,
        'problems': [ch for c in concepts for ch in c.challenges][:6],
        'proposed_solution': 'A system with ' + _join([c.solution for c in concepts]) + '.',
        'modules': [f'{name} — {purpose}' for c in concepts for name, purpose in c.modules][:12],
        'proposed_workflow': workflow_steps(concepts)[:8],
        'products': products,
        'composition': plan.composition,
        'solution_approach': plan.solution_approach,
        'custom_development_proposal': plan.custom_development_proposal,
        'next_steps': next_steps,
    }
