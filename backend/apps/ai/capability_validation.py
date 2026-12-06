"""Deterministic grounding of structured capability claims against prepared evidence."""
import re


def validate_capability_claims(parsed_data, catalog):
    """Sanitize product-fit fields using only the supplied immutable catalog.

    Matching is deliberately exact. A generated citation or paraphrase is not
    proof that the underlying document supports the claim.
    """
    fit = parsed_data.get('product_fit')
    if not isinstance(fit, dict) or not fit.get('matched_products'):
        return parsed_data
    products = {p.name.strip().casefold(): p for p in catalog}
    for item in fit['matched_products']:
        name = item.get('product_name', '')
        product = products.get(name.strip().casefold()) if isinstance(name, str) else None
        evidence = {c.id: c for c in product.capabilities} if product else {}
        claims = item.get('capability_claims')
        if not isinstance(claims, list) or not claims:
            claims = [{}]
        accepted = []
        failed = False
        conditional = False
        for claim in claims:
            if not isinstance(claim, dict):
                failed = True
                continue
            cap = evidence.get(str(claim.get('capability_id', '')))
            # A real ID cannot authenticate a fabricated claim or citation.
            if (not cap or claim.get('description') != cap.description or
                    claim.get('document_id') != cap.document_id or
                    claim.get('source_reference') != cap.document_title):
                failed = True
                continue
            conditional |= bool(cap.limitations.strip())
            accepted.append(cap)
        item['capability_claims'] = [
            {'capability_id': c.id, 'description': c.description, 'document_id': c.document_id,
             'source_reference': c.document_title, 'document_version': c.document_version,
             'limitations': c.limitations, 'status': 'conditional' if c.limitations.strip() else 'supported'}
            for c in accepted
        ]
        item['evidence_points'] = [c.description for c in accepted]
        item['rationale'] = ('Documented capability requires assessment against the visitor requirements.'
                             if accepted else 'Product suitability requires documentation review.')
        # Provider-authored gaps may themselves assert fabricated capabilities.
        item['gaps'] = (['One or more claimed capabilities require documentation review.'] if failed else [])
        if conditional:
            item['gaps'].extend(c.limitations for c in accepted if c.limitations.strip())
        if failed or conditional or not accepted:
            item['fit_classification'] = 'partial_fit' if accepted else 'insufficient_documentation'
            item['requires_staff_review'] = True
        elif item.get('fit_classification') == 'direct_fit':
            # Exact documented text establishes a capability, not that all
            # customer requirements have been captured and satisfied.
            item['fit_classification'] = 'partial_fit'
            item['gaps'] = ['Confirm that documented capabilities satisfy all requirements.']
            item['requires_staff_review'] = True
        else:
            # A documented feature alone does not establish product suitability.
            item['requires_staff_review'] = True
            if not item['gaps']:
                item['gaps'] = ['Confirm that documented capabilities satisfy all requirements.']
    fit['status'] = 'evaluating'
    fit['title'] = 'Documentation review required'
    fit['message'] = 'Product suitability and remaining requirements require staff review.'
    return parsed_data


