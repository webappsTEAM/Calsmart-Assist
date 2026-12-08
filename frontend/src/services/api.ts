import { 
  Visitor, 
  VisitorRegistrationData, 
  VisitorSession, 
  Product, 
  ConversationMessage, 
  ConsultationState, 
  GeneratedProposal, 
  ExpoMetrics, 
  LeadItem,
  ConversationListItem,
  CommandCenterMetrics,
  CommandCenterVisitor,
  CommandCenterEmail,
  ApiLimitDetails,
  ExpoConfigData,
  ExpoEventDayConfig,
  PublicAccessConfigData,
  RegistrationAnalyticsData,
  RegistrationFieldConfig,
  RegistrationMode,
  VisitorRegistrationItem,
  ConversationQueueStatus,
  ProductChatOpenResult,
  ProductScope
} from '../types';

const API_BASE = '/api/v1';

export type SpeechVocabularyEntry = {
  id: string; canonical: string; kind: 'company' | 'product' | 'term'; aliases: string[]; alternatives: string[];
  ordinary_cues: string[]; product_name: string; language: string; enabled: boolean;
};

export const formatRetentionCountdown = (
  expiresAt?: string | null,
  remainingSeconds?: number | null,
  status?: string
): { label: string; isExpired: boolean } => {
  if (status === 'deleted') {
    return { label: 'Deleted', isExpired: true };
  }
  let secs = typeof remainingSeconds === 'number' ? remainingSeconds : null;
  if (secs === null && expiresAt) {
    const expMs = new Date(expiresAt).getTime();
    if (!isNaN(expMs)) {
      secs = Math.floor((expMs - Date.now()) / 1000);
    }
  }
  if (secs === null) {
    return { label: 'Temporary (5 days)', isExpired: false };
  }
  if (secs <= 0 || status === 'expired') {
    return { label: 'Expired', isExpired: true };
  }
  const days = Math.floor(secs / 86400);
  const hours = Math.floor((secs % 86400) / 3600);
  const mins = Math.floor((secs % 3600) / 60);
  if (days > 0) {
    return { label: `${days}d ${hours}h left`, isExpired: false };
  }
  if (hours > 0) {
    return { label: `${hours}h ${mins}m left`, isExpired: false };
  }
  return { label: `${Math.max(1, mins)}m left`, isExpired: false };
};

export const formatExactExpiry = (expiresAt?: string | null): string => {
  if (!expiresAt) return '';
  const d = new Date(expiresAt);
  if (isNaN(d.getTime())) return expiresAt;
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(d);
};

export const formatLocalTimestamp = (isoOrTimeStr?: string): string => {
  if (!isoOrTimeStr) return '';

  // If it's already a short time string like "10:24 AM", return as is
  if (/^\d{1,2}:\d{2}\s*(AM|PM)$/i.test(isoOrTimeStr.trim())) {
    return `Today, ${isoOrTimeStr.trim()}`;
  }

  const d = new Date(isoOrTimeStr);
  if (isNaN(d.getTime())) {
    return isoOrTimeStr;
  }

  const now = new Date();
  const timeFormatter = new Intl.DateTimeFormat('en-IN', {
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
    timeZone: 'Asia/Kolkata'
  });
  const timeStr = timeFormatter.format(d);

  // Check if today
  const isToday = d.getDate() === now.getDate() &&
                  d.getMonth() === now.getMonth() &&
                  d.getFullYear() === now.getFullYear();

  if (isToday) {
    return `Today, ${timeStr}`;
  }

  // Check if yesterday
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  const isYesterday = d.getDate() === yesterday.getDate() &&
                      d.getMonth() === yesterday.getMonth() &&
                      d.getFullYear() === yesterday.getFullYear();

  if (isYesterday) {
    return `Yesterday, ${timeStr}`;
  }

  // Older date formatting: 05 Nov 2026, 11:45 AM
  const dateFormatter = new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    timeZone: 'Asia/Kolkata'
  });
  return `${dateFormatter.format(d)}, ${timeStr}`;
};

class ApiService {
  private sessionToken: string | null = null;
  private staffToken: string | null = null;

  setSessionToken(token: string | null) {
    this.sessionToken = token;
  }

  getSessionToken(): string | null {
    return this.sessionToken;
  }

  setStaffToken(token: string | null) {
    this.staffToken = token;
    try {
      if (token) localStorage.setItem('caldim_staff_token', token);
      else localStorage.removeItem('caldim_staff_token');
    } catch {}
  }

  getStaffToken(): string | null {
    if (this.staffToken) return this.staffToken;
    try {
      const stored = localStorage.getItem('caldim_staff_token');
      // Never inject hardcoded shared fallback credentials into client requests
      if (!stored || stored === 'caldim-staff-expo-2026') {
        if (stored === 'caldim-staff-expo-2026') {
          localStorage.removeItem('caldim_staff_token');
        }
        return null;
      }
      return stored;
    } catch {
      return null;
    }
  }

