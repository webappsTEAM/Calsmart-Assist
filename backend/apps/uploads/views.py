import os
import socket
import secrets
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.http import HttpResponse, FileResponse, StreamingHttpResponse
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.conversations.models import Conversation
from apps.sessions_app.models import VisitorSession
from apps.uploads.models import MobileUploadSession, UploadedDocument
from apps.uploads.serializers import MobileUploadSessionSerializer, UploadedDocumentSerializer
from apps.uploads.utils import generate_upload_token, hash_token, generate_qr_data_url, sanitize_filename
from apps.uploads.extractor import calculate_checksum, validate_file_content, extract_document_text
from apps.conversations.views import check_conversation_ownership

def check_document_ownership(request, doc: UploadedDocument) -> bool:
    """Verifies that the request belongs to the document owner or authorized staff."""
    if request.user and (getattr(request.user, 'is_staff', False) or getattr(request.user, 'is_superuser', False)):
        return True
    staff_key = getattr(settings, 'STAFF_API_KEY', None)
    if staff_key and (request.headers.get('X-Staff-Token') == staff_key or request.headers.get('x-staff-token') == staff_key):
        return True

    # Check upload session token
    raw_token = request.headers.get('X-Upload-Token') or request.query_params.get('token')
    if raw_token and doc.upload_session:
        if hash_token(raw_token) == doc.upload_session.token_hash:
            return True

    # Check visitor session token
    session_token = request.headers.get('X-Session-Token') or request.headers.get('x-session-token') or request.query_params.get('session_token')
    if session_token:
        session = VisitorSession.objects.filter(session_token=session_token, is_active=True).first()
        if not session:
            session = VisitorSession.objects.filter(id=session_token, is_active=True).first()
        if session and session.visitor_id == doc.visitor_id:
            return True

    return False

def get_network_ip(request=None) -> str:
    """
    Returns the network IP reachable by external devices (e.g. mobile phones on Wi-Fi).
    If the request host is already a network IP or domain, use it.
    Otherwise, resolves the local LAN IP (e.g., 192.168.1.27).
    """
    if request:
        try:
            req_host = request.get_host().split(':')[0]
            if req_host and req_host not in ('localhost', '127.0.0.1', '0.0.0.0', 'testserver'):
                return req_host
        except Exception:
            pass

    env_ip = os.getenv('NETWORK_HOST_IP')
    if env_ip:
        return env_ip

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '192.168.1.27'


class CreateUploadSessionView(APIView):
    """Generates a secure, short-lived QR upload session scoped to the active conversation."""

    def post(self, request):
        conversation_id = request.data.get('conversation_id')
        if not conversation_id:
            return Response({'error': 'conversation_id is required'}, status=status.HTTP_400_BAD_REQUEST)

        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to create an upload session for this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        visitor = conv.visitor
        visitor_session = conv.session

        raw_token, token_hash = generate_upload_token()
        expiry_minutes = getattr(settings, 'MOBILE_UPLOAD_TOKEN_EXPIRY_MINUTES', 10)
        expires_at = timezone.now() + timedelta(minutes=expiry_minutes)

        upload_session = MobileUploadSession.objects.create(
            visitor=visitor,
            visitor_session=visitor_session,
            conversation=conv,
            token_hash=token_hash,
            status='created',
            expires_at=expires_at,
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )

        # Build Mobile Upload URL pointing to client reachable over network
        network_ip = get_network_ip(request)
        # Port 8000 serves the frontend SPA directly through Django and is permitted by Windows Firewall on Wi-Fi.
        # Can be customized with FRONTEND_PORT in .env (e.g. 5173 for Vite dev server)
        port = os.getenv('FRONTEND_PORT', '8000')
        upload_url = f"http://{network_ip}:{port}/mobile-upload?session_id={upload_session.id}&token={raw_token}"

        qr_data_url = generate_qr_data_url(upload_url)

        return Response({
            'success': True,
            'session_id': str(upload_session.id),
            'raw_token': raw_token,
            'upload_url': upload_url,
            'qr_code_data_url': qr_data_url,
            'expires_at': expires_at.isoformat(),
            'expires_in_seconds': int(timedelta(minutes=expiry_minutes).total_seconds()),
            'visitor': {
                'name': visitor.full_name,
                'company': visitor.company_name,
                'industry': visitor.industry,
            }
        }, status=status.HTTP_201_CREATED)


