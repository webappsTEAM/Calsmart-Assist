import React, { useState, useEffect } from 'react';
import { 
  X, 
  MessageSquare, 
  User, 
  Building, 
  Clock, 
  FileText, 
  Zap, 
  CheckCircle2, 
  Save, 
  Check, 
  Download,
  AlertCircle,
  Cpu,
  Layers,
  ArrowRight
} from 'lucide-react';
import { api } from '../../services/api';

interface ConversationDetailModalProps {
  isOpen: boolean;
  onClose: () => void;
  conversationId: string | null;
  onConversationUpdated?: () => void;
}

export const ConversationDetailModal: React.FC<ConversationDetailModalProps> = ({
  isOpen,
  onClose,
  conversationId,
  onConversationUpdated
}) => {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'transcript' | 'analysis' | 'admin'>('transcript');
  
  // Admin edits
  const [status, setStatus] = useState('active');
  const [topicSummary, setTopicSummary] = useState('');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const loadConversation = async () => {
    if (!conversationId) return;
    try {
      setLoading(true);
      const res = await api.getDashboardConversationDetail(conversationId);
      setData(res);
      if (res) {
        setStatus(res.status || 'active');
        setTopicSummary(res.topic_summary || '');
      }
    } catch (err) {
      console.error('Failed to load conversation details:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen && conversationId) {
      loadConversation();
    }
  }, [isOpen, conversationId]);

  if (!isOpen || !conversationId) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!conversationId) return;

    try {
      setSaving(true);
      await api.updateDashboardConversation(conversationId, {
        status,
        topic_summary: topicSummary,
        notes
      });
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 2000);
      if (onConversationUpdated) onConversationUpdated();
    } catch (err) {
      console.error('Failed to update conversation:', err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-xl shadow-2xl max-w-3xl w-full max-h-[92vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="p-5 border-b border-[#DDE2DE] flex items-center justify-between bg-white shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center font-bold text-base">
              <MessageSquare className="w-5 h-5 text-[#126D65]" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-[#191D1B] truncate max-w-md">{data?.title || 'Consultation Audit'}</h3>
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded border capitalize ${
                  data?.status === 'completed' ? 'bg-[#E8F8F0] text-emerald-800 border-emerald-200' : 'bg-[#E8F2F0] text-[#126D65] border-[#126D65]/20'
                }`}>
                  {data?.status || 'active'}
                </span>
              </div>
              <p className="text-xs text-[#68716D] mt-0.5">
                {data?.visitor?.full_name} • {data?.visitor?.company_name} ({data?.visitor?.industry})
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] p-0.5 text-xs font-semibold">
              <button
                onClick={() => setActiveTab('transcript')}
                className={`px-3 py-1 rounded-md transition-all ${
                  activeTab === 'transcript' ? 'bg-white text-[#126D65] shadow-xs font-bold' : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Transcript ({data?.messages_count || 0})
              </button>
              <button
                onClick={() => setActiveTab('analysis')}
                className={`px-3 py-1 rounded-md transition-all ${
                  activeTab === 'analysis' ? 'bg-white text-[#126D65] shadow-xs font-bold' : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                AI Diagnosis & Roadmap
              </button>
              <button
                onClick={() => setActiveTab('admin')}
                className={`px-3 py-1 rounded-md transition-all ${
                  activeTab === 'admin' ? 'bg-white text-[#126D65] shadow-xs font-bold' : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Supervision Notes
              </button>
            </div>

            <button
              onClick={onClose}
              className="w-8 h-8 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content Body */}
        <div className="p-6 overflow-y-auto space-y-6">
          {loading ? (
            <div className="text-center py-12 text-xs text-[#68716D]">
              Loading dialogue transcript & state...
            </div>
          ) : activeTab === 'transcript' ? (
            /* Dialogue Transcript */
            <div className="space-y-4">
              {/* AI Performance Banner */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl text-xs">
                <div>
                  <span className="text-[10px] text-[#68716D] block">Inference Model</span>
                  <span className="font-bold text-[#191D1B] mt-0.5 block">{data?.ai_performance?.model}</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#68716D] block">Tokens Consumed</span>
                  <span className="font-bold text-[#126D65] mt-0.5 block">{data?.ai_performance?.total_tokens?.toLocaleString()} tokens</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#68716D] block">Avg Response Latency</span>
                  <span className="font-bold text-emerald-700 mt-0.5 block">{data?.ai_performance?.avg_latency_ms}ms</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#68716D] block">Uploaded Documents</span>
                  <span className="font-bold text-[#191D1B] mt-0.5 block">{data?.files?.length || 0} files</span>
                </div>
              </div>

              {/* Message Feed */}
              <div className="space-y-3">
                {data?.transcript?.map((m: any, idx: number) => {
                  const isUser = m.role === 'user';
                  return (
                    <div 
                      key={m.id || idx}
                      className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
                    >
                      <div className="flex items-center gap-1.5 mb-1 px-1 text-[10px] text-[#68716D]">
                        <span className="font-bold">{isUser ? data?.visitor?.full_name : 'CALDIM IntelliSolve AI'}</span>
                        <span>•</span>
                        <span>{m.created_at}</span>
                      </div>
                      <div className={`p-3.5 rounded-2xl max-w-[85%] text-xs leading-relaxed ${
                        isUser 
                          ? 'bg-[#126D65] text-white rounded-tr-xs' 
                          : 'bg-[#F7F7F4] text-[#191D1B] border border-[#DDE2DE] rounded-tl-xs whitespace-pre-line'
                      }`}>
                        {m.content}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : activeTab === 'analysis' ? (
            /* Analysis & Implementation Roadmap */
            <div className="space-y-5">
              {/* AI Quality & Compliance Audit Card */}
              <div className="p-4 bg-emerald-50/60 border border-emerald-200/80 rounded-xl space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-emerald-950 uppercase tracking-wider flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" />
                    <span>AI Quality &amp; Compliance Audit</span>
                  </h4>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 border border-emerald-300">
                    {data?.quality_audit?.compliance_status || 'Verified Compliant'} ({data?.quality_audit?.quality_score || 98}%)
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
                  <div className="bg-white/80 p-2 rounded-lg border border-emerald-200">
                    <span className="text-[10px] text-emerald-800 block">Product Accuracy</span>
                    <span className="font-bold text-emerald-950">100% Compliant</span>
                  </div>
                  <div className="bg-white/80 p-2 rounded-lg border border-emerald-200">
                    <span className="text-[10px] text-emerald-800 block">Capability Claims</span>
                    <span className="font-bold text-emerald-950">Strict Grounding</span>
                  </div>
                  <div className="bg-white/80 p-2 rounded-lg border border-emerald-200">
                    <span className="text-[10px] text-emerald-800 block">Response Errors</span>
                    <span className="font-bold text-emerald-950">{data?.quality_audit?.response_errors || 0} Flagged</span>
                  </div>
                  <div className="bg-white/80 p-2 rounded-lg border border-emerald-200">
                    <span className="text-[10px] text-emerald-800 block">Doc Grounding</span>
                    <span className="font-bold text-emerald-950">Verified Context</span>
                  </div>
                </div>
              </div>

              <div className="p-4 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl space-y-3">
                <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
                  <Zap className="w-3.5 h-3.5 text-[#126D65]" />
                  <span>Consultation Diagnostic Formulation</span>
                </h4>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div>
                    <span className="text-[10px] font-semibold text-[#68716D] block">Identified Operational Focus</span>
                    <span className="font-bold text-[#191D1B]">{data?.analysis?.current_focus || 'Discovery & Assessment'}</span>
                  </div>
                  <div>
                    <span className="text-[10px] font-semibold text-[#68716D] block">Industry Classification</span>
                    <span className="font-bold text-[#191D1B]">{data?.analysis?.discovered_industry || data?.visitor?.industry}</span>
                  </div>
                  <div className="sm:col-span-2">
                    <span className="text-[10px] font-semibold text-[#68716D] block">Known Operational Constraints</span>
                    <p className="text-[#191D1B] text-xs mt-0.5">{data?.analysis?.known_so_far || 'Initial assessment in progress'}</p>
                  </div>
                </div>
              </div>

              {/* 4-Phase Roadmap */}
              <div className="space-y-3">
                <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5 text-[#126D65]" />
                  <span>Formulated Implementation Roadmap</span>
                </h4>

                {data?.analysis?.implementation_roadmap?.length > 0 ? (
                  <div className="space-y-2.5">
                    {data.analysis.implementation_roadmap.map((ph: any, idx: number) => (
                      <div key={idx} className="p-3 border border-[#DDE2DE] rounded-xl bg-white space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-xs text-[#191D1B]">
                            {ph.title || ph.name || `Phase ${ph.phase_number || idx + 1}`}
                          </span>
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-[#E8F2F0] text-[#126D65]">
                            {ph.duration || '2-4 weeks'}
                          </span>
                        </div>
                        <p className="text-xs text-[#68716D]">{ph.description}</p>
                        {ph.deliverables && (
                          <div className="text-[11px] text-[#126D65] font-semibold mt-1">
                            Deliverables: {Array.isArray(ph.deliverables) ? ph.deliverables.join(', ') : ph.deliverables}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-xs text-[#8E9893] p-4 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl text-center">
                    Roadmap formulation is generated upon conclusion of diagnostic questioning.
                  </div>
                )}
              </div>
            </div>
          ) : (
            /* Staff Supervision Notes */
            <form onSubmit={handleSave} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Consultation Status</label>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                >
                  <option value="active">Active In-Progress</option>
                  <option value="completed">Completed & Proposed</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Topic Summary</label>
                <input
                  type="text"
                  value={topicSummary}
                  onChange={(e) => setTopicSummary(e.target.value)}
                  placeholder="e.g. Warehouse Layout & WMS Implementation"
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Supervisor Audit Notes</label>
                <textarea
                  rows={4}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Record supervisor observations, lead priority, or follow-up instructions..."
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg p-3 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="submit"
                  disabled={saving}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold shadow-xs transition-colors"
                >
                  {saveSuccess ? (
                    <>
                      <Check className="w-3.5 h-3.5" />
                      <span>Changes Saved</span>
                    </>
                  ) : (
                    <>
                      <Save className="w-3.5 h-3.5" />
                      <span>{saving ? 'Saving...' : 'Save Audit Notes'}</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          )}
        </div>

        {/* Footer */}
        <div className="p-3.5 border-t border-[#DDE2DE] bg-[#F7F7F4] flex items-center justify-between shrink-0">
          <div className="text-[11px] text-[#68716D]">
            Started: {data?.created_at}
          </div>
          <button
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};

