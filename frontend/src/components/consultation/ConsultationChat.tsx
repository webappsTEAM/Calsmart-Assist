import React, { useState, useEffect, useLayoutEffect, useRef, useCallback } from 'react';
import type {
  ConversationMessage,
  Visitor,
  VisitorSession,
  ConsultationState,
  GeneratedProposal,
  UploadedDocument,
  QueuedMessageItem,
  Product,
  MessageAttachment,
  ConversationCompletionResult,
  ProductScope,
  SolutionRecommendation,
} from '../../types';
import { api, formatExactExpiry, formatLocalTimestamp, formatRetentionCountdown } from '../../services/api';
import { ChatHistorySidebar } from './ChatHistorySidebar';
import { VisualInspectionCard } from './VisualInspectionCard';
import { VisualRepresentationCard } from './VisualRepresentationCard';
import { RelevantProductsCard } from './RelevantProductsCard';
import { SolutionRecommendations } from './SolutionRecommendations';
import { MarkdownRenderer } from './MarkdownRenderer';
import { splitClosingQuestion } from './closingQuestion';
import { useVoice } from './useVoice';
import { AutoSpeakOffer, MicButton, VoiceFixes, VoiceOptions, VoiceRecordingBar } from './VoiceComposer';
import { useAutoSpeak } from './autoSpeak';
import { EditContextModal } from './EditContextModal';
import { ImplementationPlanModal } from './ImplementationPlanModal';
import { ArchitectureModal } from './ArchitectureModal';
import { FilePreviewModal } from './FilePreviewModal';
import { ImageLightbox, AttachmentImageThumb } from './ImageLightbox';
import { CostChartViewer } from './CostChartViewer';
import { ProposalModal } from './ProposalModal';
import { MobileUploadModal } from './MobileUploadModal';
import { ProgressiveFollowUpModal } from './ProgressiveFollowUpModal';
import {
  isImageAttachment,
  isPdfAttachment,
  normalizeAttachmentToDocument,
  clearAttachmentMediaCache,
} from '../../utils/attachmentMedia';
import caldimLogoWhite from '../../assets/caldim_logo_white.png';
import caldimLogoDark from '../../assets/caldim_logo_dark.png';
import prodEnterpriseDesk from '../../assets/prod_enterprise_desk.jpg';
import {
  User,
  Send,
  Paperclip,
  Upload,
  QrCode,
  FileText,
  Sparkles,
  Eye,
  Trash2,
  Clock,
  AlertCircle,
  Bell,
  ChevronDown,
  Layers,
  FileSpreadsheet,
  X,
  Compass,
  LayoutGrid,
  TrendingUp,
  BookOpen,
  LogOut,
  Menu,
  Calendar,
  ThumbsUp,
  ThumbsDown,
  Copy,
  Check,
  CheckCheck,
  Share2,
  RefreshCw,
  ArrowDown,
  FolderOpen,
  Loader2,
  Image as ImageIcon,
  Target,
  Mail,
  Download,
  Smartphone,
  UserPlus,
  CheckCircle2,
  ShieldCheck,
  ArrowLeft,
} from 'lucide-react';

interface ConsultationChatProps {
  visitor: Visitor;
  session: VisitorSession;
  conversationId: string;
  initialGreeting?: string;
  expoName?: string;
  brandName?: string;
  onResetSession: () => void;
  onForceLogoutAfterErasure?: () => void;
  onSelectTab?: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
  onConversationChange?: (newConversationId: string) => void;
  onVisitorUpdated?: (updatedVisitor: Visitor) => void;
  /** Id of a just-created product introduction; spoken once if auto-speak is on. */
  productIntroId?: string;
}

const deduplicateMessages = (msgList: ConversationMessage[]): ConversationMessage[] => {
  const seenIds = new Set<string>();
  const result: ConversationMessage[] = [];

  for (const msg of msgList) {
    if (!msg || !msg.id) continue;
    if (seenIds.has(msg.id)) continue;
    seenIds.add(msg.id);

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

function toMessageAttachment(doc: UploadedDocument): MessageAttachment {
  return {
    id: doc.id,
    original_filename: doc.original_filename,
    file_type: doc.file_type,
    file_extension: doc.file_extension,
    file_size: doc.file_size,
    file_size_formatted: doc.file_size_formatted,
    is_image: doc.is_image,
    validation_status: doc.validation_status,
    processing_status: doc.processing_status,
    text_summary: doc.text_summary,
    extracted_text: doc.extracted_text,
    download_url: doc.download_url,
    created_at: doc.created_at,
  };
}

async function copyTextToClipboard(text: string): Promise<boolean> {
  if (!text) return false;
  if (typeof window !== 'undefined' && window.isSecureContext && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall through to execCommand fallback below
    }
  }

  try {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.setAttribute('readonly', '');
    textarea.style.position = 'fixed';
    textarea.style.top = '-9999px';
    textarea.style.left = '-9999px';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);

    const activeEl = document.activeElement as HTMLElement | null;
    textarea.focus();
    textarea.select();
    textarea.setSelectionRange(0, textarea.value.length);

    const copied = document.execCommand('copy');
    document.body.removeChild(textarea);
    if (activeEl && typeof activeEl.focus === 'function') {
      activeEl.focus({ preventScroll: true });
    }
    return copied;
  } catch {
    return false;
  }
}

function buildFormattedShareSummary(
  message: ConversationMessage,
  consultationState: ConsultationState | null,
  visitor: Visitor,
  eventName = '',
): string {
  const sections: string[] = ['CAL SmartAssist — Consultation Summary'];
  if (eventName) sections.push(`Event: ${eventName}`);
  const focus = consultationState?.current_focus || consultationState?.discovered_industry;
  if (visitor.company_name || focus) {
    const metaLine = [visitor.company_name, focus].filter(Boolean).join(' • ');
    if (metaLine) sections.push(`Context: ${metaLine}`);
  }
  sections.push('', message.content.trim());

  if (message.recommendations && message.recommendations.length > 0) {
    sections.push('', 'Recommended CALDIM Platforms:');
    for (const rec of message.recommendations) {
      const label = rec.fit_label ? ` (${rec.fit_label})` : '';
      const rationale = rec.rationale ? ` — ${rec.rationale}` : '';
      sections.push(`- ${rec.product_name}${label}${rationale}`);
    }
  }
  return sections.join('\n');
}

