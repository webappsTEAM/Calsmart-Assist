import mimetypes
from django.contrib import admin
from django.urls import path, include, re_path
from django.http import HttpResponse, FileResponse, JsonResponse
from django.conf import settings
from django.conf.urls.static import static

# Views from domain apps
from apps.visitors.views import RegisterVisitorView, VisitorProfileView
from apps.visitors.otp_views import RequestOtpView, VerifyOtpView
from apps.sessions_app.views import RestoreSessionView, EndSessionView
from apps.conversations.views import (
    CreateConversationView,
    ConversationMessagesView,
    VisitorConversationListView,
    ConversationDetailView,
    ConversationQueueStatusView,
    RetryQueuedMessageView,
)
from apps.consultations.views import ConsultationStateView
from apps.products.views import ProductListView, ProductDetailView
from apps.proposals.views import GenerateProposalView, DownloadProposalPdfView
from apps.notifications.views import SendProposalEmailView
from apps.demos.views import DemoRequestView
from apps.staff.views import (
    DashboardMetricsView,
    DashboardVisitorsView,
    DashboardVisitorDetailView,
    DashboardConversationsView,
    DashboardConversationDetailView,
    DashboardLeadsView,
    UpdateLeadStatusView,
    DashboardApiLimitsView,
    DashboardApiLogsView,
    DashboardEmailsView,
    DashboardEmailTemplatesView,
    DashboardNotificationsView,
    DashboardReportsExportView,
    DashboardReportsPreviewView,
    DashboardExportHistoryView,
    DashboardSystemDiagnosticsView,
    DashboardExpoConfigView
)
from apps.knowledge.views import KnowledgeDocumentListView, KnowledgeUploadView, KnowledgeDocumentDetailView

def health_check(request):
    return JsonResponse({
        'status': 'healthy',
        'application': 'CALDIM IntelliSolve AI',
        'version': '1.0.0',
        'event': 'PSG Alumni Expo 2026'
    })

FRONTEND_DIST = settings.BASE_DIR.parent / 'frontend' / 'dist'

