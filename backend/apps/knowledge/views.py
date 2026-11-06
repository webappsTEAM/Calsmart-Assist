from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.knowledge.models import KnowledgeDocument, KnowledgeChunk
from apps.core.permissions import IsStaffOrSuperAdmin

def chunk_text(text, chunk_size=800, overlap=100):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start += (chunk_size - overlap)
    return chunks

class KnowledgeDocumentListView(APIView):
    permission_classes = [IsStaffOrSuperAdmin]

    def get(self, request):
        docs = KnowledgeDocument.objects.all().order_by('-created_at')
        return Response([{
            'id': str(d.id),
            'title': d.title,
            'source_type': d.source_type,
            'status': d.status,
            'chunks_count': d.chunks.count(),
            'uploaded_by': d.uploaded_by,
            'approved_by': d.approved_by,
            'created_at': d.created_at.strftime('%Y-%m-%d %H:%M')
        } for d in docs])

class KnowledgeUploadView(APIView):
    permission_classes = [IsStaffOrSuperAdmin]
    def post(self, request):
        title = request.data.get('title', 'Ingested Document')
        raw_text = request.data.get('text', '')
        source_type = request.data.get('source_type', 'txt')
        uploaded_file = request.FILES.get('file')

        if uploaded_file and not raw_text:
            title = uploaded_file.name
            # If text/markdown
            if uploaded_file.name.endswith(('.txt', '.md')):
                raw_text = uploaded_file.read().decode('utf-8', errors='ignore')
                source_type = 'txt'
            # If PDF
            elif uploaded_file.name.endswith('.pdf'):
                try:
                    from pypdf import PdfReader
                    reader = PdfReader(uploaded_file)
                    raw_text = "\n".join([page.extract_text() or '' for page in reader.pages])
                    source_type = 'pdf'
                except Exception as e:
                    return Response({'error': f"PDF parsing error: {e}"}, status=status.HTTP_400_BAD_REQUEST)

        if not raw_text:
            return Response({'error': 'No text or supported file provided'}, status=status.HTTP_400_BAD_REQUEST)

        doc = KnowledgeDocument.objects.create(
            title=title,
            source_type=source_type,
            raw_text=raw_text,
            status='draft'
        )

        # Chunk and index
        chunks = chunk_text(raw_text)
        for idx, text in enumerate(chunks):
            KnowledgeChunk.objects.create(
                document=doc,
                chunk_index=idx,
                chunk_text=text,
                metadata={'source': title, 'char_length': len(text)}
            )

        return Response({
            'success': True,
            'document_id': str(doc.id),
            'chunks_created': len(chunks),
            'title': doc.title,
            'status': doc.status
        }, status=status.HTTP_201_CREATED)


class KnowledgeDocumentDetailView(APIView):
    permission_classes = [IsStaffOrSuperAdmin]

    def get(self, request, doc_id):
        try:
            doc = KnowledgeDocument.objects.get(id=doc_id)
        except KnowledgeDocument.DoesNotExist:
            return Response({'error': 'Knowledge document not found'}, status=status.HTTP_404_NOT_FOUND)

        return Response({
            'id': str(doc.id),
            'title': doc.title,
            'source_type': doc.source_type,
            'status': doc.status,
            'chunks_count': doc.chunks.count(),
            'uploaded_by': doc.uploaded_by,
            'approved_by': doc.approved_by,
            'created_at': doc.created_at.strftime('%Y-%m-%d %H:%M')
        })

    def patch(self, request, doc_id):
        try:
            doc = KnowledgeDocument.objects.get(id=doc_id)
        except KnowledgeDocument.DoesNotExist:
            return Response({'error': 'Knowledge document not found'}, status=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get('status')
        if new_status and new_status in dict(KnowledgeDocument.STATUS_CHOICES):
            doc.status = new_status
            if new_status in ('approved', 'published'):
                doc.approved_by = getattr(request.user, 'username', 'staff_admin')
            doc.save()

        return Response({
            'success': True,
            'id': str(doc.id),
            'status': doc.status,
            'approved_by': doc.approved_by
        })

    def delete(self, request, doc_id):
        try:
            doc = KnowledgeDocument.objects.get(id=doc_id)
        except KnowledgeDocument.DoesNotExist:
            return Response({'error': 'Knowledge document not found'}, status=status.HTTP_404_NOT_FOUND)

        doc.delete()
        return Response({'success': True, 'message': 'Document deleted'}, status=status.HTTP_204_NO_CONTENT)