export const ConsultationChat: React.FC<ConsultationChatProps> = ({
  visitor,
  session,
  conversationId: initialConversationId,
  initialGreeting,
  expoName = 'CALDIM Exhibition',
  brandName = 'CAL SmartAssist',
  onResetSession,
  onForceLogoutAfterErasure,
  onSelectTab,
  onConversationChange,
  onVisitorUpdated,
  productIntroId,
}) => {
  const [activeConversationId, setActiveConversationId] = useState(initialConversationId);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [consultationState, setConsultationState] = useState<ConsultationState | null>(null);
  const [catalogProducts, setCatalogProducts] = useState<Product[]>([]);
  const [sidebarRefreshKey, setSidebarRefreshKey] = useState(0);

  // Mobile/portrait-tablet sidebar drawer state
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  // Attachments & Upload State
  const [attachedDocuments, setAttachedDocuments] = useState<UploadedDocument[]>([]);
  const [pendingAttachments, setPendingAttachments] = useState<UploadedDocument[]>([]);
  const [isUploadingFiles, setIsUploadingFiles] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [isFilesDrawerOpen, setIsFilesDrawerOpen] = useState(false);
  const [isAttachmentMenuOpen, setIsAttachmentMenuOpen] = useState(false);
  const [isMobileUploadOpen, setIsMobileUploadOpen] = useState(false);
  const desktopFileInputRef = useRef<HTMLInputElement>(null);
  const attachmentMenuRef = useRef<HTMLDivElement>(null);

  // Header Popovers
  const [isProfileDropdownOpen, setIsProfileDropdownOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const profileDropdownRef = useRef<HTMLDivElement>(null);
  const notificationsRef = useRef<HTMLDivElement>(null);

  // Modals & Previews
  const [isEditContextOpen, setIsEditContextOpen] = useState(false);
  const [isPlanModalOpen, setIsPlanModalOpen] = useState(false);
  const [isArchitectureOpen, setIsArchitectureOpen] = useState(false);
  const [isBenefitsModalOpen, setIsBenefitsModalOpen] = useState(false);
  const [previewDocument, setPreviewDocument] = useState<UploadedDocument | null>(null);
  const [lightboxState, setLightboxState] = useState<{
    isOpen: boolean;
    images: UploadedDocument[];
    index: number;
  }>({ isOpen: false, images: [], index: 0 });
  const [isProposalModalOpen, setIsProposalModalOpen] = useState(false);
  const [proposal, setProposal] = useState<GeneratedProposal | null>(null);
  const [generatingProposal, setGeneratingProposal] = useState(false);
  const [isFollowUpModalOpen, setIsFollowUpModalOpen] = useState(false);
  const [submittingFollowUpDecision, setSubmittingFollowUpDecision] = useState(false);
  const [completionResult, setCompletionResult] = useState<ConversationCompletionResult | null>(null);
  const [isCompleting, setIsCompleting] = useState(false);
  const [uploadPolicy, setUploadPolicy] = useState<{
    retention_hours: number;
    retention_days: number;
    notice_text: string;
    max_upload_size_mb: number;
  } | null>(null);
  const [isPrivacyModalOpen, setIsPrivacyModalOpen] = useState(false);
  const [privacyConsents, setPrivacyConsents] = useState<Record<string, boolean>>({});
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [privacyConfirmErase, setPrivacyConfirmErase] = useState(false);

  // Message interaction states
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [sharedMsgId, setSharedMsgId] = useState<string | null>(null);
  const [shareMenuMsgId, setShareMenuMsgId] = useState<string | null>(null);
  const shareMenuRef = useRef<HTMLDivElement>(null);
  const [feedbackSavingId, setFeedbackSavingId] = useState<string | null>(null);
  const [regeneratingMsgId, setRegeneratingMsgId] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<{
    msgId: string;
    tone: 'success' | 'error';
    text: string;
  } | null>(null);
  const actionNoticeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const voiceDraftRef = useRef(false);
  // Dictation writes into the real chat input; the hook never overwrites the user's own edits.
  const inputTextRef = useRef('');
  useLayoutEffect(() => { inputTextRef.current = inputText; }, [inputText]);
  const voice = useVoice(session.session_token || '', activeConversationId, {
    get: () => inputTextRef.current,
    set: (value) => { voiceDraftRef.current = true; inputTextRef.current = value; setInputText(value); },
  });
  useEffect(() => {
    const area = textareaRef.current;
    if (!area) return;
    area.style.height = 'auto';
    area.style.height = `${Math.min(area.scrollHeight, 128)}px`;
  }, [inputText]);

  // Speech recognition

  // FIFO Queue state
  const [queueItems, setQueueItems] = useState<QueuedMessageItem[]>([]);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const queuePollingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Scroll management
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [isScrolledUp, setIsScrolledUp] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const currentConvIdRef = useRef(activeConversationId);
  const submittingRef = useRef(false);

  useEffect(() => () => {
    voiceDraftRef.current = false;
  }, [activeConversationId]);

  // Session-level "Automatically speak responses" (consented, keyed by message id).
  const autoSpeak = useAutoSpeak(session.session_token || '', activeConversationId, messages, voice);
  const autoSpeakRef = useRef(autoSpeak);
  autoSpeakRef.current = autoSpeak;
  // Unmount (logout, leaving the chat) never leaves audio playing.
  const stopPlaybackRef = useRef(voice.stopPlayback);
  stopPlaybackRef.current = voice.stopPlayback;
  useEffect(() => () => { stopPlaybackRef.current(); }, []);
  const allowSpeakOnce = autoSpeak.allowOnce;
  useEffect(() => { if (productIntroId) allowSpeakOnce(productIntroId); }, [productIntroId, allowSpeakOnce]);

  // Product-specific chat scope: authoritative from the backend conversation record.
  const [conversationProduct, setConversationProduct] = useState<ProductScope | null>(null);
  const [productError, setProductError] = useState('');
  const [closingMessage, setClosingMessage] = useState('');
  const [farewell, setFarewell] = useState('');
  useEffect(() => {
    let cancelled = false;
    setConversationProduct(null);
    api.getConversationDetail(activeConversationId)
      .then((detail) => { if (!cancelled) setConversationProduct(detail?.product || null); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [activeConversationId]);
  useEffect(() => {
    api.getActiveAccessMode().then((m) => setClosingMessage(m?.closing_message || '')).catch(() => {});
  }, []);

  // Load approved product catalog once for structured recommendations
  useEffect(() => {
    let cancelled = false;
    api
      .getProducts()
      .then((list) => {
        if (!cancelled && Array.isArray(list)) {
          setCatalogProducts(list);
        }
      })
      .catch((err) => {
        console.warn('Product catalog preload unavailable:', err);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Outside click / Escape dismissal for menus
  useEffect(() => {
    const handlePointerDown = (e: PointerEvent) => {
      const target = e.target as Node;
      if (profileDropdownRef.current && !profileDropdownRef.current.contains(target)) {
        setIsProfileDropdownOpen(false);
      }
      if (notificationsRef.current && !notificationsRef.current.contains(target)) {
        setIsNotificationsOpen(false);
      }
      if (attachmentMenuRef.current && !attachmentMenuRef.current.contains(target)) {
        setIsAttachmentMenuOpen(false);
      }
      if (shareMenuRef.current && !shareMenuRef.current.contains(target)) {
        setShareMenuMsgId(null);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsProfileDropdownOpen(false);
        setIsNotificationsOpen(false);
        setIsAttachmentMenuOpen(false);
        setShareMenuMsgId(null);
      }
    };
    document.addEventListener('pointerdown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  // Cleanup active queue timer and notice timer on unmount
  useEffect(() => {
    return () => {
      if (queuePollingRef.current) {
        clearInterval(queuePollingRef.current);
        queuePollingRef.current = null;
      }
      if (actionNoticeTimerRef.current) {
        clearTimeout(actionNoticeTimerRef.current);
        actionNoticeTimerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    setActiveConversationId(initialConversationId);
  }, [initialConversationId]);

  useEffect(() => {
    api.getUploadPolicy().then((p) => {
      if (p) setUploadPolicy(p);
    }).catch(() => {});
    const tok = session?.session_token;
    if (tok && !visitor.email_masked) {
      api.getVisitorProfile(tok).then((fresh) => {
        if (fresh?.id) {
          onVisitorUpdated?.({ ...visitor, ...fresh });
        }
      }).catch(() => {});
    }
  }, [session?.id]);

  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'smooth') => {
    messagesEndRef.current?.scrollIntoView({ behavior });
  }, []);

  const handleMessagesScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setIsScrolledUp(distanceFromBottom > 180);
  };

  useEffect(() => {
    if (!isScrolledUp) {
      scrollToBottom('smooth');
    }
  }, [messages.length, loading, isScrolledUp, scrollToBottom]);

  const pollQueueStatusRef = useRef<(convId: string) => Promise<void>>(async () => {});

  const pollQueueStatus = useCallback(async (convId: string) => {
    if (convId !== currentConvIdRef.current) return;
    try {
      const qStatus = await api.getConversationQueue(convId);
      if (convId !== currentConvIdRef.current) return;
      if (qStatus && Array.isArray(qStatus.items)) {
        setQueueItems(qStatus.items);

        const hasActive = qStatus.items.some(
          (it) => it.status === 'queued' || it.status === 'processing'
        );
        if (hasActive) {
          const updatedMsgs = await api.getConversationMessages(convId).catch(() => []);
          if (convId === currentConvIdRef.current && updatedMsgs && updatedMsgs.length > 0) {
            setMessages(deduplicateMessages(updatedMsgs));
          }

          if (!queuePollingRef.current) {
            queuePollingRef.current = setInterval(() => {
              pollQueueStatusRef.current(convId);
            }, 1000);
          }
        } else {
          if (queuePollingRef.current) {
            clearInterval(queuePollingRef.current);
            queuePollingRef.current = null;
          }
          const [updatedMsgs, updatedSt] = await Promise.all([
            api.getConversationMessages(convId).catch(() => []),
            api.getConsultationState(convId).catch(() => null),
          ]);
          if (convId === currentConvIdRef.current) {
            if (updatedMsgs && updatedMsgs.length > 0) {
              setMessages(deduplicateMessages(updatedMsgs));
            }
            if (updatedSt) {
              setConsultationState(updatedSt);
            }
            setSidebarRefreshKey((k) => k + 1);
          }
        }
      }
    } catch (err) {
      console.error('Queue poll error:', err);
    }
  }, []);

  useEffect(() => {
    pollQueueStatusRef.current = pollQueueStatus;
  }, [pollQueueStatus]);

  const loadConversationData = useCallback(
    async (convId: string) => {
      try {
        setLoading(true);
        const [msgs, st, docs] = await Promise.all([
          api.getConversationMessages(convId).catch(() => []),
          api.getConsultationState(convId).catch(() => null),
          api.getConversationDocuments(convId).catch(() => []),
        ]);

        if (convId !== currentConvIdRef.current) return;

        let combinedMsgs = deduplicateMessages(msgs || []);
        if (combinedMsgs.length === 0 && (initialGreeting || visitor.full_name)) {
          const isAnonVisitor =
            visitor.visitor_mode === 'anonymous' || visitor.full_name === 'Expo Visitor';
          const greetingText =
            initialGreeting ||
            (isAnonVisitor
              ? "Hi there! Welcome to CAL SmartAssist. Feel free to ask anything—I'm happy to help you explore our platforms, bounce around ideas, or answer any questions."
              : `Hi ${visitor.full_name}! Welcome to CAL SmartAssist. Feel free to share what you're curious about or working on today.`);
          const initialBotMsg: ConversationMessage = {
            id: `initial-${convId}`,
            role: 'assistant',
            content: greetingText,
            is_initial_greeting: true,
            created_at: new Date().toISOString(),
          };
          combinedMsgs = [initialBotMsg];
        }

        autoSpeakRef.current.baseline(convId, combinedMsgs);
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
    },
    [initialGreeting, pollQueueStatus, visitor.full_name]
  );

  useEffect(() => {
    currentConvIdRef.current = activeConversationId;
    if (queuePollingRef.current) {
      clearInterval(queuePollingRef.current);
      queuePollingRef.current = null;
    }
    loadConversationData(activeConversationId);
  }, [activeConversationId, loadConversationData]);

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

  const handleDeclineFollowUp = async () => {
    try {
      setSubmittingFollowUpDecision(true);
      await api.submitFollowUpDecision(activeConversationId, 'decline');
      setConsultationState((prev) =>
        prev ? { ...prev, follow_up_offer_state: 'declined' } : prev
      );
    } catch (err) {
      console.error('Failed to decline follow-up:', err);
    } finally {
      setSubmittingFollowUpDecision(false);
    }
  };

  const handleCompleteConsultation = async () => {
    try {
      setIsCompleting(true);
      const res = await api.completeConsultation(activeConversationId);
      setCompletionResult(res);
      setConsultationState((prev) =>
        prev
          ? {
              ...prev,
              completion_state: res.completion_state,
              follow_up_offer_state: res.follow_up_offer_state,
            }
          : prev
      );
      setSidebarRefreshKey((k) => k + 1);
    } catch (err) {
      console.error('Failed to complete consultation:', err);
    } finally {
      setIsCompleting(false);
    }
  };

  const handleSelectConversation = (newId: string) => {
    if (newId === activeConversationId) return;
    voice.cancel(); voice.stopPlayback();
    voiceDraftRef.current = false;
    setMessages([]);
    setConsultationState(null);
    setCompletionResult(null);
    setAttachedDocuments([]);
    setPendingAttachments([]);
    setUploadError(null);
    setQueueItems([]);
    setInputText('');
    setIsScrolledUp(false);
    currentConvIdRef.current = newId;
    setActiveConversationId(newId);
    onConversationChange?.(newId);
  };

  const handleNewChat = async () => {
    voice.cancel(); voice.stopPlayback();
    voiceDraftRef.current = false;
    try {
      setLoading(true);
      setMessages([]);
      setConsultationState(null);
      setCompletionResult(null);
      setAttachedDocuments([]);
      setPendingAttachments([]);
      setUploadError(null);
      setQueueItems([]);
      setInputText('');
      setIsScrolledUp(false);

      const res = await api.createConversation(session.id, 'New Consultation');
      if (res && res.conversation_id) {
        currentConvIdRef.current = res.conversation_id;
        setActiveConversationId(res.conversation_id);
        onConversationChange?.(res.conversation_id);
        setSidebarRefreshKey((k) => k + 1);
      }
    } catch (err) {
      console.error('Failed to create new conversation:', err);
    } finally {
      setLoading(false);
    }
  };

  const scopedProduct: ProductScope | null =
    conversationProduct || messages.find((m) => m.product_scope)?.product_scope || null;

  /** Opens (or resumes) a product chat; never changes the product of the current conversation. */
  const handleOpenProductChat = async (productId: string) => {
    voice.cancel(); voice.stopPlayback();
    setProductError('');
    try {
      const res = await api.openProductChat(productId);
      if (!res.resumed && res.initial_message?.id) autoSpeak.allowOnce(res.initial_message.id);
      setSidebarRefreshKey((k) => k + 1);
      if (res.conversation_id !== activeConversationId) handleSelectConversation(res.conversation_id);
    } catch (err) {
      setProductError(err instanceof Error ? err.message : 'This product chat is not available right now.');
    }
  };

  /** Returns from a product chat to the visitor's general consultation. */
  const handleBackToConsultation = async () => {
    voice.cancel(); voice.stopPlayback();
    try {
      const list = await api.getConversations({ page_size: 30 });
      const general = (list?.results || []).find((c) => !c.product && c.status === 'active');
      if (general) { handleSelectConversation(general.id); return; }
    } catch { /* fall through to a new consultation */ }
    await handleNewChat();
  };

  const handleCloseProductChat = () => {
    voice.cancel(); voice.stopPlayback();
    if (onSelectTab) onSelectTab('showcase');
    else void handleBackToConsultation();
  };

  /** Explicit finish: speak the event closing message once (bounded), then end the session. */
  const [finishing, setFinishing] = useState(false);
  const handleFinishConsultation = async () => {
    if (finishing) return;
    setFinishing(true);
    voice.cancel(); voice.stopPlayback();
    try {
      if (closingMessage) {
        setFarewell(closingMessage);
        if (autoSpeak.enabled) await autoSpeak.speakClosing(closingMessage);
      }
    } finally {
      voice.stopPlayback();
      setFinishing(false);
      onResetSession();
    }
  };

  const handleSendMessage = async (
    textToSend?: string,
    options?: { originatingMessageId?: string; selectedSuggestion?: string }
  ) => {
    if (submittingRef.current) return;
    const rawText = (textToSend !== undefined ? textToSend : inputText).trim();
    const stagedDocs = textToSend === undefined ? [...pendingAttachments] : [];

    if (!rawText && stagedDocs.length === 0) return;
    submittingRef.current = true;
    const conversationId = activeConversationId;
    const idempotencyKey = crypto.randomUUID();
    if (textToSend === undefined) voiceDraftRef.current = false;

    const finalText =
      rawText ||
      `Please review the attached ${stagedDocs.length === 1 ? 'file' : `${stagedDocs.length} files`} (${stagedDocs
        .map((d) => d.original_filename)
        .join(', ')}) and provide operational analysis and relevant CALDIM product recommendations.`;

    if (textToSend === undefined) {
      setInputText('');
      setPendingAttachments([]);
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto';
      }
    }

    const currentMaxSeq = Math.max(
      ...messages.map((m) => m.sequence_number || 0),
      ...queueItems.map((q) => q.sequence_number || 0),
      0
    );
    const nextSeq = currentMaxSeq + 1;
    const tempId = `temp-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;

    const hasActiveQueue = queueItems.some(
      (it) => it.status === 'queued' || it.status === 'processing'
    );
    const initialStatus = hasActiveQueue ? 'queued' : 'processing';

    const tempUserMsg: ConversationMessage = {
      id: tempId,
      role: 'user',
      content: finalText,
      sequence_number: nextSeq,
      queue_status: initialStatus,
      created_at: new Date().toISOString(),
      user_attachments: stagedDocs.map(toMessageAttachment),
    };

    setIsScrolledUp(false);
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const attachmentPayload = stagedDocs.map((d) => ({
        id: d.id,
        original_filename: d.original_filename,
      }));
      const res = await api.sendMessage(
        conversationId,
        finalText,
        attachmentPayload,
        idempotencyKey,
        6.0,
        options
      );

      if (currentConvIdRef.current !== conversationId) return;

      if (res.status === 201 && res.data?.id) {
        const assistantReply: ConversationMessage = res.data;
        setMessages((prev) => {
          const updated = prev.map((m) =>
            m.id === tempId
              ? {
                  ...m,
                  id: assistantReply.user_message_id || m.id,
                  queue_status: assistantReply.queue_status === 'failed' ? 'failed' as const : 'completed' as const,
                }
              : m
          );
          return deduplicateMessages([...updated, assistantReply]);
        });

        const updatedState = await api
          .getConsultationState(conversationId)
          .catch(() => null);
        if (currentConvIdRef.current !== conversationId) return;
        if (updatedState) setConsultationState(updatedState);

        setSidebarRefreshKey((k) => k + 1);
        pollQueueStatus(conversationId);
      } else if (res.status === 202) {
        const queuedInfo = res.data;
        setMessages((prev) =>
          prev.map((m) => {
            if (m.id === tempId) {
              return {
                ...m,
                id: queuedInfo.user_message?.id || m.id,
                sequence_number: queuedInfo.sequence_number || m.sequence_number,
                queue_status: queuedInfo.status || 'queued',
                queued_id: queuedInfo.queued_id,
              };
            }
            return m;
          })
        );

        pollQueueStatus(conversationId);
      } else {
        setMessages((prev) =>
          prev.map((m) => (m.id === tempId ? { ...m, queue_status: 'failed' as const } : m))
        );
      }
    } catch (err) {
      console.error('Message failed:', err);
      if (currentConvIdRef.current !== conversationId) return;
      setMessages((prev) =>
        prev.map((m) => (m.id === tempId ? { ...m, queue_status: 'failed' as const } : m))
      );
    } finally {
      submittingRef.current = false;
    }
  };

  const handleDesktopFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    try {
      setIsUploadingFiles(true);
      setUploadError(null);
      const sessionRes = await api.createUploadSession(activeConversationId);
      if (sessionRes.success) {
        const uploadRes = await api.uploadFiles(
          sessionRes.session_id,
          sessionRes.raw_token,
          Array.from(files)
        );
        if (uploadRes.success && Array.isArray(uploadRes.documents)) {
          setAttachedDocuments((prev) => {
            const ids = new Set(prev.map((d) => d.id));
            const uniqueNew = uploadRes.documents.filter((d) => !ids.has(d.id));
            return [...prev, ...uniqueNew];
          });
          setPendingAttachments((prev) => {
            const ids = new Set(prev.map((d) => d.id));
            const uniqueNew = uploadRes.documents.filter((d) => !ids.has(d.id));
            return [...prev, ...uniqueNew];
          });
        } else {
          setUploadError('Upload succeeded without file metadata. Please refresh or retry.');
        }
      } else {
        setUploadError('Unable to initialize upload session. Please verify your session.');
      }
    } catch (err: any) {
      console.error('Desktop upload failed:', err);
      setUploadError(err?.message || 'File upload failed. Check file size and format.');
    } finally {
      setIsUploadingFiles(false);
      setIsAttachmentMenuOpen(false);
      if (e.target) e.target.value = '';
    }
  };

  const handleUnstagePendingAttachment = (docId: string) => {
    setPendingAttachments((prev) => prev.filter((d) => d.id !== docId));
  };

  const handleDeleteConversationDocument = async (docId: string) => {
    try {
      await api.deleteDocumentDirect(docId);
      setAttachedDocuments((prev) => prev.filter((d) => d.id !== docId));
      setPendingAttachments((prev) => prev.filter((d) => d.id !== docId));
    } catch (err) {
      console.error('Failed to delete document:', err);
      setUploadError('Could not remove file from server.');
    }
  };

  const handleOpenAttachmentPreview = (
    att: UploadedDocument | MessageAttachment,
    siblingAttachments: Array<UploadedDocument | MessageAttachment>
  ) => {
    const normalized = normalizeAttachmentToDocument(att);
    if (isImageAttachment(normalized)) {
      const imageDocs = siblingAttachments
        .filter((item) => isImageAttachment(item))
        .map(normalizeAttachmentToDocument);
      const targetList = imageDocs.length > 0 ? imageDocs : [normalized];
      const idx = Math.max(
        0,
        targetList.findIndex((img) => img.id === normalized.id)
      );
      setLightboxState({ isOpen: true, images: targetList, index: idx });
    } else {
      setPreviewDocument(normalized);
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

  const showActionNotice = useCallback(
    (msgId: string, tone: 'success' | 'error', text: string) => {
      setActionNotice({ msgId, tone, text });
      if (actionNoticeTimerRef.current) {
        clearTimeout(actionNoticeTimerRef.current);
      }
      actionNoticeTimerRef.current = setTimeout(() => {
        setActionNotice((curr) => (curr?.msgId === msgId ? null : curr));
      }, 2600);
    },
    []
  );

  const handleFeedback = async (
    messageId: string,
    clicked: 'helpful' | 'not_helpful',
    currentFeedback?: 'helpful' | 'not_helpful' | null
  ) => {
    if (messageId.startsWith('initial-') || messageId.startsWith('temp-') || feedbackSavingId === messageId) {
      return;
    }
    const nextValue = currentFeedback === clicked ? null : clicked;
    const prevValue = currentFeedback ?? null;

    setMessages((prev) =>
      prev.map((m) => (m.id === messageId ? { ...m, feedback: nextValue } : m))
    );

    try {
      setFeedbackSavingId(messageId);
      const res = await api.submitMessageFeedback(activeConversationId, messageId, nextValue);
      const confirmed = res?.message_feedback ? res.message_feedback.feedback : nextValue;
      setMessages((prev) =>
        prev.map((m) => (m.id === messageId ? { ...m, feedback: confirmed ?? null } : m))
      );
      showActionNotice(
        messageId,
        'success',
        confirmed === 'helpful'
          ? 'Marked helpful'
          : confirmed === 'not_helpful'
            ? 'Feedback noted'
            : 'Feedback cleared'
      );
    } catch (err: any) {
      console.error('Failed to persist feedback:', err);
      setMessages((prev) =>
        prev.map((m) => (m.id === messageId ? { ...m, feedback: prevValue } : m))
      );
      showActionNotice(
        messageId,
        'error',
        err?.message || 'Unable to save feedback. Please try again.'
      );
    } finally {
      setFeedbackSavingId(null);
    }
  };

  const handleCopyMessage = async (messageId: string, content: string) => {
    const ok = await copyTextToClipboard(content);
    if (ok) {
      setCopiedMsgId(messageId);
      showActionNotice(messageId, 'success', 'Copied to clipboard');
      setTimeout(() => {
        setCopiedMsgId((curr) => (curr === messageId ? null : curr));
      }, 2000);
    } else {
      showActionNotice(
        messageId,
        'error',
        'Clipboard access was blocked by the browser.'
      );
    }
  };

  const markMessageShared = (messageId: string, noticeText: string) => {
    setSharedMsgId(messageId);
    setShareMenuMsgId(null);
    showActionNotice(messageId, 'success', noticeText);
    setTimeout(() => {
      setSharedMsgId((curr) => (curr === messageId ? null : curr));
    }, 2200);
  };

  const handleShareCopySummary = async (message: ConversationMessage) => {
    const summary = buildFormattedShareSummary(message, consultationState, visitor, expoName);
    const ok = await copyTextToClipboard(summary);
    if (ok) {
      markMessageShared(message.id, 'Share summary copied');
    } else {
      showActionNotice(message.id, 'error', 'Unable to copy summary to clipboard.');
    }
  };

  const handleShareEmail = (message: ConversationMessage) => {
    const summary = buildFormattedShareSummary(message, consultationState, visitor, expoName);
    const subject = encodeURIComponent(
      `CAL SmartAssist — ${consultationState?.current_focus || 'Consultation Summary'}`
    );
    const truncatedBody =
      summary.length > 1600 ? `${summary.slice(0, 1597)}...` : summary;
    const body = encodeURIComponent(truncatedBody);
    const recipient = visitor.email ? encodeURIComponent(visitor.email) : '';
    window.location.href = `mailto:${recipient}?subject=${subject}&body=${body}`;
    markMessageShared(message.id, 'Email draft opened');
  };

  const handleShareDownload = (message: ConversationMessage) => {
    try {
      const summary = buildFormattedShareSummary(message, consultationState, visitor, expoName);
      const blob = new Blob([summary], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `caldim-consultation-${new Date().toISOString().slice(0, 10)}.txt`;
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      markMessageShared(message.id, 'Summary downloaded');
    } catch {
      showActionNotice(message.id, 'error', 'Unable to download summary file.');
    }
  };

  const handleShareNative = async (message: ConversationMessage) => {
    if (typeof navigator === 'undefined' || typeof navigator.share !== 'function') {
      await handleShareCopySummary(message);
      return;
    }
    const shareText = buildFormattedShareSummary(message, consultationState, visitor, expoName);
    try {
      await navigator.share({
        title: 'CAL SmartAssist Recommendation',
        text: shareText,
      });
      markMessageShared(message.id, 'Shared via device');
    } catch (err: any) {
      if (err?.name === 'AbortError') {
        setShareMenuMsgId(null);
        return;
      }
      // Fall back to copying summary when OS share fails/unavailable in context
      await handleShareCopySummary(message);
    }
  };

  const handleRegenerateResponse = async (message: ConversationMessage) => {
    if (loading || regeneratingMsgId || activeQueueCount > 0) return;
    if (message.id.startsWith('initial-') || message.id.startsWith('temp-')) return;

    const targetConvId = activeConversationId;
    setShareMenuMsgId(null);
    setRegeneratingMsgId(message.id);

    try {
      const updatedMsg = await api.regenerateMessage(targetConvId, message.id);
      if (currentConvIdRef.current !== targetConvId) return;

      setMessages((prev) =>
        prev.map((m) =>
          m.id === message.id
            ? {
                ...m,
                ...updatedMsg,
                feedback: updatedMsg.feedback ?? null,
              }
            : m
        )
      );

      const updatedState = await api.getConsultationState(targetConvId).catch(() => null);
      if (updatedState && currentConvIdRef.current === targetConvId) {
        setConsultationState(updatedState);
      }
      setSidebarRefreshKey((k) => k + 1);
      showActionNotice(message.id, 'success', 'Response regenerated');
    } catch (err: any) {
      console.error('Failed to regenerate response:', err);
      showActionNotice(
        message.id,
        'error',
        err?.message || 'Could not regenerate response. Please try again.'
      );
    } finally {
      setRegeneratingMsgId((curr) => (curr === message.id ? null : curr));
    }
  };

  const handleResetAll = () => {
    clearAttachmentMediaCache();
    voice.cancel(); voice.stopPlayback();
    onResetSession();
  };

  const activeQueueCount = queueItems.filter(
    (it) => it.status === 'queued' || it.status === 'processing'
  ).length;

  return (
    <div className="flex flex-col h-screen w-full bg-[#F7F9F7] overflow-hidden select-text font-sans antialiased text-[#191D1B]">
      {/* ========================================================= */}
      {/* FULL-WIDTH DARK EMERALD APPLICATION HEADER                */}
      {/* ========================================================= */}
      <header className="h-15 sm:h-16 w-full bg-gradient-to-r from-[#05291E] via-[#0A4131] to-[#0D513E] border-b border-white/10 px-3 sm:px-5 lg:px-6 flex items-center justify-between shrink-0 z-30 select-none relative overflow-visible">
        {/* Subtle Flowing Emerald Wave Texture */}
        <svg
          aria-hidden="true"
          viewBox="0 0 1200 80"
          preserveAspectRatio="none"
          className="absolute inset-0 w-full h-full pointer-events-none opacity-35"
        >
          <path
            d="M420 75 C 620 20, 820 85, 1200 18"
            fill="none"
            stroke="#34A37E"
            strokeWidth="1.5"
          />
          <path
            d="M520 78 C 720 35, 920 65, 1200 42"
            fill="none"
            stroke="#5CD0A8"
            strokeWidth="1"
            opacity="0.6"
          />
        </svg>

        {/* Left: Sidebar Trigger (mobile/portrait), Official White CALDIM Logo + Identity */}
        <div className="flex items-center gap-2.5 sm:gap-3.5 relative z-10 min-w-0">
          <button
            type="button"
            onClick={() => setIsMobileSidebarOpen(true)}
            aria-label="Open Chat History"
            className="lg:hidden w-11 h-11 rounded-xl bg-white/10 hover:bg-white/20 text-white flex items-center justify-center transition-colors cursor-pointer shrink-0"
          >
            <Menu className="w-5 h-5" />
          </button>

          <button
            type="button"
            onClick={() => onSelectTab?.('showcase')}
            className="flex items-center gap-2 shrink-0 cursor-pointer focus:outline-none"
            title="CALDIM Solutions"
          >
            <img
              src={caldimLogoWhite}
              alt="CALDIM"
              className="h-6 sm:h-7 w-auto object-contain"
            />
            <span className="font-extrabold text-base sm:text-lg text-white tracking-tight">
              CALDIM
            </span>
          </button>

          <div className="h-6 w-px bg-white/25 mx-0.5 hidden sm:block shrink-0" />

          <div className="hidden sm:flex flex-col min-w-0">
            <h1 className="text-xs sm:text-sm font-bold text-white leading-tight truncate">
              {brandName.replace(/^CALDIM\s+/i, '') || 'CAL SmartAssist'}
            </h1>
            <p className="text-[10.5px] sm:text-[11px] text-white/75 leading-tight truncate">
              Industrial Technology &amp; Operations Advisor
            </p>
          </div>
        </div>

        {/* Right: Expo Event Pill, Live Indicator, Notifications, Visitor Profile */}
        <div className="flex items-center gap-1.5 sm:gap-2.5 relative z-10 shrink-0">
          <div className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white/10 border border-white/15 text-white text-xs font-medium">
            <Calendar className="w-3.5 h-3.5 text-[#7AE0BC]" />
            <span>{session.expo_event_name || expoName}</span>
          </div>

          <div className="hidden xl:flex items-center gap-1.5 px-2.5 py-1.5 rounded-full bg-[#135C46] border border-[#2D8D6F]/60 text-[#DDF5E8] text-[11px] font-semibold">
            <span className="w-2 h-2 rounded-full bg-[#52DFAA] animate-pulse" />
            <span>Live</span>
          </div>

          {/* Notification Bell Popover */}
          <div className="relative" ref={notificationsRef}>
            <button
              type="button"
              onClick={() => setIsNotificationsOpen((o) => !o)}
              aria-label="Session notifications"
              className="w-11 h-11 rounded-full text-white/90 hover:text-white hover:bg-white/12 flex items-center justify-center transition-colors relative cursor-pointer"
            >
              <Bell className="w-4 h-4" />
              {attachedDocuments.length > 0 && (
                <span className="w-2 h-2 rounded-full bg-[#64E3B3] absolute top-2.5 right-2.5" />
              )}
            </button>

            {isNotificationsOpen && (
              <div className="absolute right-0 top-12 w-80 bg-white border border-[#DDE2DE] rounded-xl shadow-xl p-3 z-50 text-[#191D1B]">
                <div className="flex items-center justify-between pb-2 border-b border-[#EEF1EE]">
                  <span className="text-xs font-bold">Session Activity &amp; Status</span>
                  <span className="text-[10.5px] font-semibold px-2 py-0.5 rounded-full bg-[#E9F5EE] text-[#0B3D2E]">
                    Connected
                  </span>
                </div>
                <div className="py-2.5 space-y-2 text-xs">
                  <div className="p-2.5 rounded-lg bg-[#F6F8F6] border border-[#E5EAE6]">
                    <div className="font-semibold text-[#191D1B]">
                      {session.expo_event_name || expoName} Live Session
                    </div>
                    <div className="text-[11px] text-[#5E6763] mt-0.5">
                      Session Day {session.expo_day_number || 1} active for {visitor.company_name}.
                    </div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#F6F8F6] border border-[#E5EAE6]">
                    <div className="font-semibold text-[#191D1B]">
                      Document Ingestion ({attachedDocuments.length})
                    </div>
                    <div className="text-[11px] text-[#5E6763] mt-0.5">
                      {attachedDocuments.length > 0
                        ? `${attachedDocuments.length} file(s) attached to this consultation.`
                        : 'Upload PDF specs, spreadsheets, or plant photos via the paperclip menu.'}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Visitor Profile Dropdown */}
          <div className="relative" ref={profileDropdownRef}>
            <button
              type="button"
              onClick={() => setIsProfileDropdownOpen((o) => !o)}
              className="min-h-[44px] flex items-center gap-2 pl-1.5 pr-2.5 py-1 rounded-full bg-white/10 hover:bg-white/18 border border-white/15 transition-colors cursor-pointer"
            >
              <div className="w-8 h-8 rounded-full bg-white text-[#0B3D2E] flex items-center justify-center font-bold text-xs shrink-0">
                {visitor.full_name?.charAt(0).toUpperCase() || 'V'}
              </div>
              <span className="text-xs font-semibold text-white max-w-[130px] md:max-w-[190px] truncate hidden sm:inline">
                {visitor.full_name} ({visitor.company_name})
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-white/80" />
            </button>

            {isProfileDropdownOpen && (
              <div className="absolute right-0 top-12 w-72 bg-white border border-[#DDE2DE] rounded-xl shadow-xl p-2 z-50 text-[#191D1B]">
                <div className="p-3 border-b border-[#EEF1EE] bg-[#F6F8F6] rounded-lg mb-1">
                  <div className="font-bold text-xs text-[#191D1B]">{visitor.full_name}</div>
                  <div className="text-[11px] text-[#5E6763] truncate">
                    {visitor.company_name} • {visitor.industry || 'Industrial Operations'}
                  </div>
                  <div className="text-[10px] text-[#6E7873] mt-1">
                    Session Day {session.expo_day_number || 1} • {visitor.designation || 'Visitor'}
                  </div>
                </div>

                <div className="space-y-0.5 py-1">
                  <button
                    type="button"
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      setIsEditContextOpen(true);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer"
                  >
                    <Target className="w-4 h-4 text-[#0B3D2E]" />
                    <span>Edit Consultation Focus</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      setIsPlanModalOpen(true);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer"
                  >
                    <Compass className="w-4 h-4 text-[#0B3D2E]" />
                    <span>View Implementation Plan</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      setIsArchitectureOpen(true);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer"
                  >
                    <Layers className="w-4 h-4 text-[#0B3D2E]" />
                    <span>View Architecture Blueprint</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      handleGenerateProposal();
                    }}
                    disabled={generatingProposal}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer disabled:opacity-50"
                  >
                    <FileText className="w-4 h-4 text-[#0B3D2E]" />
                    <span>
                      {generatingProposal ? 'Generating Proposal...' : 'Executive Solution Proposal'}
                    </span>
                  </button>

                  {visitor.visitor_mode === 'anonymous' && (
                    <button
                      type="button"
                      onClick={() => {
                        setIsProfileDropdownOpen(false);
                        setIsFollowUpModalOpen(true);
                      }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#0B3D2E] hover:bg-[#E9F5EE] rounded-lg text-left cursor-pointer"
                    >
                      <UserPlus className="w-4 h-4 text-[#126D65]" />
                      <span>Request Specialist Follow-Up</span>
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => {
                      setIsProfileDropdownOpen(false);
                      handleCompleteConsultation();
                    }}
                    disabled={isCompleting}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#0B3D2E] hover:bg-[#E9F5EE] rounded-lg text-left cursor-pointer disabled:opacity-50"
                  >
                    <CheckCircle2 className="w-4 h-4 text-[#126D65]" />
                    <span>{isCompleting ? 'Completing...' : 'Complete Consultation'}</span>
                  </button>
                </div>

                {onSelectTab && (
                  <>
                    <div className="h-px bg-[#EEF1EE] my-1" />
                    <div className="space-y-0.5 py-1">
                      <button
                        type="button"
                        onClick={() => {
                          setIsProfileDropdownOpen(false);
                          onSelectTab('showcase');
                        }}
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#4E5A54] hover:text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer"
                      >
                        <LayoutGrid className="w-4 h-4 text-[#126D65]" />
                        <span>Product Showcase</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => {
                          setIsProfileDropdownOpen(false);
                          onSelectTab('dashboard');
                        }}
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#4E5A54] hover:text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer"
                      >
                        <TrendingUp className="w-4 h-4 text-[#126D65]" />
                        <span>Staff Command Center</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => {
                          setIsProfileDropdownOpen(false);
                          onSelectTab('knowledge');
                        }}
                        className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#4E5A54] hover:text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer"
                      >
                        <BookOpen className="w-4 h-4 text-[#126D65]" />
                        <span>Knowledge Base Admin</span>
                      </button>
                    </div>
                  </>
                )}

                <div className="h-px bg-[#EEF1EE] my-1" />

                <button
                  type="button"
                  onClick={() => {
                    setIsProfileDropdownOpen(false);
                    setPrivacyConfirmErase(false);
                    setIsPrivacyModalOpen(true);
                    api.getPrivacyConsents().then((res) => {
                      const map: Record<string, boolean> = {};
                      for (const c of res?.consents || []) {
                        map[c.consent_type] = Boolean(c.is_granted);
                      }
                      setPrivacyConsents(map);
                    }).catch(() => {});
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F3F6F3] rounded-lg text-left cursor-pointer"
                >
                  <ShieldCheck className="w-4 h-4 text-[#126D65]" />
                  <span>Privacy &amp; Data Rights</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setIsProfileDropdownOpen(false);
                    handleResetAll();
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-50 rounded-lg text-left cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                  <span>End Session &amp; Reset Kiosk</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* ========================================================= */}
      {/* WORKSPACE: SIDEBAR + INDEPENDENTLY SCROLLABLE CHAT STREAM */}
      {/* ========================================================= */}
      <div className="flex-1 flex w-full overflow-hidden min-h-0 relative">
        {/* Desktop & Landscape Tablet Persistent Sidebar */}
        <div className="hidden lg:flex h-full shrink-0">
          <ChatHistorySidebar
            currentConversationId={activeConversationId}
            visitorId={visitor.id}
            refreshTrigger={sidebarRefreshKey}
            onSelectConversation={handleSelectConversation}
            onNewChat={handleNewChat}
            onSelectTab={onSelectTab}
          />
        </div>

        {/* Mobile & Portrait Tablet Slide-Over Drawer Sidebar */}
        {isMobileSidebarOpen && (
          <div className="lg:hidden fixed inset-0 z-50 flex">
            <div
              onClick={() => setIsMobileSidebarOpen(false)}
              className="fixed inset-0 bg-black/45 backdrop-blur-2xs"
            />
            <div className="relative z-10 h-full max-w-[85vw]">
              <ChatHistorySidebar
                currentConversationId={activeConversationId}
                visitorId={visitor.id}
                refreshTrigger={sidebarRefreshKey}
                onSelectConversation={handleSelectConversation}
                onNewChat={handleNewChat}
                onSelectTab={onSelectTab}
                isCollapsed={false}
                isMobileOpen={true}
                onCloseMobile={() => setIsMobileSidebarOpen(false)}
              />
            </div>
          </div>
        )}

        {/* Central Chat Area */}
        <main className="flex-1 flex flex-col h-full overflow-hidden min-w-0 relative bg-[#F6F8F6]">
          {scopedProduct && (
            <div role="region" aria-label="Product chat" className="shrink-0 border-b border-[#DDE2DE] bg-white px-4 sm:px-6 lg:px-8 py-2">
              <div className="max-w-4xl xl:max-w-5xl mx-auto flex items-center gap-2.5">
                <button type="button" onClick={() => { void handleBackToConsultation(); }} aria-label="Back to general consultation"
                  className="min-h-[36px] px-2 rounded-lg inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F5C4E] hover:bg-[#EDF5F1] cursor-pointer">
                  <ArrowLeft className="w-4 h-4" /><span className="hidden sm:inline">Consultation</span>
                </button>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 min-w-0">
                    <h2 className="text-sm font-bold text-[#141816] truncate" data-testid="product-chat-name">{scopedProduct.name}</h2>
                    <span className="shrink-0 px-2 py-0.5 rounded-md bg-[#EDF5F1] text-[#0F5C4E] text-[10px] font-semibold uppercase tracking-wide">Product chat</span>
                  </div>
                  <p className="text-[11px] text-[#5E6864] truncate">
                    {scopedProduct.category ? `${scopedProduct.category} · ` : ''}Focused on {scopedProduct.name} only
                  </p>
                </div>
                <button type="button" onClick={handleCloseProductChat} aria-label="Close product chat"
                  className="w-9 h-9 rounded-lg flex items-center justify-center text-[#4E5A54] hover:bg-[#F3F6F3] cursor-pointer">
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
          {/* Scrollable Message Stream */}
          <div
            ref={scrollContainerRef}
            onScroll={handleMessagesScroll}
            className="flex-1 min-h-0 overflow-y-auto overscroll-contain px-4 sm:px-6 lg:px-8 pt-5 pb-10 scroll-smooth"
          >
            <div className="max-w-4xl xl:max-w-5xl mx-auto w-full space-y-5">
              {/* Welcome Hero Strip */}
              <section
                aria-label="CAL SmartAssist Welcome Banner"
                className="rounded-xl border border-[#DCE5DF] bg-gradient-to-r from-white via-[#F4FAF6] to-[#EAF5EE] overflow-hidden shadow-2xs"
              >
                <div className="flex flex-col sm:flex-row items-stretch justify-between">
                  <div className="p-4 sm:p-5 flex items-center gap-4 flex-1 min-w-0">
                    <div className="w-12 h-12 sm:w-14 sm:h-14 rounded-xl bg-white border border-[#DDE5E0] flex items-center justify-center p-2 shrink-0 shadow-2xs">
                      <img
                        src={caldimLogoDark}
                        alt="CALDIM"
                        className="w-full h-full object-contain"
                      />
                    </div>
                    <div className="min-w-0">
                      <h2 className="text-base sm:text-lg font-bold text-[#0B2D22] tracking-tight">
                        Welcome to CAL SmartAssist
                      </h2>
                      <p className="text-xs sm:text-[13px] font-semibold text-[#126D65] mt-0.5">
                        Your Industrial AI Assistant
                      </p>
                      <p className="text-xs text-[#515D57] mt-1 leading-relaxed">
                        Ask anything about our solutions, uploaded operational specifications, or challenges to find the right industrial platform.
                      </p>
                    </div>
                  </div>

                  <div className="hidden md:block w-52 lg:w-64 relative overflow-hidden shrink-0">
                    <img
                      src={prodEnterpriseDesk}
                      alt="CALDIM Industrial Operations Workspace"
                      className="w-full h-full object-cover opacity-90"
                    />
                    <div className="absolute inset-0 bg-gradient-to-r from-[#EAF5EE] via-[#EAF5EE]/35 to-transparent" />
                  </div>
                </div>
              </section>

              {/* Messages Feed */}
              {messages.map((m, idx) => {
                const isUser = m.role === 'user';
                const hasPrecedingUser =
                  !isUser && messages.slice(0, idx).some((prev) => prev.role === 'user');
                const isInitialGreeting =
                  m.id.startsWith('initial-') ||
                  Boolean(m.is_initial_greeting || m.metadata?.is_initial_greeting) ||
                  (!isUser && idx === 0 && !hasPrecedingUser);
                const isProductIntro = Boolean(m.is_product_introduction || m.metadata?.is_product_introduction);
                const isPersistedMsg = (!isInitialGreeting || isProductIntro) && !m.id.startsWith('temp-');
                const isErrorMsg = Boolean(m.is_error || m.metadata?.is_error);
                const canFeedback = isPersistedMsg && !isErrorMsg;
                const canRegenerate = isPersistedMsg && hasPrecedingUser;
                const isRegenerating = regeneratingMsgId === m.id;
                const msgAttachments = m.user_attachments || m.attachments || [];
                const msgImageDocs = msgAttachments
                  .filter((att) => isImageAttachment(att))
                  .map(normalizeAttachmentToDocument);
                const msgFileDocs = msgAttachments
                  .filter((att) => !isImageAttachment(att))
                  .map(normalizeAttachmentToDocument);

                const followUpChips =
                  !isUser && (!isInitialGreeting || isProductIntro) && !isErrorMsg && Array.isArray(m.quick_replies) && m.quick_replies.length > 0
                    ? Array.from(new Set(m.quick_replies.map((q) => String(q || '').trim()).filter(Boolean))).slice(0, 5)
                    : [];

                return (
                  <div key={m.id} className="space-y-2">
                    <div className={`flex items-start gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}>
                      {/* Assistant CALDIM Brand Emblem */}
                      {!isUser && (
                        <div className="w-9 h-9 rounded-full bg-[#0B3D2E] border border-[#126D65]/40 flex items-center justify-center p-1.5 shrink-0 mt-0.5 shadow-xs">
                          <img
                            src={caldimLogoWhite}
                            alt="CALDIM AI"
                            className="w-full h-full object-contain"
                          />
                        </div>
                      )}

                      {/* Message Bubble / Card */}
                      <div className={`space-y-2.5 min-w-0 ${isUser ? 'max-w-[88%] sm:max-w-[78%]' : 'flex-1 max-w-full'}`}>
                        <div
                          className={`transition-colors ${
                            isUser
                              ? 'bg-[#E5F4EC] border border-[#C3E1D1] rounded-2xl rounded-tr-sm px-4 py-3 text-[13.5px] text-[#112A22] shadow-2xs'
                              : 'bg-white border border-[#DDE2DE] rounded-xl p-4 sm:p-5 lg:p-6 text-sm text-[#191D1B] shadow-2xs space-y-4'
                          }`}
                        >
                          {isUser ? (
                            <div className="space-y-2.5">
                              <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>

                              {/* Rendered User Attachments (Images + PDFs/Docs) */}
                              {(msgImageDocs.length > 0 || msgFileDocs.length > 0) && (
                                <div className="pt-1.5 border-t border-[#C3E1D1]/70 space-y-2">
                                  {msgImageDocs.length > 0 && (
                                    <div className="flex flex-wrap gap-2">
                                      {msgImageDocs.map((imgDoc, imgIdx) => (
                                        <AttachmentImageThumb
                                          key={imgDoc.id}
                                          document={imgDoc}
                                          compact
                                          onOpen={() =>
                                            setLightboxState({
                                              isOpen: true,
                                              images: msgImageDocs,
                                              index: imgIdx,
                                            })
                                          }
                                        />
                                      ))}
                                    </div>
                                  )}

                                  {msgFileDocs.length > 0 && (
                                    <div className="flex flex-wrap gap-2">
                                      {msgFileDocs.map((fileDoc) => {
                                        const isPdf = isPdfAttachment(fileDoc);
                                        return (
                                          <button
                                            key={fileDoc.id}
                                            type="button"
                                            onClick={() =>
                                              handleOpenAttachmentPreview(fileDoc, msgAttachments)
                                            }
                                            className="min-h-[40px] flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/90 hover:bg-white border border-[#BFE0CF] text-xs font-medium text-[#0B3D2E] shadow-2xs transition-colors cursor-pointer"
                                          >
                                            {isPdf ? (
                                              <FileText className="w-4 h-4 text-[#0B3D2E] shrink-0" />
                                            ) : (
                                              <FileSpreadsheet className="w-4 h-4 text-[#126D65] shrink-0" />
                                            )}
                                            <span className="max-w-[180px] truncate font-semibold">
                                              {fileDoc.original_filename}
                                            </span>
                                            {fileDoc.file_size_formatted && (
                                              <span className="text-[10.5px] text-[#5E6763] hidden sm:inline">
                                                ({fileDoc.file_size_formatted})
                                              </span>
                                            )}
                                            <Eye className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                                          </button>
                                        );
                                      })}
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>
                          ) : (
                            <>
                              <MarkdownRenderer content={splitClosingQuestion(m).body} variant="conversational" />
                              {scopedProduct && (m.supporting_sources?.length ?? 0) > 0 && (
                                <details className="mt-1 text-[13px] sm:text-sm text-[#525B57]" data-testid="supporting-sources">
                                  <summary className="cursor-pointer select-none text-[#126D65]">Supporting documentation ({m.supporting_sources!.length})</summary>
                                  <ul className="mt-1.5 list-disc pl-5 space-y-0.5">
                                    {m.supporting_sources!.map(src => <li key={src}>{src}</li>)}
                                  </ul>
                                </details>
                              )}
                              {m.solution_recommendations && m.solution_recommendations.length > 0 && (
                                <SolutionRecommendations
                                  recommendations={m.solution_recommendations}
                                  catalogProducts={catalogProducts}
                                  onExploreProductChat={(id) => { void handleOpenProductChat(id); }}
                                  onDiscussCustomRequirements={() => { setInputText('I would like to discuss custom software development requirements and technical feasibility with the CALDIM engineering team.'); }}
                                />
                              )}
                              {(!m.solution_recommendations || m.solution_recommendations.length === 0) && m.metadata?.custom_development_recommendation && (
                                <SolutionRecommendations
                                  recommendations={[m.metadata.custom_development_recommendation as SolutionRecommendation]}
                                  catalogProducts={catalogProducts}
                                  onExploreProductChat={(id) => { void handleOpenProductChat(id); }}
                                  onDiscussCustomRequirements={() => { setInputText('I would like to discuss custom software development requirements and technical feasibility with the CALDIM engineering team.'); }}
                                />
                              )}
                              {splitClosingQuestion(m).question && (
                                <p className="mt-3 text-[15px] sm:text-base leading-7 text-[#191D1B]" data-testid="closing-question">
                                  {splitClosingQuestion(m).question}
                                </p>
                              )}
                              {voice.enabled && !voice.serverSpeech && isPersistedMsg && !isErrorMsg && !voice.fallbackConsent && (
                                <p className="text-xs text-[#68716D]" role="note">
                                  Server speech is not available.{voice.fallbackAvailable ? ' To listen, allow browser speech services in Voice options.' : ''}
                                </p>
                              )}
                              {voice.enabled && voice.serverSpeech && isPersistedMsg && !isErrorMsg && (
                                <div className="flex gap-2 text-xs" aria-label="Voice playback controls">
                                  <button type="button" onClick={() => voice.play(m.id, m.speech_text || m.content)} disabled={Boolean(voice.loading)} className="text-[#126D65] underline">
                                    {voice.loading === m.id ? 'Preparing audio…' : voice.playing === m.id && !voice.browserPlaying ? (voice.paused ? 'Resume' : 'Pause') : 'Speak'}
                                  </button>
                                  {(voice.playing === m.id || voice.loading === m.id) && <button type="button" onClick={() => { voice.cancel(); voice.stopPlayback(); }} className="text-[#126D65] underline">Stop</button>}
                                  {voice.playing === m.id && !voice.browserPlaying && <button type="button" onClick={() => { voice.stopPlayback(); void voice.play(m.id, m.speech_text || m.content); }} className="text-[#126D65] underline">Replay</button>}
                                  {m.speech_text && m.speech_text.trim() !== (m.content || '').trim() && voice.playing !== m.id && voice.loading !== m.id && (
                                    <button type="button" onClick={() => { voice.stopPlayback(); void voice.play(m.id, m.content, 'full'); }} disabled={Boolean(voice.loading)} className="text-[#126D65] underline">Listen to full answer</button>
                                  )}
                                </div>
                              )}
                              {voice.fallbackAvailable && voice.fallbackConsent && isPersistedMsg && !isErrorMsg && (
                                <div className="flex gap-2 text-xs" aria-label="Browser speech controls">
                                  <button type="button" className="text-[#126D65] underline" onClick={() => voice.browserPlaying && voice.playing === m.id ? voice.stopPlayback() : voice.browserSpeak(m.id, m.speech_text || m.content)}>{voice.browserPlaying && voice.playing === m.id ? 'Stop browser speech' : 'Speak with browser'}</button>
                                  {voice.browserPlaying && voice.playing === m.id && <button type="button" className="text-[#126D65] underline" onClick={() => voice.paused ? voice.resumePlayback() : voice.pausePlayback()}>{voice.paused ? 'Resume' : 'Pause'}</button>}
                                  {voice.browserPlaying && voice.playing === m.id && <button type="button" className="text-[#126D65] underline" onClick={() => voice.browserSpeak(m.id, m.speech_text || m.content)}>Replay</button>}
                                  {m.speech_text && m.speech_text.trim() !== (m.content || '').trim() && !(voice.browserPlaying && voice.playing === m.id) && (
                                    <button type="button" className="text-[#126D65] underline" onClick={() => voice.browserSpeak(m.id, m.content)}>Listen to full answer</button>
                                  )}
                                </div>
                              )}
                              {m.product_switch && (
                                <button type="button" onClick={() => { void handleOpenProductChat(m.product_switch!.id); }}
                                  className="mt-1 min-h-[36px] px-3 py-1.5 rounded-lg border border-[#0F5C4E]/40 bg-[#EDF5F1] text-xs font-semibold text-[#0B5546] cursor-pointer">
                                  Open {m.product_switch.name} chat
                                </button>
                              )}

                              {/* Error Recovery */}
                              {isErrorMsg && (
                                <div className="pt-3 border-t border-rose-200 flex flex-wrap items-center justify-between gap-3 bg-rose-50/70 p-3 rounded-xl">
                                  <div className="flex items-center gap-2 text-rose-800 text-xs font-medium">
                                    <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                                    <span>
                                      {m.metadata?.error_details ||
                                        'AI advisory service encountered a temporary interruption.'}
                                    </span>
                                  </div>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      const queuedId = m.metadata?.queued_id;
                                      if (queuedId) {
                                        handleRetryQueuedMessage(queuedId);
                                      } else {
                                        handleRegenerateResponse(m);
                                      }
                                    }}
                                    disabled={
                                      retryingId === m.metadata?.queued_id || isRegenerating
                                    }
                                    className="min-h-[38px] flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs cursor-pointer transition-colors ml-auto disabled:opacity-50"
                                  >
                                    <RefreshCw
                                      className={`w-3.5 h-3.5 ${
                                        isRegenerating ? 'animate-spin' : ''
                                      }`}
                                    />
                                    <span>
                                      {retryingId === m.metadata?.queued_id || isRegenerating
                                        ? 'Retrying...'
                                        : 'Retry Response'}
                                    </span>
                                  </button>
                                </div>
                              )}


                              {/* Structured Product Recommendation Shelf */}
                              {!m.solution_plan && !m.solution_recommendations?.length && m.recommendations && m.recommendations.length > 0 && (
                                <RelevantProductsCard
                                  recommendations={m.recommendations}
                                  catalogProducts={catalogProducts}
                                  conversationId={activeConversationId}
                                  onViewAllSolutions={() => onSelectTab?.('showcase')}
                                  onSelectPrompt={(prompt) =>
                                    handleSendMessage(prompt, {
                                      originatingMessageId: m.id,
                                      selectedSuggestion: prompt,
                                    })
                                  }
                                />
                              )}

                              {/* Visual Floor/Asset Inspection Card */}
                              {m.visual_inspection && (
                                <VisualInspectionCard
                                  inspection={m.visual_inspection}
                                  onOpenArchitecture={() => setIsArchitectureOpen(true)}
                                  onOpenRoadmap={() => setIsPlanModalOpen(true)}
                                  onOpenBenefits={() => setIsBenefitsModalOpen(true)}
                                />
                              )}

                              {/* On-Demand Visual Architecture / Roadmap Presentation */}
                              {m.visual_representation && (
                                <VisualRepresentationCard
                                  visual={
                                    followUpChips.length > 0
                                      ? { ...m.visual_representation, follow_up_questions: [] }
                                      : m.visual_representation
                                  }
                                  onSelectPrompt={(promptText) =>
                                    handleSendMessage(promptText, {
                                      originatingMessageId: m.id,
                                      selectedSuggestion: promptText,
                                    })
                                  }
                                />
                              )}

                              {/* Cost / ROI Breakdown Chart */}
                              {m.chart && <CostChartViewer spec={m.chart} />}

                              {/* Footer Timestamp & Response Action Toolbar */}
                              <div className="pt-2.5 border-t border-[#EEF1EE] flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#6E7873]">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span>{formatLocalTimestamp(m.created_at)}</span>
                                  {Boolean(m.regenerate_count && m.regenerate_count > 0) && (
                                    <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-[#F2F5F2] border border-[#DCE2DD] text-[10px] font-medium text-[#4F5B55]">
                                      Regenerated
                                    </span>
                                  )}
                                  {actionNotice?.msgId === m.id && (
                                    <span
                                      role="status"
                                      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[10.5px] font-semibold border ${
                                        actionNotice.tone === 'error'
                                          ? 'bg-rose-50 text-rose-700 border-rose-200'
                                          : 'bg-[#E5F4EC] text-[#0B3D2E] border-[#C3E1D1]'
                                      }`}
                                    >
                                      {actionNotice.text}
                                    </span>
                                  )}
                                </div>

                                {!isErrorMsg && (
                                  <div className="flex items-center gap-1">
                                    {canFeedback && (
                                      <>
                                        <button
                                          type="button"
                                          onClick={() => handleFeedback(m.id, 'helpful', m.feedback)}
                                          disabled={feedbackSavingId === m.id || isRegenerating}
                                          title="Helpful response"
                                          aria-label="Mark response helpful"
                                          aria-pressed={m.feedback === 'helpful'}
                                          className={`w-9 h-8 rounded-lg flex items-center justify-center transition-colors cursor-pointer disabled:opacity-50 ${
                                            m.feedback === 'helpful'
                                              ? 'bg-[#E5F4EC] text-[#0B3D2E] border border-[#BFE0CF]'
                                              : 'text-[#68716D] hover:bg-[#F2F5F2] hover:text-[#191D1B]'
                                          }`}
                                        >
                                          <ThumbsUp
                                            className={`w-3.5 h-3.5 ${
                                              m.feedback === 'helpful' ? 'fill-current' : ''
                                            }`}
                                          />
                                        </button>

                                        <button
                                          type="button"
                                          onClick={() =>
                                            handleFeedback(m.id, 'not_helpful', m.feedback)
                                          }
                                          disabled={feedbackSavingId === m.id || isRegenerating}
                                          title="Not helpful"
                                          aria-label="Mark response not helpful"
                                          aria-pressed={m.feedback === 'not_helpful'}
                                          className={`w-9 h-8 rounded-lg flex items-center justify-center transition-colors cursor-pointer disabled:opacity-50 ${
                                            m.feedback === 'not_helpful'
                                              ? 'bg-rose-50 text-rose-700 border border-rose-200'
                                              : 'text-[#68716D] hover:bg-[#F2F5F2] hover:text-[#191D1B]'
                                          }`}
                                        >
                                          <ThumbsDown
                                            className={`w-3.5 h-3.5 ${
                                              m.feedback === 'not_helpful' ? 'fill-current' : ''
                                            }`}
                                          />
                                        </button>
                                      </>
                                    )}

                                    <button
                                      type="button"
                                      onClick={() => handleCopyMessage(m.id, m.content)}
                                      disabled={isRegenerating}
                                      title="Copy response"
                                      aria-label="Copy response"
                                      className="h-8 px-2 rounded-lg flex items-center gap-1 text-[#68716D] hover:bg-[#F2F5F2] hover:text-[#191D1B] transition-colors cursor-pointer disabled:opacity-50"
                                    >
                                      {copiedMsgId === m.id ? (
                                        <>
                                          <Check className="w-3.5 h-3.5 text-[#0B3D2E]" />
                                          <span className="text-[11px] font-semibold text-[#0B3D2E]">
                                            Copied
                                          </span>
                                        </>
                                      ) : (
                                        <Copy className="w-3.5 h-3.5" />
                                      )}
                                    </button>

                                    <div
                                      className="relative"
                                      ref={shareMenuMsgId === m.id ? shareMenuRef : undefined}
                                    >
                                      <button
                                        type="button"
                                        onClick={() =>
                                          setShareMenuMsgId((curr) =>
                                            curr === m.id ? null : m.id
                                          )
                                        }
                                        disabled={isRegenerating}
                                        title="Share summary"
                                        aria-label="Share response summary"
                                        aria-expanded={shareMenuMsgId === m.id}
                                        className={`h-8 px-2 rounded-lg flex items-center gap-1 transition-colors cursor-pointer disabled:opacity-50 ${
                                          shareMenuMsgId === m.id || sharedMsgId === m.id
                                            ? 'bg-[#E5F4EC] text-[#0B3D2E]'
                                            : 'text-[#68716D] hover:bg-[#F2F5F2] hover:text-[#191D1B]'
                                        }`}
                                      >
                                        {sharedMsgId === m.id ? (
                                          <>
                                            <Check className="w-3.5 h-3.5 text-[#0B3D2E]" />
                                            <span className="text-[11px] font-semibold text-[#0B3D2E]">
                                              Shared
                                            </span>
                                          </>
                                        ) : (
                                          <Share2 className="w-3.5 h-3.5" />
                                        )}
                                      </button>

                                      {shareMenuMsgId === m.id && (
                                        <div
                                          role="menu"
                                          aria-label="Share response options"
                                          className="absolute right-0 bottom-10 z-30 w-52 rounded-xl border border-[#DCE2DD] bg-white shadow-lg p-1.5 text-left"
                                        >
                                          <button
                                            type="button"
                                            role="menuitem"
                                            onClick={() => handleShareCopySummary(m)}
                                            className="w-full min-h-[36px] px-2.5 py-1.5 rounded-lg flex items-center gap-2 text-xs font-medium text-[#191D1B] hover:bg-[#F2F7F4] hover:text-[#0B3D2E] transition-colors cursor-pointer"
                                          >
                                            <Copy className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                                            <span>Copy Formatted Summary</span>
                                          </button>
                                          <button
                                            type="button"
                                            role="menuitem"
                                            onClick={() => handleShareEmail(m)}
                                            className="w-full min-h-[36px] px-2.5 py-1.5 rounded-lg flex items-center gap-2 text-xs font-medium text-[#191D1B] hover:bg-[#F2F7F4] hover:text-[#0B3D2E] transition-colors cursor-pointer"
                                          >
                                            <Mail className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                                            <span>Share via Email</span>
                                          </button>
                                          <button
                                            type="button"
                                            role="menuitem"
                                            onClick={() => handleShareDownload(m)}
                                            className="w-full min-h-[36px] px-2.5 py-1.5 rounded-lg flex items-center gap-2 text-xs font-medium text-[#191D1B] hover:bg-[#F2F7F4] hover:text-[#0B3D2E] transition-colors cursor-pointer"
                                          >
                                            <Download className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                                            <span>Download Summary (.txt)</span>
                                          </button>
                                          {typeof navigator !== 'undefined' &&
                                            typeof navigator.share === 'function' && (
                                              <button
                                                type="button"
                                                role="menuitem"
                                                onClick={() => handleShareNative(m)}
                                                className="w-full min-h-[36px] px-2.5 py-1.5 rounded-lg flex items-center gap-2 text-xs font-medium text-[#191D1B] hover:bg-[#F2F7F4] hover:text-[#0B3D2E] transition-colors cursor-pointer border-t border-[#EEF1EE] mt-1 pt-2"
                                              >
                                                <Smartphone className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                                                <span>Device Share…</span>
                                              </button>
                                            )}
                                        </div>
                                      )}
                                    </div>

                                    {canRegenerate && (
                                      <button
                                        type="button"
                                        onClick={() => handleRegenerateResponse(m)}
                                        disabled={
                                          loading ||
                                          regeneratingMsgId !== null ||
                                          activeQueueCount > 0
                                        }
                                        title={
                                          isRegenerating
                                            ? 'Regenerating response...'
                                            : 'Regenerate response'
                                        }
                                        aria-label="Regenerate response"
                                        className="h-8 px-2 rounded-lg flex items-center gap-1 text-[#68716D] hover:bg-[#F2F5F2] hover:text-[#191D1B] transition-colors cursor-pointer disabled:opacity-40"
                                      >
                                        <RefreshCw
                                          className={`w-3.5 h-3.5 ${
                                            isRegenerating ? 'animate-spin text-[#0B3D2E]' : ''
                                          }`}
                                        />
                                        {isRegenerating && (
                                          <span className="text-[11px] font-semibold text-[#0B3D2E]">
                                            Regenerating...
                                          </span>
                                        )}
                                      </button>
                                    )}
                                  </div>
                                )}
                              </div>
                            </>
                          )}
                        </div>

                        {/* Queue Status Pill & Actions on User Messages */}
                        {isUser &&
                          (() => {
                            const qItem = queueItems.find(
                              (q) =>
                                q.user_message_id === m.id ||
                                (m.queued_id && q.id === m.queued_id)
                            );
                            const currentStatus = qItem?.status || m.queue_status;

                            const userCopyButton = (
                              <button
                                type="button"
                                onClick={() => handleCopyMessage(m.id, m.content)}
                                title="Copy message"
                                aria-label="Copy message"
                                className="h-6 px-1.5 rounded-md flex items-center gap-1 text-[#68716D] hover:bg-[#E5F4EC] hover:text-[#0B3D2E] transition-colors cursor-pointer"
                              >
                                {copiedMsgId === m.id ? (
                                  <>
                                    <Check className="w-3.5 h-3.5 text-[#0B3D2E]" />
                                    <span className="text-[11px] font-semibold text-[#0B3D2E]">
                                      Copied
                                    </span>
                                  </>
                                ) : (
                                  <Copy className="w-3.5 h-3.5" />
                                )}
                              </button>
                            );

                            if (currentStatus === 'queued') {
                              const pos = queueItems.filter(
                                (q) =>
                                  q.status === 'queued' &&
                                  q.sequence_number <=
                                    (qItem?.sequence_number || m.sequence_number || 1)
                              ).length;
                              return (
                                <div className="flex items-center justify-end gap-2 text-[11px] text-[#6E7873] pr-1">
                                  {userCopyButton}
                                  <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-800 text-[11px] font-medium w-fit">
                                    <Clock className="w-3.5 h-3.5 text-amber-600 animate-pulse" />
                                    <span>Queued (Position #{pos || 1})</span>
                                  </div>
                                </div>
                              );
                            }

                            if (currentStatus === 'processing') {
                              return (
                                <div className="flex items-center justify-end gap-2 text-[11px] text-[#6E7873] pr-1">
                                  {userCopyButton}
                                  <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#E9F5EE] border border-[#BFE0CF] text-[#0B3D2E] text-[11px] font-medium w-fit">
                                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                    <span>Analyzing inquiry...</span>
                                  </div>
                                </div>
                              );
                            }

                            if (currentStatus === 'failed') {
                              return (
                                <div className="flex items-center justify-end gap-2 text-[11px] pr-1">
                                  {userCopyButton}
                                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium w-fit">
                                    <AlertCircle className="w-3.5 h-3.5 text-rose-600" />
                                    <span>Delivery interrupted</span>
                                    <button
                                      type="button"
                                      onClick={() => {
                                        if (qItem) {
                                          handleRetryQueuedMessage(qItem.id);
                                        } else {
                                          handleSendMessage(m.content);
                                        }
                                      }}
                                      disabled={retryingId === qItem?.id}
                                      className="px-2.5 py-1 rounded-md bg-rose-600 hover:bg-rose-700 text-white font-semibold text-[11px] cursor-pointer"
                                    >
                                      Retry
                                    </button>
                                  </div>
                                </div>
                              );
                            }

                            return (
                              <div className="flex items-center justify-end gap-2 text-[11px] text-[#6E7873] pr-1">
                                {userCopyButton}
                                <span>{formatLocalTimestamp(m.created_at)}</span>
                                <CheckCheck className="w-3.5 h-3.5 text-[#126D65]" />
                              </div>
                            );
                          })()}

                        {/* Contextual Follow-up Prompt Pills */}
                        {followUpChips.length > 0 && (
                          <div className="flex flex-wrap items-center gap-2 pt-0.5">
                            {followUpChips.map((chip) => {
                              const isBusy =
                                loading ||
                                queueItems.some(
                                  (q) => q.status === 'queued' || q.status === 'processing'
                                );
                              return (
                                <button
                                  key={`${m.id}-${chip}`}
                                  type="button"
                                  disabled={isBusy}
                                  onClick={() =>
                                    handleSendMessage(chip, {
                                      originatingMessageId: m.id,
                                      selectedSuggestion: chip,
                                    })
                                  }
                                  className="min-h-[38px] inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#DCE2DD] bg-white hover:border-[#126D65] hover:bg-[#F1F8F4] text-xs font-medium text-[#191D1B] shadow-2xs transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                                >
                                  <Sparkles className="w-3 h-3 text-[#126D65] shrink-0" />
                                  <span>{chip}</span>
                                </button>
                              );
                            })}
                          </div>
                        )}
                      </div>

                      {/* User Avatar */}
                      {isUser && (
                        <div className="w-9 h-9 rounded-full bg-[#0B3D2E] text-white flex items-center justify-center shrink-0 mt-0.5 shadow-xs">
                          <User className="w-4 h-4" />
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}

              {/* Assistant Processing Indicator */}
              {loading && (
                <div className="flex items-start gap-3">
                  <div className="w-9 h-9 rounded-full bg-[#0B3D2E] border border-[#126D65]/40 flex items-center justify-center p-1.5 shrink-0 shadow-xs">
                    <img
                      src={caldimLogoWhite}
                      alt="CALDIM AI"
                      className="w-full h-full object-contain"
                    />
                  </div>
                  <div className="bg-white border border-[#DDE2DE] rounded-xl px-4 py-3 shadow-2xs flex items-center gap-2.5 text-xs text-[#4E5A54]">
                    <Loader2 className="w-4 h-4 animate-spin text-[#0B3D2E]" />
                    <span className="font-medium text-[#191D1B]">
                      CAL SmartAssist is preparing recommendations...
                    </span>
                  </div>
                </div>
              )}

              {/* Progressive Optional Follow-Up Prompt (Offered ONLY after business value delivered) */}
              {!completionResult &&
                consultationState?.follow_up_offer_state === 'offered' &&
                (visitor.visitor_mode === 'anonymous' || visitor.email_verification_status !== 'VERIFIED') && (
                  <div
                    data-testid="progressive-followup-card"
                    className="rounded-xl border border-[#BFE0CF] bg-gradient-to-r from-[#F3FAF6] to-[#EAF5EE] p-4 shadow-2xs"
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div className="flex items-start gap-3">
                        <div className="w-9 h-9 rounded-lg bg-[#0B3D2E] text-white flex items-center justify-center shrink-0">
                          <ShieldCheck className="w-4 h-4 text-[#A7E6C5]" />
                        </div>
                        <div className="space-y-0.5">
                          <h4 className="text-xs font-bold text-[#0B3D2E]">
                            Request a Tailored Business Proposal &amp; Conference Follow-Up
                          </h4>
                          <p className="text-[11px] text-[#4E5A54]">
                            Share your organization details so our CALDIM engineering team can prepare a formal proposal, implementation roadmap, and reach out after the conference.
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-2 shrink-0">
                        <button
                          type="button"
                          onClick={handleDeclineFollowUp}
                          disabled={submittingFollowUpDecision}
                          className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[#C6D1CA] bg-white hover:bg-[#F3F6F3] text-xs font-semibold text-[#4E5A54] cursor-pointer disabled:opacity-50"
                        >
                          Continue without sharing details
                        </button>
                        <button
                          type="button"
                          onClick={() => setIsFollowUpModalOpen(true)}
                          className="min-h-[36px] px-3.5 py-1.5 rounded-lg bg-[#0B3D2E] hover:bg-[#0D4A38] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
                        >
                          <UserPlus className="w-3.5 h-3.5" />
                          <span>Request Business Proposal</span>
                        </button>
                      </div>
                    </div>
                  </div>
                )}

              {/* Tailored 4-State Consultation Completion Card */}
              {completionResult && (
                <div
                  data-testid="consultation-completion-card"
                  className="rounded-xl border border-[#126D65]/40 bg-white p-4 shadow-sm space-y-3"
                >
                  <div className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-lg bg-[#E9F5EE] text-[#0B3D2E] flex items-center justify-center shrink-0">
                      <CheckCircle2 className="w-5 h-5 text-[#126D65]" />
                    </div>
                    <div className="flex-1 min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h4 className="text-sm font-bold text-[#191D1B]">
                          {completionResult.completion_title}
                        </h4>
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#E9F5EE] text-[#0B3D2E]">
                          {completionResult.completion_state.replace('completed_', '').replace(/_/g, ' ')}
                        </span>
                      </div>
                      <p className="text-xs text-[#4E5A54] leading-relaxed">
                        {completionResult.completion_message}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-end gap-2 pt-1 border-t border-[#EEF1EE]">
                    {visitor.visitor_mode === 'anonymous' &&
                      completionResult.completion_state !== 'completed_academic' &&
                      completionResult.follow_up_offer_state !== 'declined' && (
                        <button
                          type="button"
                          onClick={() => setIsFollowUpModalOpen(true)}
                          className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[#126D65] text-[#0B3D2E] hover:bg-[#F1F8F4] text-xs font-semibold cursor-pointer"
                        >
                          Share Follow-Up Details
                        </button>
                      )}
                    <button
                      type="button"
                      onClick={() => handleGenerateProposal()}
                      disabled={generatingProposal}
                      className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F3F6F3] text-xs font-semibold text-[#191D1B] cursor-pointer disabled:opacity-50"
                    >
                      Generate PDF Summary
                    </button>
                    <button
                      type="button"
                      onClick={() => setCompletionResult(null)}
                      className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F3F6F3] text-xs font-semibold text-[#4E5A54] cursor-pointer"
                    >
                      Ask Another Question
                    </button>
                    <button
                      type="button"
                      onClick={() => { void handleFinishConsultation(); }}
                      disabled={finishing}
                      className="min-h-[36px] px-3.5 py-1.5 rounded-lg bg-[#0B3D2E] hover:bg-[#0D4A38] text-white text-xs font-semibold cursor-pointer"
                    >
                      Finish Consultation
                    </button>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} className="h-4" />
            </div>
          </div>

          {/* Floating Scroll-to-Latest Button */}
          {isScrolledUp && (
            <div className="absolute bottom-28 left-1/2 -translate-x-1/2 z-20 pointer-events-none">
              <button
                type="button"
                onClick={() => {
                  setIsScrolledUp(false);
                  scrollToBottom('smooth');
                }}
                className="pointer-events-auto min-h-[40px] px-4 py-2 rounded-full bg-white hover:bg-[#F3FAF6] border border-[#C3E1D1] text-xs font-semibold text-[#0B3D2E] shadow-lg flex items-center gap-1.5 transition-all cursor-pointer"
              >
                <ArrowDown className="w-3.5 h-3.5" />
                <span>Scroll to latest</span>
              </button>
            </div>
          )}

          {/* Active Sequential Queue Status Bar */}
          {activeQueueCount > 0 && (
            <div className="px-4 sm:px-6 py-2 bg-[#E9F5EE] border-t border-[#C3E1D1] flex items-center justify-between text-xs text-[#0B3D2E] shrink-0">
              <div className="flex items-center gap-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                <span className="font-semibold">
                  Processing sequential turn ({activeQueueCount} remaining)...
                </span>
              </div>
              <span className="text-[11px] font-medium hidden sm:inline">
                Sequential Consultation Queue
              </span>
            </div>
          )}

          {/* ========================================================= */}
          {/* PERSISTENT BOTTOM COMPOSER & ATTACHMENT STAGING            */}
          {/* ========================================================= */}
          <div className="border-t border-[#DDE2DE] bg-white px-4 sm:px-6 lg:px-8 py-3 shrink-0 z-20">
            <div className="max-w-4xl xl:max-w-5xl mx-auto w-full space-y-2.5">
              {/* Error / Status Alerts */}
              <AutoSpeakOffer autoSpeak={autoSpeak} />
              {farewell && <p role="status" className="px-3.5 py-2 rounded-lg bg-[#EDF5F1] border border-[#CFE3D8] text-xs text-[#0B3D2E]">{farewell}</p>}
              {productError && (
                <div role="alert" className="flex items-center justify-between gap-3 px-3.5 py-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
                  <span>{productError}</span>
                  <button type="button" onClick={() => setProductError('')} className="underline cursor-pointer">Dismiss</button>
                </div>
              )}
              <VoiceRecordingBar voice={voice} />
              <VoiceFixes voice={voice} draft={inputText} />
              {(uploadError || voice.error) && (
                <div className="flex items-center justify-between gap-3 px-3.5 py-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 text-xs">
                  <div className="flex items-center gap-2 min-w-0">
                    <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                    <span className="truncate font-medium">{uploadError || voice.error}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setUploadError(null);
                      voice.clearError();
                    }}
                    aria-label="Dismiss error"
                    className="w-7 h-7 rounded-md flex items-center justify-center text-rose-700 hover:bg-rose-100 cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {/* Upload Progress Banner */}
              {isUploadingFiles && (
                <div className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-[#E9F5EE] border border-[#C3E1D1] text-[#0B3D2E] text-xs font-medium">
                  <Loader2 className="w-4 h-4 animate-spin shrink-0" />
                  <span>Uploading and validating attachment for preview and AI context...</span>
                </div>
              )}

              {/* Conversation Uploaded Files Summary Bar */}
              {attachedDocuments.length > 0 && (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => setIsFilesDrawerOpen((s) => !s)}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#F4F7F4] hover:bg-[#EAF2EC] border border-[#DCE4DE] text-[11px] font-semibold text-[#0B3D2E] cursor-pointer"
                  >
                    <FolderOpen className="w-3.5 h-3.5" />
                    <span>
                      Conversation Files ({attachedDocuments.length})
                    </span>
                  </button>

                  {pendingAttachments.length > 0 && (
                    <span className="text-[11px] font-medium text-[#126D65]">
                      {pendingAttachments.length} staged for next message
                    </span>
                  )}
                </div>
              )}

              {/* Collapsible Conversation Files Drawer */}
              {isFilesDrawerOpen && attachedDocuments.length > 0 && (
                <div className="p-2.5 rounded-xl bg-[#F8FAF8] border border-[#DDE2DE] space-y-2 max-h-44 overflow-y-auto">
                  {uploadPolicy?.notice_text && (
                    <div className="text-[10.5px] text-[#4E5954] bg-white border border-[#DCE6E0] rounded-lg px-2.5 py-1.5 flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                      <span>{uploadPolicy.notice_text}</span>
                    </div>
                  )}
                  <div className="flex flex-wrap gap-2">
                  {attachedDocuments.map((doc) => {
                    const isImg = isImageAttachment(doc);
                    const expiryInfo = formatRetentionCountdown(doc.expires_at, doc.remaining_seconds, doc.status);
                    const exactExp = formatExactExpiry(doc.expires_at);
                    return (
                      <div
                        key={doc.id}
                        className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-white border border-[#DDE2DE] text-xs"
                      >
                        {isImg ? (
                          <ImageIcon className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                        ) : (
                          <FileText className="w-3.5 h-3.5 text-[#0B3D2E] shrink-0" />
                        )}
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5">
                            <span className="max-w-[140px] truncate font-medium text-[#191D1B]">
                              {doc.original_filename}
                            </span>
                            <span className="px-1.5 py-0.5 rounded bg-[#E8F2F0] text-[#0B3D2E] text-[9.5px] font-semibold shrink-0">
                              Temporary Storage
                            </span>
                          </div>
                          <div className={`text-[10px] ${expiryInfo.isExpired ? 'text-rose-700 font-semibold' : 'text-[#5E6763]'}`}>
                            {doc.file_size_formatted} • {doc.processing_status === 'ready' ? 'Ready' : doc.processing_status} • {expiryInfo.label}
                            {exactExp ? ` • Deletes ${exactExp}` : ''}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleOpenAttachmentPreview(doc, attachedDocuments)}
                          title="Preview"
                          aria-label={`Preview ${doc.original_filename}`}
                          className="w-6 h-6 rounded flex items-center justify-center text-[#126D65] hover:bg-[#E9F5EE] cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteConversationDocument(doc.id)}
                          title="Delete from session"
                          aria-label={`Delete ${doc.original_filename}`}
                          className="w-6 h-6 rounded flex items-center justify-center text-[#68716D] hover:text-rose-700 hover:bg-rose-50 cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    );
                  })}
                  </div>
                </div>
              )}

              {/* Staged Pending Attachments Before Sending */}
              {pendingAttachments.length > 0 && (
                <div className="flex flex-wrap items-center gap-2.5 pt-1">
                  {pendingAttachments.map((doc) =>
                    isImageAttachment(doc) ? (
                      <AttachmentImageThumb
                        key={doc.id}
                        document={doc}
                        compact
                        onOpen={() => handleOpenAttachmentPreview(doc, pendingAttachments)}
                        onRemove={() => handleUnstagePendingAttachment(doc.id)}
                      />
                    ) : (
                      <div
                        key={doc.id}
                        className="flex items-center gap-2 px-3 py-2 rounded-xl border border-[#BFE0CF] bg-[#F1F8F4] text-xs"
                      >
                        <FileText className="w-4 h-4 text-[#0B3D2E] shrink-0" />
                        <div className="min-w-0">
                          <div className="font-semibold text-[#191D1B] max-w-[160px] truncate">
                            {doc.original_filename}
                          </div>
                          <div className="text-[10.5px] text-[#5E6763]">
                            {doc.file_size_formatted || 'Document ready'}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleOpenAttachmentPreview(doc, pendingAttachments)}
                          title="Preview file"
                          aria-label={`Preview ${doc.original_filename}`}
                          className="w-7 h-7 rounded-lg flex items-center justify-center text-[#0B3D2E] hover:bg-white cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleUnstagePendingAttachment(doc.id)}
                          title="Unstage attachment"
                          aria-label={`Remove ${doc.original_filename}`}
                          className="w-7 h-7 rounded-lg flex items-center justify-center text-[#5E6763] hover:text-rose-700 hover:bg-white cursor-pointer"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    )
                  )}
                </div>
              )}

              {/* Unified Input Box */}
              <div className="relative rounded-xl border border-[#D4DCD6] bg-[#F8FAF8] focus-within:bg-white focus-within:border-[#126D65] focus-within:ring-1 focus-within:ring-[#126D65] transition-all px-2 py-1.5 flex items-end gap-2">
                {/* Paperclip & Upload Choices */}
                <div className="relative shrink-0" ref={attachmentMenuRef}>
                  <button
                    type="button"
                    onClick={() => setIsAttachmentMenuOpen((o) => !o)}
                    disabled={isUploadingFiles}
                    aria-label="Attach document or image"
                    title="Attach PDF, Office doc, or image"
                    className={`w-11 h-11 rounded-lg flex items-center justify-center transition-colors cursor-pointer disabled:opacity-50 ${
                      isAttachmentMenuOpen
                        ? 'bg-[#0B3D2E] text-white'
                        : 'text-[#545E59] hover:text-[#0B3D2E] hover:bg-[#EAF2EC]'
                    }`}
                  >
                    <Paperclip className="w-4 h-4" />
                  </button>

                  {isAttachmentMenuOpen && (
                    <div className="absolute left-0 bottom-13 w-76 bg-white border border-[#DDE2DE] rounded-xl shadow-xl p-2 z-40">
                      <div className="text-[10.5px] font-bold text-[#68716D] px-2.5 py-1 uppercase tracking-wider">
                        Attach to Consultation
                      </div>
                      <div className="mx-1.5 mb-1.5 px-2.5 py-1.5 rounded-lg bg-[#F4F8F5] border border-[#DCE8E1] text-[10.5px] text-[#355248] leading-snug">
                        {uploadPolicy?.notice_text ||
                          'Your uploaded documents are temporarily stored for five days and will be automatically deleted after the retention period.'}
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setIsAttachmentMenuOpen(false);
                          desktopFileInputRef.current?.click();
                        }}
                        className="w-full min-h-[44px] flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F3F7F4] rounded-lg text-left cursor-pointer"
                      >
                        <Upload className="w-4 h-4 text-[#0B3D2E] shrink-0" />
                        <div>
                          <div>Upload from this device</div>
                          <div className="text-[10.5px] text-[#68716D] font-normal">
                            PDF, DOCX, XLSX, PPTX, CSV, JPG, PNG, WEBP
                          </div>
                        </div>
                      </button>

                      <button
                        type="button"
                        onClick={() => {
                          setIsAttachmentMenuOpen(false);
                          setIsMobileUploadOpen(true);
                        }}
                        className="w-full min-h-[44px] flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#191D1B] hover:bg-[#F3F7F4] rounded-lg text-left mt-1 cursor-pointer"
                      >
                        <QrCode className="w-4 h-4 text-[#0B3D2E] shrink-0" />
                        <div>
                          <div>Upload via mobile QR code</div>
                          <div className="text-[10.5px] text-[#68716D] font-normal">
                            Capture plant photos or specs from phone
                          </div>
                        </div>
                      </button>
                    </div>
                  )}
                </div>

                {/* Hidden File Picker */}
                <input
                  type="file"
                  ref={desktopFileInputRef}
                  onChange={handleDesktopFileUpload}
                  className="hidden"
                  multiple
                  accept=".pdf,.docx,.xlsx,.pptx,.csv,.txt,.png,.jpg,.jpeg,.webp"
                />

                {/* Auto-expanding Textarea */}
                <textarea
                  ref={textareaRef}
                  rows={1}
                  value={inputText}
                  onChange={(e) => {
                    setInputText(e.target.value);
                    e.target.style.height = 'auto';
                    e.target.style.height = `${Math.min(e.target.scrollHeight, 128)}px`;
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                      e.preventDefault();
                      handleSendMessage();
                    }
                  }}
                  placeholder="Ask a follow-up question, upload a document or image..."
                  aria-label="Consultation message input"
                  className="flex-1 bg-transparent text-xs sm:text-sm text-[#191D1B] placeholder-[#7B8480] outline-none resize-none max-h-32 min-h-[44px] leading-relaxed px-1.5 py-2.5"
                />

                <VoiceOptions voice={voice} autoSpeak={autoSpeak} />
                <MicButton voice={voice} />

                {/* Primary Send Button */}
                <button
                  type="button"
                  onClick={() => handleSendMessage()}
                  disabled={
                    isUploadingFiles || (!inputText.trim() && pendingAttachments.length === 0)
                  }
                  aria-label="Send message"
                  title="Send message (Enter)"
                  className={`w-11 h-11 rounded-lg flex items-center justify-center transition-all shrink-0 ${
                    !isUploadingFiles && (inputText.trim() || pendingAttachments.length > 0)
                      ? 'bg-[#0B3D2E] hover:bg-[#0E4D3A] text-white shadow-xs cursor-pointer'
                      : 'bg-[#E9ECE9] text-[#8E9893] cursor-not-allowed'
                  }`}
                >
                  <Send className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        </main>
      </div>

      {/* ========================================================= */}
      {/* MODALS & VIEWERS                                          */}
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

      <ImageLightbox
        isOpen={lightboxState.isOpen}
        onClose={() => setLightboxState((prev) => ({ ...prev, isOpen: false }))}
        images={lightboxState.images}
        initialIndex={lightboxState.index}
      />

      {isBenefitsModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-xs p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-xl w-full p-6">
            <div className="flex items-center justify-between pb-3 border-b border-[#DDE2DE]">
              <h3 className="text-sm font-bold text-[#191D1B]">
                Estimated Operational Benefits
              </h3>
              <button
                type="button"
                onClick={() => setIsBenefitsModalOpen(false)}
                aria-label="Close modal"
                className="w-9 h-9 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="mt-4 space-y-2.5 text-xs">
              <div className="p-3 bg-[#E9F5EE] border border-[#BFE0CF] rounded-xl flex items-center justify-between">
                <span className="font-semibold text-[#0B3D2E]">Operational Traceability</span>
                <span className="font-bold text-[#0B3D2E]">Real-time Item &amp; Asset Visibility</span>
              </div>
              <div className="p-3 bg-[#F4F7F4] border border-[#DDE2DE] rounded-xl flex items-center justify-between">
                <span className="font-semibold text-[#191D1B]">Workflow Automation</span>
                <span className="font-bold text-[#126D65]">Reduced Manual Entry &amp; Rework</span>
              </div>
              <div className="p-3 bg-[#F4F7F4] border border-[#DDE2DE] rounded-xl flex items-center justify-between">
                <span className="font-semibold text-[#191D1B]">Compliance &amp; Audit Readiness</span>
                <span className="font-bold text-[#191D1B]">Automated Process Checkpoints</span>
              </div>
            </div>
            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() => setIsBenefitsModalOpen(false)}
                className="min-h-[40px] px-4 py-2 text-xs font-semibold text-white bg-[#0B3D2E] hover:bg-[#0D4A38] rounded-lg cursor-pointer"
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
            api.getConversationDocuments(activeConversationId).then((docs) => {
              if (!docs) return;
              setAttachedDocuments((prev) => {
                const prevIds = new Set(prev.map((d) => d.id));
                const newlyAdded = docs.filter((d) => !prevIds.has(d.id));
                if (newlyAdded.length > 0) {
                  setPendingAttachments((curr) => {
                    const currIds = new Set(curr.map((d) => d.id));
                    return [...curr, ...newlyAdded.filter((d) => !currIds.has(d.id))];
                  });
                }
                return docs;
              });
            });
          }}
          conversationId={activeConversationId}
          onDocumentsUpdated={(documents) => {
            setAttachedDocuments((prev) => {
              const prevIds = new Set(prev.map((d) => d.id));
              const newlyAdded = documents.filter((d) => !prevIds.has(d.id));
              if (newlyAdded.length > 0) {
                setPendingAttachments((curr) => {
                  const currIds = new Set(curr.map((d) => d.id));
                  return [...curr, ...newlyAdded.filter((d) => !currIds.has(d.id))];
                });
              }
              return documents;
            });
          }}
        />
      )}

      {isPrivacyModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl overflow-hidden text-[#191D1B]">
            <div className="px-5 py-4 bg-[#0B3D2E] text-white flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-[#7AE0BC]" />
                <h3 className="text-sm font-bold">Privacy &amp; Data Rights</h3>
              </div>
              <button
                type="button"
                onClick={() => setIsPrivacyModalOpen(false)}
                className="p-1 rounded-lg text-white/80 hover:text-white hover:bg-white/10 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 space-y-4 text-xs">
              <div className="p-3 rounded-xl bg-[#F4F8F5] border border-[#D4E4DC] text-[#355248] leading-relaxed">
                {uploadPolicy?.notice_text ||
                  'Uploaded documents are stored temporarily for up to 5 days (120 hours) and automatically purged upon expiry.'}
              </div>

              {visitor.visitor_mode !== 'anonymous' && (
                <div className="space-y-2.5">
                  <div className="font-bold text-[11px] uppercase tracking-wider text-[#5E6763]">
                    Consent Preferences
                  </div>
                  {(
                    [
                      ['email_summary', 'Email consultation transcript & summary reports'],
                      ['followup_contact', 'CALDIM specialist follow-up outreach'],
                      ['marketing', 'Product release notifications'],
                    ] as const
                  ).map(([key, label]) => (
                    <label
                      key={key}
                      className="flex items-center justify-between gap-3 p-2.5 rounded-lg border border-[#E5EAE6] hover:bg-[#F8FAF8] cursor-pointer"
                    >
                      <span className="text-[#191D1B]">{label}</span>
                      <input
                        type="checkbox"
                        checked={Boolean(privacyConsents[key])}
                        disabled={privacyBusy}
                        onChange={async (e) => {
                          const nextVal = e.target.checked;
                          try {
                            setPrivacyBusy(true);
                            await api.updatePrivacyConsent(key, nextVal);
                            setPrivacyConsents((prev) => ({ ...prev, [key]: nextVal }));
                            if (key === 'email_summary') {
                              onVisitorUpdated?.({ ...visitor, has_email_summary_consent: nextVal });
                            }
                          } finally {
                            setPrivacyBusy(false);
                          }
                        }}
                        className="rounded border-[#9CB8AC] text-[#126D65]"
                      />
                    </label>
                  ))}
                </div>
              )}

              <div className="pt-2 border-t border-[#E5EAE6] space-y-2">
                <div className="font-bold text-[11px] uppercase tracking-wider text-rose-700">
                  Data Erasure Request (DPDP)
                </div>
                <p className="text-[11px] text-[#5E6763]">
                  Anonymize your visitor identity, purge uploaded files immediately, and end your session. Previously dispatched emails cannot be recalled.
                </p>
                {!privacyConfirmErase ? (
                  <button
                    type="button"
                    onClick={() => setPrivacyConfirmErase(true)}
                    className="w-full py-2 px-3 rounded-xl border border-rose-300 text-rose-700 hover:bg-rose-50 font-semibold cursor-pointer"
                  >
                    Erase My Data &amp; End Session
                  </button>
                ) : (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={privacyBusy}
                      onClick={async () => {
                        try {
                          setPrivacyBusy(true);
                          await api.submitErasureRequest('Visitor requested self-service erasure in consultation');
                          setIsPrivacyModalOpen(false);
                          onForceLogoutAfterErasure?.();
                        } finally {
                          setPrivacyBusy(false);
                        }
                      }}
                      className="flex-1 py-2 px-3 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-semibold cursor-pointer"
                    >
                      {privacyBusy ? 'Erasing...' : 'Confirm Permanent Erasure'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setPrivacyConfirmErase(false)}
                      className="py-2 px-3 rounded-xl border border-[#DDE2DE] text-[#4E5954] font-semibold cursor-pointer"
                    >
                      Cancel
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {isFollowUpModalOpen && (
        <ProgressiveFollowUpModal
          isOpen={isFollowUpModalOpen}
          onClose={() => setIsFollowUpModalOpen(false)}
          visitor={visitor}
          conversationId={activeConversationId}
          discoveredIndustry={consultationState?.discovered_industry}
          onUpgraded={(updatedVisitor) => {
            onVisitorUpdated?.(updatedVisitor);
            setConsultationState((prev) =>
              prev
                ? {
                    ...prev,
                    visitor_mode: updatedVisitor.visitor_mode,
                    visitor_category: updatedVisitor.visitor_category,
                    email_verification_status: updatedVisitor.email_verification_status,
                    follow_up_offer_state: 'accepted',
                  }
                : prev
            );
            setSidebarRefreshKey((k) => k + 1);
          }}
        />
      )}
    </div>
  );
};

export default ConsultationChat;