def serve_spa(request, path=''):
    """Serves the production frontend SPA and its static assets directly from Django."""
    if not FRONTEND_DIST.exists():
        return JsonResponse({'error': 'Frontend build not found. Run npm run build in frontend directory.'}, status=404)

    target_path = (FRONTEND_DIST / path).resolve()
    # Security check: prevent directory traversal
    try:
        target_path.relative_to(FRONTEND_DIST.resolve())
    except ValueError:
        return HttpResponse("Forbidden", status=403)

    if path and target_path.exists() and target_path.is_file():
        content_type, _ = mimetypes.guess_type(str(target_path))
        return FileResponse(open(target_path, 'rb'), content_type=content_type or 'application/octet-stream')

    index_file = FRONTEND_DIST / 'index.html'
    if index_file.exists():
        return HttpResponse(index_file.read_text(encoding='utf-8'), content_type='text/html')
    return HttpResponse("index.html not found", status=404)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/health/', health_check),

    # Auth & OTP
    path('api/v1/auth/otp/request/', RequestOtpView.as_view(), name='otp_request'),
    path('api/v1/auth/otp/verify/', VerifyOtpView.as_view(), name='otp_verify'),

    # Visitor Lifecycle & Continuity
    path('api/v1/visitors/register/', RegisterVisitorView.as_view(), name='visitor_register'),
    path('api/v1/visitors/me/', VisitorProfileView.as_view(), name='visitor_profile'),
    path('api/v1/sessions/restore/', RestoreSessionView.as_view(), name='session_restore'),
    path('api/v1/sessions/<str:session_id>/end/', EndSessionView.as_view(), name='session_end'),

    # Conversations & AI Consultation (Mode B)
    path('api/v1/conversations/', VisitorConversationListView.as_view(), name='conversation_list'),
    path('api/v1/conversations/create/', CreateConversationView.as_view(), name='conversation_create'),
    path('api/v1/conversations/<uuid:conversation_id>/', ConversationDetailView.as_view(), name='conversation_detail'),
    path('api/v1/conversations/<uuid:conversation_id>/messages/', ConversationMessagesView.as_view(), name='conversation_messages'),
    path('api/v1/conversations/<uuid:conversation_id>/queue/', ConversationQueueStatusView.as_view(), name='conversation_queue_status'),
    path('api/v1/conversations/<uuid:conversation_id>/queue/<uuid:queued_id>/retry/', RetryQueuedMessageView.as_view(), name='conversation_queue_retry'),
    path('api/v1/consultations/<uuid:conversation_id>/state/', ConsultationStateView.as_view(), name='consultation_state'),

    # Products Catalogue (Mode A Showcase & Exploration)
    path('api/v1/products/', ProductListView.as_view(), name='product_list'),
    path('api/v1/products/<slug:slug>/', ProductDetailView.as_view(), name='product_detail'),

    # Proposals & Protected PDFs
    path('api/v1/proposals/<uuid:conversation_id>/generate/', GenerateProposalView.as_view(), name='proposal_generate'),
    path('api/v1/proposals/<uuid:proposal_id>/download/', DownloadProposalPdfView.as_view(), name='proposal_download'),

    # Notifications & SMTP Delivery
    path('api/v1/notifications/send-email/', SendProposalEmailView.as_view(), name='send_proposal_email'),

    # Demo Requests
    path('api/v1/demos/request/', DemoRequestView.as_view(), name='demo_request'),

    # Staff Dashboard / Expo Command Center
    path('api/v1/dashboard/metrics/', DashboardMetricsView.as_view(), name='dashboard_metrics'),
    path('api/v1/dashboard/visitors/', DashboardVisitorsView.as_view(), name='dashboard_visitors'),
    path('api/v1/dashboard/visitors/<uuid:visitor_id>/', DashboardVisitorDetailView.as_view(), name='dashboard_visitor_detail'),
    path('api/v1/dashboard/conversations/', DashboardConversationsView.as_view(), name='dashboard_conversations'),
    path('api/v1/dashboard/conversations/<uuid:conversation_id>/', DashboardConversationDetailView.as_view(), name='dashboard_conversation_detail'),
    path('api/v1/dashboard/leads/', DashboardLeadsView.as_view(), name='dashboard_leads'),
    path('api/v1/dashboard/leads/<uuid:lead_id>/', UpdateLeadStatusView.as_view(), name='dashboard_lead_update'),
    path('api/v1/dashboard/api-limits/', DashboardApiLimitsView.as_view(), name='dashboard_api_limits'),
    path('api/v1/dashboard/api-logs/', DashboardApiLogsView.as_view(), name='dashboard_api_logs'),
    path('api/v1/dashboard/emails/', DashboardEmailsView.as_view(), name='dashboard_emails'),
    path('api/v1/dashboard/emails/<uuid:email_id>/retry/', DashboardEmailsView.as_view(), name='dashboard_email_retry'),
    path('api/v1/dashboard/email-templates/', DashboardEmailTemplatesView.as_view(), name='dashboard_email_templates'),
    path('api/v1/dashboard/email-templates/<uuid:template_id>/', DashboardEmailTemplatesView.as_view(), name='dashboard_email_template_detail'),
    path('api/v1/dashboard/notifications/', DashboardNotificationsView.as_view(), name='dashboard_notifications'),
    path('api/v1/dashboard/notifications/<uuid:notification_id>/read/', DashboardNotificationsView.as_view(), name='dashboard_notification_read'),
    path('api/v1/dashboard/notifications/mark-all-read/', DashboardNotificationsView.as_view(), name='dashboard_notifications_mark_all_read'),
    path('api/v1/dashboard/reports/preview/', DashboardReportsPreviewView.as_view(), name='dashboard_reports_preview'),
    path('api/v1/dashboard/export/', DashboardReportsExportView.as_view(), name='dashboard_export'),
    path('api/v1/dashboard/export-history/', DashboardExportHistoryView.as_view(), name='dashboard_export_history'),
    path('api/v1/dashboard/system-diagnostics/', DashboardSystemDiagnosticsView.as_view(), name='dashboard_system_diagnostics'),
    path('api/v1/dashboard/expo-config/', DashboardExpoConfigView.as_view(), name='dashboard_expo_config'),

    # Admin Knowledge Base Ingestion
    path('api/v1/admin/knowledge/', KnowledgeDocumentListView.as_view(), name='knowledge_list'),
    path('api/v1/admin/knowledge/upload/', KnowledgeUploadView.as_view(), name='knowledge_upload'),
    path('api/v1/admin/knowledge/<uuid:doc_id>/', KnowledgeDocumentDetailView.as_view(), name='knowledge_detail'),

    # Mobile QR & File Uploads
    path('api/v1/uploads/', include('apps.uploads.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# SPA fallback: Catch-all route to serve Vite React build
urlpatterns += [
    re_path(r'^(?P<path>.*)$', serve_spa),
]