class UploadSessionStatusView(APIView):
    """Provides current status and uploaded documents for an upload session."""

    def get(self, request, session_id):
        upload_session = get_object_or_404(MobileUploadSession, id=session_id)

        # Check and update expiry
        if upload_session.status not in ['revoked', 'expired'] and timezone.now() > upload_session.expires_at:
            upload_session.status = 'expired'
            upload_session.save(update_fields=['status', 'updated_at'])

        # Optional token verification if called by mobile
        token = request.headers.get('X-Upload-Token') or request.query_params.get('token')
        if token:
            thash = hash_token(token)
            if thash != upload_session.token_hash:
                return Response({'error': 'Invalid upload authorization token'}, status=status.HTTP_403_FORBIDDEN)

        serializer = MobileUploadSessionSerializer(upload_session)
        data = serializer.data
        data['remaining_seconds'] = max(0, int((upload_session.expires_at - timezone.now()).total_seconds()))
        return Response(data)


class MobileConnectView(APIView):
    """Called by mobile phone when QR code is scanned to notify desktop in real time."""

    def post(self, request, session_id):
        upload_session = get_object_or_404(MobileUploadSession, id=session_id)
        raw_token = request.data.get('token') or request.headers.get('X-Upload-Token')

        if not raw_token or hash_token(raw_token) != upload_session.token_hash:
            return Response({'error': 'Invalid or missing upload authorization token'}, status=status.HTTP_403_FORBIDDEN)

        if not upload_session.is_active:
            return Response({'error': f'Upload session is {upload_session.status}'}, status=status.HTTP_400_BAD_REQUEST)

        if upload_session.status == 'created':
            upload_session.status = 'connected'
            upload_session.connected_at = timezone.now()
            upload_session.save(update_fields=['status', 'connected_at', 'updated_at'])

        return Response({
            'success': True,
            'status': upload_session.status,
            'visitor_name': upload_session.visitor.full_name,
            'company_name': upload_session.visitor.company_name,
            'conversation_id': str(upload_session.conversation.id),
        })


class UploadFilesView(APIView):
    """Accepts single or multiple files from either mobile phone (with token) or desktop."""

    def post(self, request, session_id):
        upload_session = get_object_or_404(MobileUploadSession, id=session_id)
        raw_token = request.data.get('token') or request.headers.get('X-Upload-Token') or request.query_params.get('token')

        # Verify token authorization
        if not raw_token or hash_token(raw_token) != upload_session.token_hash:
            return Response({'error': 'Unauthorized: Invalid upload token'}, status=status.HTTP_403_FORBIDDEN)

        if not upload_session.is_active:
            return Response({'error': f'Upload session is {upload_session.status}'}, status=status.HTTP_400_BAD_REQUEST)

        files = request.FILES.getlist('files')
        if not files and 'file' in request.FILES:
            files = [request.FILES['file']]

        if not files:
            return Response({'error': 'No files provided for upload'}, status=status.HTTP_400_BAD_REQUEST)

        max_files = getattr(settings, 'MAX_FILES_PER_SESSION', 10)
        current_count = upload_session.documents.count()
        if current_count + len(files) > max_files:
            return Response({
                'error': f'Upload exceeds maximum allowed files ({max_files} files per session).'
            }, status=status.HTTP_400_BAD_REQUEST)

        max_bytes = getattr(settings, 'MAX_UPLOAD_SIZE_BYTES', 25 * 1024 * 1024)
        processed_docs = []
        errors = []

        upload_session.status = 'uploading'
        upload_session.save(update_fields=['status', 'updated_at'])

        for f in files:
            orig_name = sanitize_filename(f.name)
            file_size = f.size

            if file_size > max_bytes:
                errors.append(f"{orig_name}: File exceeds {max_bytes // (1024*1024)} MB limit.")
                continue

            checksum = calculate_checksum(f)

            # Prevent duplicate uploads within the same conversation
            existing = UploadedDocument.objects.filter(
                conversation=upload_session.conversation,
                checksum=checksum
            ).first()
            if existing:
                processed_docs.append(existing)
                continue

            is_valid, err_msg, ext = validate_file_content(f, orig_name)
            if not is_valid:
                errors.append(f"{orig_name}: {err_msg}")
                continue

            # Create document record
            doc = UploadedDocument.objects.create(
                upload_session=upload_session,
                visitor=upload_session.visitor,
                conversation=upload_session.conversation,
                original_filename=orig_name,
                file=f,
                file_type=f.content_type or 'application/octet-stream',
                file_extension=ext,
                file_size=file_size,
                checksum=checksum,
                validation_status='valid',
                processing_status='processing'
            )

            # Extract text & summary
            try:
                extracted_text, summary = extract_document_text(doc.file.path, ext)
                doc.extracted_text = extracted_text
                doc.text_summary = summary
                doc.processing_status = 'ready'
                doc.processed_at = timezone.now()
            except Exception as e:
                doc.processing_status = 'failed'
                doc.error_message = str(e)

            doc.save()
            processed_docs.append(doc)

        upload_session.status = 'completed'
        upload_session.save(update_fields=['status', 'updated_at'])

        return Response({
            'success': len(processed_docs) > 0,
            'uploaded_count': len(processed_docs),
            'documents': UploadedDocumentSerializer(processed_docs, many=True).data,
            'errors': errors
        }, status=status.HTTP_201_CREATED if processed_docs else status.HTTP_400_BAD_REQUEST)


