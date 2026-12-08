"""DATA-01 capability evidence: eligibility, proposal validation and readiness.

Nothing here approves anything. Approval is an administrator action recorded on
``CapabilityEvidence``; this module only decides whether an approved record is
still valid evidence (same product, unchanged approved/published document, exact
passage present) and reports readiness from real database counts.
"""
import hashlib
import re
from collections import defaultdict

ELIGIBLE_DOCUMENT_STATUSES = ('approved', 'published')
MIN_EXCERPT_CHARS = 40
MAX_EXCERPT_CHARS = 1200


def document_checksum(text):
    return hashlib.sha256((text or '').encode('utf-8')).hexdigest()


def applicable_document_ids(product_id):
    """Documents whose knowledge may be used for one product: its own, plus shared
    documents an administrator explicitly marked as applicable to it."""
    from apps.knowledge.models import KnowledgeDocument
    from apps.products.models import ProductDocumentApplicability
    own = set(KnowledgeDocument.objects.filter(product_id=product_id, is_active=True).values_list('id', flat=True))
    shared = set(ProductDocumentApplicability.objects.filter(product_id=product_id, is_active=True,
                                                             document__is_active=True).values_list('document_id', flat=True))
    return own | shared


def evidence_problem(evidence, document=None, applicable_ids=None):
    """Return why an evidence record cannot support its capability, or '' if it can."""
    doc = document or evidence.document
    cap = evidence.capability
    if not doc.is_active:
        return 'Document is inactive.'
    if applicable_ids is None:
        applicable_ids = applicable_document_ids(cap.product_id)
    if doc.id not in applicable_ids:
        return 'Document is not associated with this product.'
    excerpt = (evidence.excerpt or '').strip()
    if len(excerpt) < MIN_EXCERPT_CHARS:
        return 'Supporting passage is too short to establish the capability.'
    if excerpt not in (doc.raw_text or ''):
        return 'Supporting passage no longer appears verbatim in the document.'
    if evidence.document_checksum != document_checksum(doc.raw_text):
        return 'Document text changed after the evidence was prepared; review it again.'
    return ''


def validate_proposal(capability, document, excerpt):
    """Raise ValueError unless a proposal could become valid evidence after review."""
    excerpt = (excerpt or '').strip()
    if not MIN_EXCERPT_CHARS <= len(excerpt) <= MAX_EXCERPT_CHARS:
        raise ValueError(f'Supporting passage must be {MIN_EXCERPT_CHARS}-{MAX_EXCERPT_CHARS} characters.')
    if document.id not in applicable_document_ids(capability.product_id):
        raise ValueError('The document is not associated with the capability\'s product.')
    if excerpt not in (document.raw_text or ''):
        raise ValueError('The supporting passage must appear verbatim in the document.')
    return excerpt


def eligible_evidence(product_ids=None):
    """Approved, currently valid evidence by capability id (approved/published documents only)."""
    from apps.products.models import CapabilityEvidence
    qs = CapabilityEvidence.objects.filter(
        status='approved', is_active=True, capability__is_active=True,
        capability__product__status='approved', capability__product__is_active=True,
        document__status__in=ELIGIBLE_DOCUMENT_STATUSES,
    ).select_related('capability', 'document')
    if product_ids is not None:
        qs = qs.filter(capability__product_id__in=list(product_ids))
    applicable = {}
    result = defaultdict(list)
    for ev in qs.order_by('created_at'):
        pid = ev.capability.product_id
        if pid not in applicable:
            applicable[pid] = applicable_document_ids(pid)
        if not evidence_problem(ev, applicable_ids=applicable[pid]):
            result[ev.capability_id].append(ev)
    return result


_HEADING = re.compile(r'^(#{1,6}\s+\S.*|\d+\. [A-Z].{2,80}|Module \d+:.+|\d{2} [A-Z].{3,100}|[A-Z] · [A-Z].{3,80})$')


