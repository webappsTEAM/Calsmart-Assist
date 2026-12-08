"""Administrator product-knowledge review (DATA-01) and expo readiness.

Reuses the staff session permissions and the activity audit log. Nothing is
approved automatically: evidence changes state only through an explicit
administrator decision recorded with the reviewer's identity.
"""
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import ActivityAuditLog
from apps.core.permissions import IsStaffAdmin, IsStaffManagerOrAdmin, resolve_staff_context
from apps.knowledge.models import KnowledgeDocument
from apps.products.evidence import (MISSING_HINT, applicable_document_ids, evidence_problem, product_readiness)
from apps.products.models import CapabilityEvidence, Product, ProductDocumentApplicability

EDITABLE_TEXT = {'tagline': 255, 'description': 4000, 'category': 150}
EDITABLE_LISTS = ('industries', 'supported_problems')


def _audit(request, action, resource_type, resource_id, details):
    _, role, _, actor = resolve_staff_context(request)
    ActivityAuditLog.objects.create(actor_type='staff', actor_id=actor, action=action, resource_type=resource_type,
                                    resource_id=str(resource_id), details={**details, 'role': role})
    return actor


def _missing_requirements():
    """Exact missing-information notes recorded by the evidence preparation spec."""
    try:
        from apps.products.management.commands.prepare_capability_evidence import load_spec
        spec = load_spec()
    except Exception:
        return {}
    return {(m['product'], m['capability']): m for m in spec.get('missing', [])}


def _serialize_evidence(ev, applicable):
    problem = evidence_problem(ev, applicable_ids=applicable)
    return {
        'id': str(ev.id), 'status': ev.status, 'document_id': str(ev.document_id), 'document_title': ev.document.title,
        'document_status': ev.document.status, 'section': ev.section, 'excerpt': ev.excerpt,
        'limitations': ev.limitations, 'prepared_by': ev.prepared_by, 'reviewed_by': ev.reviewed_by,
        'reviewed_at': ev.reviewed_at.isoformat() if ev.reviewed_at else None, 'review_notes': ev.review_notes,
        'valid': not problem, 'problem': problem,
        'eligible': ev.status == 'approved' and not problem and ev.document.status in ('approved', 'published'),
    }


class ProductKnowledgeReadinessView(APIView):
    """Per-product readiness from real counts; no percentages or rounding up."""
    permission_classes = [IsStaffManagerOrAdmin]

    def get(self, request):
        products = Product.objects.filter(is_active=True).order_by('display_order', 'name')
        return Response({'generated_at': timezone.now().isoformat(),
                         'products': [product_readiness(p) for p in products]})


