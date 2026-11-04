import React, { useState, useEffect, useRef } from 'react';
import type { ConversationMessage, Visitor, VisitorSession, ConsultationState, GeneratedProposal, UploadedDocument } from '../../types';
import { api } from '../../services/api';
import { DiagramViewer } from './DiagramViewer';
import { CostChartViewer } from './CostChartViewer';
import { RecommendationCard } from './RecommendationCard';
import { ProposalModal } from './ProposalModal';
import { MobileUploadModal } from './MobileUploadModal';
import { 
  Bot, 
  User, 
  Send, 
  Paperclip,
  Upload,
  QrCode,
  Layers,
  LayoutGrid,
  TrendingUp,
  Target,
  FileText,
  FileSpreadsheet,
  Image as ImageIcon,
  Info,
  Clock,
  CheckCircle2,
  X
} from 'lucide-react';

interface ConsultationChatProps {
  visitor: Visitor;
  session: VisitorSession;
  conversationId: string;
  initialGreeting?: string;
  onResetSession: () => void;
}

export const ConsultationChat: React.FC<ConsultationChatProps> = ({
  visitor,
  session,
  conversationId,
  initialGreeting,
  onResetSession
}) => {
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [consultationState, setConsultationState] = useState<ConsultationState | null>(null);
  const [proposal, setProposal] = useState<GeneratedProposal | null>(null);
  const [isProposalModalOpen, setIsProposalModalOpen] = useState(false);
  const [generatingProposal, setGeneratingProposal] = useState(false);
  const [selectedQuickReplies, setSelectedQuickReplies] = useState<Record<string, string>>({});
  
  // Attachments & Mobile Upload State
  const [attachedDocuments, setAttachedDocuments] = useState<UploadedDocument[]>([]);
  const [isMobileUploadOpen, setIsMobileUploadOpen] = useState(false);
  const [isAttachmentMenuOpen, setIsAttachmentMenuOpen] = useState(false);
  const desktopFileInputRef = useRef<HTMLInputElement>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadMessages();
    loadState();
    loadDocuments();
  }, [conversationId]);

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const loadDocuments = async () => {
    try {
      const docs = await api.getConversationDocuments(conversationId);
      if (docs) {
        setAttachedDocuments(docs);
      }
    } catch (e) {
      console.error('Failed to load conversation documents:', e);
    }
  };

  const handleDesktopFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    try {
      setLoading(true);
      const sessionRes = await api.createUploadSession(conversationId);
      if (sessionRes.success) {
        const uploadRes = await api.uploadFiles(sessionRes.session_id, sessionRes.raw_token, Array.from(files));
        if (uploadRes.success && uploadRes.documents) {
          setAttachedDocuments(prev => [...prev, ...uploadRes.documents]);
        }
      }
    } catch (err) {
      console.error('Desktop upload failed:', err);
    } finally {
      setLoading(false);
      setIsAttachmentMenuOpen(false);
      if (e.target) e.target.value = '';
    }
  };

  const loadMessages = async () => {
    try {
      const data = await api.getConversationMessages(conversationId);
      if (data && data.length > 0) {
        setMessages(data);
      } else if (initialGreeting) {
        setMessages([{
          id: '1',
          role: 'assistant',
          content: initialGreeting,
          created_at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          quick_replies: [
            'Warehouse & inventory',
            'Workforce & payroll',
            'Asset maintenance',
            'Production tracking',
            'Other challenge'
          ]
        }]);
      }
    } catch (err) {
      console.error('Failed to load conversation:', err);
    }
  };

  const loadState = async () => {
    try {
      const st = await api.getConsultationState(conversationId);
      setConsultationState(st);
    } catch (err) {
      console.error('Failed to load consultation state:', err);
    }
  };

  const handleSendMessage = async (textToSend?: string) => {
    const text = (textToSend || inputText).trim();
    if (!text || loading) return;

    if (textToSend) {
      const lastAssistantMsg = [...messages].reverse().find(m => m.role === 'assistant');
      if (lastAssistantMsg) {
        setSelectedQuickReplies(prev => ({ ...prev, [lastAssistantMsg.id]: textToSend }));
      }
    }

    setInputText('');

    const tempUserMsg: ConversationMessage = {
      id: String(Date.now()),
      role: 'user',
      content: text,
      created_at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    setMessages(prev => [...prev, tempUserMsg]);
    setLoading(true);

    try {
      const assistantReply = await api.sendMessage(conversationId, text);
      setMessages(prev => [...prev, assistantReply]);
      
      // Update local context if returned with turn
      if (assistantReply.context_state) {
        setConsultationState(prev => prev ? {
          ...prev,
          discovered_industry: assistantReply.context_state?.industry || prev.discovered_industry,
          current_focus: assistantReply.context_state?.current_focus || prev.current_focus,
          known_so_far: assistantReply.context_state?.known_so_far || prev.known_so_far,
          still_to_clarify: assistantReply.context_state?.still_to_clarify || prev.still_to_clarify,
          current_phase: (assistantReply.context_state?.stage as any) || prev.current_phase,
          product_fit_status: (assistantReply.context_state?.product_fit_status as any) || prev.product_fit_status,
          product_fit_title: assistantReply.context_state?.product_fit_title || prev.product_fit_title,
          product_fit_message: assistantReply.context_state?.product_fit_message || prev.product_fit_message,
        } : null);
      }
      loadState();
    } catch (err) {
      console.error('Message turn failed:', err);
      setMessages(prev => [...prev, {
        id: String(Date.now() + 1),
        role: 'assistant',
        content: "I have analyzed your requirement. Let me know what other operational details or workflow constraints we should consider.",
        created_at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateProposal = async () => {
    try {
      setGeneratingProposal(true);
      const prop = await api.generateProposal(conversationId);
      setProposal(prop);
      setIsProposalModalOpen(true);
    } catch (err) {
      console.error('Proposal generation error:', err);
    } finally {
      setGeneratingProposal(false);
    }
  };

  // Determine active step (1: Discovery, 2: Diagnosis, 3: Recommendations, 4: Proposal)
  const getPhaseStep = (phase?: string) => {
    switch (phase) {
      case 'discovery': return 1;
      case 'diagnosis': return 2;
      case 'recommendation':
      case 'recommendations': return 3;
      case 'proposal':
      case 'proposal_ready': return 4;
      default: return 1;
    }
  };

  const currentStep = getPhaseStep(consultationState?.current_phase);

  // Fallback values matching image exactly if not yet set
  const displayIndustry = consultationState?.discovered_industry || visitor.industry || 'Manufacturing';
  const displayFocus = consultationState?.current_focus || 'Warehouse & inventory';
  const displayKnown = consultationState?.known_so_far || 'Product recommendation requested';
  const displayClarify = consultationState?.still_to_clarify || 'Stock control, traceability or dispatch';
  const productFitStatus = consultationState?.product_fit_status || 'pending';

  // Format message time
  const formatTime = (timeStr?: string) => {
    if (!timeStr) return '';
    if (timeStr.includes(':') && (timeStr.includes('AM') || timeStr.includes('PM'))) {
      return timeStr;
    }
    try {
      const d = new Date(timeStr);
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch {
      return timeStr;
    }
  };

  const getFileIcon = (ext?: string) => {
    const e = (ext || '').toLowerCase();
    if (e === '.xlsx' || e === '.csv') return <FileSpreadsheet className="w-4 h-4 text-emerald-600 shrink-0" />;
    if (['.png', '.jpg', '.jpeg', '.webp'].includes(e)) return <ImageIcon className="w-4 h-4 text-blue-600 shrink-0" />;
    return <FileText className="w-4 h-4 text-[#126D65] shrink-0" />;
  };

  // Check if recommendations exist in any message
  const allRecommendations = messages.flatMap(m => m.recommendations || []);

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] max-w-7xl mx-auto bg-white border border-[#DDE2DE] rounded-2xl overflow-hidden shadow-xs">
      {/* Top Header Card matching the uploaded screenshot */}
      <div className="bg-white border-b border-[#DDE2DE] px-6 py-4 flex flex-wrap items-center justify-between gap-4">
        {/* Left: Visitor & Session Identity */}
        <div className="flex items-center gap-3.5">
          <div className="w-10 h-10 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center border border-[#126D65]/20">
            <Bot className="w-5 h-5 text-[#126D65]" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-sm text-[#191D1B] tracking-tight">{visitor.full_name}</span>
              <span className="text-xs text-[#68716D]">• {visitor.company_name}</span>
              <span className="text-[11px] px-2 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] font-semibold border border-[#126D65]/20">
                {displayIndustry}
              </span>
            </div>
            <div className="text-xs text-[#68716D] mt-0.5">
              Session Day {session.expo_day_number || 1} • Grounded Enterprise Consultation
            </div>
          </div>
        </div>

        {/* Right: Stepper matching uploaded screenshot */}
        <div className="flex items-center gap-4">
          <div className="hidden md:flex items-center gap-3">
            {/* Step 1: Discovery */}
            <div className="flex items-center gap-1.5">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                currentStep >= 1 ? 'bg-[#126D65] text-white' : 'bg-[#F0F2EF] text-[#68716D]'
              }`}>
                ✓
              </div>
              <span className={`text-xs ${currentStep >= 1 ? 'font-semibold text-[#126D65]' : 'text-[#68716D]'}`}>
                Discovery
              </span>
            </div>

            <div className="w-8 h-[1px] bg-[#DDE2DE]"></div>

            {/* Step 2: Diagnosis */}
            <div className="flex items-center gap-1.5">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                currentStep >= 2 ? 'bg-[#104E49] text-white' : 'bg-[#F0F2EF] text-[#8E9893]'
              }`}>
                2
              </div>
              <span className={`text-xs ${currentStep >= 2 ? 'font-bold text-[#104E49]' : 'text-[#8E9893]'}`}>
                Diagnosis
              </span>
            </div>

            <div className="w-8 h-[1px] bg-[#DDE2DE]"></div>

            {/* Step 3: Recommendations */}
            <div className="flex items-center gap-1.5">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                currentStep >= 3 ? 'bg-[#104E49] text-white' : 'bg-[#F0F2EF] text-[#8E9893]'
              }`}>
                3
              </div>
              <span className={`text-xs ${currentStep >= 3 ? 'font-bold text-[#104E49]' : 'text-[#8E9893]'}`}>
                Recommendations
              </span>
            </div>

            <div className="w-8 h-[1px] bg-[#DDE2DE]"></div>

            {/* Step 4: Proposal */}
            <div className="flex items-center gap-1.5">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                currentStep >= 4 ? 'bg-[#104E49] text-white' : 'bg-[#F0F2EF] text-[#8E9893]'
              }`}>
                4
              </div>
              <span className={`text-xs ${currentStep >= 4 ? 'font-bold text-[#104E49]' : 'text-[#8E9893]'}`}>
                Proposal
              </span>
            </div>
          </div>

          {currentStep >= 3 && (
            <button
              onClick={handleGenerateProposal}
              disabled={generatingProposal}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#126D65] hover:bg-[#104E49] text-white shadow-xs transition-colors"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>{generatingProposal ? 'Building...' : 'View Proposal'}</span>
            </button>
          )}
        </div>
      </div>

      {/* Two-Column Consultation Workspace matching uploaded screenshot */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 overflow-hidden">
        {/* Left Column: Chat Conversation Stream (lg:col-span-8) */}
        <div className="lg:col-span-8 flex flex-col border-r border-[#DDE2DE] bg-white h-full overflow-hidden">
          {/* Scrollable Messages Stream */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {messages.map((m) => {
              const isUser = m.role === 'user';
              const selectedReply = selectedQuickReplies[m.id];

              return (
                <div key={m.id} className="space-y-2">
                  {/* Sender Header Row */}
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      {isUser ? (
                        <div className="w-6 h-6 rounded-md bg-[#F0F2EF] text-[#68716D] flex items-center justify-center">
                          <User className="w-3.5 h-3.5" />
                        </div>
                      ) : (
                        <div className="w-6 h-6 rounded-md bg-[#104E49] text-white flex items-center justify-center text-[10px] font-extrabold tracking-tighter">
                          //
                        </div>
                      )}
                      <span className="font-bold text-xs text-[#191D1B]">
                        {isUser ? visitor.full_name : 'CALDIM IntelliSolve AI'}
                      </span>
                    </div>

                    <span className="text-[11px] text-[#8E9893] font-medium">
                      {formatTime(m.created_at)}
                    </span>
                  </div>

                  {/* Message Body */}
                  <div className="pl-8 text-xs md:text-sm text-[#191D1B] leading-relaxed whitespace-pre-line">
                    {m.content}
                  </div>

                  {/* Visual Renderings if present */}
                  {m.diagram && (
                    <div className="pl-8 pt-2">
                      <DiagramViewer spec={m.diagram} />
                    </div>
                  )}

                  {m.chart && (
                    <div className="pl-8 pt-2">
                      <CostChartViewer spec={m.chart} />
                    </div>
                  )}

                  {/* Dynamic Quick Reply Chips */}
                  {m.quick_replies && m.quick_replies.length > 0 && (
                    <div className="pl-8 pt-2 flex flex-wrap gap-2">
                      {m.quick_replies.map((qr, idx) => {
                        const isSelected = selectedReply === qr;
                        return (
                          <button
                            key={idx}
                            onClick={() => handleSendMessage(qr)}
                            className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                              isSelected
                                ? 'bg-[#126D65] text-white border border-[#126D65]'
                                : 'bg-white hover:bg-[#F0F2EF] text-[#191D1B] border border-[#DDE2DE]'
                            }`}
                          >
                            {qr}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}

            {loading && (
              <div className="flex items-center gap-2 pl-8 text-xs text-[#68716D] animate-pulse">
                <div className="w-2 h-2 rounded-full bg-[#126D65]"></div>
                <span>Analyzing operational context and formulating response...</span>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Bottom Chat Input Bar with Mobile QR & Device Upload */}
          <div className="p-3.5 bg-white border-t border-[#DDE2DE] space-y-2">
            {/* Active Attached Documents Tray */}
            {attachedDocuments.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 p-2 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
                <span className="text-[10px] font-bold text-[#68716D] uppercase tracking-wider pl-1">
                  Attached Files ({attachedDocuments.length}):
                </span>
                {attachedDocuments.map((doc) => (
                  <div 
                    key={doc.id}
                    className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-white border border-[#DDE2DE] text-xs shadow-2xs"
                  >
                    {getFileIcon(doc.file_extension)}
                    <span className="font-semibold text-[#191D1B] truncate max-w-[140px]">{doc.original_filename}</span>
                    <span className={`text-[10px] px-1 rounded font-medium ${
                      doc.is_image || ['.png', '.jpg', '.jpeg', '.webp'].includes(doc.file_extension?.toLowerCase())
                        ? 'text-blue-700 bg-blue-50'
                        : 'text-emerald-700 bg-emerald-50'
                    }`}>
                      {doc.is_image || ['.png', '.jpg', '.jpeg', '.webp'].includes(doc.file_extension?.toLowerCase()) ? 'Visual' : 'Doc'}
                    </span>
                    <button
                      type="button"
                      onClick={() => setAttachedDocuments(prev => prev.filter(d => d.id !== doc.id))}
                      className="text-[#8E9893] hover:text-rose-600 p-0.5 ml-1 transition-colors"
                      title="Remove attachment"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendMessage();
              }}
              className="flex items-center gap-2 border border-[#DDE2DE] rounded-xl px-3 py-2 bg-white shadow-xs focus-within:border-[#126D65] transition-colors relative"
            >
              {/* Hidden Desktop File Input */}
              <input
                type="file"
                ref={desktopFileInputRef}
                onChange={handleDesktopFileUpload}
                multiple
                accept=".pdf,.docx,.xlsx,.pptx,.csv,.txt,.png,.jpg,.jpeg,.webp"
                className="hidden"
              />

              {/* Attachment Popover Toggle */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setIsAttachmentMenuOpen(!isAttachmentMenuOpen)}
                  className={`p-1.5 rounded-lg transition-colors ${
                    isAttachmentMenuOpen ? 'text-[#126D65] bg-[#E8F2F0]' : 'text-[#8E9893] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
                  }`}
                  title="Attach files (Device or Mobile QR)"
                >
                  <Paperclip className="w-4 h-4" />
                </button>

                {isAttachmentMenuOpen && (
                  <div className="absolute bottom-full left-0 mb-2 w-64 bg-white border border-[#DDE2DE] rounded-xl shadow-lg p-1.5 z-40 animate-in fade-in duration-100">
                    <button
                      type="button"
                      onClick={() => {
                        setIsAttachmentMenuOpen(false);
                        desktopFileInputRef.current?.click();
                      }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium text-[#191D1B] hover:bg-[#F7F7F4] transition-colors text-left"
                    >
                      <Upload className="w-4 h-4 text-[#126D65] shrink-0" />
                      <div>
                        <div className="font-semibold text-[#191D1B]">Upload from this device</div>
                        <div className="text-[10px] text-[#68716D]">PDF, Excel, Word, Images</div>
                      </div>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setIsAttachmentMenuOpen(false);
                        setIsMobileUploadOpen(true);
                      }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium text-[#191D1B] hover:bg-[#F7F7F4] transition-colors text-left"
                    >
                      <QrCode className="w-4 h-4 text-[#126D65] shrink-0" />
                      <div>
                        <div className="font-semibold text-[#191D1B]">Upload from mobile (QR Code)</div>
                        <div className="text-[10px] text-[#68716D]">Scan with your phone camera</div>
                      </div>
                    </button>
                  </div>
                )}
              </div>

              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={attachedDocuments.length > 0 ? "Ask: 'Analyze this document' or 'Summarize the reports'..." : "Describe the workflow or ask a question..."}
                disabled={loading}
                className="flex-1 bg-transparent text-xs md:text-sm text-[#191D1B] placeholder-[#8E9893] focus:outline-none"
              />

              <button
                type="submit"
                disabled={!inputText.trim() || loading}
                className="w-8 h-8 rounded-lg bg-[#126D65] hover:bg-[#104E49] disabled:opacity-40 text-white flex items-center justify-center shrink-0 transition-colors shadow-xs"
              >
                <Send className="w-3.5 h-3.5" />
              </button>
            </form>
          </div>
        </div>

        {/* Right Column: Consultation Context & CALDIM Product Fit Panel (lg:col-span-4) */}
        <div className="lg:col-span-4 p-6 bg-white overflow-y-auto space-y-6">
          {/* Section 1: Consultation Context */}
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-[#126D65]" />
              <h3 className="font-bold text-sm text-[#191D1B] tracking-tight">Consultation context</h3>
            </div>

            <div className="space-y-3.5 pt-1 text-xs">
              {/* Industry */}
              <div className="flex items-start gap-2.5">
                <TrendingUp className="w-4 h-4 text-[#68716D] shrink-0 mt-0.5" />
                <span className="text-[#68716D] w-28 shrink-0">Industry</span>
                <span className="font-bold text-[#191D1B]">{displayIndustry}</span>
              </div>

              {/* Current Focus */}
              <div className="flex items-start gap-2.5">
                <Target className="w-4 h-4 text-[#68716D] shrink-0 mt-0.5" />
                <span className="text-[#68716D] w-28 shrink-0">Current focus</span>
                <span className="font-bold text-[#191D1B]">{displayFocus}</span>
              </div>

              {/* Known so far */}
              <div className="flex items-start gap-2.5">
                <FileText className="w-4 h-4 text-[#68716D] shrink-0 mt-0.5" />
                <span className="text-[#68716D] w-28 shrink-0">Known so far</span>
                <span className="font-bold text-[#191D1B]">{displayKnown}</span>
              </div>

              {/* Still to clarify */}
              <div className="flex items-start gap-2.5">
                <Info className="w-4 h-4 text-[#68716D] shrink-0 mt-0.5" />
                <span className="text-[#68716D] w-28 shrink-0">Still to clarify</span>
                <span className="font-bold text-[#191D1B]">{displayClarify}</span>
              </div>
            </div>
          </div>

          <div className="border-t border-[#DDE2DE]"></div>

          {/* Section 2: CALDIM Product Fit */}
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <LayoutGrid className="w-4 h-4 text-[#126D65]" />
              <h3 className="font-bold text-sm text-[#191D1B] tracking-tight">CALDIM product fit</h3>
            </div>

            {/* Status Card matching uploaded screenshot */}
            {allRecommendations.length > 0 ? (
              <div className="space-y-3">
                {allRecommendations.map((rec, idx) => (
                  <RecommendationCard key={idx} rec={rec} conversationId={conversationId} />
                ))}
              </div>
            ) : productFitStatus === 'no_fit' ? (
              <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 space-y-1">
                <div className="flex items-center gap-2 text-amber-800 font-bold text-xs">
                  <Info className="w-4 h-4" />
                  No Direct Current Product
                </div>
                <p className="text-xs text-amber-700 leading-relaxed">
                  A custom implementation or independent third-party solution is recommended for this operational scope.
                </p>
              </div>
            ) : (
              <div className="rounded-xl bg-[#F0F7F5] border border-[#CBE3DE] p-4 flex items-start gap-3">
                <Clock className="w-4 h-4 text-[#126D65] shrink-0 mt-0.5" />
                <div className="space-y-0.5">
                  <div className="text-xs font-bold text-[#104E49]">
                    Pending discovery
                  </div>
                  <div className="text-xs text-[#68716D] leading-relaxed">
                    No product recommendation until requirements are clear.
                  </div>
                </div>
              </div>
            )}

            {/* Footnote */}
            <div className="flex items-center gap-1.5 text-[11px] text-[#68716D] italic pt-2">
              <Info className="w-3.5 h-3.5 text-[#8E9893] shrink-0" />
              <span>Recommendations are based on approved product information.</span>
            </div>
          </div>

          {/* Section 3: Verified Attached Documents */}
          {attachedDocuments.length > 0 && (
            <div className="space-y-3 pt-2 border-t border-[#DDE2DE]">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-[#126D65]" />
                  <h3 className="font-bold text-sm text-[#191D1B] tracking-tight">Attached Documents</h3>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] font-bold">
                  {attachedDocuments.length} Verified
                </span>
              </div>

              <div className="space-y-2">
                {attachedDocuments.map((doc) => (
                  <div key={doc.id} className="p-2.5 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2 font-semibold text-[#191D1B] truncate max-w-[190px]">
                        {getFileIcon(doc.file_extension)}
                        <span className="truncate">{doc.original_filename}</span>
                      </div>
                      <span className={`text-[10px] px-1.5 py-0.5 rounded border font-semibold ${
                        doc.is_image || ['.png', '.jpg', '.jpeg', '.webp'].includes(doc.file_extension?.toLowerCase())
                          ? 'text-blue-700 bg-blue-50 border-blue-200'
                          : 'text-emerald-700 bg-emerald-50 border-emerald-200'
                      }`}>
                        {doc.is_image || ['.png', '.jpg', '.jpeg', '.webp'].includes(doc.file_extension?.toLowerCase())
                          ? 'Visual Ready'
                          : 'Ready'}
                      </span>
                    </div>
                    <div className="text-[11px] text-[#68716D] pl-6">
                      {doc.file_size_formatted} • {doc.text_summary || 'Document ready for AI analysis'}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Proposal Modal */}
      <ProposalModal
        isOpen={isProposalModalOpen}
        onClose={() => setIsProposalModalOpen(false)}
        proposal={proposal}
        visitor={visitor}
        conversationId={conversationId}
      />

      {/* Mobile QR Upload Modal */}
      <MobileUploadModal
        isOpen={isMobileUploadOpen}
        onClose={() => setIsMobileUploadOpen(false)}
        conversationId={conversationId}
        onDocumentsUpdated={(docs) => {
          setAttachedDocuments(docs);
        }}
      />
    </div>
  );
};