def render_product_consultation(parsed_data, catalog, user_message=''):
    """Use controlled text for a product consultation's customer-facing output.

    Provider prose is not proof, including prose in secondary structures. This
    renderer deliberately keeps only normalized recommendations and fixed
    operational guidance; it does not classify arbitrary narrative text.
    """
    fit = parsed_data.get('product_fit') or {}
    names = {p.name.strip().casefold(): p.name for p in catalog}
    matched = fit.get('matched_products') or []
    fit['status'] = 'evaluating'
    fit['title'] = 'Documentation review required'
    fit['message'] = 'Product suitability and remaining requirements require staff review.'
    lines = [
        'To assess the operational requirement, map the current workflow, identify its constraints, '
        'and agree on the required outcomes with the people who use it.',
        'A proposed approach is to assess process changes, data capture, integration needs and a '
        'phased implementation before choosing a product; integration scope requires confirmation.',
    ]
    if parsed_data.get('domain') in ('warehouse', 'logistics', 'inventory'):
        lines.append('For warehouse and inventory operations, assess receiving, storage, tracking and dispatch workflows.')
    # Product identities can be repeated when the visitor explicitly names an
    # approved catalog entry; this is not a recommendation or capability claim.
    requested_catalog = [p.name for p in catalog if p.name.casefold() in user_message.casefold()]
    if requested_catalog:
        lines.append('Requested approved product: ' + ', '.join(requested_catalog) + '. Suitability requires review.')
    safe_items = []
    for item in matched:
        name = item.get('product_name', '')
        safe_name = names.get(name.strip().casefold()) if isinstance(name, str) else None
        requested_name = name.split(' (', 1)[0].strip() if isinstance(name, str) else ''
        if (not safe_name and requested_name and len(requested_name) <= 80
                and requested_name.casefold() in user_message.casefold()):
            # Repeat only the visitor's own requested identity; it is not an
            # approved catalog link or a confirmed product capability.
            safe_name = requested_name
        item['product_name'] = safe_name or 'Unverified product'
        item = {key: item[key] for key in ('product_name', 'fit_classification', 'rationale',
                'evidence_points', 'gaps', 'requires_staff_review', 'capability_claims') if key in item}
        safe_items.append(item)
        lines.append(f"{item['product_name']}: product suitability requires staff review.")
        for claim in item.get('capability_claims', []):
            lines.append(f"Documented capability: {claim['description']} (source: {claim['source_reference']}).")
            if claim.get('limitations'):
                lines.append(f"Documented limitation: {claim['limitations']}")
    if any(item['product_name'].casefold() in names for item in safe_items):
        lines.append('The approved product portfolio can be reviewed against the visitor requirements.')
    lines.append('Any additional functionality or integration is a proposal until its scope and feasibility are verified.')
    # Only these structural fields are carried through. Arbitrary provider
    # fields can otherwise leak into metadata or future report context.
    result = {key: parsed_data[key] for key in ('intent', 'orchestration_intent', 'domain') if key in parsed_data}
    domain = parsed_data.get('domain')
    domain_labels = {'warehouse': 'Warehouse operations', 'logistics': 'Logistics operations',
                     'workforce': 'Workforce operations', 'manufacturing': 'Manufacturing operations',
                     'pharmacy': 'Pharmacy operations', 'maintenance': 'Maintenance operations',
                     'energy': 'Energy operations', 'retail': 'Retail operations'}
    safe_context = {'current_focus': domain_labels[domain]} if domain in domain_labels else {}
    result.update(reply='\n\n'.join(lines), stage='recommendation', context_state=safe_context, knowledge_sources=[],
                  is_verified=False, product_fit={'status': fit['status'], 'title': fit['title'],
                  'message': fit['message'], 'matched_products': safe_items},
                  quick_replies=['What requirements should we confirm?', 'How should we assess integration?',
                                 'What are the next implementation steps?'])
    if parsed_data.get('intent') == 'product_comparison':
        # The two labels are visitor-provided, never evidence for a capability.
        match = re.search(r'\bcompare\s+([\w .&-]{1,80}?)\s+(?:with|vs\.?|versus)\s+([\w .&-]{1,80})',
                          user_message, flags=re.IGNORECASE)
        if match:
            labels = [part.strip(' .') for part in match.groups()]
            if all(labels):
                result['comparison_summary'] = {
                    'requested_products': labels,
                    'financial_information': 'unavailable',
                    'capabilities': 'Only separately documented capabilities can be confirmed.',
                    'limitations': 'Product limitations and applicability require evidence review.',
                    'integration': 'Customizations and integrations require separate feasibility review.',
                }
                result['reply'] += ('\n\nComparison requested: ' + ' and '.join(labels) +
                    '. Confirm supported features and limitations from approved evidence. '
                    'Total cost of ownership (TCO) cannot be compared until reliable cost information is available. '
                    'Any integration or customization is a proposal pending review.')
    if parsed_data.get('cost_comparison'):
        result['cost_comparison'] = {'should_include': False, 'record_status': 'unavailable_incomplete_values'}
    return result
