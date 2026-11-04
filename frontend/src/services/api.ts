import { 
  Visitor, 
  VisitorRegistrationData, 
  VisitorSession, 
  Product, 
  ConversationMessage, 
  ConsultationState, 
  GeneratedProposal, 
  ExpoMetrics, 
  LeadItem 
} from '../types';

const getApiBase = (): string => {
  if (typeof window !== 'undefined' && window.location && window.location.hostname) {
    return `http://${window.location.hostname}:8000/api/v1`;
  }
  return 'http://localhost:8000/api/v1';
};

const API_BASE = getApiBase();

class ApiService {
  private getHeaders(sessionToken?: string): Record<string, string> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (sessionToken) {
      headers['X-Session-Token'] = sessionToken;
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
        return { success: true, message: text } as unknown as T;
      }
    }

    if (!res.ok) {
      if (data && typeof data === 'object') {
        const err = data.error || data.detail || data.message;
        if (err) {
          throw new Error(err);
        }
        return data as T;
      }
      throw new Error(`Server returned error ${res.status}. Please try again.`);
    }

    return data as T;
  }

  // --- Auth & OTP ---
  async requestOtp(mobileOrEmail: string, intent: 'register' | 'return_visit' = 'return_visit'): Promise<{ success: boolean; message: string; test_otp?: string }> {
    const res = await fetch(`${API_BASE}/auth/otp/request/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ identifier: mobileOrEmail, intent })
    });
    return this.parseResponse(res);
  }

  async verifyOtp(mobileOrEmail: string, otp: string, intent: 'register' | 'return_visit' = 'return_visit'): Promise<{ success: boolean; session_token?: string; visitor?: Visitor; error?: string }> {
    const res = await fetch(`${API_BASE}/auth/otp/verify/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ identifier: mobileOrEmail, otp, intent })
    });
    return this.parseResponse(res);
  }

  // --- Visitor Onboarding ---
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

  async endSession(sessionId: string): Promise<{ success: boolean }> {
    const res = await fetch(`${API_BASE}/sessions/${sessionId}/end/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return this.parseResponse(res);
  }

  // --- Product Catalogue (Public Mode A) ---
  async getProducts(industry?: string): Promise<Product[]> {
    const url = industry ? `${API_BASE}/products/?industry=${encodeURIComponent(industry)}` : `${API_BASE}/products/`;
    const res = await fetch(url, { headers: this.getHeaders() });
    return res.json();
  }

  async getProductDetails(slug: string): Promise<Product> {
    const res = await fetch(`${API_BASE}/products/${slug}/`, { headers: this.getHeaders() });
    return res.json();
  }

  // --- Conversation & AI Consultation (Mode B) ---
  async createConversation(sessionId: string, topic?: string): Promise<{ conversation_id: string; title: string }> {
    const res = await fetch(`${API_BASE}/conversations/create/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ session_id: sessionId, topic })
    });
    return res.json();
  }

  async getConversationMessages(conversationId: string): Promise<ConversationMessage[]> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/messages/`, {
      headers: this.getHeaders()
    });
    return res.json();
  }

  async sendMessage(conversationId: string, message: string, onChunk?: (textDelta: string) => void): Promise<ConversationMessage> {
    const res = await fetch(`${API_BASE}/conversations/${conversationId}/messages/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ message })
    });
    
    // Check if streaming response or standard JSON
    const contentType = res.headers.get('content-type');
    if (contentType && contentType.includes('text/event-stream') && res.body && onChunk) {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let completeMessage: Partial<ConversationMessage> = {};

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value);
        const lines = chunk.split('\n\n');
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = JSON.parse(line.replace('data: ', ''));
            if (data.type === 'delta') {
              onChunk(data.text);
            } else if (data.type === 'complete') {
              completeMessage = data.message;
            }
          }
        }
      }
      return completeMessage as ConversationMessage;
    } else {
      return res.json();
    }
  }

  async getConsultationState(conversationId: string): Promise<ConsultationState> {
    const res = await fetch(`${API_BASE}/consultations/${conversationId}/state/`, {
      headers: this.getHeaders()
    });
    return res.json();
  }

  // --- Proposals & Emailing ---
  async generateProposal(conversationId: string): Promise<GeneratedProposal> {
    const res = await fetch(`${API_BASE}/proposals/${conversationId}/generate/`, {
      method: 'POST',
      headers: this.getHeaders()
    });
    return res.json();
  }

  async sendProposalEmail(conversationId: string, recipientEmail: string): Promise<{ success: boolean; message: string; tracking_id?: string }> {
    const res = await fetch(`${API_BASE}/notifications/send-email/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ conversation_id: conversationId, email: recipientEmail })
    });
    return res.json();
  }

  async requestDemo(conversationId: string, productId: string, preferredTime?: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${API_BASE}/demos/request/`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ conversation_id: conversationId, product_id: productId, preferred_time: preferredTime })
    });
    return res.json();
  }

  // --- Staff Command Center & Dashboard ---
  async getDashboardMetrics(): Promise<ExpoMetrics> {
    const res = await fetch(`${API_BASE}/dashboard/metrics/`, { headers: this.getHeaders() });
    return res.json();
  }

  async getLeads(): Promise<LeadItem[]> {
    const res = await fetch(`${API_BASE}/dashboard/leads/`, { headers: this.getHeaders() });
    return res.json();
  }

  async updateLeadStatus(leadId: string, status: string, priority?: string, notes?: string): Promise<{ success: boolean }> {
    const res = await fetch(`${API_BASE}/dashboard/leads/${leadId}/`, {
      method: 'PATCH',
      headers: this.getHeaders(),
      body: JSON.stringify({ status, priority, notes })
    });
    return res.json();
  }

  getExportLeadsUrl(format: 'csv' | 'xlsx' = 'csv'): string {
    return `${API_BASE}/dashboard/export/?format=${format}`;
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
}

export const api = new ApiService();