class ProductKnowledgeDetailView(APIView):
    def get_permissions(self):
        return [IsStaffAdmin()] if self.request.method == 'PATCH' else [IsStaffManagerOrAdmin()]

    def get(self, request, product_id):
        product = Product.objects.filter(id=product_id, is_active=True).first()
        if product is None:
            return Response({'error': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)
        applicable = applicable_document_ids(product.id)
        shared = {a.document_id: a for a in ProductDocumentApplicability.objects.filter(product=product, is_active=True)}
        docs = KnowledgeDocument.objects.filter(id__in=applicable).order_by('title')
        missing = _missing_requirements()
        capabilities = []
        for cap in product.capabilities.filter(is_active=True).order_by('name'):
            evidence = [_serialize_evidence(ev, applicable) for ev in cap.evidence.filter(is_active=True)
                        .select_related('document').order_by('created_at')]
            note = missing.get((product.slug, cap.name))
            capabilities.append({
                'id': str(cap.id), 'name': cap.name, 'description': cap.description,
                'record_limitations': cap.limitations, 'source_reference': cap.source_reference,
                'evidence': evidence,
                'eligible': any(e['eligible'] for e in evidence),
                'missing_information': (note['required'] if note else (MISSING_HINT if not evidence else '')),
                'related_source': note.get('related_source', '') if note else '',
            })
        return Response({
            'product': {'id': str(product.id), 'name': product.name, 'slug': product.slug, 'status': product.status,
                        'category': product.category, 'tagline': product.tagline, 'description': product.description,
                        'industries': product.industries, 'supported_problems': product.supported_problems},
            'readiness': product_readiness(product),
            'documents': [{'id': str(d.id), 'title': d.title, 'status': d.status, 'version': d.version,
                           'chunks_count': d.chunks.count(), 'review_notes': d.review_notes,
                           'association': 'shared' if d.id in shared else 'product'} for d in docs],
            'capabilities': capabilities,
        })

    def patch(self, request, product_id):
        product = Product.objects.filter(id=product_id, is_active=True).first()
        if product is None:
            return Response({'error': 'Product not found.'}, status=status.HTTP_404_NOT_FOUND)
        changes = {}
        for field, limit in EDITABLE_TEXT.items():
            if field in request.data:
                value = str(request.data.get(field) or '').strip()
                if field == 'description' and not value:
                    return Response({'error': 'Description cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)
                if len(value) > limit:
                    return Response({'error': f'{field} must be at most {limit} characters.'}, status=status.HTTP_400_BAD_REQUEST)
                changes[field] = value
        for field in EDITABLE_LISTS:
            if field in request.data:
                value = request.data.get(field)
                if not isinstance(value, list) or len(value) > 12 or not all(isinstance(v, str) and 0 < len(v.strip()) <= 200 for v in value):
                    return Response({'error': f'{field} must be a list of up to 12 short text items.'}, status=status.HTTP_400_BAD_REQUEST)
                changes[field] = [v.strip() for v in value]
        if not changes:
            return Response({'error': 'No editable product fields were provided.'}, status=status.HTTP_400_BAD_REQUEST)
        before = {field: getattr(product, field) for field in changes}
        for field, value in changes.items():
            setattr(product, field, value)
        product.save(update_fields=[*changes, 'updated_at'] if hasattr(product, 'updated_at') else list(changes))
        _audit(request, 'product_information_updated', 'Product', product.id,
               {'fields': sorted(changes), 'before': {k: str(v)[:200] for k, v in before.items()}})
        return Response({'success': True, 'product_id': str(product.id), 'updated': sorted(changes)})


class CapabilityEvidenceReviewView(APIView):
    """Administrator decision on one evidence record: approve or reject, never automatic."""
    permission_classes = [IsStaffAdmin]

    def post(self, request, evidence_id):
        decision = str(request.data.get('decision') or '').strip().lower()
        notes = str(request.data.get('notes') or '').strip()[:2000]
        if decision not in ('approve', 'reject'):
            return Response({'error': 'Decision must be "approve" or "reject".'}, status=status.HTTP_400_BAD_REQUEST)
        if decision == 'reject' and not notes:
            return Response({'error': 'A rejection needs a note explaining what is wrong or missing.'},
                            status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            ev = (CapabilityEvidence.objects.select_for_update().select_related('capability', 'document')
                  .filter(id=evidence_id, is_active=True).first())
            if ev is None:
                return Response({'error': 'Evidence record not found.'}, status=status.HTTP_404_NOT_FOUND)
            problem = evidence_problem(ev)
            if decision == 'approve' and problem:
                return Response({'error': f'Cannot approve: {problem}', 'code': 'EVIDENCE_INVALID'},
                                status=status.HTTP_409_CONFLICT)
            _, _, _, actor = resolve_staff_context(request)
            if decision == 'approve' and actor and actor == ev.prepared_by:
                return Response({'error': 'Evidence must be approved by someone other than its preparer.',
                                 'code': 'FOUR_EYES_VIOLATION'}, status=status.HTTP_403_FORBIDDEN)
            previous = ev.status
            ev.status = 'approved' if decision == 'approve' else 'rejected'
            ev.reviewed_by = actor
            ev.reviewed_at = timezone.now()
            if notes:
                ev.review_notes = notes
            ev.save(update_fields=['status', 'reviewed_by', 'reviewed_at', 'review_notes', 'updated_at'])
            _audit(request, f'capability_evidence_{ev.status}', 'CapabilityEvidence', ev.id,
                   {'capability': ev.capability.name, 'product_id': str(ev.capability.product_id),
                    'document_id': str(ev.document_id), 'from': previous, 'notes': notes[:200]})
        applicable = applicable_document_ids(ev.capability.product_id)
        return Response({'success': True, 'evidence': _serialize_evidence(ev, applicable),
                         'readiness': product_readiness(ev.capability.product)})


class ProductDocumentApplicabilityView(APIView):
    """Explicitly approve (or withdraw) use of another product's document for this product."""
    permission_classes = [IsStaffAdmin]

    def post(self, request, product_id):
        product = Product.objects.filter(id=product_id, is_active=True).first()
        doc = KnowledgeDocument.objects.filter(id=request.data.get('document_id'), is_active=True).first()
        if product is None or doc is None:
            return Response({'error': 'Product or document not found.'}, status=status.HTTP_404_NOT_FOUND)
        if doc.product_id == product.id:
            return Response({'error': 'The document already belongs to this product.'}, status=status.HTTP_400_BAD_REQUEST)
        notes = str(request.data.get('notes') or '').strip()[:1000]
        if not notes:
            return Response({'error': 'Explain why this document applies to the product.'}, status=status.HTTP_400_BAD_REQUEST)
        _, _, _, actor = resolve_staff_context(request)
        link, created = ProductDocumentApplicability.objects.update_or_create(
            product=product, document=doc,
            defaults={'approved_by': actor, 'approved_at': timezone.now(), 'notes': notes, 'is_active': True})
        _audit(request, 'product_document_applicability_approved', 'KnowledgeDocument', doc.id,
               {'product_id': str(product.id), 'notes': notes[:200]})
        return Response({'success': True, 'created': created}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def delete(self, request, product_id):
        link = ProductDocumentApplicability.objects.filter(product_id=product_id, document_id=request.data.get('document_id'),
                                                           is_active=True).first()
        if link is None:
            return Response({'error': 'No shared-document approval found.'}, status=status.HTTP_404_NOT_FOUND)
        link.is_active = False
        link.save(update_fields=['is_active', 'updated_at'])
        _audit(request, 'product_document_applicability_withdrawn', 'KnowledgeDocument', link.document_id,
               {'product_id': str(product_id)})
        return Response({'success': True})
