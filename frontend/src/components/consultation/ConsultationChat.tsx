import React, { useState, useEffect, useRef } from 'react';
import type { 
  ConversationMessage, 
  Visitor, 
  VisitorSession, 
  ConsultationState, 
  GeneratedProposal, 
  UploadedDocument,
  RoadmapPhase,
  QueuedMessageItem
} from '../../types';
import { api, formatLocalTimestamp } from '../../services/api';
import { ChatHistorySidebar } from './ChatHistorySidebar';
import { VisualInspectionCard } from './VisualInspectionCard';
import { VisualRepresentationCard } from './VisualRepresentationCard';
import { EditContextModal } from './EditContextModal';
import { ImplementationPlanModal } from './ImplementationPlanModal';
import { ArchitectureModal } from './ArchitectureModal';
import { FilePreviewModal } from './FilePreviewModal';
import { CostChartViewer } from './CostChartViewer';
import { ProposalModal } from './ProposalModal';
import { MobileUploadModal } from './MobileUploadModal';
import { 
  Bot, 
  User, 
  Send, 
  Paperclip,
  Upload,
  QrCode,
  Target,
  Edit2,
  Calendar,
  FileText,
  FileSpreadsheet,
  Image as ImageIcon,
  Sparkles,
  Download,
  Eye,
  Trash2,
  Mic,
  ArrowRight,
  CheckCircle2,
  Box,
  Layers,
  Settings,
  Rocket,
  Clock,
  RotateCw,
  AlertCircle
} from 'lucide-react';

interface ConsultationChatProps {
  visitor: Visitor;
  session: VisitorSession;
  conversationId: string;
  initialGreeting?: string;
  onResetSession: () => void;
  onSelectTab?: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
  onConversationChange?: (newConversationId: string) => void;
}