  async staffLogin(username: string, password: string): Promise<any> {
    const res = await fetch(`${API_BASE}/staff/auth/login/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    const data = await this.parseResponse(res);
    if (data?.token) {
      this.setStaffToken(data.token);
    }
    return data;
  }

  async staffLogout(): Promise<void> {
    try {
      if (this.getStaffToken()) {
        await fetch(`${API_BASE}/staff/auth/logout/`, {
          method: 'POST',
          headers: this.getHeaders(),
        });
      }
    } finally {
      this.setStaffToken(null);
    }
  }

  async getStaffMe(): Promise<any> {
    const res = await fetch(`${API_BASE}/staff/auth/me/`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  async getStaffAccounts(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/staff/accounts/`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  async createStaffAccount(payload: {
    username: string;
    password: string;
    role: 'admin' | 'manager' | 'sales';
    email?: string;
    full_name?: string;
  }): Promise<any> {
    const res = await fetch(`${API_BASE}/staff/accounts/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(payload),
    });
    return this.parseResponse(res);
  }

  async revokeStaffAccountSessions(assignmentId: string, deactivateUser = false): Promise<any> {
    const res = await fetch(`${API_BASE}/staff/accounts/${assignmentId}/revoke/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ deactivate_user: deactivateUser }),
    });
    return this.parseResponse(res);
  }

  private getHeaders(sessionToken?: string): Record<string, string> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    const token = sessionToken || this.sessionToken;
    if (token) {
      headers['X-Session-Token'] = token;
    }
    const staffKey = this.getStaffToken();
    if (staffKey) {
      headers['X-Staff-Token'] = staffKey;
    }
    return headers;
  }

  private async parseResponse<T = any>(res: Response): Promise<T> {
    const contentType = res.headers.get('content-type') || '';
    let data: any = null;

    if (contentType.includes('application/json')) {
      try {
        data = await res.json();
      } catch {
        data = null;
      }
    } else {
      const text = await res.text();
      try {
        data = JSON.parse(text);
      } catch {
        if (!res.ok) {
          throw new Error(`Server temporarily busy (${res.status}). Please try again in a moment.`);
        }
        if (text.includes('<!DOCTYPE') || text.includes('<html')) {
          throw new Error(`Unable to reach backend API. Please verify server connection.`);
        }
        return { success: true, message: text } as unknown as T;
      }
    }

    if (!res.ok) {
      if (data && typeof data === 'object') {
        const err = data.error || data.detail || data.message;
        if (err) {
          throw new Error(typeof err === 'string' ? err : JSON.stringify(err));
        }
      }
      throw new Error(`Server returned error ${res.status}. Please try again.`);
    }

    if (data === null) {
      throw new Error(`Invalid response received from server.`);
    }

    return data as T;
  }

  // --- Auth & OTP ---
  async requestOtp(
    mobileOrEmail: string,
    intent: 'register' | 'return_visit' | 'registered_auth' | 'scheduled_auth' = 'return_visit'
  ): Promise<{
    success: boolean;
    message: string;
    test_otp?: string;
    dev_otp?: string;
    cooldown_seconds?: number;
    is_registered?: boolean;
  }> {
    const res = await fetch(`${API_BASE}/auth/otp/request/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ identifier: mobileOrEmail, intent })
    });
    return this.parseResponse(res);
  }

  async verifyOtp(
    mobileOrEmail: string,
    otp: string,
    intent: 'register' | 'return_visit' | 'registered_auth' | 'scheduled_auth' = 'return_visit'
  ): Promise<{
    success: boolean;
    session_token?: string;
    visitor?: Visitor;
    session?: VisitorSession;
    is_existing_visitor?: boolean;
    requires_registration?: boolean;
    registration_fields?: RegistrationFieldConfig[];
    active_conversation_id?: string | null;
    conversations_count?: number;
    message?: string;
    error?: string;
  }> {
    const res = await fetch(`${API_BASE}/auth/otp/verify/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ identifier: mobileOrEmail, otp, intent })
    });
    return this.parseResponse(res);
  }

  async completeScheduledProfile(payload: Record<string, any>): Promise<{
    success: boolean;
    visitor: Visitor;
    field_values: Record<string, string>;
  }> {
    const res = await fetch(`${API_BASE}/expo/profile/complete/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(payload)
    });
    return this.parseResponse(res);
  }

  // --- Visitor Onboarding ---
  async startAnonymousSession(): Promise<{
    success: boolean;
    visitor: Visitor;
    session: VisitorSession;
    conversation_id: string;
    greeting: string;
  }> {
    const res = await fetch(`${API_BASE}/sessions/anonymous/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({})
    });
    return this.parseResponse(res);
  }

  async upgradeVisitorContact(payload: {
    full_name: string;
    company_name?: string;
    industry?: string;
    designation?: string;
    email?: string;
    mobile?: string;
    preferred_contact_method?: string;
    conversation_id?: string;
    consent_storage?: boolean;
    consent_followup: boolean;
    consent_email?: boolean;
    consent_marketing?: boolean;
    policy_version?: string;
  }): Promise<{
    success: boolean;
    visitor: Visitor;
    email_verification_status: string;
    message: string;
  }> {
    const res = await fetch(`${API_BASE}/visitors/upgrade-contact/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(payload)
    });
    return this.parseResponse(res);
  }

  async submitFollowUpDecision(conversationId: string, decision: 'accept' | 'decline'): Promise<{
    success: boolean;
    follow_up_offer_state: 'not_offered' | 'offered' | 'accepted' | 'declined';
    message?: string;
  }> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/followup-decision/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ decision })
    });
    return this.parseResponse(res);
  }

  async completeConsultation(conversationId: string): Promise<import('../types').ConversationCompletionResult> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/complete/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({})
    });
    return this.parseResponse(res);
  }

  async registerVisitor(data: VisitorRegistrationData): Promise<{ success: boolean; visitor: Visitor; session: VisitorSession; session_token: string }> {
    const res = await fetch(`${API_BASE}/visitors/register/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async getVisitorProfile(sessionToken: string): Promise<Visitor> {
    const res = await fetch(`${API_BASE}/visitors/me/`, {
      headers: this.getHeaders(sessionToken)
    });
    return this.parseResponse(res);
  }

  // --- Kiosk Sessions & Continuity ---
  async restoreVisitorSession(identifier: string, otp: string): Promise<{ success: boolean; visitor: Visitor; session: VisitorSession; active_conversation_id?: string; greeting: string }> {
    const res = await fetch(`${API_BASE}/sessions/restore/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ identifier, otp })
    });
    return this.parseResponse(res);
  }

  async endSession(
    sessionId: string,
    options?: { sendReportEmail?: boolean; closureReason?: string }
  ): Promise<{
    success: boolean;
    session_id?: string;
    is_active?: boolean;
    ended_at?: string;
    closure_reason?: string;
    report_status?: string;
    report_job_id?: string | null;
  }> {
    const payload: Record<string, any> = {};
    if (options?.sendReportEmail !== undefined) {
      payload.send_report_email = options.sendReportEmail;
    }
    if (options?.closureReason) {
      payload.closure_reason = options.closureReason;
    }
    const res = await fetch(`${API_BASE}/sessions/${sessionId}/end/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(payload),
    });
    return this.parseResponse(res);
  }

  // --- Visitor Privacy & Retention Controls ---
  async getPrivacyConsents(): Promise<any> {
    const res = await fetch(`${API_BASE}/visitors/privacy/consents/`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  async updatePrivacyConsent(
    consentType: 'data_storage' | 'email_summary' | 'followup_contact' | 'marketing' | 'privacy_notice',
    isGranted: boolean,
    notes = ''
  ): Promise<any> {
    const res = await fetch(`${API_BASE}/visitors/privacy/consents/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ consent_type: consentType, is_granted: isGranted, notes }),
    });
    return this.parseResponse(res);
  }

  async submitErasureRequest(reason = 'Visitor requested erasure via kiosk'): Promise<any> {
    const res = await fetch(`${API_BASE}/visitors/privacy/erasure-request/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ reason }),
    });
    return this.parseResponse(res);
  }

  async getUploadPolicy(): Promise<{
    retention_hours: number;
    retention_days: number;
    notice_text: string;
    policy_version: string;
    allow_manual_deletion?: boolean;
    auto_cleanup_enabled?: boolean;
    cleanup_max_retries?: number;
    cleanup_retry_delay_minutes?: number;
    max_file_size_mb?: number;
    max_upload_size_mb: number;
    allowed_extensions: string[];
  }> {
    const res = await fetch(`${API_BASE}/uploads/policy/`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  async getReportConfig(): Promise<any> {
    const res = await fetch(`${API_BASE}/dashboard/report-config/`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  async updateReportConfig(payload: Record<string, any>): Promise<any> {
    const res = await fetch(`${API_BASE}/dashboard/report-config/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(payload),
    });
    return this.parseResponse(res);
  }

  // --- Product Catalogue (Public Mode A) ---
  async getProducts(industry?: string): Promise<Product[]> {
    const url = industry ? `${API_BASE}/products/?industry=${encodeURIComponent(industry)}` : `${API_BASE}/products/`;
    const res = await fetch(url, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getProductDetails(slug: string): Promise<Product> {
    const res = await fetch(`${API_BASE}/products/${slug}/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  // --- Conversation & AI Consultation (Mode B) ---
  async createConversation(sessionId: string, topic?: string): Promise<{ conversation_id: string; title: string }> {
    const res = await fetch(`${API_BASE}/conversations/create/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ session_id: sessionId, topic })
    });
    return this.parseResponse(res);
  }

  /** Create or resume this session's product-specific chat (authoritative product id). */
  async openProductChat(productId: string): Promise<ProductChatOpenResult> {
    const res = await fetch(`${API_BASE}/conversations/create/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ product_id: productId }),
    });
    return this.parseResponse(res);
  }

  async getConversationDetail(conversationId: string): Promise<{ id: string; title: string; status: string; product: ProductScope | null }> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getConversationMessages(conversationId: string): Promise<ConversationMessage[]> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/messages/`, {
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async sendMessage(
    conversationId: string, 
    message: string, 
    attachments: any[] = [], 
    idempotencyKey?: string,
    waitSeconds: number = 6.0,
    options?: {
      originatingMessageId?: string;
      selectedSuggestion?: string;
    }
  ): Promise<{ status: number; data: any }> {
    const payload: Record<string, any> = {
      message,
      attachments,
      idempotency_key: idempotencyKey,
      wait_seconds: waitSeconds,
    };
    if (options?.originatingMessageId) {
      payload.originating_message_id = options.originatingMessageId;
    }
    if (options?.selectedSuggestion) {
      payload.selected_suggestion = options.selectedSuggestion;
    }
    const send = () => fetch(`${API_BASE}/conversations/${conversationId}/messages/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(payload)
    });
    let res: Response;
    try {
      res = await send();
    } catch (error) {
      // Only replay requests with a stable key; the server rejects conflicting reuse.
      if (!idempotencyKey) throw error;
      res = await send();
    }
    let data: any = null;
    const contentType = res.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      try { data = await res.json(); } catch { data = null; }
    } else {
      const text = await res.text();
      try { data = JSON.parse(text); } catch { data = { error: text.includes('<!DOCTYPE') ? 'Server error' : text }; }
    }
    return { status: res.status, data: data || { error: 'No response from server' } };
  }

  async getConversationQueue(conversationId: string): Promise<ConversationQueueStatus> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/queue/`, {
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async retryQueuedMessage(conversationId: string, queuedId: string): Promise<{ success: boolean; message?: string }> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/queue/${queuedId}/retry/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async getConversations(params?: {
    search?: string;
    timeframe?: string;
    page?: number;
    page_size?: number;
    session_token?: string;
  }): Promise<{ count: number; page: number; page_size: number; has_more: boolean; results: ConversationListItem[] }> {
    const query = new URLSearchParams();
    if (params?.search) query.append('search', params.search);
    if (params?.timeframe) query.append('timeframe', params.timeframe);
    if (params?.page) query.append('page', params.page.toString());
    if (params?.page_size) query.append('page_size', params.page_size.toString());

    const res = await fetch(`${API_BASE}/conversations/?${query.toString()}`, {
      headers: this.getHeaders(params?.session_token)
    });
    return this.parseResponse(res);
  }

  async renameConversation(conversationId: string, title: string): Promise<{ success: boolean; id: string; title: string }> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify({ title })
    });
    return this.parseResponse(res);
  }

  async submitMessageFeedback(
    conversationId: string,
    messageId: string,
    feedback: 'helpful' | 'not_helpful' | null
  ): Promise<{ success: boolean; message_feedback?: { message_id: string; feedback: 'helpful' | 'not_helpful' | null } }> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify({ message_feedback: { message_id: messageId, feedback } })
    });
    return this.parseResponse(res);
  }

  async regenerateMessage(
    conversationId: string,
    messageId: string
  ): Promise<ConversationMessage> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/messages/${messageId}/regenerate/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  /**
   * Resolves a backend API/media path against the configured backend API origin.
   */
  resolveBackendUrl(pathOrUrl: string): string {
    if (!pathOrUrl) return '';
    if (/^https?:\/\//i.test(pathOrUrl) || pathOrUrl.startsWith('blob:') || pathOrUrl.startsWith('data:')) {
      return pathOrUrl;
    }
    const baseWithoutSuffix = API_BASE.replace(/\/api\/v1\/?$/, '');
    const normalizedPath = pathOrUrl.startsWith('/') ? pathOrUrl : `/${pathOrUrl}`;
    return `${baseWithoutSuffix}${normalizedPath}`;
  }

  /**
   * Securely fetches binary files (PDFs, images, etc.) using session/staff auth headers
   * without placing credentials into URLs.
   */
  async fetchAuthenticatedFile(
    pathOrUrl: string,
    options?: { signal?: AbortSignal; timeoutMs?: number }
  ): Promise<{ blob: Blob; contentType: string }> {
    const targetUrl = this.resolveBackendUrl(pathOrUrl);
    if (!targetUrl) {
      const err: any = new Error('Document retrieval URL is missing.');
      err.code = 'MISSING_URL';
      throw err;
    }

    const controller = new AbortController();
    const timeoutMs = options?.timeoutMs ?? 25000;
    let timedOut = false;

    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);

    const onExternalAbort = () => controller.abort();
    if (options?.signal) {
      if (options.signal.aborted) {
        clearTimeout(timer);
        const abortErr: any = new Error('Request aborted');
        abortErr.code = 'ABORTED';
        throw abortErr;
      }
      options.signal.addEventListener('abort', onExternalAbort, { once: true });
    }

    try {
      const headers = { ...this.getHeaders() };
      delete headers['Content-Type'];

      const res = await fetch(targetUrl, {
        method: 'GET',
        headers,
        signal: controller.signal,
      });

      const contentType = (res.headers.get('content-type') || '').toLowerCase();

      if (!res.ok) {
        let serverDetail = '';
        if (contentType.includes('application/json')) {
          try {
            const j = await res.json();
            serverDetail = j.error || j.detail || j.message || '';
          } catch {}
        }
        if (res.status === 401 || res.status === 403) {
          const authErr: any = new Error(serverDetail || 'Unauthorized or expired access to this document.');
          authErr.code = 'UNAUTHORIZED';
          authErr.status = res.status;
          throw authErr;
        }
        if (res.status === 404) {
          const notFoundErr: any = new Error(serverDetail || 'Document file was not found on server storage.');
          notFoundErr.code = 'NOT_FOUND';
          notFoundErr.status = res.status;
          throw notFoundErr;
        }
        const httpErr: any = new Error(serverDetail || `Failed to load document (HTTP ${res.status}).`);
        httpErr.code = 'HTTP_ERROR';
        httpErr.status = res.status;
        throw httpErr;
      }

      if (contentType.includes('text/html')) {
        const htmlErr: any = new Error('Received HTML page instead of binary file from server.');
        htmlErr.code = 'INVALID_RESPONSE';
        throw htmlErr;
      }

      const blob = await res.blob();
      if (!blob || blob.size === 0) {
        const emptyErr: any = new Error('The file returned by the server is empty (0 bytes).');
        emptyErr.code = 'EMPTY_FILE';
        throw emptyErr;
      }

      return { blob, contentType: contentType || blob.type || 'application/octet-stream' };
    } catch (err: any) {
      if (err?.code) throw err;
      if (timedOut) {
        const timeoutErr: any = new Error('Document download timed out. Please retry.');
        timeoutErr.code = 'TIMEOUT';
        throw timeoutErr;
      }
      if (err?.name === 'AbortError') {
        const abortErr: any = new Error('Request aborted');
        abortErr.code = 'ABORTED';
        throw abortErr;
      }
      const netErr: any = new Error('Network error while retrieving file. Check backend connectivity.');
      netErr.code = 'NETWORK';
      throw netErr;
    } finally {
      clearTimeout(timer);
      if (options?.signal) {
        options.signal.removeEventListener('abort', onExternalAbort);
      }
    }
  }

  async downloadAuthenticatedDocument(pathOrUrl: string, filename: string): Promise<void> {
    const { blob } = await this.fetchAuthenticatedFile(pathOrUrl);
    const objectUrl = URL.createObjectURL(blob);
    try {
      const a = document.createElement('a');
      a.href = objectUrl;
      a.download = filename || 'document';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } finally {
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    }
  }

  async deleteConversation(conversationId: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/`, {
      method: 'DELETE',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async getConsultationState(conversationId: string): Promise<ConsultationState> {
    const res = await fetch(`${API_BASE}/consultations/${conversationId}/state/`, {
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async updateConsultationState(conversationId: string, data: Partial<ConsultationState>): Promise<{ success: boolean; state: ConsultationState }> {
    const res = await fetch(`${API_BASE}/consultations/${conversationId}/state/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async deleteDocumentDirect(documentId: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/uploads/documents/${documentId}/delete/`, {
      method: 'DELETE',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  // --- Proposals & Emailing ---
  async generateProposal(conversationId: string): Promise<GeneratedProposal> {
    const res = await fetch(`${API_BASE}/proposals/${conversationId}/generate/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async sendProposalEmail(conversationId: string, recipientEmail: string): Promise<{ success: boolean; message: string; tracking_id?: string }> {
    const res = await fetch(`${API_BASE}/notifications/send-email/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ conversation_id: conversationId, email: recipientEmail })
    });
    return this.parseResponse(res);
  }

  async requestDemo(conversationId: string, productId: string, preferredTime?: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/demos/request/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ conversation_id: conversationId, product_id: productId, preferred_time: preferredTime })
    });
    return this.parseResponse(res);
  }

  // --- Staff Command Center & Dashboard ---
  async getDashboardMetrics(): Promise<ExpoMetrics> {
    const res = await fetch(`${API_BASE}/dashboard/metrics/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getCommandCenterMetrics(dayNumber: number | string = 1): Promise<CommandCenterMetrics> {
    const res = await fetch(`${API_BASE}/dashboard/metrics/?day_number=${dayNumber}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getDashboardVisitors(params?: { search?: string; industry?: string; status?: string; expo_day?: string; page?: number; page_size?: number }): Promise<{
    count: number;
    page: number;
    page_size: number;
    has_more: boolean;
    results: CommandCenterVisitor[];
  }> {
    const query = new URLSearchParams();
    if (params?.search) query.append('search', params.search);
    if (params?.industry) query.append('industry', params.industry);
    if (params?.status) query.append('status', params.status);
    if (params?.expo_day) query.append('expo_day', params.expo_day);
    if (params?.page) query.append('page', params.page.toString());
    if (params?.page_size) query.append('page_size', params.page_size.toString());

    const res = await fetch(`${API_BASE}/dashboard/visitors/?${query.toString()}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getDashboardVisitorDetail(visitorId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/dashboard/visitors/${visitorId}/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async updateDashboardVisitor(visitorId: string, data: any): Promise<{ success: boolean; message: string; visitor: any }> {
    const res = await fetch(`${API_BASE}/dashboard/visitors/${visitorId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async getDashboardConversations(params?: { search?: string; status?: string; industry?: string }): Promise<any> {
    const query = new URLSearchParams();
    if (params?.search) query.append('search', params.search);
    if (params?.status) query.append('status', params.status);
    if (params?.industry) query.append('industry', params.industry);

    const res = await fetch(`${API_BASE}/dashboard/conversations/?${query.toString()}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getDashboardConversationDetail(conversationId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/dashboard/conversations/${conversationId}/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async updateDashboardConversation(conversationId: string, data: any): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/dashboard/conversations/${conversationId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async getLeads(): Promise<LeadItem[]> {
    const res = await fetch(`${API_BASE}/dashboard/leads/`, { headers: this.getHeaders() });
    const data = await this.parseResponse(res);
    return Array.isArray(data) ? data : (data.leads || []);
  }

  async getDashboardLeads(params?: { stage?: string; priority?: string; search?: string }): Promise<{
    stage_counts: Record<string, number>;
    total_leads: number;
    open_opportunities: number;
    leads: LeadItem[];
  }> {
    const query = new URLSearchParams();
    if (params?.stage) query.append('stage', params.stage);
    if (params?.priority) query.append('priority', params.priority);
    if (params?.search) query.append('search', params.search);

    const res = await fetch(`${API_BASE}/dashboard/leads/?${query.toString()}`, { headers: this.getHeaders() });
    const data = await this.parseResponse(res);
    if (Array.isArray(data)) {
      return { stage_counts: {}, total_leads: data.length, open_opportunities: data.length, leads: data };
    }
    return data;
  }

  async createDashboardLead(data: any): Promise<{ success: boolean; message: string; lead_id: string }> {
    const res = await fetch(`${API_BASE}/dashboard/leads/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async updateLeadStatus(
    leadId: string, 
    status?: string, 
    priority?: string, 
    notes?: string,
    assignedStaffName?: string,
    lossReason?: string,
    nextFollowUpDate?: string
  ): Promise<{ success: boolean }> {
    const res = await fetch(`${API_BASE}/dashboard/leads/${leadId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify({ 
        status, 
        priority, 
        notes,
        assigned_staff_name: assignedStaffName,
        loss_reason: lossReason,
        next_follow_up_date: nextFollowUpDate
      })
    });
    return this.parseResponse(res);
  }

  async getDashboardApiLogs(params?: { provider?: string; status?: string; search?: string; page?: number }): Promise<{
    count: number;
    page: number;
    page_size: number;
    has_more: boolean;
    results: any[];
  }> {
    const query = new URLSearchParams();
    if (params?.provider) query.append('provider', params.provider);
    if (params?.status) query.append('status', params.status);
    if (params?.search) query.append('search', params.search);
    if (params?.page) query.append('page', params.page.toString());

    const res = await fetch(`${API_BASE}/dashboard/api-logs/?${query.toString()}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getDashboardEmailTemplates(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/dashboard/email-templates/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async updateDashboardEmailTemplate(templateId: string, data: any): Promise<{ success: boolean; message: string; version: number }> {
    const res = await fetch(`${API_BASE}/dashboard/email-templates/${templateId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async getDashboardNotifications(): Promise<{ unread_count: number; notifications: any[] }> {
    const res = await fetch(`${API_BASE}/dashboard/notifications/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async markNotificationRead(notificationId: string): Promise<{ success: boolean }> {
    const res = await fetch(`${API_BASE}/dashboard/notifications/${notificationId}/read/`, {
      method: 'PATCH',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async markAllNotificationsRead(): Promise<{ success: boolean }> {
    const res = await fetch(`${API_BASE}/dashboard/notifications/mark-all-read/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async getReportsPreview(type: string): Promise<{ report_type: string; columns: string[]; rows: any[][]; summary: Record<string, any> }> {
    const res = await fetch(`${API_BASE}/dashboard/reports/preview/?type=${encodeURIComponent(type)}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getReportsExportHistory(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/dashboard/export-history/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getSystemDiagnostics(): Promise<{ timestamp: string; overall_status: string; diagnostics: any[] }> {
    const res = await fetch(`${API_BASE}/dashboard/system-diagnostics/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getApiLimits(): Promise<Record<string, ApiLimitDetails>> {
    const res = await fetch(`${API_BASE}/dashboard/api-limits/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async updateApiLimits(data: Partial<ApiLimitDetails>): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/dashboard/api-limits/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async getDashboardEmails(params?: { search?: string; status?: string }): Promise<CommandCenterEmail[]> {
    const query = new URLSearchParams();
    if (params?.search) query.append('search', params.search);
    if (params?.status) query.append('status', params.status);

    const res = await fetch(`${API_BASE}/dashboard/emails/?${query.toString()}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async retryEmail(emailId: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/dashboard/emails/${emailId}/retry/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async getSpeechVocabulary(): Promise<{ entries: SpeechVocabularyEntry[]; published_names: string[]; languages: string[] }> {
    const res = await fetch(`${API_BASE}/dashboard/speech-vocabulary/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async saveSpeechVocabulary(data: Partial<SpeechVocabularyEntry>, id?: string): Promise<SpeechVocabularyEntry> {
    const res = await fetch(`${API_BASE}/dashboard/speech-vocabulary/${id ? `${id}/` : ''}`, {
      method: id ? 'PATCH' : 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  async getExpoConfig(): Promise<ExpoConfigData> {
    const res = await fetch(`${API_BASE}/dashboard/expo-config/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async updateExpoConfig(data: Partial<ExpoConfigData>): Promise<{ success: boolean; message: string; config?: PublicAccessConfigData }> {
    const res = await fetch(`${API_BASE}/dashboard/expo-config/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(data)
    });
    return this.parseResponse(res);
  }

  // --- Dynamic Expo Access Mode & Registration ---
  async getActiveAccessMode(eventSlug?: string): Promise<{
    event_id: string;
    event_name: string;
    event_slug: string;
    timezone: string;
    current_day_number: number | null;
    registration_mode: RegistrationMode;
    require_otp_verification: boolean;
    qr_entry_enabled: boolean;
    instructions: string;
    booth_number?: string;
    company_name?: string;
    website_url?: string;
    closing_message?: string;
  }> {
    const query = eventSlug ? `?event=${encodeURIComponent(eventSlug)}` : '';
    const res = await fetch(`${API_BASE}/expo/access-mode/${query}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getPublicAccessConfig(eventSlug?: string): Promise<PublicAccessConfigData> {
    const query = eventSlug ? `?event=${encodeURIComponent(eventSlug)}` : '';
    const res = await fetch(`${API_BASE}/expo/access-config/${query}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getPublicEventDays(eventSlug?: string): Promise<{ event_id: string; event_name: string; timezone: string; days: ExpoEventDayConfig[] }> {
    const query = eventSlug ? `?event=${encodeURIComponent(eventSlug)}` : '';
    const res = await fetch(`${API_BASE}/expo/days/${query}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async createScheduledRegistration(payload: Record<string, any>): Promise<{
    success: boolean;
    is_returning?: boolean;
    registration: VisitorRegistrationItem;
    visitor: Visitor;
    session: VisitorSession;
    conversation_id: string;
    greeting: string;
  }> {
    const res = await fetch(`${API_BASE}/expo/registrations/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(payload)
    });
    return this.parseResponse(res);
  }

  async cancelVisitorRegistration(registrationId: string, reason?: string): Promise<{ success: boolean; registration: VisitorRegistrationItem }> {
    const res = await fetch(`${API_BASE}/expo/registrations/${registrationId}/cancel/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ reason: reason || '' })
    });
    return this.parseResponse(res);
  }

  async createQrEntry(eventSlug?: string): Promise<{
    success: boolean;
    channel_token: string;
    entry_url: string;
    qr_code_data_url: string;
    registration_mode: RegistrationMode;
    event_name: string;
    event_slug: string;
    expires_at: string;
  }> {
    const res = await fetch(`${API_BASE}/expo/qr-entry/create/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(eventSlug ? { event_slug: eventSlug } : {})
    });
    return this.parseResponse(res);
  }

  async getQrEntryStatus(channelToken: string): Promise<{
    channel_token: string;
    status: 'waiting' | 'scanned' | 'completed' | 'expired';
    registration_mode: RegistrationMode;
    event_name: string;
    event_slug: string;
    expires_at: string;
    visitor?: Visitor;
    session?: VisitorSession;
    conversation_id?: string;
    greeting?: string;
    registration?: VisitorRegistrationItem;
  }> {
    const res = await fetch(`${API_BASE}/expo/qr-entry/${channelToken}/status/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async connectQrEntry(channelToken: string): Promise<{
    success: boolean;
    status: string;
    registration_mode: RegistrationMode;
    event_name: string;
    event_slug: string;
  }> {
    const res = await fetch(`${API_BASE}/expo/qr-entry/${channelToken}/connect/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({})
    });
    return this.parseResponse(res);
  }

  async completeQrWalkIn(channelToken: string, eventSlug?: string): Promise<{
    success: boolean;
    visitor: Visitor;
    session: VisitorSession;
    conversation_id: string;
    greeting: string;
  }> {
    const res = await fetch(`${API_BASE}/expo/qr-entry/${channelToken}/complete-walkin/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(eventSlug ? { event_slug: eventSlug } : {})
    });
    return this.parseResponse(res);
  }

  // --- Admin Expo Schedule, Fields & Registration Analytics ---
  async getAdminAccessConfig(): Promise<PublicAccessConfigData> {
    const res = await fetch(`${API_BASE}/dashboard/expo-access-config/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async updateAdminAccessConfig(payload: Record<string, any>): Promise<{ success: boolean; message: string; config: PublicAccessConfigData }> {
    const res = await fetch(`${API_BASE}/dashboard/expo-access-config/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(payload)
    });
    return this.parseResponse(res);
  }

  async createAdminExpoDay(payload: { day_number?: number; date?: string | null; theme: string; is_current?: boolean }): Promise<{ success: boolean; day: ExpoEventDayConfig }> {
    const res = await fetch(`${API_BASE}/dashboard/expo-days/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(payload)
    });
    return this.parseResponse(res);
  }

  async updateAdminExpoDay(dayId: string, payload: Partial<ExpoEventDayConfig>): Promise<{ success: boolean; day: ExpoEventDayConfig }> {
    const res = await fetch(`${API_BASE}/dashboard/expo-days/${dayId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(payload)
    });
    return this.parseResponse(res);
  }

  async deleteAdminExpoDay(dayId: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/dashboard/expo-days/${dayId}/`, {
      method: 'DELETE',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async updateAdminRegistrationFields(fields: RegistrationFieldConfig[]): Promise<{ success: boolean; message: string; fields: RegistrationFieldConfig[] }> {
    const res = await fetch(`${API_BASE}/dashboard/expo-fields/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify({ fields })
    });
    return this.parseResponse(res);
  }

  async getAdminRegistrations(params?: {
    dayNumber?: string | number;
    status?: string;
    registrationMode?: string;
    search?: string;
  }): Promise<{ count: number; results: VisitorRegistrationItem[] }> {
    const query = new URLSearchParams();
    if (params?.dayNumber !== undefined) query.append('day_number', String(params.dayNumber));
    if (params?.status) query.append('status', params.status);
    if (params?.registrationMode) query.append('registration_mode', params.registrationMode);
    if (params?.search) query.append('search', params.search);
    const res = await fetch(`${API_BASE}/dashboard/registrations/?${query.toString()}`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getAdminRegistrationAnalytics(dayNumber: string | number = 'all'): Promise<RegistrationAnalyticsData> {
    const res = await fetch(`${API_BASE}/dashboard/registrations/analytics/?day_number=${encodeURIComponent(String(dayNumber))}`, {
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async cancelAdminRegistration(registrationId: string, reason?: string): Promise<{ success: boolean; registration: VisitorRegistrationItem }> {
    const res = await fetch(`${API_BASE}/dashboard/registrations/${registrationId}/cancel/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ reason: reason || 'Cancelled by administrator' })
    });
    return this.parseResponse(res);
  }

  getReportsExportUrl(type: string = 'leads', format: 'csv' | 'json' = 'csv'): string {
    const normalizedType = type === 'api_usage' ? 'api' : type;
    return `${API_BASE}/dashboard/export/?type=${encodeURIComponent(normalizedType)}&format=${format}`;
  }

  /**
   * Downloads an authenticated Command Center report using staff headers.
   * For JSON exports, parses the verified CSV export stream so full datasets
   * are exported cleanly while recording an ExportAuditLog entry.
   */
  async downloadDashboardExport(type: string = 'leads', format: 'csv' | 'json' = 'csv'): Promise<void> {
    const normalizedType = type === 'api_usage' ? 'api' : type;
    const url = `${API_BASE}/dashboard/export/?type=${encodeURIComponent(normalizedType)}&format=csv`;
    const headers = { ...this.getHeaders() };
    delete headers['Content-Type'];

    const res = await fetch(url, { method: 'GET', headers });
    if (!res.ok) {
      let detail = `Export failed (HTTP ${res.status})`;
      try {
        const j = await res.json();
        detail = j.error || j.detail || j.message || detail;
      } catch {}
      throw new Error(detail);
    }

    const csvText = await res.text();
    let blob: Blob;
    let filename = `CALDIM_${normalizedType.charAt(0).toUpperCase() + normalizedType.slice(1)}_Report.${format}`;

    if (format === 'json') {
      const rows: string[][] = [];
      let row: string[] = [];
      let field = '';
      let inQuotes = false;
      for (let i = 0; i < csvText.length; i++) {
        const ch = csvText[i];
        const next = csvText[i + 1];
        if (inQuotes) {
          if (ch === '"' && next === '"') {
            field += '"';
            i++;
          } else if (ch === '"') {
            inQuotes = false;
          } else {
            field += ch;
          }
        } else if (ch === '"') {
          inQuotes = true;
        } else if (ch === ',') {
          row.push(field);
          field = '';
        } else if (ch === '\r' || ch === '\n') {
          if (ch === '\r' && next === '\n') i++;
          row.push(field);
          if (row.some((cell) => cell.length > 0)) rows.push(row);
          row = [];
          field = '';
        } else {
          field += ch;
        }
      }
      if (field.length > 0 || row.length > 0) {
        row.push(field);
        if (row.some((cell) => cell.length > 0)) rows.push(row);
      }

      const [header = [], ...dataRows] = rows;
      const jsonRecords = dataRows.map((cols) => {
        const obj: Record<string, string> = {};
        header.forEach((h, idx) => {
          obj[h] = cols[idx] ?? '';
        });
        return obj;
      });
      blob = new Blob([JSON.stringify(jsonRecords, null, 2)], { type: 'application/json;charset=utf-8' });
    } else {
      blob = new Blob([csvText], { type: 'text/csv;charset=utf-8' });
    }

    const objectUrl = URL.createObjectURL(blob);
    try {
      const a = document.createElement('a');
      a.href = objectUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } finally {
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);
    }
  }

  // --- QR Mobile & Desktop File Uploads ---
  async createUploadSession(conversationId: string): Promise<{
    success: boolean;
    session_id: string;
    raw_token: string;
    upload_url: string;
    qr_code_data_url: string;
    expires_at: string;
    expires_in_seconds: number;
    visitor: { name: string; company: string; industry: string };
  }> {
    const res = await fetch(`${API_BASE}/uploads/sessions/create/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ conversation_id: conversationId })
    });
    return this.parseResponse(res);
  }

  async getUploadSessionStatus(sessionId: string, token?: string): Promise<any> {
    const headers = this.getHeaders();
    if (token) {
      headers['X-Upload-Token'] = token;
    }
    const res = await fetch(`${API_BASE}/uploads/sessions/${sessionId}/status/`, {
      headers
    });
    return this.parseResponse(res);
  }

  async connectMobileSession(sessionId: string, token: string): Promise<{ success: boolean; status: string; visitor_name: string; company_name: string; conversation_id: string }> {
    const res = await fetch(`${API_BASE}/uploads/sessions/${sessionId}/connect/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ token })
    });
    return this.parseResponse(res);
  }

  async uploadFiles(sessionId: string, token: string, files: File[]): Promise<{ success: boolean; uploaded_count: number; documents: any[]; errors: string[] }> {
    const formData = new FormData();
    formData.append('token', token);
    for (const f of files) {
      formData.append('files', f);
    }
    const res = await fetch(`${API_BASE}/uploads/sessions/${sessionId}/upload/`, {
      method: 'POST',
      headers: {
        'X-Upload-Token': token
      },
      body: formData
    });
    return this.parseResponse(res);
  }

  async deleteUploadedDocument(sessionId: string, token: string, docId: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/uploads/sessions/${sessionId}/documents/${docId}/`, {
      method: 'DELETE',
      headers: {
        'X-Upload-Token': token
      }
    });
    return this.parseResponse(res);
  }

  async revokeUploadSession(sessionId: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/uploads/sessions/${sessionId}/revoke/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async getConversationDocuments(conversationId: string): Promise<any[]> {
    const res = await fetch(`${API_BASE}/uploads/conversations/${conversationId}/documents/`, {
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async getKnowledgeDocuments(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/admin/knowledge/`, {
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  async uploadKnowledgeDocument(payload: { title: string; text?: string; source_type?: string; file?: File; product_id?: string }): Promise<any> {
    const headers = { ...this.getHeaders() };
    let body: any;
    if (payload.file) {
      const formData = new FormData();
      formData.append('title', payload.title);
      formData.append('source_type', payload.source_type || 'pdf');
      if (payload.product_id) formData.append('product_id', payload.product_id);
      formData.append('file', payload.file);
      delete headers['Content-Type'];
      body = formData;
    } else {
      body = JSON.stringify(payload);
    }
    const res = await fetch(`${API_BASE}/admin/knowledge/upload/`, {
      method: 'POST',
      headers,
      body
    });
    return this.parseResponse(res);
  }

  async updateKnowledgeDocument(
    docId: string,
    payload: { action?: string; status?: string; notes?: string }
  ): Promise<any> {
    const res = await fetch(`${API_BASE}/admin/knowledge/${docId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(payload),
    });
    return this.parseResponse(res);
  }

  async deleteKnowledgeDocument(docId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/admin/knowledge/${docId}/`, {
      method: 'DELETE',
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  // --- Product knowledge review (administrator evidence approval) ---
  async getProductKnowledgeReadiness(): Promise<{ generated_at: string; products: any[] }> {
    const res = await fetch(`${API_BASE}/admin/product-knowledge/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async getProductKnowledgeDetail(productId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/admin/product-knowledge/${productId}/`, { headers: this.getHeaders() });
    return this.parseResponse(res);
  }

  async updateProductKnowledge(
    productId: string,
    payload: { tagline?: string; description?: string; category?: string; industries?: string[]; supported_problems?: string[] }
  ): Promise<any> {
    const res = await fetch(`${API_BASE}/admin/product-knowledge/${productId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(payload),
    });
    return this.parseResponse(res);
  }

  async reviewCapabilityEvidence(evidenceId: string, decision: 'approve' | 'reject', notes = ''): Promise<any> {
    const res = await fetch(`${API_BASE}/admin/capability-evidence/${evidenceId}/review/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ decision, notes }),
    });
    return this.parseResponse(res);
  }

  async addSharedDocument(productId: string, documentId: string, notes: string): Promise<any> {
    const res = await fetch(`${API_BASE}/admin/product-knowledge/${productId}/shared-documents/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ document_id: documentId, notes }),
    });
    return this.parseResponse(res);
  }

  // --- Transcript Jobs & Admin Upload Retention ---
  async getTranscriptJobs(): Promise<{ count: number; results: any[] }> {
    const res = await fetch(`${API_BASE}/dashboard/transcript-jobs/`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  async resendTranscriptJob(jobId: string, confirmPossibleDuplicate = false): Promise<any> {
    const res = await fetch(`${API_BASE}/dashboard/transcript-jobs/${jobId}/resend/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ confirm_possible_duplicate: confirmPossibleDuplicate }),
    });
    return this.parseResponse(res);
  }

  async getAdminUploadRetention(): Promise<any> {
    const res = await fetch(`${API_BASE}/dashboard/upload-retention/`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }

  async updateAdminUploadRetention(payload: {
    retention_hours: number;
    notice_text?: string;
    allow_manual_deletion?: boolean;
    auto_cleanup_enabled?: boolean;
    max_file_size_mb?: number;
    allowed_extensions?: string[];
    cleanup_max_retries?: number;
    cleanup_retry_delay_minutes?: number;
  }): Promise<any> {
    const res = await fetch(`${API_BASE}/dashboard/upload-retention/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify(payload),
    });
    return this.parseResponse(res);
  }

  async getAdminUploads(statusFilter?: string): Promise<{ count: number; retention_policy: any; results: any[] }> {
    const qs = statusFilter && statusFilter !== 'all' ? `?status=${encodeURIComponent(statusFilter)}` : '';
    const res = await fetch(`${API_BASE}/dashboard/uploads/${qs}`, {
      headers: this.getHeaders(),
    });
    return this.parseResponse(res);
  }
}

export const api = new ApiService();

