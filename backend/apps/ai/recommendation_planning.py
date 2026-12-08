"""Pure validated recommendation planning and transitional application.

Catalog retrieval and application are separate from planning. The caller owns
turn authorization, transaction scope and any future stale-worker fencing.
"""
import json
import uuid
from dataclasses import dataclass
from typing import Tuple
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from apps.ai.turn_contracts import (ApprovedCapability, ApprovedProduct, ImmutableContract, RecommendationMutation,
                                     RecommendationMutationProposal)


@dataclass(frozen=True, repr=False)
class RecommendationPlanningInput(ImmutableContract):
    conversation_id: str
    operation_id: str
    validated_product_fit_json: str
    approved_catalog: Tuple[ApprovedProduct, ...]


def load_approved_catalog(product_ids=None) -> Tuple[ApprovedProduct, ...]:
    """Prepare only capabilities explicitly linked to approved product documents.

    The schema has no capability-to-document foreign key. A source reference
    must therefore equal a document UUID or an unambiguous title, and the
    document text must contain the capability description verbatim.
    """
    from apps.products.models import Product, ProductCapability
    from apps.knowledge.models import KnowledgeDocument
    products_qs = Product.objects.filter(status='approved', is_active=True)
    if product_ids is not None:
        # Product-specific chat: only the scoped product's evidence is prepared.
        products_qs = products_qs.filter(id__in=list(product_ids))
    products = list(products_qs.values_list('id', 'name'))
    ids = [pk for pk, _ in products]
    docs = list(KnowledgeDocument.objects.filter(product_id__in=ids, is_active=True,
                status__in=('approved', 'published')).values_list('id', 'product_id', 'title', 'version', 'raw_text'))
    capabilities = {pk: [] for pk in ids}
    rows = ProductCapability.objects.filter(product_id__in=ids, is_active=True, is_verified=True).values_list(
        'id', 'product_id', 'description', 'limitations', 'source_reference')
    # Administrator-approved DATA-01 evidence: the claim text is the exact approved
    # passage, so every capability claim remains quotable from its document.
    from apps.products.evidence import eligible_evidence
    reviewed = eligible_evidence(ids)
    for cap_id, product_id, description, limitations, reference in rows:
        if cap_id in reviewed:
            ev = reviewed[cap_id][0]
            capabilities[product_id].append(ApprovedCapability(
                str(cap_id), ev.excerpt.strip(), (ev.limitations or limitations or '').strip(),
                str(ev.document_id), ev.document.title, ev.document.version))
            continue
        ref = reference.strip().casefold()
        matching = [doc for doc in docs if doc[1] == product_id and ref and
                    ref in (str(doc[0]).casefold(), doc[2].strip().casefold())]
        if len(matching) != 1 or not description.strip() or description.strip() not in matching[0][4]:
            continue
        doc = matching[0]
        capabilities[product_id].append(ApprovedCapability(str(cap_id), description.strip(), limitations,
                                                             str(doc[0]), doc[2], doc[3]))
    return tuple(ApprovedProduct(str(pk), name, tuple(capabilities[pk])) for pk, name in products)


def plan_recommendation_changes(inputs: RecommendationPlanningInput) -> RecommendationMutationProposal:
    """Plan validated product-fit records with no database access or writes.

    The caller supplies output processed by ProductClaimValidator. Inconsistent
    inputs fail closed rather than reimplementing its classification rules.
    """
    fit = json.loads(inputs.validated_product_fit_json)
    if not inputs.operation_id:
        raise ValueError('Recommendation operation ID is required')
    catalog = {entry.name.strip().casefold(): entry for entry in inputs.approved_catalog}
    valid_classes = {'direct_fit', 'fit_with_customization', 'partial_fit', 'future_planned',
                     'no_appropriate_fit', 'supporting_product', 'not_suitable',
                     'insufficient_documentation'}
    seen, normalized, proposals = {}, [], []
    for item in fit.get('matched_products', []):
        name = item.get('product_name', 'CALDIM Enterprise Solution')
        if not isinstance(name, str):
            raise ValueError('Recommendation product name must be text')
        key = name.strip().casefold()
        if key in seen:
            if seen[key] != item:
                raise ValueError('Conflicting recommendations for the same product')
            continue
        seen[key] = item
        product = catalog.get(key) if key else None
        classification = item.get('fit_classification', 'direct_fit')
        review = item.get('requires_staff_review', False)
        if classification not in valid_classes or not isinstance(review, bool):
            raise ValueError('Invalid validated recommendation')
        if classification == 'direct_fit' and item.get('gaps'):
            raise ValueError('Direct fit with unresolved gaps was not validated')
        if product is None and (classification == 'direct_fit' or not review):
            raise ValueError('Unverified recommendation was not validated')
        normalized.append(item)
        record_id = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(
            ['calsmart-recommendation', inputs.conversation_id, inputs.operation_id, key], ensure_ascii=False,
        ))
        proposals.append(RecommendationMutation(
            record_id=str(record_id),
            product_id=product.id if product else None, product_name=name,
            fit_classification=classification, rationale=item.get('rationale', ''),
            evidence_points_json=json.dumps(item.get('evidence_points', []), ensure_ascii=False),
            gaps_json=json.dumps(item.get('gaps', []), ensure_ascii=False),
            requires_staff_review=review,
        ))
    fit['matched_products'] = normalized
    return RecommendationMutationProposal(inputs.conversation_id, tuple(proposals), json.dumps(fit, ensure_ascii=False))


def apply_recommendation_proposal(proposal: RecommendationMutationProposal, conversation):
    """Apply to a caller-authorized conversation; not a fenced staged commit."""
    from apps.products.models import Product
    from apps.recommendations.models import ProductRecommendation
    if str(conversation.id) != proposal.conversation_id:
        raise PermissionDenied('Recommendation proposal belongs to another conversation')
    created = []
    with transaction.atomic():
        for item in proposal.recommendations:
            product = None
            if item.product_id:
                product = Product.objects.select_for_update().filter(
                    id=item.product_id, status='approved', name__iexact=item.product_name.strip(),
                ).first()
                if product is None:
                    raise ValidationError('Approved recommendation product is no longer available')
            elif item.fit_classification == 'direct_fit' or not item.requires_staff_review:
                raise ValidationError('Unverified recommendation is not eligible for persistence')
            values = dict(conversation=conversation, product=product, product_name=item.product_name,
                          fit_classification=item.fit_classification, rationale=item.rationale,
                          evidence_points=json.loads(item.evidence_points_json), gaps=json.loads(item.gaps_json),
                          requires_staff_review=item.requires_staff_review)
            record, was_created = ProductRecommendation.objects.get_or_create(id=item.record_id, defaults=values)
            if not was_created:
                if (record.conversation_id != conversation.id or record.product_id != (product.id if product else None)
                    or record.product_name != item.product_name or record.fit_classification != item.fit_classification
                    or record.rationale != item.rationale or record.evidence_points != values['evidence_points']
                    or record.gaps != values['gaps'] or record.requires_staff_review != item.requires_staff_review):
                    raise ValidationError('Recommendation operation conflicts with an existing record')
            created.append(record)
    return created
