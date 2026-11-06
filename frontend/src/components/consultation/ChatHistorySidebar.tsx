import React, { useState, useEffect } from 'react';
import { 
  Plus, 
  Search, 
  Star, 
  MessageSquare, 
  Layers, 
  Factory, 
  Cog, 
  Wrench, 
  Database, 
  Trash2, 
  Edit2, 
  Check, 
  X,
  ChevronsLeft,
  ChevronsRight,
  Zap,
  Bot
} from 'lucide-react';
import type { ConversationListItem } from '../../types';
import { api, formatLocalTimestamp } from '../../services/api';

interface ChatHistorySidebarProps {
  currentConversationId: string;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onSelectTab?: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
  isCollapsed?: boolean;
  onToggleCollapse?: () => void;
}

export const ChatHistorySidebar: React.FC<ChatHistorySidebarProps> = ({
  currentConversationId,
  onSelectConversation,
  onNewChat,
  isCollapsed: controlledCollapsed,
  onToggleCollapse
}) => {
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
      } catch {}
    }
  };

  const [conversations, setConversations] = useState<ConversationListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeTimeframe, setActiveTimeframe] = useState<'all' | 'today' | 'this_week' | 'earlier'>('all');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [starredIds, setStarredIds] = useState<Set<string>>(() => {
    try {
      const saved = localStorage.getItem('caldim_starred_convs');
      return saved ? new Set(JSON.parse(saved)) : new Set();
    } catch {
      return new Set();
    }
  });

  const toggleStar = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setStarredIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      try {
        localStorage.setItem('caldim_starred_convs', JSON.stringify(Array.from(next)));
      } catch (err) {
        console.error('Failed to save starred:', err);
      }
      return next;
    });
  };

  // Load conversations from backend
  const fetchConversations = async (resetPage = false) => {
    try {
      setLoading(true);
      const currentPage = resetPage ? 1 : page;
      const res = await api.getConversations({
        search: searchQuery,
        timeframe: activeTimeframe,
        page: currentPage,
        page_size: 20
      });

      if (res && res.results) {
        if (resetPage) {
          setConversations(res.results);
          setPage(1);
        } else {
          setConversations(prev => {
            const existingIds = new Set(prev.map(c => c.id));
            const newItems = res.results.filter(r => !existingIds.has(r.id));
            return [...prev, ...newItems];
          });
        }
        setHasMore(res.has_more);
      }
    } catch (err) {
      console.error('Failed to fetch conversations:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const delayDebounce = setTimeout(() => {
      fetchConversations(true);
    }, 250);
    return () => clearTimeout(delayDebounce);
  }, [searchQuery, activeTimeframe]);

  // Handle renaming
  const handleRename = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!editingTitle.trim()) return;

    try {
      await api.renameConversation(id, editingTitle.trim());
      setConversations(prev => prev.map(c => c.id === id ? { ...c, title: editingTitle.trim() } : c));
      setEditingId(null);
    } catch (err) {
      console.error('Failed to rename conversation:', err);
    }
  };

  // Handle deletion
  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to delete this consultation history?')) return;

    try {
      await api.deleteConversation(id);
      setConversations(prev => prev.filter(c => c.id !== id));
      if (id === currentConversationId) {
        onNewChat();
      }
    } catch (err) {
      console.error('Failed to delete conversation:', err);
    }
  };

  // Format date grouping helper
  const formatTimestamp = (dateStr?: string) => {
    if (!dateStr) return 'Recently';
    return formatLocalTimestamp(dateStr);
  };

  // Icon mapping helper based on domain/topic
  const getDomainIcon = (title: string = '', topic: string = '') => {
    const combined = `${title} ${topic}`.toLowerCase();
    if (combined.includes('warehouse') || combined.includes('wms') || combined.includes('inventory') || combined.includes('dispatch')) {
      return <Layers className="w-4 h-4 text-[#126D65]" />;
    }
    if (combined.includes('workforce') || combined.includes('payroll') || combined.includes('attendance') || combined.includes('timesheet')) {
      return <Cog className="w-4 h-4 text-emerald-600" />;
    }
    if (combined.includes('maintenance') || combined.includes('machine') || combined.includes('uptime') || combined.includes('cmms')) {
      return <Wrench className="w-4 h-4 text-amber-600" />;
    }
    if (combined.includes('energy') || combined.includes('power') || combined.includes('ems') || combined.includes('carbon')) {
      return <Zap className="w-4 h-4 text-cyan-600" />;
    }
    if (combined.includes('production') || combined.includes('bottleneck') || combined.includes('manufacturing')) {
      return <Factory className="w-4 h-4 text-teal-600" />;
    }
    if (combined.includes('erp') || combined.includes('integration') || combined.includes('sync') || combined.includes('sap')) {
      return <Database className="w-4 h-4 text-blue-600" />;
    }
    return <MessageSquare className="w-4 h-4 text-[#126D65]" />;
  };

  // Sort: starred first, then chronological
  const displayConversations = [...conversations].sort((a, b) => {
    const aStarred = starredIds.has(a.id);
    const bStarred = starredIds.has(b.id);
    if (aStarred && !bStarred) return -1;
    if (!aStarred && bStarred) return 1;
    return 0;
  });

  // COLLAPSED VIEW
  if (isCollapsed) {
    return (
      <aside 
        className="w-16 bg-white border-r border-[#DDE2DE] flex flex-col h-full shrink-0 transition-all duration-300 select-none z-20"
        aria-label="Collapsed Chat History Sidebar"
      >
        {/* Toggle Expand Header */}
        <div className="p-3 border-b border-[#DDE2DE] flex items-center justify-center">
          <button
            onClick={handleToggleCollapse}
            title="Expand Chat History (Ctrl+[)"
            className="w-9 h-9 rounded-lg flex items-center justify-center text-[#68716D] hover:text-[#126D65] hover:bg-[#F0F2EF] transition-colors cursor-pointer"
          >
            <ChevronsRight className="w-5 h-5 text-[#126D65]" />
          </button>
        </div>

        {/* Compact New Chat Icon */}
        <div className="p-2.5 border-b border-[#DDE2DE] flex justify-center">
          <button
            onClick={onNewChat}
            title="Start New Consultation"
            className="w-10 h-10 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white flex items-center justify-center shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="w-5 h-5" />
          </button>
        </div>

        {/* Compact Icon List */}
        <div className="flex-1 overflow-y-auto py-3 px-2 space-y-2">
          {displayConversations.map((item) => {
            const isActive = item.id === currentConversationId;
            return (
              <button
                key={item.id}
                onClick={() => onSelectConversation(item.id)}
                title={`${item.title}\n${item.topic_summary || item.last_message_preview || ''}`}
                className={`w-10 h-10 rounded-xl flex items-center justify-center mx-auto transition-all cursor-pointer relative group ${
                  isActive
                    ? 'bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/40 shadow-xs'
                    : 'text-[#68716D] hover:bg-[#F7F7F4] hover:text-[#191D1B]'
                }`}
              >
                {getDomainIcon(item.title, item.topic_summary)}
                {starredIds.has(item.id) && (
                  <span className="w-2 h-2 rounded-full bg-amber-500 absolute top-1 right-1" />
                )}
              </button>
            );
          })}
        </div>

        {/* Bottom Logo Emblem */}
        <div className="p-3 border-t border-[#DDE2DE] flex justify-center">
          <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center font-bold text-xs">
            //
          </div>
        </div>
      </aside>
    );
  }

  // EXPANDED VIEW
  return (
    <aside 
      className="w-72 sm:w-80 bg-white border-r border-[#DDE2DE] flex flex-col h-full shrink-0 transition-all duration-300 z-20"
      aria-label="Expanded Chat History Sidebar"
    >
      {/* Top Header: Chat History Title + Collapse Button */}
      <div className="px-4 py-3 border-b border-[#DDE2DE] flex items-center justify-between">
        <h2 className="text-sm font-bold text-[#191D1B] tracking-tight">Chat History</h2>
        <button
          onClick={handleToggleCollapse}
          title="Collapse Sidebar"
          className="p-1 rounded-md text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF] transition-colors cursor-pointer"
        >
          <ChevronsLeft className="w-4 h-4" />
        </button>
      </div>

      {/* + New Chat Button (Full Width Green) */}
      <div className="p-3 border-b border-[#DDE2DE]">
        <button
          onClick={onNewChat}
          className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>New Chat</span>
        </button>
      </div>

      {/* Search Input & Timeframe Filters */}
      <div className="p-3 border-b border-[#DDE2DE] space-y-2.5">
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-[#68716D] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search conversations..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-8 pr-7 py-1.5 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] text-[#191D1B] placeholder-[#8E9893] transition-colors"
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery('')}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-[#8E9893] hover:text-[#191D1B]"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Filter Pills */}
        <div className="flex items-center gap-1 text-[11px] font-medium overflow-x-auto no-scrollbar">
          <button
            onClick={() => setActiveTimeframe('all')}
            className={`px-2.5 py-1 rounded-md transition-colors cursor-pointer ${
              activeTimeframe === 'all'
                ? 'bg-[#126D65] text-white font-semibold shadow-xs'
                : 'text-[#68716D] hover:bg-[#F0F2EF]'
            }`}
          >
            All
          </button>
          <button
            onClick={() => setActiveTimeframe('today')}
            className={`px-2.5 py-1 rounded-md transition-colors cursor-pointer ${
              activeTimeframe === 'today'
                ? 'bg-[#126D65] text-white font-semibold shadow-xs'
                : 'text-[#68716D] hover:bg-[#F0F2EF]'
            }`}
          >
            Today
          </button>
          <button
            onClick={() => setActiveTimeframe('this_week')}
            className={`px-2.5 py-1 rounded-md transition-colors cursor-pointer ${
              activeTimeframe === 'this_week'
                ? 'bg-[#126D65] text-white font-semibold shadow-xs'
                : 'text-[#68716D] hover:bg-[#F0F2EF]'
            }`}
          >
            This Week
          </button>
          <button
            onClick={() => setActiveTimeframe('earlier')}
            className={`px-2.5 py-1 rounded-md transition-colors cursor-pointer ${
              activeTimeframe === 'earlier'
                ? 'bg-[#126D65] text-white font-semibold shadow-xs'
                : 'text-[#68716D] hover:bg-[#F0F2EF]'
            }`}
          >
            Earlier
          </button>
        </div>
      </div>

      {/* Conversation Cards List */}
      <div className="flex-1 overflow-y-auto p-2.5 space-y-2">
        {displayConversations.map((item) => {
          const isActive = item.id === currentConversationId;
          const isEditing = editingId === item.id;

          return (
            <div
              key={item.id}
              onClick={() => {
                if (!isEditing) onSelectConversation(item.id);
              }}
              className={`group relative p-3 rounded-xl border transition-all cursor-pointer ${
                isActive
                  ? 'bg-[#E8F2F0] border-[#126D65]/40 shadow-xs'
                  : 'bg-white hover:bg-[#F7F7F4] border-transparent hover:border-[#DDE2DE]'
              }`}
            >
              <div className="flex items-start gap-2.5">
                {/* Domain Icon */}
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border ${
                  isActive ? 'bg-white border-[#126D65]/30' : 'bg-[#F0F2EF] border-[#DDE2DE]'
                }`}>
                  {getDomainIcon(item.title, item.topic_summary)}
                </div>

                {/* Title & Preview */}
                <div className="flex-1 min-w-0 pr-4">
                  {isEditing ? (
                    <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                      <input
                        type="text"
                        value={editingTitle}
                        onChange={(e) => setEditingTitle(e.target.value)}
                        className="w-full text-xs font-semibold bg-white border border-[#126D65] rounded px-1.5 py-0.5 outline-none"
                        autoFocus
                      />
                      <button
                        onClick={(e) => handleRename(item.id, e)}
                        className="text-[#126D65] hover:text-[#104E49] p-0.5"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingId(null);
                        }}
                        className="text-[#8E9893] hover:text-[#191D1B] p-0.5"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <h3 className={`text-xs font-bold truncate ${
                        isActive ? 'text-[#104E49]' : 'text-[#191D1B]'
                      }`}>
                        {item.title}
                      </h3>
                      <p className="text-[11px] text-[#68716D] truncate mt-0.5">
                        {item.topic_summary || item.last_message_preview || 'No messages yet'}
                      </p>
                    </>
                  )}
                </div>

                {/* Top-Right Star Indicator */}
                {!isEditing && (
                  <button
                    type="button"
                    onClick={(e) => toggleStar(item.id, e)}
                    title={starredIds.has(item.id) ? "Unstar conversation" : "Star conversation"}
                    className={`absolute right-2.5 top-2.5 transition-colors p-0.5 rounded ${
                      starredIds.has(item.id)
                        ? 'text-amber-500 fill-amber-500'
                        : isActive 
                          ? 'text-[#126D65] fill-[#126D65]' 
                          : 'text-[#8E9893] opacity-0 group-hover:opacity-100 hover:text-amber-500'
                    }`}
                  >
                    <Star className={`w-3.5 h-3.5 ${starredIds.has(item.id) || isActive ? 'fill-current' : ''}`} />
                  </button>
                )}
              </div>

              {/* Timestamp & Hover Actions */}
              <div className="flex items-center justify-between mt-1.5 pl-10.5 text-[10px] text-[#8E9893]">
                <span>{formatTimestamp(item.updated_at || item.last_message_time)}</span>

                {!isEditing && (
                  <div className="opacity-0 group-hover:opacity-100 flex items-center gap-1.5 transition-opacity">
                    <button
                      title="Rename"
                      onClick={(e) => {
                        e.stopPropagation();
                        setEditingId(item.id);
                        setEditingTitle(item.title);
                      }}
                      className="hover:text-[#126D65] p-0.5"
                    >
                      <Edit2 className="w-3 h-3" />
                    </button>
                    <button
                      title="Delete"
                      onClick={(e) => handleDelete(item.id, e)}
                      className="hover:text-rose-600 p-0.5"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {displayConversations.length === 0 && !loading && (
          <div className="py-12 px-3 text-center space-y-2">
            <div className="w-9 h-9 rounded-xl bg-[#F0F2EF] text-[#68716D] flex items-center justify-center mx-auto">
              <Bot className="w-4 h-4 text-[#8E9893]" />
            </div>
            <div className="text-xs font-semibold text-[#191D1B]">No conversations found</div>
            <div className="text-[11px] text-[#68716D]">
              {searchQuery ? 'Try another search query.' : 'Click "+ New Chat" to start an advisory consultation.'}
            </div>
          </div>
        )}

        {hasMore && (
          <div className="pt-2 text-center">
            <button
              onClick={() => {
                setPage(p => p + 1);
                fetchConversations(false);
              }}
              disabled={loading}
              className="text-xs font-medium text-[#126D65] hover:text-[#104E49] flex items-center justify-center gap-1 mx-auto py-1"
            >
              <span>{loading ? 'Loading...' : 'Load more ▾'}</span>
            </button>
          </div>
        )}
      </div>

      {/* Industrial Motto Footer matching CALDIM styling */}
      <div className="p-3 border-t border-[#DDE2DE] bg-[#F7F7F4]/80">
        <p className="text-[10px] font-bold text-[#191D1B] tracking-tight leading-snug">
          Industrial Intelligence for Modern Enterprises
        </p>
        <div className="w-6 h-0.5 bg-[#126D65] rounded mt-1"></div>
      </div>
    </aside>
  );
};

export default ChatHistorySidebar;