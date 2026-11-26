import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Plus,
  Search,
  Star,
  MessageSquare,
  Layers,
  Factory,
  Users,
  Wrench,
  Database,
  Trash2,
  Edit2,
  Check,
  X,
  ChevronsLeft,
  ChevronsRight,
  Zap,
  Bot,
  History,
  MoreVertical,
  ArrowRight,
  Loader2,
} from 'lucide-react';
import type { ConversationListItem } from '../../types';
import { api, formatLocalTimestamp } from '../../services/api';
import caldimLogoDark from '../../assets/caldim_logo_dark.png';
import prodEnterpriseDesk from '../../assets/prod_enterprise_desk.jpg';

export interface ChatHistorySidebarProps {
  currentConversationId: string;
  visitorId?: string;
  refreshTrigger?: number;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onSelectTab?: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
  isMobileOpen?: boolean;
  onCloseMobile?: () => void;
}

type TimeframeFilter = 'all' | 'today' | 'this_week' | 'earlier';

const TIMEFRAME_FILTERS: { id: TimeframeFilter; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'today', label: 'Today' },
  { id: 'this_week', label: 'This Week' },
  { id: 'earlier', label: 'Earlier' },
];

function stripMarkdownPreview(raw?: string | null): string {
  if (!raw) return 'No messages yet';
  const cleaned = raw
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/!\[([^\]]*)\]\([^)]+\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/(\*\*|__|\*|_|~~)/g, '')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim();
  return cleaned || 'No messages yet';
}

