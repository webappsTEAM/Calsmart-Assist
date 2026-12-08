import mimetypes
from django.contrib import admin
from django.urls import path, include, re_path
from django.http import HttpResponse, FileResponse, JsonResponse
from django.conf import settings
from django.conf.urls.static import static

# Views from domain apps
from apps.visitors.views import RegisterVisitorView, VisitorProfileView, UpgradeVisitorContactView
from apps.visitors.privacy_views import (
    VisitorPrivacyConsentsView,
    VisitorErasureRequestView,
    DashboardPrivacyRequestsView,
)
from apps.visitors.otp_views import RequestOtpView, VerifyOtpView
from apps.sessions_app.views import RestoreSessionView, EndSessionView, AnonymousSessionView
from apps.conversations.views import (
    CreateConversationView,
    ConversationMessagesView,
    VisitorConversationListView,
    ConversationDetailView,
    ConversationQueueStatusView,
    RetryQueuedMessageView,
    RegenerateMessageView,
    FollowUpDecisionView,
    CompleteConversationView,
)
from apps.consultations.views import ConsultationStateView
from apps.products.views import ProductListView, ProductDetailView
from apps.voice.admin_views import SpeechVocabularyView
from apps.products.admin_views import (ProductKnowledgeReadinessView, ProductKnowledgeDetailView,
                                       CapabilityEvidenceReviewView, ProductDocumentApplicabilityView)
from apps.proposals.views import GenerateProposalView, DownloadProposalPdfView
from apps.notifications.views import SendProposalEmailView
from apps.demos.views import DemoRequestView
from apps.staff.auth_views import (
    StaffLoginView,
    StaffLogoutView,
    StaffMeView,
    StaffAccountListCreateView,
    StaffSessionRevokeView,
)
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
    DashboardExpoConfigView,
    DashboardReportConfigView,
    DashboardTranscriptJobsView,
    ResendTranscriptJobView,
)
from apps.expo.views import (
    ActiveAccessModeView,
    PublicAccessConfigView,
    PublicEventDaysView,
    CompleteVisitorProfileView,
    VisitorRegistrationListCreateView,
    VisitorRegistrationDetailView,
    CancelVisitorRegistrationView,
    QrEntryCreateView,
    QrEntryStatusView,
    QrEntryConnectView,
    QrEntryCompleteWalkInView,
    AdminAccessConfigView,
    AdminEventDayListCreateView,
    AdminEventDayDetailView,
    AdminRegistrationFieldsView,
    AdminRegistrationListView,
    AdminRegistrationAnalyticsView,
)
from apps.knowledge.views import KnowledgeDocumentListView, KnowledgeUploadView, KnowledgeDocumentDetailView
from apps.uploads.views import AdminRetentionPolicyView, AdminUploadedDocumentsView

def liveness_check(request):
    return JsonResponse({'status': 'alive'})


def readiness_check(request):
    from django.db import connection
    from apps.expo.models import ExpoEvent
    from apps.staff.models import KioskConfig

    db_ok = False
    db_engine = connection.vendor
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        db_ok = True
    except Exception:
        db_ok = False

    # Staff login, OTP and anonymous sessions fail closed without the shared
    # rate-limit store, so an unreachable store makes the instance not ready.
    from apps.core import rate_limit
    rl_backend, rl_ok = rate_limit.status()
    ready = db_ok and rl_ok

    event = ExpoEvent.objects.filter(is_active=True).order_by('created_at').first() if db_ok else None
    kiosk = KioskConfig.objects.filter(is_active=True).first() if db_ok else None
    payload = {
        'status': 'healthy' if ready else 'unhealthy',
        'database': {'engine': db_engine, 'reachable': db_ok},
        'rate_limit_store': {'backend': rl_backend, 'reachable': rl_ok},
        'application': kiosk.brand_name if (kiosk and kiosk.brand_name) else 'CAL SmartAssist',
        'event': event.name if event else 'CALDIM Event',
    }
    return JsonResponse(payload, status=200 if ready else 503)


