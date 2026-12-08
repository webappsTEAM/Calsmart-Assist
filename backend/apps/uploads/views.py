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
from apps.uploads.models import MobileUploadSession, RetentionPolicyConfig, UploadedDocument
from apps.uploads.serializers import MobileUploadSessionSerializer, UploadedDocumentSerializer
from apps.uploads.utils import generate_upload_token, hash_token, generate_qr_data_url, sanitize_filename
from apps.uploads.extractor import calculate_checksum, validate_file_content, extract_document_text
from apps.uploads.lifecycle import (
    compute_upload_expiry,
    delete_document_and_artifacts,
    get_effective_retention_policy,
    serialize_retention_policy,
)
from apps.conversations.views import check_conversation_ownership
from apps.core.models import ActivityAuditLog
from apps.core.permissions import IsStaffAdmin, IsStaffManagerOrAdmin, is_staff_request, resolve_staff_context, resolve_visitor_session


def check_document_ownership(request, doc: UploadedDocument) -> bool:
    """Verifies that the request belongs to the document owner or authorized staff."""
    if is_staff_request(request):
        return True

    # Check upload session token
    raw_token = request.headers.get('X-Upload-Token') or request.query_params.get('token')
    if raw_token and doc.upload_session:
        if (doc.upload_session.is_active and doc.upload_session.visitor_session.is_active
                and secrets.compare_digest(hash_token(raw_token), doc.upload_session.token_hash)):
            return True

    # Check visitor session token
    session = resolve_visitor_session(request)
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


class UploadPolicyView(APIView):
    """GET /api/v1/uploads/policy/ — Returns effective temporary document retention policy for UI notice."""

    def get(self, request):
        policy = get_effective_retention_policy()
        return Response(serialize_retention_policy(policy))