export const ChatHistorySidebar: React.FC<ChatHistorySidebarProps> = ({
  currentConversationId,
  visitorId,
  refreshTrigger = 0,
  onSelectConversation,
  onNewChat,
  onSelectTab,
  isCollapsed: controlledCollapsed,
  onToggleCollapse,
  isMobileOpen = false,
  onCloseMobile,
}) => {
  const storageScope = visitorId || 'default';
  const starredStorageKey = `caldim_starred_convs_${storageScope}`;

  const [internalCollapsed, setInternalCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem('caldim_chat_sidebar_collapsed') === 'true';
    } catch {
      return false;
    }
  });

  const isCollapsed = controlledCollapsed !== undefined ? controlledCollapsed : internalCollapsed;

  const handleToggleCollapse = () => {
    if (onToggleCollapse) {
      onToggleCollapse();
    } else {
      const next = !internalCollapsed;
      setInternalCollapsed(next);
      try {
        localStorage.setItem('caldim_chat_sidebar_collapsed', String(next));
      } catch {
        // Ignore storage errors in restricted contexts
      }
    }
  };

  const [conversations, setConversations] = useState<ConversationListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTimeframe, setActiveTimeframe] = useState<TimeframeFilter>('all');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [openMenuId, setOpenMenuId] = useState<string | null>(null);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [starredIds, setStarredIds] = useState<Set<string>>(() => {
    try {
      const saved = localStorage.getItem(starredStorageKey);
      return saved ? new Set(JSON.parse(saved)) : new Set();
    } catch {
      return new Set();
    }
  });

  const menuContainerRef = useRef<HTMLDivElement | null>(null);

  // Sync starred IDs when active visitor changes
  useEffect(() => {
    try {
      const saved = localStorage.getItem(starredStorageKey);
      setStarredIds(saved ? new Set(JSON.parse(saved)) : new Set());
    } catch {
      setStarredIds(new Set());
    }
  }, [starredStorageKey]);

  // Close open row menu on outside pointerdown
  useEffect(() => {
    if (!openMenuId) return;
    const handlePointerDown = (e: PointerEvent) => {
      if (menuContainerRef.current && !menuContainerRef.current.contains(e.target as Node)) {
        setOpenMenuId(null);
      }
    };
    window.addEventListener('pointerdown', handlePointerDown);
    return () => window.removeEventListener('pointerdown', handlePointerDown);
  }, [openMenuId]);

  const toggleStar = (id: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setStarredIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      try {
        localStorage.setItem(starredStorageKey, JSON.stringify(Array.from(next)));
      } catch {
        // Ignore storage quota issues
      }
      return next;
    });
  };

  const fetchConversations = useCallback(
    async (resetPage = false, explicitPage?: number) => {
      const targetPage = explicitPage ?? (resetPage ? 1 : page);
      try {
        setLoading(true);
        const res = await api.getConversations({
          search: searchQuery.trim() || undefined,
          timeframe: activeTimeframe,
          page: targetPage,
          page_size: 20,
        });

        if (res && Array.isArray(res.results)) {
          if (resetPage) {
            setConversations(res.results);
            setPage(1);
          } else {
            setConversations((prev) => {
              const existingIds = new Set(prev.map((c) => c.id));
              const newItems = res.results.filter((r) => !existingIds.has(r.id));
              return [...prev, ...newItems];
            });
            setPage(targetPage);
          }
          setHasMore(Boolean(res.has_more));
        }
      } catch (err) {
        console.error('Failed to fetch conversations:', err);
      } finally {
        setLoading(false);
      }
    },
    [searchQuery, activeTimeframe, page]
  );

  useEffect(() => {
    const delayDebounce = setTimeout(() => {
      fetchConversations(true, 1);
    }, 220);
    return () => clearTimeout(delayDebounce);
  }, [searchQuery, activeTimeframe, currentConversationId, refreshTrigger]);

  const handleRenameSubmit = async (id: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    const trimmed = editingTitle.trim();
    if (!trimmed) {
      setEditingId(null);
      return;
    }

    try {
      setActionBusyId(id);
      await api.renameConversation(id, trimmed);
      setConversations((prev) => prev.map((c) => (c.id === id ? { ...c, title: trimmed } : c)));
      setEditingId(null);
    } catch (err) {
      console.error('Failed to rename conversation:', err);
    } finally {
      setActionBusyId(null);
    }
  };

  const handleDeleteConfirmed = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      setActionBusyId(id);
      await api.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      setConfirmDeleteId(null);
      setOpenMenuId(null);
      if (id === currentConversationId) {
        onNewChat();
      }
    } catch (err) {
      console.error('Failed to delete conversation:', err);
    } finally {
      setActionBusyId(null);
    }
  };

  const formatTimestamp = (dateStr?: string) => {
    if (!dateStr) return 'Recently';
    return formatLocalTimestamp(dateStr);
  };

  const getDomainIcon = (title: string = '', topic: string = '') => {
    const combined = `${title} ${topic}`.toLowerCase();
    if (
      combined.includes('warehouse') ||
      combined.includes('wms') ||
      combined.includes('inventory') ||
      combined.includes('logistics') ||
      combined.includes('dispatch')
    ) {
      return <Layers className="w-4 h-4 text-[#0F523C]" />;
    }
    if (
      combined.includes('workforce') ||
      combined.includes('payroll') ||
      combined.includes('attendance') ||
      combined.includes('timesheet') ||
      combined.includes('caltims')
    ) {
      return <Users className="w-4 h-4 text-[#126D65]" />;
    }
    if (
      combined.includes('maintenance') ||
      combined.includes('machine') ||
      combined.includes('uptime') ||
      combined.includes('asset') ||
      combined.includes('cmms')
    ) {
      return <Wrench className="w-4 h-4 text-[#0B3D2E]" />;
    }
    if (
      combined.includes('energy') ||
      combined.includes('power') ||
      combined.includes('ems') ||
      combined.includes('carbon') ||
      combined.includes('calems')
    ) {
      return <Zap className="w-4 h-4 text-[#126D65]" />;
    }
    if (
      combined.includes('production') ||
      combined.includes('bottleneck') ||
      combined.includes('manufacturing') ||
      combined.includes('shopfloor') ||
      combined.includes('ped') ||
      combined.includes('material handling')
    ) {
      return <Factory className="w-4 h-4 text-[#0B3D2E]" />;
    }
    if (
      combined.includes('erp') ||
      combined.includes('procurement') ||
      combined.includes('calbuy') ||
      combined.includes('vendor') ||
      combined.includes('sync')
    ) {
      return <Database className="w-4 h-4 text-[#126D65]" />;
    }
    return <MessageSquare className="w-4 h-4 text-[#0F523C]" />;
  };

  const displayConversations = [...conversations].sort((a, b) => {
    const aStarred = starredIds.has(a.id);
    const bStarred = starredIds.has(b.id);
    if (aStarred && !bStarred) return -1;
    if (!aStarred && bStarred) return 1;
    return 0;
  });

  const handleSelectRow = (id: string) => {
    setOpenMenuId(null);
    setConfirmDeleteId(null);
    onSelectConversation(id);
    onCloseMobile?.();
  };

  // Collapsed desktop rail view
  if (isCollapsed && !isMobileOpen) {
    return (
      <aside
        className="hidden lg:flex w-[68px] bg-white border-r border-[#DDE2DE] flex-col h-full shrink-0 transition-all duration-200 select-none z-20"
        aria-label="Collapsed Chat History Sidebar"
      >
        <div className="p-2.5 border-b border-[#DDE2DE] flex items-center justify-center">
          <button
            type="button"
            onClick={handleToggleCollapse}
            title="Expand Chat History (Ctrl+[)"
            aria-label="Expand Chat History"
            className="w-11 h-11 rounded-lg flex items-center justify-center text-[#0B3D2E] hover:bg-[#E9F5EE] transition-colors cursor-pointer"
          >
            <ChevronsRight className="w-5 h-5" />
          </button>
        </div>

        <div className="p-2.5 border-b border-[#DDE2DE] flex justify-center">
          <button
            type="button"
            onClick={onNewChat}
            title="New Conversation"
            aria-label="New Conversation"
            className="w-11 h-11 rounded-xl bg-[#0B3D2E] hover:bg-[#0D4A38] text-white flex items-center justify-center shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain py-2.5 px-2 space-y-2 scrollbar-none">
          {displayConversations.map((item) => {
            const isActive = item.id === currentConversationId;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleSelectRow(item.id)}
                title={`${item.title}\n${stripMarkdownPreview(item.topic_summary || item.last_message_preview)}`}
                className={`w-11 h-11 rounded-xl flex items-center justify-center mx-auto transition-all cursor-pointer relative ${
                  isActive
                    ? 'bg-[#E6F4EC] text-[#0B3D2E] border border-[#126D65]/50 shadow-xs'
                    : 'text-[#68716D] hover:bg-[#F3F5F3] hover:text-[#191D1B]'
                }`}
              >
                {getDomainIcon(item.title, item.topic_summary)}
                {starredIds.has(item.id) && (
                  <span className="w-2 h-2 rounded-full bg-amber-500 absolute top-1.5 right-1.5" />
                )}
              </button>
            );
          })}
        </div>

        <div className="p-2.5 border-t border-[#DDE2DE] flex justify-center">
          <button
            type="button"
            onClick={() => onSelectTab?.('showcase')}
            title="Explore CALDIM Solutions"
            className="w-10 h-10 rounded-lg bg-[#F7F8F6] hover:bg-[#E9F5EE] border border-[#DDE2DE] flex items-center justify-center p-1.5 transition-colors cursor-pointer"
          >
            <img
              src={caldimLogoDark}
              alt="CALDIM"
              className="w-full h-full object-contain"
            />
          </button>
        </div>
      </aside>
    );
  }

  return (
    <aside
      className="w-[292px] sm:w-[304px] lg:w-[276px] xl:w-[296px] bg-white border-r border-[#DDE2DE] flex flex-col h-full shrink-0 select-none shadow-sm lg:shadow-none"
      aria-label="Chat History Sidebar"
    >
      {/* Top Heading + Collapse/Close */}
      <div className="px-4 pt-3.5 pb-2.5 flex items-center justify-between border-b border-[#EEF1EE]">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-[#0B3D2E]" strokeWidth={2} />
          <h2 className="text-[14px] font-bold text-[#191D1B] tracking-tight">Chat History</h2>
        </div>

        <div className="flex items-center gap-1">
          {!isMobileOpen && (
            <button
              type="button"
              onClick={handleToggleCollapse}
              title="Collapse Sidebar (Ctrl+[)"
              aria-label="Collapse Chat History"
              className="hidden lg:inline-flex w-9 h-9 rounded-lg items-center justify-center text-[#68716D] hover:text-[#0B3D2E] hover:bg-[#F1F4F1] transition-colors cursor-pointer"
            >
              <ChevronsLeft className="w-4 h-4" />
            </button>
          )}
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close Sidebar"
              className="lg:hidden w-10 h-10 rounded-lg flex items-center justify-center text-[#68716D] hover:text-[#191D1B] hover:bg-[#F1F4F1] transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Primary Action & Filters */}
      <div className="px-3.5 pt-3 pb-2.5 space-y-2.5 border-b border-[#EEF1EE]">
        <button
          type="button"
          onClick={() => {
            onNewChat();
            onCloseMobile?.();
          }}
          className="w-full min-h-[44px] px-4 rounded-xl bg-[#0B3D2E] hover:bg-[#0D4A38] active:bg-[#083024] text-white text-[13px] font-semibold flex items-center justify-center gap-2 shadow-xs transition-colors cursor-pointer"
        >
          <Plus className="w-4 h-4" strokeWidth={2.2} />
          <span>New Conversation</span>
        </button>

        {/* Search Field */}
        <div className="relative">
          <Search className="w-4 h-4 text-[#68716D] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search conversations..."
            aria-label="Search conversations"
            className="w-full min-h-[40px] pl-9 pr-8 py-1.5 bg-[#F6F8F6] border border-[#DDE2DE] rounded-lg text-xs text-[#191D1B] placeholder-[#68716D] focus:outline-none focus:bg-white focus:border-[#126D65] transition-colors"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery('')}
              aria-label="Clear search"
              className="w-7 h-7 rounded-md flex items-center justify-center text-[#68716D] hover:text-[#191D1B] absolute right-1.5 top-1/2 -translate-y-1/2 cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Timeframe Filter Pills */}
        <div className="flex items-center gap-1 overflow-x-auto scrollbar-none pb-0.5" role="tablist" aria-label="Timeframe filters">
          {TIMEFRAME_FILTERS.map((tab) => {
            const isActive = activeTimeframe === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveTimeframe(tab.id)}
                className={`px-2.5 py-1.5 rounded-lg text-[11px] font-semibold whitespace-nowrap transition-colors cursor-pointer ${
                  isActive
                    ? 'bg-[#0B3D2E] text-white shadow-2xs'
                    : 'text-[#545E59] hover:text-[#191D1B] hover:bg-[#F2F4F2]'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Scrollable Conversation List */}
      <div
        ref={menuContainerRef}
        className="flex-1 min-h-0 overflow-y-auto overscroll-contain px-3 py-2.5 space-y-2"
      >
        {loading && conversations.length === 0 && (
          <div className="py-8 flex flex-col items-center justify-center text-xs text-[#68716D] gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-[#126D65]" />
            <span>Loading conversations...</span>
          </div>
        )}

        {displayConversations.map((item) => {
          const isActive = item.id === currentConversationId;
          const isEditing = editingId === item.id;
          const isStarred = starredIds.has(item.id);
          const isConfirmDelete = confirmDeleteId === item.id;
          const isMenuOpen = openMenuId === item.id;
          const previewText = stripMarkdownPreview(item.topic_summary || item.last_message_preview);

          return (
            <div
              key={item.id}
              onClick={() => {
                if (!isEditing && !isConfirmDelete) {
                  handleSelectRow(item.id);
                }
              }}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !isEditing && !isConfirmDelete) {
                  handleSelectRow(item.id);
                }
              }}
              className={`group relative p-3 rounded-xl transition-all cursor-pointer border ${
                isActive
                  ? 'bg-[#E9F5EE] border-[#126D65]/45 shadow-2xs'
                  : 'bg-white border-transparent hover:bg-[#F6F8F6] hover:border-[#E2E6E2]'
              }`}
            >
              {/* Active left edge marker */}
              {isActive && (
                <span className="absolute left-0 top-2.5 bottom-2.5 w-1 rounded-r-full bg-[#0B3D2E]" />
              )}

              <div className="flex items-start gap-2.5">
                <div
                  className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border ${
                    isActive
                      ? 'bg-white border-[#C3E1D1]'
                      : 'bg-[#F3F6F3] border-[#E4E8E4]'
                  }`}
                >
                  {getDomainIcon(item.title, item.topic_summary)}
                </div>

                <div className="flex-1 min-w-0 pr-1">
                  {isEditing ? (
                    <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="text"
                        value={editingTitle}
                        onChange={(e) => setEditingTitle(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') handleRenameSubmit(item.id);
                          if (e.key === 'Escape') setEditingId(null);
                        }}
                        autoFocus
                        className="w-full px-2 py-1 text-xs font-medium bg-white border border-[#126D65] rounded-md text-[#191D1B] focus:outline-none"
                      />
                      <button
                        type="button"
                        onClick={(e) => handleRenameSubmit(item.id, e)}
                        disabled={actionBusyId === item.id}
                        aria-label="Save title"
                        className="w-7 h-7 rounded-md flex items-center justify-center text-[#0B3D2E] hover:bg-[#DDF0E5] cursor-pointer"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingId(null);
                        }}
                        aria-label="Cancel rename"
                        className="w-7 h-7 rounded-md flex items-center justify-center text-[#68716D] hover:bg-[#EEF1EE] cursor-pointer"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="flex items-center justify-between gap-1.5">
                        <h3
                          className={`text-[12.5px] font-semibold truncate leading-snug ${
                            isActive ? 'text-[#0B3D2E]' : 'text-[#191D1B]'
                          }`}
                        >
                          {item.title}
                        </h3>

                        <button
                          type="button"
                          onClick={(e) => toggleStar(item.id, e)}
                          title={isStarred ? 'Unstar conversation' : 'Star conversation'}
                          aria-label={isStarred ? 'Unstar conversation' : 'Star conversation'}
                          className={`w-6 h-6 rounded-md flex items-center justify-center shrink-0 transition-colors cursor-pointer ${
                            isStarred
                              ? 'text-[#0B3D2E]'
                              : isActive
                                ? 'text-[#126D65]'
                                : 'text-[#9BA5A0] hover:text-[#0B3D2E]'
                          }`}
                        >
                          <Star
                            className={`w-3.5 h-3.5 ${
                              isStarred || isActive ? 'fill-current' : ''
                            }`}
                          />
                        </button>
                      </div>

                      <p className="text-[11px] text-[#5E6763] truncate mt-0.5">
                        {previewText}
                      </p>
                    </>
                  )}
                </div>
              </div>

              {/* Delete inline confirmation bar */}
              {isConfirmDelete ? (
                <div
                  className="mt-2 pt-2 border-t border-rose-200 flex items-center justify-between gap-2 text-[11px]"
                  onClick={(e) => e.stopPropagation()}
                >
                  <span className="font-semibold text-rose-700">Delete chat?</span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={(e) => handleDeleteConfirmed(item.id, e)}
                      disabled={actionBusyId === item.id}
                      className="px-2.5 py-1 rounded-md bg-rose-600 hover:bg-rose-700 text-white font-semibold cursor-pointer disabled:opacity-50"
                    >
                      {actionBusyId === item.id ? 'Deleting...' : 'Delete'}
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setConfirmDeleteId(null);
                      }}
                      className="px-2 py-1 rounded-md bg-white border border-[#DDE2DE] text-[#545E59] hover:text-[#191D1B] font-medium cursor-pointer"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                /* Timestamp + accessible context menu button */
                <div className="flex items-center justify-between mt-1.5 pl-10.5 text-[10.5px] text-[#6E7873]">
                  <span>{formatTimestamp(item.updated_at || item.last_message_time)}</span>

                  {!isEditing && (
                    <div className="relative">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setConfirmDeleteId(null);
                          setOpenMenuId(isMenuOpen ? null : item.id);
                        }}
                        aria-label={`Conversation options for ${item.title}`}
                        className="w-7 h-6 rounded-md flex items-center justify-center text-[#68716D] hover:text-[#191D1B] hover:bg-black/5 transition-colors cursor-pointer"
                      >
                        <MoreVertical className="w-3.5 h-3.5" />
                      </button>

                      {isMenuOpen && (
                        <div
                          onClick={(e) => e.stopPropagation()}
                          className="absolute right-0 bottom-7 w-40 bg-white border border-[#DDE2DE] rounded-xl shadow-lg py-1 z-30 text-xs"
                        >
                          <button
                            type="button"
                            onClick={() => {
                              toggleStar(item.id);
                              setOpenMenuId(null);
                            }}
                            className="w-full px-3 py-2 text-left flex items-center gap-2 text-[#191D1B] hover:bg-[#F5F7F5] cursor-pointer"
                          >
                            <Star className={`w-3.5 h-3.5 ${isStarred ? 'fill-[#0B3D2E] text-[#0B3D2E]' : 'text-[#68716D]'}`} />
                            <span>{isStarred ? 'Remove Star' : 'Star Chat'}</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(item.id);
                              setEditingTitle(item.title);
                              setOpenMenuId(null);
                            }}
                            className="w-full px-3 py-2 text-left flex items-center gap-2 text-[#191D1B] hover:bg-[#F5F7F5] cursor-pointer"
                          >
                            <Edit2 className="w-3.5 h-3.5 text-[#68716D]" />
                            <span>Rename</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setConfirmDeleteId(item.id);
                              setOpenMenuId(null);
                            }}
                            className="w-full px-3 py-2 text-left flex items-center gap-2 text-rose-700 hover:bg-rose-50 cursor-pointer"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                            <span>Delete</span>
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}

        {displayConversations.length === 0 && !loading && (
          <div className="py-10 px-3 text-center space-y-2.5">
            <div className="w-10 h-10 rounded-xl bg-[#F1F4F1] text-[#0B3D2E] flex items-center justify-center mx-auto">
              <Bot className="w-5 h-5" />
            </div>
            <div className="text-xs font-semibold text-[#191D1B]">No conversations found</div>
            <div className="text-[11px] text-[#68716D] leading-relaxed">
              {searchQuery || activeTimeframe !== 'all'
                ? 'Try clearing your search or timeframe filter.'
                : 'Select "+ New Conversation" to begin an industrial consultation.'}
            </div>
            {(searchQuery || activeTimeframe !== 'all') && (
              <button
                type="button"
                onClick={() => {
                  setSearchQuery('');
                  setActiveTimeframe('all');
                }}
                className="px-3 py-1.5 rounded-lg text-[11px] font-semibold text-[#0B3D2E] bg-[#E9F5EE] hover:bg-[#DBF0E4] transition-colors cursor-pointer"
              >
                Reset Filters
              </button>
            )}
          </div>
        )}

        {hasMore && (
          <div className="pt-1 pb-2 text-center">
            <button
              type="button"
              onClick={() => fetchConversations(false, page + 1)}
              disabled={loading}
              className="px-3 py-2 text-xs font-semibold text-[#0B3D2E] hover:bg-[#E9F5EE] rounded-lg transition-colors cursor-pointer disabled:opacity-50"
            >
              {loading ? 'Loading...' : 'Load older consultations'}
            </button>
          </div>
        )}
      </div>

      {/* Bottom Expo Showcase Promo Card */}
      <div className="p-3 border-t border-[#EEF1EE] bg-[#FAFBFA]">
        <button
          type="button"
          onClick={() => {
            onSelectTab?.('showcase');
            onCloseMobile?.();
          }}
          className="w-full relative rounded-xl overflow-hidden border border-[#DCE5DF] bg-[#F1F6F3] hover:border-[#126D65]/50 transition-all text-left group cursor-pointer"
        >
          <div className="grid grid-cols-12 items-stretch min-h-[76px]">
            <div className="col-span-5 relative overflow-hidden">
              <img
                src={prodEnterpriseDesk}
                alt="CALDIM Industrial Operations"
                className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
              />
              <div className="absolute inset-0 bg-gradient-to-r from-transparent to-[#F1F6F3]" />
            </div>
            <div className="col-span-7 py-2.5 pr-3 pl-1 flex flex-col justify-between">
              <p className="text-[12px] font-bold text-[#112A22] leading-tight">
                Smarter Industry. With CALDIM.
              </p>
              <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0B3D2E] group-hover:translate-x-0.5 transition-transform mt-1">
                Explore Our Solutions
                <ArrowRight className="w-3 h-3" />
              </span>
            </div>
          </div>
        </button>
      </div>
    </aside>
  );
};

export default ChatHistorySidebar;
