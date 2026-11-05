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
  LayoutGrid,
  TrendingUp,
  BookOpen
} from 'lucide-react';
import type { ConversationListItem } from '../../types';
import { api, formatLocalTimestamp } from '../../services/api';

interface ChatHistorySidebarProps {
  currentConversationId: string;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onSelectTab?: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
}

export const ChatHistorySidebar: React.FC<ChatHistorySidebarProps> = ({
  currentConversationId,
  onSelectConversation,
  onNewChat,
  onSelectTab
}) => {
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
        page_size: 15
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
    fetchConversations(true);
  }, [searchQuery, activeTimeframe, currentConversationId]);

  const handleRename = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!editingTitle.trim()) {
      setEditingId(null);
      return;
    }
    try {
      await api.renameConversation(id, editingTitle.trim());
      setConversations(prev => prev.map(c => c.id === id ? { ...c, title: editingTitle.trim() } : c));
    } catch (err) {
      console.error('Failed to rename conversation:', err);
    } finally {
      setEditingId(null);
    }
  };

  const handleDelete = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to delete this conversation?')) return;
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

  const formatTimestamp = (isoStr: string) => {
    return formatLocalTimestamp(isoStr);
  };

  const getDomainIcon = (title: string, topic?: string) => {
    const combined = `${title} ${topic || ''}`.toLowerCase();
    if (combined.includes('warehouse') || combined.includes('inventory')) {
      return <Layers className="w-4 h-4 text-[#126D65]" />;
    }
    if (combined.includes('production') || combined.includes('line') || combined.includes('manufacturing')) {
      return <Factory className="w-4 h-4 text-[#126D65]" />;
    }
    if (combined.includes('workforce') || combined.includes('employee') || combined.includes('payroll') || combined.includes('attendance')) {
      return <Cog className="w-4 h-4 text-[#126D65]" />;
    }
    if (combined.includes('asset') || combined.includes('machine') || combined.includes('maintenance')) {
      return <Wrench className="w-4 h-4 text-[#126D65]" />;
    }
    return <Database className="w-4 h-4 text-[#126D65]" />;
  };

  const displayConversations = conversations;

  return (
    <div className="flex h-full select-none">
      {/* 1. Global Icon Rail matching reference image */}
      <div className="w-16 border-r border-[#DDE2DE] bg-white flex flex-col items-center py-4 justify-between shrink-0">
        <div className="flex flex-col items-center gap-4 w-full">
          {/* Showcase tab */}
          <button
            onClick={() => onSelectTab && onSelectTab('showcase')}
            title="Showcase"
            className="w-10 h-10 rounded-xl flex items-center justify-center text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF] transition-colors"
          >
            <LayoutGrid className="w-5 h-5" />
          </button>

          {/* AI Consultation tab (Active) */}
          <button
            onClick={() => onSelectTab && onSelectTab('consultation')}
            title="AI Consultation"
            className="w-10 h-10 rounded-xl flex items-center justify-center bg-[#126D65] text-white shadow-xs"
          >
            <MessageSquare className="w-5 h-5" />
          </button>

          {/* Command Center tab */}
          <button
            onClick={() => onSelectTab && onSelectTab('dashboard')}
            title="Command Center"
            className="w-10 h-10 rounded-xl flex items-center justify-center text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF] transition-colors"
          >
            <TrendingUp className="w-5 h-5" />
          </button>

          {/* Knowledge Base tab */}
          <button
            onClick={() => onSelectTab && onSelectTab('knowledge')}
            title="Knowledge Base"
            className="w-10 h-10 rounded-xl flex items-center justify-center text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF] transition-colors"
          >
            <BookOpen className="w-5 h-5" />
          </button>
        </div>

        {/* Industrial Graphic Silhouette at Rail Bottom */}
        <div className="flex flex-col items-center px-1 text-center">
          <svg className="w-10 h-16 text-[#126D65]/40 opacity-80" viewBox="0 0 40 60" fill="currentColor">
            <path d="M4 55V35L10 38V25L18 30V15L24 18V45H36V55H4Z" />
            <circle cx="14" cy="10" r="2" />
            <circle cx="16" cy="6" r="1.5" />
            <circle cx="20" cy="8" r="1.5" />
          </svg>
          <div className="w-8 h-1 bg-[#126D65] rounded-full mt-2"></div>
        </div>
      </div>

      {/* 2. Chat History Panel */}
      <div className="w-72 bg-white border-r border-[#DDE2DE] flex flex-col h-full overflow-hidden shrink-0">
        {/* Header: Chat History & + New Chat button */}
        <div className="p-4 border-b border-[#DDE2DE] flex items-center justify-between">
          <h2 className="text-sm font-bold text-[#191D1B]">Chat History</h2>
          <button
            onClick={onNewChat}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold shadow-xs transition-all"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New Chat</span>
          </button>
        </div>

        {/* Search Bar */}
        <div className="p-3 border-b border-[#DDE2DE]">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#68716D] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search conversations..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-8 pr-3 py-1.5 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] text-[#191D1B] placeholder-[#8E9893]"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#8E9893] hover:text-[#191D1B]"
              >
                <X className="w-3 h-3" />
              </button>
            )}
          </div>

          {/* Timeframe Filter Pills */}
          <div className="flex items-center gap-1 mt-2.5 text-[11px] font-medium">
            <button
              onClick={() => setActiveTimeframe('all')}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                activeTimeframe === 'all'
                  ? 'bg-[#126D65] text-white font-semibold'
                  : 'text-[#68716D] hover:bg-[#F0F2EF]'
              }`}
            >
              All
            </button>
            <button
              onClick={() => setActiveTimeframe('today')}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                activeTimeframe === 'today'
                  ? 'bg-[#126D65] text-white font-semibold'
                  : 'text-[#68716D] hover:bg-[#F0F2EF]'
              }`}
            >
              Today
            </button>
            <button
              onClick={() => setActiveTimeframe('this_week')}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                activeTimeframe === 'this_week'
                  ? 'bg-[#126D65] text-white font-semibold'
                  : 'text-[#68716D] hover:bg-[#F0F2EF]'
              }`}
            >
              This Week
            </button>
            <button
              onClick={() => setActiveTimeframe('earlier')}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                activeTimeframe === 'earlier'
                  ? 'bg-[#126D65] text-white font-semibold'
                  : 'text-[#68716D] hover:bg-[#F0F2EF]'
              }`}
            >
              Earlier
            </button>
          </div>
        </div>

        {/* Conversation List */}
        <div className="flex-1 overflow-y-auto p-2 space-y-1.5">
          {displayConversations.map((item) => {
            const isActive = item.id === currentConversationId;
            const isEditing = editingId === item.id;

            return (
              <div
                key={item.id}
                onClick={() => {
                  if (!isEditing) onSelectConversation(item.id);
                }}
                className={`group relative p-2.5 rounded-xl border transition-all cursor-pointer ${
                  isActive
                    ? 'bg-[#E8F2F0]/50 border-[#126D65] shadow-xs'
                    : 'bg-white hover:bg-[#F7F7F4] border-transparent hover:border-[#DDE2DE]'
                }`}
              >
                <div className="flex items-start gap-2.5">
                  {/* Domain Icon */}
                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
                    isActive ? 'bg-[#126D65]/10' : 'bg-[#F0F2EF]'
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
                          className="w-full text-xs font-semibold bg-white border border-[#126D65] rounded px-1.5 py-0.5"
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
                        <div className="flex items-center justify-between gap-1">
                          <h3 className={`text-xs font-semibold truncate ${
                            isActive ? 'text-[#104E49]' : 'text-[#191D1B]'
                          }`}>
                            {item.title}
                          </h3>
                        </div>

                        <p className="text-[11px] text-[#68716D] truncate mt-0.5">
                          {item.topic_summary || item.last_message_preview}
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

                {/* Bottom Row: Time and Quick Actions on hover */}
                <div className="flex items-center justify-between mt-1 pl-10 text-[10px] text-[#8E9893]">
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
                        <Edit2 className="w-2.5 h-2.5" />
                      </button>
                      <button
                        title="Delete"
                        onClick={(e) => handleDelete(item.id, e)}
                        className="hover:text-rose-600 p-0.5"
                      >
                        <Trash2 className="w-2.5 h-2.5" />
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
                <MessageSquare className="w-4 h-4 text-[#8E9893]" />
              </div>
              <div className="text-xs font-semibold text-[#191D1B]">No conversations found</div>
              <div className="text-[11px] text-[#68716D]">
                {searchQuery ? 'Try adjusting your search query.' : 'Click "+ New Chat" above to start an advisory consultation.'}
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
                className="text-xs font-medium text-[#126D65] hover:text-[#104E49] flex items-center justify-center gap-1 mx-auto py-1.5"
              >
                <span>{loading ? 'Loading...' : 'Load more ▾'}</span>
              </button>
            </div>
          )}
        </div>

        {/* Industrial Motto Banner matching left sidebar */}
        <div className="p-3 border-t border-[#DDE2DE] bg-[#F7F7F4]/60">
          <p className="text-[10px] font-bold text-[#191D1B] tracking-tight leading-snug">
            Industrial Intelligence for Modern Enterprises
          </p>
          <div className="w-6 h-0.5 bg-[#126D65] rounded mt-1.5"></div>
        </div>
      </div>
    </div>
  );
};

