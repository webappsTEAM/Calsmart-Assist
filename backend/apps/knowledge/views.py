import hashlib
import os
import tempfile

from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import ActivityAuditLog
from apps.core.permissions import IsStaffManagerOrAdmin, resolve_staff_context
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument, KnowledgeRevision
from apps.staff.models import StaffAssignment
from apps.uploads.extractor import extract_document_text


def chunk_text(text, chunk_size=800, overlap=100):
    chunks = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += step
    return chunks


ALLOWED_TRANSITIONS = {
    ('draft', 'pending_approval'): 'submitted_for_approval',
    ('draft', 'archived'): 'archived',
    ('pending_approval', 'approved'): 'approved',
    ('pending_approval', 'draft'): 'returned_to_draft',
    ('pending_approval', 'archived'): 'archived',
    ('approved', 'published'): 'published',
    ('approved', 'draft'): 'returned_to_draft',
    ('approved', 'archived'): 'archived',
    ('published', 'archived'): 'archived',
    ('archived', 'draft'): 'reopened_to_draft',
}

ACTION_TO_TARGET_STATUS = {
    'submit': 'pending_approval',
    'submit_for_approval': 'pending_approval',
    'approve': 'approved',
    'publish': 'published',
    'archive': 'archived',
    'reopen': 'draft',
    'reject': 'draft',
    'request_changes': 'draft',
}


def _serialize_knowledge_doc(doc: KnowledgeDocument, include_revisions: bool = False):
    payload = {
        'id': str(doc.id),
        'title': doc.title,
        'source_type': doc.source_type,
        'status': doc.status,
        'version': doc.version,
        'chunks_count': doc.chunks.count(),
        'product_id': str(doc.product_id) if doc.product_id else None,
        'product_name': doc.product.name if doc.product_id else None,
        'uploaded_by': doc.uploaded_by,
        'submitted_by': doc.submitted_by,
        'reviewed_by': doc.reviewed_by,
        'approved_by': doc.approved_by,
        'review_notes': doc.review_notes,
        'published_at': doc.published_at.isoformat() if doc.published_at else None,
        'archived_at': doc.archived_at.isoformat() if doc.archived_at else None,
        'created_at': doc.created_at.strftime('%Y-%m-%d %H:%M'),
    }
    if include_revisions:
        payload['revisions'] = [
            {
                'id': str(rev.id),
                'version': rev.version,
                'action': rev.action,
                'actor': rev.actor,
                'from_status': rev.from_status,
                'to_status': rev.to_status,
                'notes': rev.notes,
                'created_at': rev.created_at.isoformat(),
            }
            for rev in doc.revisions.all()[:20]
        ]
    return payload


class KnowledgeDocumentListView(APIView):
    permission_classes = [IsStaffManagerOrAdmin]

    def get(self, request):
        docs = KnowledgeDocument.objects.select_related('product').order_by('-created_at')
        return Response([_serialize_knowledge_doc(d) for d in docs])


class KnowledgeUploadView(APIView):
    permission_classes = [IsStaffManagerOrAdmin]

    def post(self, request):
        _, _, _, actor = resolve_staff_context(request)
        title = str(request.data.get('title') or '').strip()
        raw_text = str(request.data.get('text') or '').strip()
        source_type = str(request.data.get('source_type') or 'txt').strip().lower()
        uploaded_file = request.FILES.get('file')

        if uploaded_file:
            if not title:
                title = uploaded_file.name
            ext = os.path.splitext(uploaded_file.name)[1].lower()
            allowed_exts = {'.txt', '.md', '.pdf', '.docx', '.xlsx', '.pptx', '.csv'}
            if ext not in allowed_exts:
                return Response(
                    {'error': f"Unsupported knowledge file type '{ext}'. Allowed: {', '.join(sorted(allowed_exts))}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            ext_to_source = {
                '.txt': 'txt',
                '.md': 'txt',
                '.csv': 'txt',
                '.pdf': 'pdf',
                '.docx': 'docx',
                '.xlsx': 'xlsx',
                '.pptx': 'pptx',
            }
            source_type = ext_to_source.get(ext, source_type)
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                for chunk in uploaded_file.chunks():
                    tmp.write(chunk)
                tmp_path = tmp.name
            try:
                if ext in {'.txt', '.md'}:
                    with open(tmp_path, 'r', encoding='utf-8', errors='replace') as fh:
                        raw_text = fh.read().strip()
                else:
                    extracted, summary = extract_document_text(tmp_path, ext)
                    raw_text = (extracted or '').strip()
                    if not raw_text and summary and summary.lower().startswith('extraction error'):
                        return Response({'error': summary}, status=status.HTTP_400_BAD_REQUEST)
            finally:
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

        if not title:
            title = 'Ingested Document'
        if not raw_text:
            return Response({'error': 'No extractable text or supported file provided.'}, status=status.HTTP_400_BAD_REQUEST)

        if source_type not in dict(KnowledgeDocument.SOURCE_TYPES):
            source_type = 'txt'

        product = None
        product_id = str(request.data.get('product_id') or '').strip()
        if product_id:
            from django.core.exceptions import ValidationError
            from apps.products.models import Product
            try:
                product = Product.objects.filter(id=product_id, is_active=True).first()
            except (ValidationError, ValueError):
                product = None
            if product is None:
                return Response({'error': 'Selected product was not found.'}, status=status.HTTP_400_BAD_REQUEST)

        checksum = hashlib.sha256(raw_text.encode('utf-8')).hexdigest()
        doc = KnowledgeDocument.objects.create(
            product=product,
            title=title,
            source_type=source_type,
            raw_text=raw_text,
            status='draft',
            uploaded_by=actor,
            version=1,
        )

        chunks = chunk_text(raw_text)
        for idx, text_part in enumerate(chunks):
            KnowledgeChunk.objects.create(
                document=doc,
                chunk_index=idx,
                chunk_text=text_part,
                metadata={'source': title, 'char_length': len(text_part), 'checksum': checksum[:12]},
            )

        KnowledgeRevision.objects.create(
            document=doc,
            version=1,
            action='uploaded',
            actor=actor,
            from_status='',
            to_status='draft',
            notes='Initial ingestion in draft state',
            content_checksum=checksum,
        )
        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=actor,
            action='knowledge_document_uploaded',
            resource_type='KnowledgeDocument',
            resource_id=str(doc.id),
            details={'title': doc.title, 'source_type': source_type, 'chunks_created': len(chunks)},
        )

        return Response({
            'success': True,
            'document_id': str(doc.id),
            'chunks_created': len(chunks),
            'title': doc.title,
            'status': doc.status,
            'uploaded_by': doc.uploaded_by,
            'version': doc.version,
        }, status=status.HTTP_201_CREATED)