def health_check(request):
    return readiness_check(request)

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
    path('api/v1/health/live/', liveness_check),
    path('api/v1/health/ready/', readiness_check),

    # Individual Staff Auth & Account Governance (G01 / G02)
    path('api/v1/staff/auth/login/', StaffLoginView.as_view(), name='staff_login'),
    path('api/v1/staff/auth/logout/', StaffLogoutView.as_view(), name='staff_logout'),
    path('api/v1/staff/auth/me/', StaffMeView.as_view(), name='staff_me'),
    path('api/v1/staff/accounts/', StaffAccountListCreateView.as_view(), name='staff_accounts'),
    path('api/v1/staff/accounts/<uuid:assignment_id>/revoke/', StaffSessionRevokeView.as_view(), name='staff_session_revoke'),

    # Auth & OTP
    path('api/v1/auth/otp/request/', RequestOtpView.as_view(), name='otp_request'),
    path('api/v1/auth/otp/verify/', VerifyOtpView.as_view(), name='otp_verify'),

    # Visitor Lifecycle, Privacy & Continuity
    path('api/v1/visitors/register/', RegisterVisitorView.as_view(), name='visitor_register'),
    path('api/v1/visitors/upgrade-contact/', UpgradeVisitorContactView.as_view(), name='visitor_upgrade_contact'),
    path('api/v1/visitors/me/', VisitorProfileView.as_view(), name='visitor_profile'),
    path('api/v1/visitors/privacy/consents/', VisitorPrivacyConsentsView.as_view(), name='visitor_privacy_consents'),
    path('api/v1/visitors/privacy/erasure-request/', VisitorErasureRequestView.as_view(), name='visitor_privacy_erasure'),
    path('api/v1/dashboard/privacy-requests/', DashboardPrivacyRequestsView.as_view(), name='dashboard_privacy_requests'),
    path('api/v1/sessions/anonymous/', AnonymousSessionView.as_view(), name='session_anonymous'),
    path('api/v1/sessions/restore/', RestoreSessionView.as_view(), name='session_restore'),
    path('api/v1/sessions/<str:session_id>/end/', EndSessionView.as_view(), name='session_end'),

    # Conversations & AI Consultation (Mode B)
    path('api/v1/conversations/', VisitorConversationListView.as_view(), name='conversation_list'),
    path('api/v1/conversations/create/', CreateConversationView.as_view(), name='conversation_create'),
    path('api/v1/conversations/<uuid:conversation_id>/', ConversationDetailView.as_view(), name='conversation_detail'),
    path('api/v1/conversations/<uuid:conversation_id>/messages/', ConversationMessagesView.as_view(), name='conversation_messages'),
    path('api/v1/conversations/<uuid:conversation_id>/messages/<uuid:message_id>/regenerate/', RegenerateMessageView.as_view(), name='conversation_message_regenerate'),
    path('api/v1/conversations/<uuid:conversation_id>/followup-decision/', FollowUpDecisionView.as_view(), name='conversation_followup_decision'),
    path('api/v1/conversations/<uuid:conversation_id>/complete/', CompleteConversationView.as_view(), name='conversation_complete'),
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
    path('api/v1/dashboard/speech-vocabulary/', SpeechVocabularyView.as_view(), name='dashboard_speech_vocabulary'),
    path('api/v1/dashboard/speech-vocabulary/<uuid:entry_id>/', SpeechVocabularyView.as_view(), name='dashboard_speech_vocabulary_detail'),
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
    path('api/v1/dashboard/report-config/', DashboardReportConfigView.as_view(), name='dashboard_report_config'),
    path('api/v1/dashboard/transcript-jobs/', DashboardTranscriptJobsView.as_view(), name='dashboard_transcript_jobs'),
    path('api/v1/dashboard/transcript-jobs/<uuid:job_id>/resend/', ResendTranscriptJobView.as_view(), name='dashboard_transcript_job_resend'),

    # Admin Knowledge Base Ingestion
    path('api/v1/admin/knowledge/', KnowledgeDocumentListView.as_view(), name='knowledge_list'),
    path('api/v1/admin/knowledge/upload/', KnowledgeUploadView.as_view(), name='knowledge_upload'),
    path('api/v1/admin/knowledge/<uuid:doc_id>/', KnowledgeDocumentDetailView.as_view(), name='knowledge_detail'),
    path('api/v1/admin/product-knowledge/', ProductKnowledgeReadinessView.as_view(), name='product_knowledge_readiness'),
    path('api/v1/admin/product-knowledge/<uuid:product_id>/', ProductKnowledgeDetailView.as_view(), name='product_knowledge_detail'),
    path('api/v1/admin/product-knowledge/<uuid:product_id>/shared-documents/', ProductDocumentApplicabilityView.as_view(), name='product_shared_documents'),
    path('api/v1/admin/capability-evidence/<uuid:evidence_id>/review/', CapabilityEvidenceReviewView.as_view(), name='capability_evidence_review'),

    # Mobile QR, File Uploads & Temporary Retention Governance
    path('api/v1/uploads/', include('apps.uploads.urls')),
    path('api/v1/voice/', include('apps.voice.urls')),
    path('api/v1/dashboard/upload-retention/', AdminRetentionPolicyView.as_view(), name='dashboard_upload_retention'),
    path('api/v1/dashboard/uploads/', AdminUploadedDocumentsView.as_view(), name='dashboard_uploads'),

    # Dynamic Expo Access Mode, Schedule & Registration
    path('api/v1/expo/access-mode/', ActiveAccessModeView.as_view(), name='expo_access_mode'),
    path('api/v1/expo/access-config/', PublicAccessConfigView.as_view(), name='expo_access_config'),
    path('api/v1/expo/days/', PublicEventDaysView.as_view(), name='expo_days'),
    path('api/v1/expo/profile/complete/', CompleteVisitorProfileView.as_view(), name='expo_profile_complete'),
    path('api/v1/expo/registrations/', VisitorRegistrationListCreateView.as_view(), name='expo_registrations'),
    path('api/v1/expo/registrations/<uuid:registration_id>/', VisitorRegistrationDetailView.as_view(), name='expo_registration_detail'),
    path('api/v1/expo/registrations/<uuid:registration_id>/cancel/', CancelVisitorRegistrationView.as_view(), name='expo_registration_cancel'),
    path('api/v1/expo/qr-entry/create/', QrEntryCreateView.as_view(), name='expo_qr_entry_create'),
    path('api/v1/expo/qr-entry/<uuid:channel_token>/status/', QrEntryStatusView.as_view(), name='expo_qr_entry_status'),
    path('api/v1/expo/qr-entry/<uuid:channel_token>/connect/', QrEntryConnectView.as_view(), name='expo_qr_entry_connect'),
    path('api/v1/expo/qr-entry/<uuid:channel_token>/complete-walkin/', QrEntryCompleteWalkInView.as_view(), name='expo_qr_entry_walkin'),

    # Admin Expo Access & Registration Configuration
    path('api/v1/dashboard/expo-access-config/', AdminAccessConfigView.as_view(), name='dashboard_expo_access_config'),
    path('api/v1/dashboard/expo-days/', AdminEventDayListCreateView.as_view(), name='dashboard_expo_days'),
    path('api/v1/dashboard/expo-days/<uuid:day_id>/', AdminEventDayDetailView.as_view(), name='dashboard_expo_day_detail'),
    path('api/v1/dashboard/expo-fields/', AdminRegistrationFieldsView.as_view(), name='dashboard_expo_fields'),
    path('api/v1/dashboard/registrations/', AdminRegistrationListView.as_view(), name='dashboard_registrations'),
    path('api/v1/dashboard/registrations/analytics/', AdminRegistrationAnalyticsView.as_view(), name='dashboard_registration_analytics'),
    path('api/v1/dashboard/registrations/<uuid:registration_id>/cancel/', CancelVisitorRegistrationView.as_view(), name='dashboard_registration_cancel'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# SPA fallback: Catch-all route to serve Vite React build
urlpatterns += [
    re_path(r'^(?P<path>.*)$', serve_spa),
]