export const ConsultationChat: React.FC<ConsultationChatProps> = ({
  visitor,
  session,
  conversationId: initialConversationId,
  initialGreeting,
  onResetSession,
  onSelectTab,
  onConversationChange
}) => {
  const [activeConversationId, setActiveConversationId] = useState(initialConversationId);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [consultationState, setConsultationState] = useState<ConsultationState | null>(null);
  
  // Attachments State
  const [attachedDocuments, setAttachedDocuments] = useState<UploadedDocument[]>([]);
  const [isAttachmentMenuOpen, setIsAttachmentMenuOpen] = useState(false);
  const [isMobileUploadOpen, setIsMobileUploadOpen] = useState(false);
  const desktopFileInputRef = useRef<HTMLInputElement>(null);

  // Modals
  const [isEditContextOpen, setIsEditContextOpen] = useState(false);
  const [isPlanModalOpen, setIsPlanModalOpen] = useState(false);
  const [isArchitectureOpen, setIsArchitectureOpen] = useState(false);
  const [isBenefitsModalOpen, setIsBenefitsModalOpen] = useState(false);
  const [previewDocument, setPreviewDocument] = useState<UploadedDocument | null>(null);
  const [isProposalModalOpen, setIsProposalModalOpen] = useState(false);
  const [proposal, setProposal] = useState<GeneratedProposal | null>(null);
  const [generatingProposal, setGeneratingProposal] = useState(false);

  // Speech recording simulation state
  const [isListening, setIsListening] = useState(false);

  // FIFO Queue state
  const [queueItems, setQueueItems] = useState<QueuedMessageItem[]>([]);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const queuePollingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const currentConvIdRef = useRef(activeConversationId);

  useEffect(() => {
    setActiveConversationId(initialConversationId);
  }, [initialConversationId]);

  useEffect(() => {
    currentConvIdRef.current = activeConversationId;
    loadConversationData(activeConversationId);
  }, [activeConversationId]);

  const pollQueueStatus = async (convId: string) => {
    if (convId !== currentConvIdRef.current) return;
    try {
      const qStatus = await api.getConversationQueue(convId);
      if (convId !== currentConvIdRef.current) return;
      if (qStatus && qStatus.items) {
        setQueueItems(qStatus.items);

        const hasActive = qStatus.items.some(it => it.status === 'queued' || it.status === 'processing');
        if (hasActive) {
          // Sync messages periodically while queue is working
          const updatedMsgs = await api.getConversationMessages(convId).catch(() => []);
          if (convId === currentConvIdRef.current && updatedMsgs && updatedMsgs.length > 0) {
            setMessages(updatedMsgs);
          }

          if (!queuePollingRef.current) {
            queuePollingRef.current = setInterval(() => {
              pollQueueStatus(convId);
            }, 1000);
          }
        } else {
          // Finished processing all items!
          if (queuePollingRef.current) {
            clearInterval(queuePollingRef.current);
            queuePollingRef.current = null;
          }
          const [updatedMsgs, updatedSt] = await Promise.all([
            api.getConversationMessages(convId).catch(() => []),
            api.getConsultationState(convId).catch(() => null)
          ]);
          if (convId === currentConvIdRef.current) {
            if (updatedMsgs && updatedMsgs.length > 0) {
              setMessages(updatedMsgs);
            }
            if (updatedSt) {
              setConsultationState(updatedSt);
            }
          }
        }
      }
    } catch (err) {
      console.error('Queue poll error:', err);
    }
  };

  const handleRetryQueuedMessage = async (queuedId: string) => {
    try {
      setRetryingId(queuedId);
      const res = await api.retryQueuedMessage(activeConversationId, queuedId);
      if (res.success) {
        pollQueueStatus(activeConversationId);
      }
    } catch (err) {
      console.error('Retry failed:', err);
    } finally {
      setRetryingId(null);
    }
  };

  const loadConversationData = async (convId: string) => {
    try {
      setLoading(true);
      const [msgs, st, docs] = await Promise.all([
        api.getConversationMessages(convId).catch(() => []),
        api.getConsultationState(convId).catch(() => null),
        api.getConversationDocuments(convId).catch(() => [])
      ]);

      // Guard against race conditions if conversation was changed while requests were in flight
      if (convId !== currentConvIdRef.current) return;

      setMessages(msgs || []);
      setConsultationState(st || null);
      setAttachedDocuments(docs || []);

      // Poll queue status on load to restore any in-flight turns
      pollQueueStatus(convId);
    } catch (e) {
      console.error('Failed to load conversation:', e);
    } finally {
      if (convId === currentConvIdRef.current) {
        setLoading(false);
      }
    }
  };

  const handleSelectConversation = (newId: string) => {
    if (newId === activeConversationId) return;
    // Clear previous conversation data immediately to prevent data leakage
    setMessages([]);
    setConsultationState(null);
    setAttachedDocuments([]);
    setQueueItems([]);
    setInputText('');
    currentConvIdRef.current = newId;
    setActiveConversationId(newId);
    if (onConversationChange) onConversationChange(newId);
  };

  const handleNewChat = async () => {
    try {
      setLoading(true);
      // Clear active workspace immediately
      setMessages([]);
      setConsultationState(null);
      setAttachedDocuments([]);
      setQueueItems([]);
      setInputText('');

      const res = await api.createConversation(session.id, 'New Consultation');
      if (res && res.conversation_id) {
        currentConvIdRef.current = res.conversation_id;
        setActiveConversationId(res.conversation_id);
        if (onConversationChange) onConversationChange(res.conversation_id);
        await loadConversationData(res.conversation_id);
      }
    } catch (err) {
      console.error('Failed to create new conversation:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleSendMessage = async (textToSend?: string) => {
    const text = (textToSend || inputText).trim();
    if (!text) return;

    // Immediately clear input so the composer remains active for rapid successive inputs
    setInputText('');

    // Compute monotonic sequence number
    const currentMaxSeq = Math.max(
      ...messages.map(m => m.sequence_number || 0),
      ...queueItems.map(q => q.sequence_number || 0),
      0
    );
    const nextSeq = currentMaxSeq + 1;
    const tempId = `temp-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;

    // Queue status
    const hasActiveQueue = queueItems.some(it => it.status === 'queued' || it.status === 'processing');
    const initialStatus = hasActiveQueue ? 'queued' : 'processing';

    const tempUserMsg: ConversationMessage = {
      id: tempId,
      role: 'user',
      content: text,
      sequence_number: nextSeq,
      queue_status: initialStatus,
      created_at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    setMessages(prev => [...prev, tempUserMsg]);

    try {
      const res = await api.sendMessage(activeConversationId, text, [], undefined, 6.0);

      if (res.status === 201 && res.data?.id) {
        // Immediate synchronous AI response
        const assistantReply: ConversationMessage = res.data;
        setMessages(prev => {
          const updated = prev.map(m => m.id === tempId ? { ...m, queue_status: 'completed' as const } : m);
          return [...updated, assistantReply];
        });

        const updatedState = await api.getConsultationState(activeConversationId).catch(() => null);
        if (updatedState) setConsultationState(updatedState);

        pollQueueStatus(activeConversationId);
      } else if (res.status === 202) {
        // Queued turn in FIFO queue!
        const queuedInfo = res.data;
        setMessages(prev => prev.map(m => {
          if (m.id === tempId) {
            return {
              ...m,
              id: queuedInfo.user_message?.id || m.id,
              sequence_number: queuedInfo.sequence_number || m.sequence_number,
              queue_status: queuedInfo.status || 'queued',
              queued_id: queuedInfo.queued_id
            };
          }
          return m;
        }));

        pollQueueStatus(activeConversationId);
      } else {
        // Status neither 201 nor 202 (e.g. rate limit or error)
        setMessages(prev => prev.map(m => m.id === tempId ? { ...m, queue_status: 'failed' as const } : m));
      }
    } catch (err) {
      console.error('Message failed:', err);
      setMessages(prev => prev.map(m => m.id === tempId ? { ...m, queue_status: 'failed' as const } : m));
    }
  };

  const handleDesktopFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    try {
      setLoading(true);
      const sessionRes = await api.createUploadSession(activeConversationId);
      if (sessionRes.success) {
        const uploadRes = await api.uploadFiles(sessionRes.session_id, sessionRes.raw_token, Array.from(files));
        if (uploadRes.success && uploadRes.documents) {
          setAttachedDocuments(prev => [...prev, ...uploadRes.documents]);
          // Notify AI with the uploaded file
          for (const doc of uploadRes.documents) {
            await handleSendMessage(`I've uploaded ${doc.original_filename} for consultation analysis.`);
          }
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

  const handleDeleteDocument = async (docId: string, docName: string) => {
    if (!window.confirm(`Delete attached file "${docName}"?`)) return;
    try {
      await api.deleteDocumentDirect(docId);
      setAttachedDocuments(prev => prev.filter(d => d.id !== docId));
    } catch (err) {
      console.error('Failed to delete document:', err);
    }
  };

  const handleVoiceToggle = () => {
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
      alert('Speech recognition is not supported in this browser. Please type your message.');
      return;
    }
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.interimResults = false;

    if (!isListening) {
      setIsListening(true);
      recognition.start();
      recognition.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript;
        setInputText(prev => prev ? `${prev} ${transcript}` : transcript);
        setIsListening(false);
      };
      recognition.onerror = () => setIsListening(false);
      recognition.onend = () => setIsListening(false);
    } else {
      setIsListening(false);
      recognition.stop();
    }
  };

  const handleGenerateProposal = async () => {
    try {
      setGeneratingProposal(true);
      const p = await api.generateProposal(activeConversationId);
      setProposal(p);
      setIsProposalModalOpen(true);
    } catch (err) {
      console.error('Proposal generation failed:', err);
    } finally {
      setGeneratingProposal(false);
    }
  };

  // Stepper calculations (1 Discovery, 2 Analysis, 3 Solution, 4 Roadmap)
  const getPhaseStep = (phase?: string) => {
    switch (phase) {
      case 'discovery': return 1;
      case 'diagnosis': return 2;
      case 'recommendation':
      case 'recommendations': return 3;
      case 'proposal':
      case 'proposal_ready': return 4;
      default: return 2; // Default to step 2 as in reference screenshot
    }
  };

  const currentStep = getPhaseStep(consultationState?.current_phase);

  // Dynamic field display values
  const displayIndustry = consultationState?.discovered_industry || visitor.industry || 'Not specified';
  const displayFocus = consultationState?.current_focus || 'Discovery & Assessment';
  const displayKnown = consultationState?.known_so_far || 'Initial operational requirements gathering';
  const displayStatus = consultationState?.status_label || (consultationState?.current_phase ? consultationState.current_phase.toUpperCase() : 'Discovery');

  return (
    <div className="flex h-[calc(100vh-120px)] w-full bg-white border border-[#DDE2DE] rounded-2xl overflow-hidden shadow-xs">
      {/* ========================================================= */}
      {/* 1. LEFT REGION: Chat History Sidebar & Global Icon Rail  */}
      {/* ========================================================= */}
      <ChatHistorySidebar
        currentConversationId={activeConversationId}
        onSelectConversation={handleSelectConversation}
        onNewChat={handleNewChat}
        onSelectTab={onSelectTab}
      />

      {/* ========================================================= */}
      {/* 2. CENTER REGION: Active AI Consultation Workspace        */}
      {/* ========================================================= */}
      <div className="flex-1 flex flex-col min-w-0 bg-white border-r border-[#DDE2DE] h-full overflow-hidden">
        {/* Header Card matching reference image */}
        <div className="bg-white border-b border-[#DDE2DE] px-6 py-3.5 flex flex-wrap items-center justify-between gap-4 shrink-0">
          {/* Visitor & Session Identity */}
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center border border-[#126D65]/20">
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
                Session Day {session.expo_day_number || 1} • Enterprise Consultation
              </div>
            </div>
          </div>

          {/* Stepper matching reference screenshot (1 Discovery, 2 Analysis, 3 Solution, 4 Roadmap) */}
          <div className="flex items-center gap-2 md:gap-3">
            {/* Step 1: Discovery */}
            <div className="flex items-center gap-1.5">
              <div className="w-5 h-5 rounded-full bg-[#126D65] text-white flex items-center justify-center text-[10px] font-bold">
                ✓
              </div>
              <span className="text-xs font-semibold text-[#126D65]">Discovery</span>
            </div>

            <div className="w-6 h-[1px] bg-[#DDE2DE]"></div>

            {/* Step 2: Analysis */}
            <div className="flex items-center gap-1.5">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold ${
                currentStep >= 2 ? 'bg-[#104E49] text-white' : 'bg-[#F0F2EF] text-[#68716D]'
              }`}>
                2
              </div>
              <span className={`text-xs ${currentStep >= 2 ? 'font-bold text-[#104E49]' : 'text-[#68716D]'}`}>
                Analysis
              </span>
            </div>

            <div className="w-6 h-[1px] bg-[#DDE2DE]"></div>

            {/* Step 3: Solution */}
            <div className="flex items-center gap-1.5">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold ${
                currentStep >= 3 ? 'bg-[#104E49] text-white' : 'bg-[#F0F2EF] text-[#8E9893]'
              }`}>
                3
              </div>
              <span className={`text-xs ${currentStep >= 3 ? 'font-bold text-[#104E49]' : 'text-[#8E9893]'}`}>
                Solution
              </span>
            </div>

            <div className="w-6 h-[1px] bg-[#DDE2DE]"></div>

            {/* Step 4: Roadmap */}
            <div className="flex items-center gap-1.5">
              <div className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold ${
                currentStep >= 4 ? 'bg-[#104E49] text-white' : 'bg-[#F0F2EF] text-[#8E9893]'
              }`}>
                4
              </div>
              <span className={`text-xs ${currentStep >= 4 ? 'font-bold text-[#104E49]' : 'text-[#8E9893]'}`}>
                Roadmap
              </span>
            </div>
          </div>
        </div>

        {/* Message Stream */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.map((m) => {
            const isUser = m.role === 'user';

            return (
              <div key={m.id} className="space-y-2">
                {/* Speech Bubble Container */}
                <div className={`flex items-start gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}>
                  {/* Left avatar for Assistant */}
                  {!isUser && (
                    <div className="w-8 h-8 rounded-xl bg-[#126D65] text-white flex items-center justify-center shrink-0 shadow-xs">
                      <Sparkles className="w-4 h-4 text-white" />
                    </div>
                  )}

                  <div className={`max-w-2xl space-y-2 ${isUser ? 'items-end' : 'items-start'}`}>
                    {/* Message Bubble */}
                    <div className={`px-4 py-3 rounded-2xl text-xs md:text-sm leading-relaxed whitespace-pre-line ${
                      isUser
                        ? 'bg-[#F0F4F4] text-[#191D1B] border border-[#DDE2DE] rounded-tr-xs'
                        : 'bg-white text-[#191D1B] border border-[#DDE2DE] rounded-tl-xs shadow-xs'
                    }`}>
                      {!isUser && m.intent && (
                        <div className="flex flex-wrap items-center gap-2 mb-2 pb-1.5 border-b border-[#F0F2F0]">
                          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                            m.intent === 'general_knowledge'
                              ? 'bg-sky-50 text-sky-700 border border-sky-200'
                              : m.intent === 'business_consultation'
                              ? 'bg-amber-50 text-amber-800 border border-amber-200'
                              : m.intent === 'caldim_product_inquiry'
                              ? 'bg-teal-50 text-teal-800 border border-teal-200'
                              : m.intent === 'product_comparison'
                              ? 'bg-indigo-50 text-indigo-800 border border-indigo-200'
                              : 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                          }`}>
                            <Sparkles className="w-2.5 h-2.5" />
                            {m.intent === 'general_knowledge' && 'General Technology Knowledge'}
                            {m.intent === 'business_consultation' && 'Independent Consultative Advisory'}
                            {m.intent === 'caldim_product_inquiry' && 'Verified CALDIM Product Knowledge'}
                            {m.intent === 'product_comparison' && 'Objective Product Comparison'}
                            {m.intent === 'product_recommendation' && 'CALDIM Solution Alignment'}
                          </span>
                          {m.knowledge_sources && m.knowledge_sources.length > 0 && (
                            <span className="text-[10px] text-[#8C9490] truncate max-w-xs" title={m.knowledge_sources.join(', ')}>
                              Source: {m.knowledge_sources[0]}
                            </span>
                          )}
                        </div>
                      )}
                      {m.content}
                    </div>

                    {/* Queue Status Pill for User Turns */}
                    {isUser && (() => {
                      const qItem = queueItems.find(q => 
                        (m.queued_id && q.id === m.queued_id) || 
                        (m.sequence_number && q.sequence_number === m.sequence_number) ||
                        (m.id && q.user_message_id === m.id)
                      );
                      const currentStatus = qItem ? qItem.status : m.queue_status;

                      if (currentStatus === 'queued') {
                        const pos = queueItems.filter(q => q.status === 'queued' && q.sequence_number <= (qItem?.sequence_number || m.sequence_number || 1)).length;
                        return (
                          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-700 text-[11px] font-medium w-fit ml-auto shadow-xs">
                            <Clock className="w-3.5 h-3.5 text-amber-500 animate-pulse" />
                            <span>Queued (Position #{pos || 1})</span>
                          </div>
                        );
                      }

                      if (currentStatus === 'processing') {
                        return (
                          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-teal-50 border border-teal-200 text-teal-700 text-[11px] font-medium w-fit ml-auto shadow-xs">
                            <Sparkles className="w-3.5 h-3.5 text-teal-600 animate-spin" />
                            <span>Processing with AI...</span>
                          </div>
                        );
                      }

                      if (currentStatus === 'failed') {
                        return (
                          <div className="flex items-center gap-2 px-2.5 py-1 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-[11px] font-medium w-fit ml-auto shadow-xs">
                            <AlertCircle className="w-3.5 h-3.5 text-rose-500" />
                            <span>Delivery interrupted</span>
                            <button
                              onClick={() => {
                                if (qItem) {
                                  handleRetryQueuedMessage(qItem.id);
                                } else {
                                  handleSendMessage(m.content);
                                }
                              }}
                              disabled={retryingId === qItem?.id}
                              className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-rose-600 hover:bg-rose-700 text-white font-semibold text-[10px] shadow-xs cursor-pointer"
                            >
                              <RotateCw className={`w-3 h-3 ${retryingId === qItem?.id ? 'animate-spin' : ''}`} />
                              Retry
                            </button>
                          </div>
                        );
                      }

                      return null;
                    })()}

                    {/* User Attachment Thumbnail Card if present */}
                    {m.user_attachments && m.user_attachments.length > 0 && (
                      <div className="flex items-center justify-end">
                        {m.user_attachments.map((att) => (
                          <div 
                            key={att.id} 
                            className="flex items-center gap-3 p-2 bg-white border border-[#DDE2DE] rounded-xl shadow-xs"
                          >
                            <img
                              src={att.download_url}
                              alt={att.original_filename}
                              className="w-14 h-10 object-cover rounded-lg border border-[#DDE2DE]"
                              onError={(e) => {
                                e.currentTarget.src = "https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=800&q=80";
                              }}
                            />
                            <div>
                              <span className="text-xs font-bold text-[#191D1B] block truncate max-w-[140px]">
                                {att.original_filename}
                              </span>
                              <span className="text-[11px] text-[#68716D]">
                                {att.file_size_formatted}
                              </span>
                            </div>
                            <a
                              href={att.download_url}
                              download={att.original_filename}
                              className="p-1.5 text-[#68716D] hover:text-[#126D65] hover:bg-[#F0F2EF] rounded-lg transition-colors"
                              title="Download"
                            >
                              <Download className="w-4 h-4" />
                            </a>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Visual Inspection Card rendered for assistant image findings */}
                    {m.visual_inspection && (
                      <div className="pt-2">
                        <VisualInspectionCard
                          inspection={m.visual_inspection}
                          onOpenArchitecture={() => setIsArchitectureOpen(true)}
                          onOpenRoadmap={() => setIsPlanModalOpen(true)}
                          onOpenBenefits={() => setIsBenefitsModalOpen(true)}
                        />
                      </div>
                    )}

                    {/* Visual Representation Card (Part 2: 7 formats with interactive expand & follow-ups) */}
                    {m.visual_representation && (
                      <div className="pt-2">
                        <VisualRepresentationCard
                          visual={m.visual_representation}
                          onSelectPrompt={(promptText) => handleSendMessage(promptText)}
                        />
                      </div>
                    )}

                    {/* Interactive Question Chips */}
                    {m.quick_replies && m.quick_replies.length > 0 && (
                      <div className="flex flex-wrap items-center gap-2 pt-1.5">
                        {m.quick_replies.map((reply, rIdx) => (
                          <button
                            key={rIdx}
                            onClick={() => handleSendMessage(reply)}
                            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-white hover:border-[#126D65] text-xs font-semibold text-[#191D1B] shadow-xs transition-all"
                          >
                            <FileText className="w-3.5 h-3.5 text-[#126D65]" />
                            <span>{reply}</span>
                          </button>
                        ))}
                      </div>
                    )}

                    {/* Human-readable local timestamp */}
                    <div className={`text-[10px] text-[#8E9893] px-1 ${isUser ? 'text-right' : 'text-left'}`}>
                      {formatLocalTimestamp(m.created_at)}
                    </div>
                  </div>

                  {/* Right avatar for User */}
                  {isUser && (
                    <div className="w-8 h-8 rounded-xl bg-[#F0F2EF] text-[#68716D] flex items-center justify-center shrink-0 border border-[#DDE2DE]">
                      <User className="w-4 h-4" />
                    </div>
                  )}
                </div>
              </div>
            );
          })}

          {loading && (
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-[#126D65] text-white flex items-center justify-center shrink-0 shadow-xs">
                <Sparkles className="w-4 h-4 animate-spin text-white" />
              </div>
              <div className="bg-white border border-[#DDE2DE] rounded-2xl rounded-tl-xs px-4 py-3 shadow-xs">
                <div className="flex items-center gap-1.5 text-xs text-[#68716D]">
                  <span className="w-2 h-2 rounded-full bg-[#126D65] animate-pulse"></span>
                  <span>CALDIM Intelligence synthesizing recommendations...</span>
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Active FIFO Queue Banner */}
        {queueItems.some(it => it.status === 'queued' || it.status === 'processing') && (
          <div className="px-4 py-2 bg-[#F0F4F4] border-t border-[#DDE2DE] flex items-center justify-between text-xs text-[#191D1B] shrink-0">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#126D65] animate-ping" />
              <span className="font-semibold text-[#104E49]">FIFO Queue Active:</span>
              <span className="text-[#68716D]">
                {queueItems.some(i => i.status === 'processing') ? 'AI analyzing current turn in sequence...' : 'Preparing next turn...'}
                {queueItems.filter(i => i.status === 'queued').length > 0 && ` (${queueItems.filter(i => i.status === 'queued').length} more queued)`}
              </span>
            </div>
            <div className="text-[11px] text-[#126D65] font-semibold bg-white px-2 py-0.5 rounded-md border border-[#DDE2DE] shadow-xs">
              Sequential Turn Control
            </div>
          </div>
        )}

        {/* Bottom Input Composer */}
        <div className="p-4 border-t border-[#DDE2DE] bg-white shrink-0">
          <div className="relative flex items-center gap-2">
            {/* Attachment Button */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setIsAttachmentMenuOpen(!isAttachmentMenuOpen)}
                className={`w-9 h-9 rounded-xl flex items-center justify-center transition-colors ${
                  isAttachmentMenuOpen 
                    ? 'bg-[#126D65] text-white' 
                    : 'text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
                }`}
                title="Attach document or image"
              >
                <Paperclip className="w-4 h-4" />
              </button>

              {/* Attachment Choice Popup Menu */}
              {isAttachmentMenuOpen && (
                <div className="absolute left-0 bottom-12 w-64 bg-white border border-[#DDE2DE] rounded-xl shadow-lg p-2 z-30 animate-in fade-in zoom-in-95 duration-100">
                  <div className="text-[11px] font-bold text-[#68716D] px-2 py-1 uppercase tracking-wider">
                    Add File
                  </div>
                  <button
                    onClick={() => {
                      setIsAttachmentMenuOpen(false);
                      desktopFileInputRef.current?.click();
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg transition-colors text-left"
                  >
                    <Upload className="w-4 h-4 text-[#126D65]" />
                    <div>
                      <div>Upload from this device</div>
                      <div className="text-[10px] text-[#68716D] font-normal">PDF, Word, Excel, JPG, PNG</div>
                    </div>
                  </button>
                  <button
                    onClick={() => {
                      setIsAttachmentMenuOpen(false);
                      setIsMobileUploadOpen(true);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg transition-colors text-left mt-1"
                  >
                    <QrCode className="w-4 h-4 text-[#126D65]" />
                    <div>
                      <div>Upload from mobile using QR code</div>
                      <div className="text-[10px] text-[#68716D] font-normal">Instant camera or file sync</div>
                    </div>
                  </button>
                </div>
              )}
            </div>

            {/* Hidden File Input */}
            <input
              type="file"
              ref={desktopFileInputRef}
              onChange={handleDesktopFileUpload}
              className="hidden"
              multiple
              accept=".pdf,.docx,.xlsx,.csv,.png,.jpg,.jpeg,.webp"
            />

            {/* Textarea Input */}
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSendMessage();
                }
              }}
              placeholder="Ask a question, upload a document or image, or describe your challenge..."
              className="flex-1 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl px-4 py-2.5 text-xs md:text-sm text-[#191D1B] placeholder-[#8E9893] focus:outline-none focus:border-[#126D65] transition-colors"
            />

            {/* Mic Button */}
            <button
              type="button"
              onClick={handleVoiceToggle}
              className={`w-9 h-9 rounded-xl flex items-center justify-center transition-colors ${
                isListening 
                  ? 'bg-rose-500 text-white animate-pulse' 
                  : 'text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
              }`}
              title={isListening ? 'Listening...' : 'Voice input'}
            >
              <Mic className="w-4 h-4" />
            </button>

            {/* Send Button */}
            <button
              type="button"
              onClick={() => handleSendMessage()}
              disabled={!inputText.trim()}
              className={`w-9 h-9 rounded-xl flex items-center justify-center transition-all ${
                inputText.trim()
                  ? 'bg-[#126D65] hover:bg-[#104E49] text-white shadow-xs cursor-pointer'
                  : 'bg-[#F0F2EF] text-[#8E9893] cursor-not-allowed'
              }`}
              title="Send Message"
            >
              <Send className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* ========================================================================= */}
      {/* 3. RIGHT REGION: Context, Roadmap & Attached Files (width ~320px)          */}
      {/* ========================================================================= */}
      <div className="w-80 bg-[#F7F7F4]/40 flex flex-col h-full overflow-y-auto p-4 space-y-4 shrink-0">
        {/* Card 1: Consultation Context */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-xs space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
            <div className="flex items-center gap-2">
              <Target className="w-4 h-4 text-[#126D65]" />
              <h3 className="text-xs font-bold text-[#191D1B]">Consultation Context</h3>
            </div>
            <button
              onClick={() => setIsEditContextOpen(true)}
              className="flex items-center gap-1 text-[11px] font-semibold text-[#126D65] hover:text-[#104E49] transition-colors"
            >
              <Edit2 className="w-3 h-3" />
              <span>Edit</span>
            </button>
          </div>

          <div className="space-y-2.5 text-xs">
            <div className="flex items-start justify-between gap-2">
              <span className="text-[#68716D] font-medium">Industry</span>
              <span className="font-bold text-[#191D1B] text-right">{displayIndustry}</span>
            </div>

            <div className="flex items-start justify-between gap-2">
              <span className="text-[#68716D] font-medium">Focus</span>
              <span className="font-bold text-[#191D1B] text-right">{displayFocus}</span>
            </div>

            <div className="flex items-start justify-between gap-2">
              <span className="text-[#68716D] font-medium shrink-0">Known Details</span>
              <span className="font-medium text-[#191D1B] text-right leading-tight">
                {displayKnown}
              </span>
            </div>

            <div className="flex items-start justify-between gap-2">
              <span className="text-[#68716D] font-medium">Status</span>
              <span className="font-bold text-[#126D65] text-right">{displayStatus}</span>
            </div>
          </div>
        </div>

        {/* Card 2: Implementation Roadmap with Industrial Road Graphic */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-xs space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
            <div className="flex items-center gap-2">
              <Calendar className="w-4 h-4 text-[#126D65]" />
              <h3 className="text-xs font-bold text-[#191D1B]">Implementation Roadmap</h3>
            </div>
            <button
              onClick={() => setIsPlanModalOpen(true)}
              className="text-[11px] font-semibold text-[#126D65] hover:text-[#104E49] flex items-center gap-1"
            >
              <span>View Full Plan</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          {/* Road graphic leading to industrial facility matching reference image */}
          <div className="relative rounded-xl overflow-hidden bg-gradient-to-b from-[#E8F2F0] to-[#F7F7F4] border border-[#DDE2DE] p-2 flex items-center justify-between">
            {/* Road graphic on right */}
            <svg className="w-full h-16 text-[#126D65]" viewBox="0 0 200 60" fill="none">
              {/* Sky and distant factory */}
              <path d="M140 30L160 22V30H175V15L185 20V30H195V45H140V30Z" fill="#126D65" opacity="0.3" />
              {/* Green landscape curve */}
              <path d="M0 45C50 35 120 40 200 35V60H0V45Z" fill="#E8F8F0" />
              {/* Winding perspective road */}
              <path d="M70 60C90 50 140 45 165 30H175C155 45 110 52 90 60Z" fill="#68716D" opacity="0.4" />
              {/* Centerline dashes */}
              <path d="M80 60L95 55M105 52L120 48M130 45L145 40" stroke="#FFFFFF" strokeWidth="1.5" strokeDasharray="3 3" />
            </svg>
          </div>

          {/* Dynamic Roadmap Phases from consultationState.implementation_roadmap */}
          <div className="space-y-3 pt-1">
            {consultationState?.implementation_roadmap && consultationState.implementation_roadmap.length > 0 ? (
              consultationState.implementation_roadmap.map((phase: any, idx: number) => {
                const isCompleted = phase.status === 'completed' || (idx === 0 && currentStep >= 3);
                const IconComponent = idx === 0 ? CheckCircle2 : idx === 1 ? Box : idx === 2 ? Settings : Rocket;
                return (
                  <div key={idx} className="flex items-start gap-2.5">
                    <div className={`w-5 h-5 rounded-lg flex items-center justify-center shrink-0 mt-0.5 ${
                      isCompleted ? 'bg-[#E8F8F0] text-[#16A34A]' : 'bg-[#E8F2F0] text-[#126D65]'
                    }`}>
                      <IconComponent className="w-3.5 h-3.5" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-[#191D1B]">
                        {phase.title || `Phase ${phase.phase_number || idx + 1} — ${phase.name || 'Assessment'}`}{' '}
                        {phase.duration && <span className="text-[#68716D] font-normal">({phase.duration})</span>}
                      </div>
                      <div className="text-[11px] text-[#68716D] leading-tight mt-0.5">
                        {phase.description}
                      </div>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="p-3 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] text-center space-y-1">
                <Clock className="w-4 h-4 text-[#8E9893] mx-auto" />
                <div className="text-xs font-semibold text-[#191D1B]">Roadmap Formulation Pending</div>
                <div className="text-[11px] text-[#68716D] leading-tight">
                  A tailored 4-phase rollout roadmap will be automatically generated as requirements and technical integration points are diagnosed.
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Card 3: Attached Files (N) */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-xs space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
            <div className="flex items-center gap-2">
              <Paperclip className="w-4 h-4 text-[#126D65]" />
              <h3 className="text-xs font-bold text-[#191D1B]">
                Attached Files ({attachedDocuments.length})
              </h3>
            </div>
            <button
              onClick={() => desktopFileInputRef.current?.click()}
              className="text-[11px] font-semibold text-[#126D65] hover:text-[#104E49]"
            >
              + Add
            </button>
          </div>

          <div className="space-y-2">
            {attachedDocuments.length === 0 ? (
              <div className="py-4 text-center text-xs text-[#8E9893]">
                No files attached yet. Click + Add or use the composer paperclip to attach files.
              </div>
            ) : (
              attachedDocuments.map((doc) => {
              const isImg = doc.is_image || ['.jpg', '.jpeg', '.png', '.webp'].includes(doc.file_extension?.toLowerCase());

              return (
                <div
                  key={doc.id}
                  className="flex items-center justify-between gap-2 p-2 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4]/60 hover:bg-white transition-all group"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    {/* Thumbnail preview */}
                    {isImg ? (
                      <img
                        src={doc.download_url}
                        alt={doc.original_filename}
                        className="w-10 h-10 rounded-lg object-cover border border-[#DDE2DE] shrink-0"
                        onError={(e) => {
                          e.currentTarget.src = "https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=800&q=80";
                        }}
                      />
                    ) : (
                      <div className="w-10 h-10 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0">
                        <FileText className="w-5 h-5" />
                      </div>
                    )}

                    <div className="min-w-0">
                      <div className="text-xs font-bold text-[#191D1B] truncate max-w-[130px]">
                        {doc.original_filename}
                      </div>
                      <div className="text-[10px] text-[#68716D]">
                        {doc.file_extension?.replace('.', '').toUpperCase()} • {doc.file_size_formatted || `${(doc.file_size / 1024).toFixed(0)} KB`}
                      </div>
                    </div>
                  </div>

                  {/* Action Icons */}
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      onClick={() => setPreviewDocument(doc)}
                      className="p-1 rounded text-[#68716D] hover:text-[#126D65] hover:bg-[#F0F2EF]"
                      title="Preview"
                    >
                      <Eye className="w-3.5 h-3.5" />
                    </button>
                    <a
                      href={doc.download_url}
                      download={doc.original_filename}
                      className="p-1 rounded text-[#68716D] hover:text-[#126D65] hover:bg-[#F0F2EF]"
                      title="Download"
                    >
                      <Download className="w-3.5 h-3.5" />
                    </a>
                    <button
                      onClick={() => handleDeleteDocument(doc.id, doc.original_filename)}
                      className="p-1 rounded text-[#68716D] hover:text-rose-600 hover:bg-rose-50"
                      title="Delete"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              );
            }))}
          </div>
        </div>
      </div>

      {/* ========================================================= */}
      {/* 4. MODALS & SLIDEOUT PANELS                               */}
      {/* ========================================================= */}
      <EditContextModal
        isOpen={isEditContextOpen}
        onClose={() => setIsEditContextOpen(false)}
        conversationId={activeConversationId}
        currentState={consultationState}
        onStateUpdated={(newState) => setConsultationState(newState)}
      />

      <ImplementationPlanModal
        isOpen={isPlanModalOpen}
        onClose={() => setIsPlanModalOpen(false)}
        phases={consultationState?.implementation_roadmap}
        onDownloadProposal={handleGenerateProposal}
      />

      <ArchitectureModal
        isOpen={isArchitectureOpen}
        onClose={() => setIsArchitectureOpen(false)}
      />

      <FilePreviewModal
        isOpen={!!previewDocument}
        onClose={() => setPreviewDocument(null)}
        document={previewDocument}
      />

      {isBenefitsModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-xl w-full p-6 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between pb-3 border-b border-[#DDE2DE]">
              <h3 className="text-sm font-bold text-[#191D1B]">Estimated Benefits & Operational ROI</h3>
              <button
                onClick={() => setIsBenefitsModalOpen(false)}
                className="w-7 h-7 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] flex items-center justify-center"
              >
                ✕
              </button>
            </div>
            <div className="mt-4 space-y-3 text-xs">
              <div className="p-3 bg-[#E8F8F0] border border-emerald-200 rounded-xl flex items-center justify-between">
                <span className="font-semibold text-emerald-900">Inventory Accuracy Target</span>
                <span className="font-bold text-emerald-800 text-sm">&gt; 99.2%</span>
              </div>
              <div className="p-3 bg-[#E8F2F0] border border-[#126D65]/20 rounded-xl flex items-center justify-between">
                <span className="font-semibold text-[#104E49]">Picking Time Reduction</span>
                <span className="font-bold text-[#126D65] text-sm">-35% to -45%</span>
              </div>
              <div className="p-3 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl flex items-center justify-between">
                <span className="font-semibold text-[#191D1B]">Floor Space Utilization Improvement</span>
                <span className="font-bold text-[#191D1B] text-sm">+22%</span>
              </div>
              <div className="p-3 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl flex items-center justify-between">
                <span className="font-semibold text-[#191D1B]">Estimated Payback Period</span>
                <span className="font-bold text-[#191D1B] text-sm">4.5 Months</span>
              </div>
            </div>
            <div className="mt-5 flex justify-end">
              <button
                onClick={() => setIsBenefitsModalOpen(false)}
                className="px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {isProposalModalOpen && proposal && (
        <ProposalModal
          isOpen={isProposalModalOpen}
          onClose={() => setIsProposalModalOpen(false)}
          proposal={proposal}
          visitor={visitor}
          conversationId={activeConversationId}
        />
      )}

      {isMobileUploadOpen && (
        <MobileUploadModal
          isOpen={isMobileUploadOpen}
          onClose={() => {
            setIsMobileUploadOpen(false);
            api.getConversationDocuments(activeConversationId).then(docs => {
              if (docs) setAttachedDocuments(docs);
            });
          }}
          conversationId={activeConversationId}
          onDocumentsUpdated={(documents) => {
            setAttachedDocuments(documents);
          }}
        />
      )}
    </div>
  );
};