class AdminRetentionPolicyView(APIView):
    """GET / PATCH /api/v1/dashboard/upload-retention/ — Admin configurable document retention policy."""

    def get_permissions(self):
        if self.request.method in ('PATCH', 'POST', 'PUT'):
            return [IsStaffAdmin()]
        return [IsStaffManagerOrAdmin()]

    def get(self, request):
        policy = get_effective_retention_policy()
        return Response(serialize_retention_policy(policy))

    def patch(self, request):
        current = get_effective_retention_policy()
        _, _, _, actor = resolve_staff_context(request)

        try:
            retention_hours = int(request.data.get('retention_hours', current.retention_hours))
        except (TypeError, ValueError):
            return Response({'error': 'retention_hours must be an integer.'}, status=status.HTTP_400_BAD_REQUEST)
        if not (1 <= retention_hours <= 720):
            return Response({'error': 'retention_hours must be between 1 and 720 hours (30 days).'}, status=status.HTTP_400_BAD_REQUEST)

        allow_manual = bool(request.data.get('allow_manual_deletion', current.allow_manual_deletion))
        # §5: Administrator must not disable mandatory cleanup while retaining automatic deletion promise
        if 'auto_cleanup_enabled' in request.data and not bool(request.data.get('auto_cleanup_enabled')):
            return Response(
                {
                    'error': 'Mandatory automatic document cleanup cannot be disabled while temporary retention notices promise automatic deletion.',
                    'code': 'MANDATORY_CLEANUP_CANNOT_BE_DISABLED',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            max_file_size_mb = int(request.data.get('max_file_size_mb', current.max_file_size_mb or 25))
            cleanup_max_retries = int(request.data.get('cleanup_max_retries', current.cleanup_max_retries or 5))
            cleanup_retry_delay_minutes = int(
                request.data.get('cleanup_retry_delay_minutes', current.cleanup_retry_delay_minutes or 15)
            )
        except (TypeError, ValueError):
            return Response({'error': 'Numeric upload policy limits must be integers.'}, status=status.HTTP_400_BAD_REQUEST)

        if not (1 <= max_file_size_mb <= 50):
            return Response({'error': 'max_file_size_mb must be between 1 and 50 MB.'}, status=status.HTTP_400_BAD_REQUEST)
        if not (1 <= cleanup_max_retries <= 20):
            return Response({'error': 'cleanup_max_retries must be between 1 and 20.'}, status=status.HTTP_400_BAD_REQUEST)
        if not (1 <= cleanup_retry_delay_minutes <= 120):
            return Response({'error': 'cleanup_retry_delay_minutes must be between 1 and 120.'}, status=status.HTTP_400_BAD_REQUEST)

        safe_extensions_pool = {'.pdf', '.docx', '.xlsx', '.pptx', '.csv', '.txt', '.png', '.jpg', '.jpeg', '.webp'}
        raw_exts = request.data.get('allowed_extensions')
        if raw_exts is not None:
            if not isinstance(raw_exts, list):
                return Response({'error': 'allowed_extensions must be a list.'}, status=status.HTTP_400_BAD_REQUEST)
            cleaned_exts = [str(e).strip().lower() for e in raw_exts if str(e).strip().lower() in safe_extensions_pool]
            if not cleaned_exts:
                return Response({'error': 'At least one safe document extension must remain enabled.'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            cleaned_exts = list(current.allowed_extensions or sorted(safe_extensions_pool))

        days_display = round(retention_hours / 24, 1) if retention_hours % 24 else retention_hours // 24
        default_notice = (
            'Your uploaded documents are temporarily stored for five days and will be automatically deleted after the retention period.'
            if retention_hours == 120
            else f"Your uploaded documents are temporarily stored for {days_display} days ({retention_hours} hours) and will be automatically deleted after the retention period."
        )
        notice_text = str(request.data.get('notice_text') or '').strip() or default_notice

        RetentionPolicyConfig.objects.filter(is_active=True).update(is_active=False)
        new_policy = RetentionPolicyConfig.objects.create(
            policy_version=current.policy_version + 1,
            retention_hours=retention_hours,
            allow_manual_deletion=allow_manual,
            auto_cleanup_enabled=True,
            cleanup_max_retries=cleanup_max_retries,
            cleanup_retry_delay_minutes=cleanup_retry_delay_minutes,
            max_file_size_mb=max_file_size_mb,
            allowed_extensions=cleaned_exts,
            notice_text=notice_text,
            updated_by=actor,
            is_active=True,
        )
        ActivityAuditLog.objects.create(
            actor_type='staff',
            actor_id=actor,
            action='upload_retention_policy_updated',
            resource_type='RetentionPolicyConfig',
            resource_id=str(new_policy.id),
            details={
                'policy_version': new_policy.policy_version,
                'retention_hours': retention_hours,
                'allow_manual_deletion': allow_manual,
                'max_file_size_mb': max_file_size_mb,
                'allowed_extensions': cleaned_exts,
            },
        )
        return Response({'success': True, 'policy': serialize_retention_policy(new_policy)})


class AdminUploadedDocumentsView(APIView):
    """GET /api/v1/dashboard/uploads/ — Staff visibility over temporary uploads, expiry & cleanup state."""
    permission_classes = [IsStaffManagerOrAdmin]

    def get(self, request):
        docs = UploadedDocument.objects.select_related('visitor', 'conversation').order_by('-created_at')[:150]
        return Response({
            'count': UploadedDocument.objects.count(),
            'results': [
                {
                    'id': str(d.id),
                    'original_filename': d.original_filename,
                    'visitor_id': str(d.visitor_id),
                    'visitor_name': d.visitor.full_name,
                    'file_size_formatted': d.file_size_formatted,
                    'status': 'expired' if (d.status == 'active' and d.is_expired) else d.status,
                    'uploaded_at': d.uploaded_at.isoformat() if d.uploaded_at else d.created_at.isoformat(),
                    'expires_at': d.expires_at.isoformat() if d.expires_at else None,
                    'deleted_at': d.deleted_at.isoformat() if d.deleted_at else None,
                    'deletion_attempts': d.deletion_attempts,
                    'last_deletion_error': d.last_deletion_error,
                    'retention_policy_version': d.retention_policy_version,
                }
                for d in docs
            ],
        })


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

        # Build Mobile Upload URL (prefer PUBLIC_BASE_URL in production behind reverse proxy)
        public_base = os.getenv('PUBLIC_BASE_URL', '').strip().rstrip('/')
        if public_base:
            upload_url = f"{public_base}/mobile-upload?session_id={upload_session.id}&token={raw_token}"
        else:
            network_ip = get_network_ip(request)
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

        caller = resolve_visitor_session(request)
        token = request.headers.get('X-Upload-Token') or request.query_params.get('token')
        upload_authorized = bool(token and upload_session.is_active and upload_session.visitor_session.is_active
                                 and secrets.compare_digest(hash_token(token), upload_session.token_hash))
        if not (is_staff_request(request) or (caller and caller.id == upload_session.visitor_session_id) or upload_authorized):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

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

        if not upload_session.is_active or not upload_session.visitor_session.is_active:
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

        if not upload_session.is_active or not upload_session.visitor_session.is_active:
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

        policy = get_effective_retention_policy()
        max_bytes = min(
            getattr(settings, 'MAX_UPLOAD_SIZE_BYTES', 25 * 1024 * 1024),
            int(policy.max_file_size_mb or 25) * 1024 * 1024,
        )
        allowed_exts = set(policy.allowed_extensions or ['.pdf', '.docx', '.xlsx', '.pptx', '.csv', '.txt', '.png', '.jpg', '.jpeg', '.webp'])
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

            # Prevent duplicate active non-expired uploads within the same conversation
            existing = UploadedDocument.objects.filter(
                conversation=upload_session.conversation,
                checksum=checksum,
                status='active',
                is_active=True,
            ).first()
            if existing and not existing.is_expired:
                processed_docs.append(existing)
                continue

            is_valid, err_msg, ext = validate_file_content(f, orig_name)
            if not is_valid:
                errors.append(f"{orig_name}: {err_msg}")
                continue
            if ext.lower() not in allowed_exts:
                errors.append(f"{orig_name}: Extension {ext} is disabled by administrator document policy.")
                continue

            uploaded_now = timezone.now()
            expires_at = compute_upload_expiry(uploaded_now, policy)

            # Create document record cleanly; remove orphaned file if persistence fails
            doc = None
            try:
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
                    processing_status='processing',
                    storage_type='local_private',
                    uploaded_at=uploaded_now,
                    expires_at=expires_at,
                    status='active',
                    retention_policy_version=policy.policy_version,
                )
                if doc.file:
                    doc.storage_key = doc.file.name
                    doc.save(update_fields=['storage_key', 'updated_at'])
            except Exception as save_err:
                if doc and doc.file:
                    try:
                        doc.file.delete(save=False)
                    except Exception:
                        pass
                errors.append(f"{orig_name}: Failed to persist upload ({save_err})")
                continue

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
    """Allows deleting a document from consultation/admin using lifecycle cleanup and audit logging."""

    def delete(self, request, document_id):
        doc = get_object_or_404(UploadedDocument, id=document_id)
        if not check_document_ownership(request, doc):
            return Response({'error': 'Unauthorized: You do not have permission to delete this document.'}, status=status.HTTP_403_FORBIDDEN)

        is_staff, _, _, actor = resolve_staff_context(request)
        if not is_staff:
            policy = get_effective_retention_policy()
            if not policy.allow_manual_deletion:
                return Response({'error': 'Manual document deletion is disabled by current policy.'}, status=status.HTTP_403_FORBIDDEN)
            actor = f"visitor:{doc.visitor_id}"

        deleted_ok = delete_document_and_artifacts(doc, actor=actor, soft_fail=False)
        if not deleted_ok:
            return Response(
                {'success': False, 'status': doc.status, 'error': 'Physical cleanup failed and was logged for retry.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return Response({
            'success': True,
            'status': doc.status,
            'deleted_at': doc.deleted_at.isoformat() if doc.deleted_at else None,
            'message': 'Document permanently deleted.',
        })


class DeleteDocumentView(APIView):
    """Deletes an uploaded document via QR mobile upload session using lifecycle cleanup."""

    def delete(self, request, session_id, document_id):
        upload_session = get_object_or_404(MobileUploadSession, id=session_id)
        raw_token = request.headers.get('X-Upload-Token') or request.query_params.get('token')

        if (not raw_token or not upload_session.is_active or not upload_session.visitor_session.is_active
                or not secrets.compare_digest(hash_token(raw_token), upload_session.token_hash)):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        policy = get_effective_retention_policy()
        if not policy.allow_manual_deletion:
            return Response({'error': 'Manual document deletion is disabled by policy.'}, status=status.HTTP_403_FORBIDDEN)

        doc = get_object_or_404(UploadedDocument, id=document_id, upload_session=upload_session)
        deleted_ok = delete_document_and_artifacts(doc, actor=f"visitor:{upload_session.visitor_id}", soft_fail=False)
        if not deleted_ok:
            return Response({'success': False, 'status': doc.status, 'error': 'Deletion failed.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            'success': True,
            'status': doc.status,
            'deleted_at': doc.deleted_at.isoformat() if doc.deleted_at else None,
            'message': 'Document deleted.',
        })


class RevokeSessionView(APIView):
    """Revokes a QR upload session so no further uploads are accepted."""

    def post(self, request, session_id):
        upload_session = get_object_or_404(MobileUploadSession, id=session_id)
        caller = resolve_visitor_session(request)
        if not is_staff_request(request) and not (caller and caller.id == upload_session.visitor_session_id):
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)
        upload_session.revoke()
        return Response({
            'success': True,
            'message': 'Upload session revoked successfully.',
            'status': upload_session.status
        })


class DownloadDocumentView(APIView):
    """Secure authorized download enforcing ownership AND strict server-side expiration (E02-02)."""

    def get(self, request, document_id):
        doc = get_object_or_404(UploadedDocument, id=document_id)
        if not check_document_ownership(request, doc):
            return Response({'error': 'Unauthorized: You do not have permission to access or download this document.'}, status=status.HTTP_403_FORBIDDEN)

        # Enforce server-side expiration immediately even before scheduled worker runs
        if doc.is_expired:
            if doc.status == 'active':
                doc.status = 'expired'
                doc.save(update_fields=['status', 'updated_at'])
            return Response(
                {
                    'error': 'This temporary document has expired or been deleted and is no longer accessible.',
                    'code': 'DOCUMENT_EXPIRED',
                    'status': doc.status,
                    'expires_at': doc.expires_at.isoformat() if doc.expires_at else None,
                },
                status=status.HTTP_410_GONE,
            )

        # Enforce clamped link expiry if optional exp query param provided
        raw_exp = request.query_params.get('exp')
        if raw_exp:
            try:
                exp_ts = int(raw_exp)
                if exp_ts < int(timezone.now().timestamp()) or (doc.expires_at and exp_ts > int(doc.expires_at.timestamp())):
                    return Response({'error': 'Download link has expired.', 'code': 'LINK_EXPIRED'}, status=status.HTTP_410_GONE)
            except (TypeError, ValueError):
                return Response({'error': 'Invalid expiration parameter.'}, status=status.HTTP_400_BAD_REQUEST)

        if not doc.file or not os.path.exists(doc.file.path):
            return Response({'error': 'File not found on server storage'}, status=status.HTTP_404_NOT_FOUND)

        safe_name = (doc.original_filename or 'document').replace('"', '').replace('\n', '').replace('\r', '')
        response = FileResponse(open(doc.file.path, 'rb'), content_type=doc.normalized_mime_type)
        response['Content-Disposition'] = f'inline; filename="{safe_name}"'
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response


class ConversationDocumentsView(APIView):
    """Returns uploaded documents for an authorized conversation (omitting physically deleted text/files)."""

    def get(self, request, conversation_id):
        conv = get_object_or_404(Conversation, id=conversation_id)
        if not check_conversation_ownership(request, conv):
            return Response({'error': 'Unauthorized: You do not have permission to view documents for this conversation.'}, status=status.HTTP_403_FORBIDDEN)

        docs = conv.uploaded_documents.exclude(status='deleted').order_by('created_at')
        return Response(UploadedDocumentSerializer(docs, many=True).data)

