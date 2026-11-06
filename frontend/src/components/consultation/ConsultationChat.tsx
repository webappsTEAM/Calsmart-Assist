import React, { useState, useEffect, useRef } from 'react';
import type { 
  ConversationMessage, 
  Visitor, 
  VisitorSession, 
  ConsultationState, 
  GeneratedProposal, 
  UploadedDocument,
  QueuedMessageItem
} from '../../types';
import { api, formatLocalTimestamp } from '../../services/api';
import { ChatHistorySidebar } from './ChatHistorySidebar';
import { VisualRepresentationCard } from './VisualRepresentationCard';
import { MarkdownRenderer } from './MarkdownRenderer';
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
  FileText,
  Sparkles,
  Eye,
  Trash2,
  Mic,
  Clock,
  AlertCircle,
  Bell,
  ChevronDown,
  ExternalLink,
  Target,
  Layers,
  FileSpreadsheet,
  X,
  Compass,
  LayoutGrid,
  TrendingUp,
  BookOpen,
  LogOut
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

const deduplicateMessages = (msgList: ConversationMessage[]): ConversationMessage[] => {
  const seenIds = new Set<string>();
  const result: ConversationMessage[] = [];

  for (const msg of msgList) {
    if (!msg || !msg.id) continue;
    if (seenIds.has(msg.id)) continue;
    seenIds.add(msg.id);

    // Guard against identical duplicate assistant response right after
    if (msg.role === 'assistant' && result.length > 0) {
      const prev = result[result.length - 1];
      if (prev.role === 'assistant' && prev.content.trim() === msg.content.trim()) {
        continue;
      }
    }
    result.push(msg);
  }
  return result;
};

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

  // Modals & Profile Dropdown
  const [isProfileDropdownOpen, setIsProfileDropdownOpen] = useState(false);
  const profileDropdownRef = useRef<HTMLDivElement>(null);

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
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const currentConvIdRef = useRef(activeConversationId);

  // Close profile dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (profileDropdownRef.current && !profileDropdownRef.current.contains(e.target as Node)) {
        setIsProfileDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    setActiveConversationId(initialConversationId);
  }, [initialConversationId]);

  useEffect(() => {
    currentConvIdRef.current = activeConversationId;
    loadConversationData(activeConversationId);
  }, [activeConversationId]);

  // Auto-scroll on new message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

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
            setMessages(deduplicateMessages(updatedMsgs));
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
              setMessages(deduplicateMessages(updatedMsgs));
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

      if (convId !== currentConvIdRef.current) return;

      let combinedMsgs = deduplicateMessages(msgs || []);
      // If conversation is brand new and has no messages, synthesize greeting matching screenshot
      if (combinedMsgs.length === 0 && (initialGreeting || visitor.full_name)) {
        const greetingText = initialGreeting || `Hello ${visitor.full_name}. Welcome to CALDIM IntelliSolve AI. What operational challenge or business requirement would you like to explore today?`;
        const initialBotMsg: ConversationMessage = {
          id: `initial-${convId}`,
          role: 'assistant',
          content: greetingText,
          created_at: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        };
        combinedMsgs = [initialBotMsg];
      }

      setMessages(combinedMsgs);
      setConsultationState(st || null);
      setAttachedDocuments(docs || []);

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

    setInputText('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }

    const currentMaxSeq = Math.max(
      ...messages.map(m => m.sequence_number || 0),
      ...queueItems.map(q => q.sequence_number || 0),
      0
    );
    const nextSeq = currentMaxSeq + 1;
    const tempId = `temp-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;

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
        const assistantReply: ConversationMessage = res.data;
        setMessages(prev => {
          const updated = prev.map(m => m.id === tempId ? { ...m, id: assistantReply.user_message_id || m.id, queue_status: 'completed' as const } : m);
          return deduplicateMessages([...updated, assistantReply]);
        });

        const updatedState = await api.getConsultationState(activeConversationId).catch(() => null);
        if (updatedState) setConsultationState(updatedState);

        pollQueueStatus(activeConversationId);
      } else if (res.status === 202) {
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

  return (
    <div className="flex flex-col h-screen w-screen bg-white overflow-hidden select-text font-sans antialiased text-[#191D1B]">
      {/* ========================================================= */}
      {/* FULL-SCREEN APPLICATION TOP HEADER (Matching Reference UI) */}
      {/* ========================================================= */}
      <header className="h-14 sm:h-16 w-full border-b border-[#DDE2DE] bg-white px-4 sm:px-6 flex items-center justify-between shrink-0 z-30 select-none">
        {/* Left: CALDIM Brand & Identity */}
        <div className="flex items-center gap-3">
          <div className="flex items-center">
            <span className="text-[#126D65] font-black text-xl tracking-tighter mr-1.5 select-none">//</span>
            <span className="font-extrabold text-base sm:text-lg text-[#191D1B] tracking-tight">CALDIM</span>
          </div>

          <div className="h-5 w-[1.5px] bg-[#DDE2DE] mx-1 sm:mx-2 hidden sm:block" />

          <div className="hidden sm:flex flex-col">
            <div className="flex items-center gap-2">
              <h1 className="text-xs sm:text-sm font-bold text-[#191D1B] leading-none">IntelliSolve AI</h1>
            </div>
            <p className="text-[10px] sm:text-[11px] text-[#68716D] mt-0.5 leading-none">
              Industrial Technology & Operations Advisor
            </p>
          </div>
        </div>

        {/* Right: Expo Badge, Live Pill, Bell, Visitor Profile Dropdown */}
        <div className="flex items-center gap-2 sm:gap-3">
          {/* Expo Identification Pill */}
          <div className="hidden lg:flex items-center px-3 py-1 rounded-full bg-[#F0F2EF] text-[#3E4844] text-xs font-semibold">
            <span>PSG Alumni Expo 2026</span>
          </div>

          {/* Live Consultation Status Pill */}
          <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#E8F2F0] border border-[#126D65]/20 text-[#126D65] text-xs font-semibold">
            <span className="w-2 h-2 rounded-full bg-[#126D65] animate-pulse" />
            <span className="hidden xs:inline">Live Consultation</span>
          </div>

          {/* Notification Bell */}
          <button 
            onClick={() => alert("All industrial AI advisory channels operational. Connected to PSG Alumni Expo 2026 Session.")}
            className="p-2 rounded-full text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF] transition-colors relative cursor-pointer"
            title="Notifications"
          >
            <Bell className="w-4 h-4" />
          </button>

          {/* Current Visitor Profile & Action Menu */}
          <div className="relative" ref={profileDropdownRef}>
            <button
              onClick={() => setIsProfileDropdownOpen(!isProfileDropdownOpen)}
              className="flex items-center gap-2 pl-1 pr-2.5 py-1 rounded-full hover:bg-[#F0F2EF] transition-colors cursor-pointer border border-transparent hover:border-[#DDE2DE]"
            >
              <div className="w-7 h-7 sm:w-8 sm:h-8 rounded-full bg-[#126D65] text-white flex items-center justify-center font-bold text-xs shrink-0 shadow-xs">
                {visitor.full_name?.charAt(0).toUpperCase() || 'V'}
              </div>
              <span className="text-xs font-semibold text-[#191D1B] max-w-[120px] sm:max-w-[180px] truncate hidden sm:inline">
                {visitor.full_name} ({visitor.company_name})
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-[#68716D]" />
            </button>

            {/* Dropdown Menu */}
            {isProfileDropdownOpen && (
              <div className="absolute right-0 top-11 w-72 bg-white border border-[#DDE2DE] rounded-2xl shadow-xl p-2 z-40 animate-in fade-in zoom-in-95 duration-100">
                <div className="p-3 border-b border-[#DDE2DE] bg-[#F7F7F4]/60 rounded-xl mb-1">
                  <div className="font-bold text-xs text-[#191D1B]">{visitor.full_name}</div>
                  <div className="text-[11px] text-[#68716D] truncate">{visitor.company_name} • {visitor.industry || 'Industrial'}</div>
                  <div className="text-[10px] text-[#8E9893] mt-1">Session Day {session.expo_day_number || 1} • {visitor.designation || 'Visitor'}</div>
                </div>

                {/* Consultation Shortcuts */}
                <div className="space-y-0.5 py-1">
                  <button
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      setIsPlanModalOpen(true);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg text-left cursor-pointer"
                  >
                    <Compass className="w-3.5 h-3.5 text-[#126D65]" />
                    <span>View Implementation Plan</span>
                  </button>

                  <button
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      setIsArchitectureOpen(true);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg text-left cursor-pointer"
                  >
                    <Layers className="w-3.5 h-3.5 text-[#126D65]" />
                    <span>View Architecture Blueprint</span>
                  </button>

                  <button
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      handleGenerateProposal();
                    }}
                    disabled={generatingProposal}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg text-left cursor-pointer"
                  >
                    <FileText className="w-3.5 h-3.5 text-[#126D65]" />
                    <span>{generatingProposal ? 'Generating Proposal...' : 'Executive Solution Proposal'}</span>
                  </button>
                </div>

                <div className="h-[1px] bg-[#DDE2DE] my-1" />

                {/* Switch Views (Showcase, Staff Dashboard, Knowledge) */}
                <div className="space-y-0.5 py-1">
                  {onSelectTab && (
                    <>
                      <button
                        onClick={() => {
                          setIsProfileDropdownOpen(false);
                          onSelectTab('showcase');
                        }}
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#68716D] hover:text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg text-left cursor-pointer"
                      >
                        <LayoutGrid className="w-3.5 h-3.5 text-[#126D65]" />
                        <span>Product Showcase</span>
                      </button>

                      <button
                        onClick={() => {
                          setIsProfileDropdownOpen(false);
                          onSelectTab('dashboard');
                        }}
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#68716D] hover:text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg text-left cursor-pointer"
                      >
                        <TrendingUp className="w-3.5 h-3.5 text-[#126D65]" />
                        <span>Staff Command Center</span>
                      </button>

                      <button
                        onClick={() => {
                          setIsProfileDropdownOpen(false);
                          onSelectTab('knowledge');
                        }}
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#68716D] hover:text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg text-left cursor-pointer"
                      >
                        <BookOpen className="w-3.5 h-3.5 text-[#126D65]" />
                        <span>Knowledge Base Admin</span>
                      </button>
                    </>
                  )}
                </div>

                <div className="h-[1px] bg-[#DDE2DE] my-1" />

                <button
                  onClick={() => {
                    setIsProfileDropdownOpen(false);
                    onResetSession();
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50 rounded-lg text-left cursor-pointer"
                >
                  <LogOut className="w-3.5 h-3.5 text-rose-500" />
                  <span>End Session & Reset Kiosk</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* ========================================================= */}
      {/* MAIN WORKSPACE BODY: Sidebar + Full-Width Central Chat     */}
      {/* ========================================================= */}
      <div className="flex-1 flex w-full overflow-hidden min-h-0 relative">
        {/* 1. LEFT REGION: Collapsible Chat History Sidebar */}
        <ChatHistorySidebar
          currentConversationId={activeConversationId}
          onSelectConversation={handleSelectConversation}
          onNewChat={handleNewChat}
          onSelectTab={onSelectTab}
        />

        {/* 2. CENTER REGION: Full-Screen Chat Workspace (No Right Panel) */}
        <main className="flex-1 flex flex-col h-full overflow-hidden bg-white min-w-0 relative">
          {/* Scrollable Conversation Messages Stream */}
          <div className="flex-1 overflow-y-auto px-4 sm:px-6 md:px-8 py-6 space-y-6 scroll-smooth">
            <div className="max-w-4xl lg:max-w-5xl mx-auto w-full space-y-6">
              {messages.map((m, idx) => {
                const isUser = m.role === 'user';

                return (
                  <div key={m.id} className="space-y-1">
                    {/* Message Bubble Container */}
                    <div className={`flex items-start gap-3.5 ${isUser ? 'justify-end' : 'justify-start'}`}>
                      {/* Assistant Avatar on Left */}
                      {!isUser && (
                        <div className="w-8 h-8 rounded-xl bg-[#126D65] text-white flex items-center justify-center shrink-0 shadow-xs border border-[#126D65]/20 mt-1">
                          <Bot className="w-4 h-4 text-white" />
                        </div>
                      )}

                      {/* Main Bubble Card */}
                      <div className={`space-y-3 min-w-0 ${isUser ? 'max-w-[85%]' : 'flex-1 max-w-full'}`}>
                        <div className={`rounded-2xl shadow-xs transition-all ${
                          isUser 
                            ? 'bg-white border border-[#DDE2DE] px-5 py-3 text-sm text-[#191D1B]' 
                            : 'bg-white border border-[#DDE2DE] p-5 sm:p-6 text-sm text-[#191D1B]'
                        }`}>
                          {/* Assistant Advisory Source Badge (Matching Screenshot) */}
                          {!isUser && (
                            <div className="flex flex-wrap items-center gap-2 mb-3 text-xs">
                              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-amber-50 border border-amber-200/80 text-amber-800 font-semibold text-[11px] shadow-xs">
                                <Sparkles className="w-3 h-3 text-amber-600" />
                                Independent Consultative Advisory
                              </span>
                              <span className="text-[11px] text-[#8E9893]">
                                Source: Independent Business Reasoning & Operational Consultation Context
                              </span>
                            </div>
                          )}

                          {/* Render Content */}
                          {isUser ? (
                            <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                          ) : (
                            <>
                              <MarkdownRenderer content={m.content} />
                              {m.metadata?.is_error && (
                                <div className="mt-4 pt-3 border-t border-rose-200 flex flex-wrap items-center justify-between gap-3 bg-rose-50/60 p-3 rounded-xl">
                                  <div className="flex items-center gap-2 text-rose-700 text-xs font-medium">
                                    <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                                    <span>{m.metadata?.error_details || 'AI reasoning service temporarily unavailable.'}</span>
                                  </div>
                                  <button
                                    onClick={() => {
                                      const queuedId = m.metadata?.queued_id;
                                      if (queuedId) {
                                        handleRetryQueuedMessage(queuedId);
                                      } else {
                                        const prevUserMsg = messages.slice(0, idx).reverse().find(msg => msg.role === 'user');
                                        if (prevUserMsg) handleSendMessage(prevUserMsg.content);
                                      }
                                    }}
                                    disabled={retryingId === m.metadata?.queued_id}
                                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs shadow-xs cursor-pointer transition-colors ml-auto"
                                  >
                                    <Sparkles className="w-3.5 h-3.5" />
                                    <span>{retryingId === m.metadata?.queued_id ? 'Retrying...' : 'Retry Generation'}</span>
                                  </button>
                                </div>
                              )}
                            </>
                          )}

                          {/* Queue Status Pill for User Turns */}
                          {isUser && (() => {
                            const qItem = queueItems.find(q => 
                              q.user_message_id === m.id || 
                              (m.queued_id && q.id === m.queued_id)
                            );
                            const currentStatus = qItem?.status || m.queue_status;

                            if (currentStatus === 'queued') {
                              const pos = queueItems.filter(q => q.status === 'queued' && q.sequence_number <= (qItem?.sequence_number || m.sequence_number || 1)).length;
                              return (
                                <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-700 text-[11px] font-medium w-fit ml-auto mt-2 shadow-xs">
                                  <Clock className="w-3.5 h-3.5 text-amber-500 animate-pulse" />
                                  <span>Queued (Position #{pos || 1})</span>
                                </div>
                              );
                            }

                            if (currentStatus === 'processing') {
                              return (
                                <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-teal-50 border border-teal-200 text-teal-700 text-[11px] font-medium w-fit ml-auto mt-2 shadow-xs">
                                  <Sparkles className="w-3.5 h-3.5 text-teal-600 animate-spin" />
                                  <span>Processing with AI...</span>
                                </div>
                              );
                            }

                            if (currentStatus === 'failed') {
                              return (
                                <div className="flex items-center gap-2 px-2.5 py-1 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-[11px] font-medium w-fit ml-auto mt-2 shadow-xs">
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
                                    <span>Retry</span>
                                  </button>
                                </div>
                              );
                            }
                            return null;
                          })()}
                        </div>

                        {/* Inline Solution Presentation Card (Generated on-demand upon explicit visual request) */}
                        {!isUser && m.visual_representation && (
                          <div className="w-full pt-1">
                            <VisualRepresentationCard
                              visual={m.visual_representation}
                              onSelectPrompt={(promptText) => handleSendMessage(promptText)}
                            />
                          </div>
                        )}

                        {/* Interactive Follow-up Question Chips */}
                        {!isUser && m.quick_replies && m.quick_replies.length > 0 && (
                          <div className="flex flex-wrap items-center gap-2 pt-1 pl-1">
                            {m.quick_replies.map((reply, rIdx) => (
                              <button
                                key={rIdx}
                                onClick={() => handleSendMessage(reply)}
                                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-white hover:border-[#126D65] text-xs font-semibold text-[#191D1B] shadow-xs transition-all cursor-pointer"
                              >
                                <FileText className="w-3.5 h-3.5 text-[#126D65]" />
                                <span>{reply}</span>
                              </button>
                            ))}
                          </div>
                        )}

                        {/* Human-readable local timestamp */}
                        <div className={`text-[10px] text-[#8E9893] px-2 ${isUser ? 'text-right' : 'text-left'}`}>
                          {formatLocalTimestamp(m.created_at)}
                        </div>
                      </div>

                      {/* User Avatar on Right */}
                      {isUser && (
                        <div className="w-8 h-8 rounded-xl bg-gray-100 text-gray-700 flex items-center justify-center shrink-0 border border-[#DDE2DE] mt-1 shadow-xs">
                          <User className="w-4 h-4 text-gray-600" />
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}

              {/* Real-time AI Synthesizing Status */}
              {loading && (
                <div className="flex items-center gap-3.5">
                  <div className="w-8 h-8 rounded-xl bg-[#126D65] text-white flex items-center justify-center shrink-0 shadow-xs">
                    <Sparkles className="w-4 h-4 animate-spin text-white" />
                  </div>
                  <div className="bg-white border border-[#DDE2DE] rounded-2xl px-5 py-3.5 shadow-xs">
                    <div className="flex items-center gap-2 text-xs text-[#68716D]">
                      <span className="w-2 h-2 rounded-full bg-[#126D65] animate-pulse" />
                      <span className="font-medium text-[#191D1B]">CALDIM Intelligence synthesizing recommendations...</span>
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          </div>

          {/* Active FIFO Queue Banner */}
          {queueItems.some(it => it.status === 'queued' || it.status === 'processing') && (
            <div className="px-6 py-2 bg-[#F0F4F4] border-t border-[#DDE2DE] flex items-center justify-between text-xs text-[#191D1B] shrink-0">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#126D65] animate-ping" />
                <span className="font-semibold text-[#104E49]">FIFO Queue Active:</span>
                <span className="text-[#68716D]">
                  {queueItems.some(i => i.status === 'processing') ? 'AI analyzing current turn in sequence...' : 'Preparing next turn...'}
                  {queueItems.filter(i => i.status === 'queued').length > 0 && ` (${queueItems.filter(i => i.status === 'queued').length} more queued)`}
                </span>
              </div>
              <div className="text-[11px] text-[#126D65] font-semibold bg-white px-2.5 py-0.5 rounded-md border border-[#DDE2DE] shadow-xs">
                Sequential Turn Control
              </div>
            </div>
          )}

          {/* Fixed-Bottom Message Composer (Matching Reference Screenshot) */}
          <div className="border-t border-[#DDE2DE] bg-white px-4 sm:px-6 py-3.5 shrink-0 z-10">
            <div className="max-w-4xl lg:max-w-5xl mx-auto w-full">
              {/* Attachment Preview Chips Drawer */}
              {attachedDocuments.length > 0 && (
                <div className="flex items-center gap-2 overflow-x-auto pb-2 mb-2 no-scrollbar">
                  {attachedDocuments.map((doc) => {
                    const isImg = doc.is_image || ['.jpg', '.jpeg', '.png', '.webp'].includes(doc.file_extension?.toLowerCase());
                    return (
                      <div
                        key={doc.id}
                        className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4] text-xs shrink-0"
                      >
                        {isImg ? (
                          <span className="text-[#126D65] font-semibold">🖼️</span>
                        ) : (
                          <FileText className="w-3.5 h-3.5 text-[#126D65]" />
                        )}
                        <span className="text-xs font-medium text-[#191D1B] max-w-[140px] truncate">{doc.original_filename}</span>
                        <button
                          onClick={() => setPreviewDocument(doc)}
                          className="text-[#68716D] hover:text-[#126D65]"
                          title="Preview"
                        >
                          <Eye className="w-3 h-3" />
                        </button>
                        <button
                          onClick={() => handleDeleteDocument(doc.id, doc.original_filename)}
                          className="text-[#8E9893] hover:text-rose-600"
                          title="Remove"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Composer Input Box */}
              <div className="relative rounded-2xl border border-[#DDE2DE] bg-[#F7F7F4]/90 focus-within:bg-white focus-within:border-[#126D65] focus-within:ring-1 focus-within:ring-[#126D65] transition-all p-2 flex items-center gap-2 shadow-xs">
                {/* Attachment Button */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setIsAttachmentMenuOpen(!isAttachmentMenuOpen)}
                    className={`w-9 h-9 rounded-xl flex items-center justify-center transition-colors cursor-pointer ${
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
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg transition-colors text-left cursor-pointer"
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
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F7F7F4] rounded-lg transition-colors text-left mt-1 cursor-pointer"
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

                {/* Multiline auto-expanding textarea */}
                <textarea
                  ref={textareaRef}
                  rows={1}
                  value={inputText}
                  onChange={(e) => {
                    setInputText(e.target.value);
                    e.target.style.height = 'auto';
                    e.target.style.height = `${Math.min(e.target.scrollHeight, 120)}px`;
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      handleSendMessage();
                    }
                  }}
                  placeholder="Ask a follow-up question, upload a document or image..."
                  className="flex-1 bg-transparent text-xs sm:text-sm text-[#191D1B] placeholder-[#8E9893] outline-none resize-none max-h-32 leading-relaxed px-2 py-1"
                />

                {/* Voice Input Mic Button */}
                <button
                  type="button"
                  onClick={handleVoiceToggle}
                  className={`w-9 h-9 rounded-xl flex items-center justify-center transition-colors cursor-pointer ${
                    isListening 
                      ? 'bg-rose-500 text-white animate-pulse' 
                      : 'text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
                  }`}
                  title={isListening ? 'Listening...' : 'Voice input'}
                >
                  <Mic className="w-4 h-4" />
                </button>

                {/* Send Button (Solid Green Pill) */}
                <button
                  type="button"
                  onClick={() => handleSendMessage()}
                  disabled={!inputText.trim()}
                  className={`w-9 h-9 rounded-xl flex items-center justify-center transition-all ${
                    inputText.trim()
                      ? 'bg-[#126D65] hover:bg-[#104E49] text-white shadow-xs cursor-pointer'
                      : 'bg-[#F0F2EF] text-[#8E9893] cursor-not-allowed opacity-50'
                  }`}
                  title="Send Message (Enter)"
                >
                  <Send className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        </main>
      </div>

      {/* ========================================================= */}
      {/* MODALS & OVERLAYS (Preserved Underlying Architecture)      */}
      {/* ========================================================= */}
      <EditContextModal
        isOpen={isEditContextOpen}
        onClose={() => setIsEditContextOpen(false)}
        conversationId={activeConversationId}
        currentState={consultationState}
        onStateUpdated={(newState: ConsultationState) => setConsultationState(newState)}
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
                className="w-7 h-7 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] flex items-center justify-center cursor-pointer"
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
                className="px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg cursor-pointer"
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

export default ConsultationChat;