class DirectDeleteDocumentView(APIView):
    """Allows deleting a document directly from the consultation attached files card with authorization."""

    def delete(self, request, document_id):
        doc = get_object_or_404(UploadedDocument, id=document_id)
        if not check_document_ownership(request, doc):
            return Response({'error': 'Unauthorized: You do not have permission to delete this document.'}, status=status.HTTP_403_FORBIDDEN)

        doc_name = doc.original_filename
        if doc.file:
            try:
                if os.path.isfile(doc.file.path):
                    os.remove(doc.file.path)
            except Exception:
                pass
        doc.delete()
        return Response({'success': True, 'message': f'Document {doc_name} deleted.'})


class DeleteDocumentView(APIView):
    """Deletes an uploaded document from the conversation."""

    def delete(self, request, session_id, document_id):
        upload_session = get_object_or_404(MobileUploadSession, id=session_id)
        raw_token = request.headers.get('X-Upload-Token') or request.query_params.get('token')

        if not raw_token or hash_token(raw_token) != upload_session.token_hash:
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        doc = get_object_or_404(UploadedDocument, id=document_id, upload_session=upload_session)
        doc_name = doc.original_filename
        if doc.file:
            try:
                if os.path.isfile(doc.file.path):
                    os.remove(doc.file.path)
            except Exception:
                pass
        doc.delete()

        return Response({'success': True, 'message': f'Document {doc_name} deleted.'})


class RevokeSessionView(APIView):
    """Revokes a QR upload session so no further uploads are accepted."""

    def post(self, request, session_id):
        upload_session = get_object_or_404(MobileUploadSession, id=session_id)
        upload_session.revoke()
        return Response({
            'success': True,
            'message': 'Upload session revoked successfully.',
            'status': upload_session.status
        })


class DownloadDocumentView(APIView):
    """Secure authorized download of an uploaded document with ownership verification."""

    def get(self, request, document_id):
        doc = get_object_or_404(UploadedDocument, id=document_id)
        if not check_document_ownership(request, doc):
            return Response({'error': 'Unauthorized: You do not have permission to access or download this document.'}, status=status.HTTP_403_FORBIDDEN)

        if not doc.file or not os.path.exists(doc.file.path):
            return Response({'error': 'File not found on server storage'}, status=status.HTTP_404_NOT_FOUND)

        safe_name = (doc.original_filename or 'document').replace('"', '').replace('\n', '').replace('\r', '')
        response = FileResponse(open(doc.file.path, 'rb'), content_type=doc.normalized_mime_type)
        response['Content-Disposition'] = f'inline; filename="{safe_name}"'
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response


class ConversationDocumentsView(APIView):
    """Returns all ready and active uploaded documents for an authorized conversation."""

    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to view documents for this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        docs = conv.uploaded_documents.all()
        return Response(UploadedDocumentSerializer(docs, many=True).data)

