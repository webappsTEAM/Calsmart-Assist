from django.urls import path
from apps.uploads.views import (
    UploadPolicyView,
    CreateUploadSessionView,
    UploadSessionStatusView,
    MobileConnectView,
    UploadFilesView,
    DeleteDocumentView,
    DirectDeleteDocumentView,
    RevokeSessionView,
    DownloadDocumentView,
    ConversationDocumentsView
)

urlpatterns = [
    path('policy/', UploadPolicyView.as_view(), name='upload-policy'),
    path('sessions/create/', CreateUploadSessionView.as_view(), name='upload-session-create'),
    path('sessions/<uuid:session_id>/status/', UploadSessionStatusView.as_view(), name='upload-session-status'),
    path('sessions/<uuid:session_id>/connect/', MobileConnectView.as_view(), name='upload-session-connect'),
    path('sessions/<uuid:session_id>/upload/', UploadFilesView.as_view(), name='upload-files'),
    path('sessions/<uuid:session_id>/documents/<uuid:document_id>/', DeleteDocumentView.as_view(), name='upload-delete-document'),
    path('sessions/<uuid:session_id>/revoke/', RevokeSessionView.as_view(), name='upload-session-revoke'),
    path('documents/<uuid:document_id>/', DirectDeleteDocumentView.as_view(), name='upload-direct-document'),
    path('documents/<uuid:document_id>/download/', DownloadDocumentView.as_view(), name='upload-download-document'),
    path('documents/<uuid:document_id>/delete/', DirectDeleteDocumentView.as_view(), name='upload-direct-delete-document'),
    path('conversations/<uuid:conversation_id>/documents/', ConversationDocumentsView.as_view(), name='conversation-documents'),
]