def extract_passage(text, start, end=None, end_line_containing=None):
    """Locate an exact passage by anchors. Raises ValueError when an anchor is missing or ambiguous."""
    text = text or ''
    if text.count(start) != 1:
        raise ValueError(f'Start anchor found {text.count(start)} times: {start[:60]!r}')
    i = text.index(start)
    if end_line_containing:
        j = text.find(end_line_containing, i)
        if j < 0:
            raise ValueError(f'End line anchor not found: {end_line_containing[:60]!r}')
        stop = text.find('\n', j)
    elif end:
        j = text.find(end, i)
        if j < 0:
            raise ValueError(f'End anchor not found: {end[:60]!r}')
        stop = j + len(end)
    else:
        stop = text.find('\n', i)
    stop = len(text) if stop < 0 else stop
    passage = text[i:stop].strip()
    return passage


def section_of(text, passage):
    """Nearest preceding heading in the document, for the evidence 'section' field."""
    before = (text or '')[:max(0, (text or '').find(passage))]
    for line in reversed(before.split('\n')):
        line = line.strip()
        if _HEADING.match(line):
            return line.lstrip('#').strip()[:255]
    return 'Document introduction'


MISSING_HINT = ('Add an approved or published product document that describes this capability, then '
                'record the exact supporting passage for administrator review.')


def product_readiness(product):
    """Real counts for one product. Readiness never rounds up missing evidence."""
    from apps.knowledge.models import KnowledgeDocument
    from apps.products.models import CapabilityEvidence
    doc_ids = applicable_document_ids(product.id)
    docs = KnowledgeDocument.objects.filter(id__in=doc_ids)
    published = docs.filter(status__in=ELIGIBLE_DOCUMENT_STATUSES).count()
    caps = list(product.capabilities.filter(is_active=True).values_list('id', flat=True))
    evidence = list(CapabilityEvidence.objects.filter(capability_id__in=caps, is_active=True)
                    .values_list('capability_id', 'status'))
    reviewed = {cid for cid, st in evidence if st in ('approved', 'rejected')}
    proposed = {cid for cid, st in evidence if st == 'proposed'} - reviewed
    eligible = set(eligible_evidence([product.id]).keys())
    missing = [cid for cid in caps if cid not in {c for c, _ in evidence}]
    from apps.products.knowledge_structure import coverage
    documented = coverage(product) if published else {
        'documented_sections': {}, 'documented_modules': 0, 'missing_information': [], 'excluded_sections': []}
    documented_kinds = [k for k, n in documented['documented_sections'].items() if n and k != 'overview']
    if product.status != 'approved' or not product.is_active:
        state, label = 'unavailable', 'Not available for product chat'
    elif not published:
        state, label = 'no_published_documents', 'No approved or published documents'
    elif not eligible and documented_kinds:
        state, label = 'documented', 'Explained from published documentation - capability evidence awaiting approval'
    elif not eligible:
        state, label = 'overview_only', 'Overview only - no approved capability evidence'
    elif len(eligible) < len(caps):
        state, label = 'partial', 'Partially evidenced'
    else:
        state, label = 'ready', 'All capabilities evidenced'
    return {
        'product_id': str(product.id), 'product_name': product.name, 'slug': product.slug,
        'category': product.category, 'product_status': product.status,
        'documents_total': docs.count(), 'documents_published': published,
        'documents_pending': docs.exclude(status__in=ELIGIBLE_DOCUMENT_STATUSES).exclude(status='archived').count(),
        'capabilities_total': len(caps), 'capabilities_reviewed': len(reviewed),
        'capabilities_awaiting_review': len(proposed), 'capabilities_eligible': len(eligible),
        'capabilities_missing_evidence': len(missing),
        'chat_readiness': state, 'chat_readiness_label': label,
        # Document-derived coverage (what the product chat can explain), never counted as approval.
        'documented_sections': documented['documented_sections'],
        'documented_section_count': sum(documented['documented_sections'].values()),
        'documented_modules': documented['documented_modules'],
        'missing_information': documented['missing_information'],
        'excluded_sections': documented['excluded_sections'],
    }