class KnowledgeDocumentDetailView(APIView):
    permission_classes = [IsStaffManagerOrAdmin]

    def get(self, request, doc_id):
        try:
            doc = KnowledgeDocument.objects.get(id=doc_id)
        except KnowledgeDocument.DoesNotExist:
            return Response({'error': 'Knowledge document not found'}, status=status.HTTP_404_NOT_FOUND)

        return Response(_serialize_knowledge_doc(doc, include_revisions=True))

    def patch(self, request, doc_id):
        try:
            doc = KnowledgeDocument.objects.get(id=doc_id)
        except KnowledgeDocument.DoesNotExist:
            return Response({'error': 'Knowledge document not found'}, status=status.HTTP_404_NOT_FOUND)

        _, role, _, actor = resolve_staff_context(request)
        action_name = str(request.data.get('action') or '').strip().lower()
        requested_status = str(request.data.get('status') or '').strip().lower()
        notes = str(request.data.get('notes') or '').strip()

        target_status = ACTION_TO_TARGET_STATUS.get(action_name) if action_name else requested_status
        if not target_status:
            return Response(
                {'error': 'Provide a valid workflow action or target status.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if target_status not in dict(KnowledgeDocument.STATUS_CHOICES):
            return Response(
                {'error': f"Invalid knowledge status '{target_status}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if target_status == doc.status:
            return Response(
                {'error': f"Document is already in '{doc.status}' state.", 'code': 'NO_STATE_CHANGE'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        transition_label = ALLOWED_TRANSITIONS.get((doc.status, target_status))
        if not transition_label:
            return Response(
                {
                    'error': f"Invalid transition from '{doc.status}' to '{target_status}'. Follow draft -> pending_approval -> approved -> published.",
                    'code': 'INVALID_WORKFLOW_TRANSITION',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # G09: Enforce four-eyes reviewer check when more than one active admin/manager exists
        if target_status in ('approved', 'published'):
            if doc.status == 'pending_approval' and target_status == 'approved':
                reviewers_count = StaffAssignment.objects.filter(
                    is_active=True,
                    user__is_active=True,
                    role__in=['admin', 'manager'],
                ).count()
                same_author = actor in {doc.uploaded_by, doc.submitted_by} and bool(actor)
                if reviewers_count > 1 and same_author:
                    return Response(
                        {
                            'error': 'Four-eyes governance requires a different manager/admin reviewer to approve this document.',
                            'code': 'FOUR_EYES_VIOLATION',
                        },
                        status=status.HTTP_403_FORBIDDEN,
                    )

        prev_status = doc.status
        now = timezone.now()
        doc.status = target_status
        doc.version = (doc.version or 1) + 1
        if notes:
            doc.review_notes = notes

        if target_status == 'pending_approval':
            doc.submitted_by = actor
        elif target_status == 'approved':
            doc.reviewed_by = actor
            doc.approved_by = actor
        elif target_status == 'published':
            doc.published_at = now
            if not doc.approved_by:
                doc.approved_by = actor
        elif target_status == 'archived':
            doc.archived_at = now

        doc.save()

        checksum = hashlib.sha256((doc.raw_text or '').encode('utf-8')).hexdigest()
        KnowledgeRevision.objects.create(
            document=doc,
            version=doc.version,
            action=transition_label,
            actor=actor,
            from_status=prev_status,
            to_status=doc.status,
            notes=notes,
            content_checksum=checksum,
        )
        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=actor,
            action=f'knowledge_document_{transition_label}',
            resource_type='KnowledgeDocument',
            resource_id=str(doc.id),
            details={'from': prev_status, 'to': doc.status, 'role': role, 'notes': notes[:200]},
        )

        payload = _serialize_knowledge_doc(doc, include_revisions=True)
        payload['success'] = True
        return Response(payload)

    def delete(self, request, doc_id):
        try:
            doc = KnowledgeDocument.objects.get(id=doc_id)
        except KnowledgeDocument.DoesNotExist:
            return Response({'error': 'Knowledge document not found'}, status=status.HTTP_404_NOT_FOUND)

        _, _, _, actor = resolve_staff_context(request)
        doc_title = doc.title
        doc.delete()
        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=actor,
            action='knowledge_document_deleted',
            resource_type='KnowledgeDocument',
            resource_id=str(doc_id),
            details={'title': doc_title},
        )
        return Response({'success': True, 'message': 'Document deleted'}, status=status.HTTP_204_NO_CONTENT)
