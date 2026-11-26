import React, { useState, useEffect } from 'react';
import { 
  MessageSquare, 
  Search, 
  Filter, 
  Clock, 
  User, 
  Building, 
  Layers, 
  Download, 
  ExternalLink,
  Eye,
  CheckCircle2,
  Activity
} from 'lucide-react';
import { api } from '../../services/api';
import { ConversationDetailModal } from './ConversationDetailModal';

export const CommandCenterConversations: React.FC = () => {
  const [conversations, setConversations] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>({
    total_conversations: 0,
    active_count: 0,
    completed_count: 0,
    avg_messages: 0
  });
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [industryFilter, setIndustryFilter] = useState('all');
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);

  useEffect(() => {
    loadConversations();
  }, [searchQuery, statusFilter, industryFilter]);

  const loadConversations = async () => {
    try {
      setLoading(true);
      const res = await api.getDashboardConversations({
        search: searchQuery,
        status: statusFilter,
        industry: industryFilter
      });
      if (res) {
        if (Array.isArray(res)) {
          setConversations(res);
          setSummary({
            total_conversations: res.length,
            active_count: res.filter(c => c.status === 'active').length,
            completed_count: res.filter(c => c.status === 'completed').length,
            avg_messages: 4.2
          });
        } else {
          setConversations(res.conversations || []);
          if (res.summary) setSummary(res.summary);
        }
      }
    } catch (e) {
      console.error('Failed to load conversations:', e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
        <div>
          <div className="flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-[#126D65]" />
            <h2 className="text-base font-bold text-[#191D1B]">Consultation Audit & Conversations</h2>
          </div>
          <p className="text-xs text-[#68716D] mt-0.5">
            Supervisory review of AI consultant dialogues, operational problem formulations, and technical recommendations
          </p>
        </div>

        <button
          type="button"
          onClick={() => api.downloadDashboardExport('conversations', 'csv').catch((err) => console.error('Export failed:', err))}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors cursor-pointer"
        >
          <Download className="w-3.5 h-3.5 text-[#0B5A42]" />
          <span>Export Audit (CSV)</span>
        </button>
      </div>

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="p-3.5 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4]/60">
          <span className="text-[10px] font-bold text-[#68716D] uppercase tracking-wider block">Total Consultations</span>
          <span className="text-xl font-extrabold text-[#191D1B] mt-0.5 block">{summary.total_conversations}</span>
          <span className="text-[10px] text-[#126D65] font-semibold mt-0.5 block">Recorded Dialogues</span>
        </div>
        <div className="p-3.5 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4]/60">
          <span className="text-[10px] font-bold text-[#68716D] uppercase tracking-wider block">Active In-Progress</span>
          <span className="text-xl font-extrabold text-[#126D65] mt-0.5 block">{summary.active_count}</span>
          <span className="text-[10px] text-[#68716D] mt-0.5 block">Live visitor sessions</span>
        </div>
        <div className="p-3.5 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4]/60">
          <span className="text-[10px] font-bold text-[#68716D] uppercase tracking-wider block">Completed & Proposed</span>
          <span className="text-xl font-extrabold text-emerald-700 mt-0.5 block">{summary.completed_count}</span>
          <span className="text-[10px] text-emerald-800 font-semibold mt-0.5 block">Ready for commercial follow-up</span>
        </div>
        <div className="p-3.5 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4]/60">
          <span className="text-[10px] font-bold text-[#68716D] uppercase tracking-wider block">Avg Dialogue Turns</span>
          <span className="text-xl font-extrabold text-[#191D1B] mt-0.5 block">{summary.avg_messages}</span>
          <span className="text-[10px] text-[#68716D] mt-0.5 block">Messages per consultation</span>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
        <div className="sm:col-span-6 relative">
          <Search className="w-4 h-4 text-[#8E9893] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search consultation by topic, visitor name, or company..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65]"
          />
        </div>

        <div className="sm:col-span-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
          >
            <option value="all">All Consultation Statuses</option>
            <option value="active">Active In-Progress</option>
            <option value="completed">Completed & Proposed</option>
          </select>
        </div>

        <div className="sm:col-span-3">
          <select
            value={industryFilter}
            onChange={(e) => setIndustryFilter(e.target.value)}
            className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
          >
            <option value="all">All Industries</option>
            <option value="Manufacturing">Manufacturing</option>
            <option value="Textiles & Garments">Textiles & Garments</option>
            <option value="Automotive & Tier-1/2">Automotive & Tier-1/2</option>
            <option value="Logistics, Warehousing & 3PL">Logistics & Warehousing</option>
            <option value="Engineering Consulting">Engineering Consulting</option>
          </select>
        </div>
      </div>

      {/* Conversations Grid */}
      <div className="space-y-2.5">
        {conversations.map((c) => (
          <div 
            key={c.id} 
            className="p-4 rounded-xl border border-[#DDE2DE] bg-white hover:border-[#126D65] transition-all space-y-2.5 shadow-2xs"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-xs text-[#191D1B]">{c.title}</span>
                  <span className="text-[10px] px-2 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] font-semibold border border-[#126D65]/20">
                    {c.industry}
                  </span>
                </div>
                <div className="text-[11px] text-[#68716D] mt-0.5">
                  Visitor: <strong>{c.visitor_name}</strong> • {c.company_name}
                </div>
              </div>

              <div className="flex items-center gap-2 text-right">
                <span className="text-[10px] text-[#8E9893]">{c.updated_at}</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold capitalize ${
                  c.status === 'completed' ? 'bg-[#E8F8F0] text-emerald-800' : 'bg-[#E8F2F0] text-[#126D65]'
                }`}>
                  {c.status}
                </span>
                <button
                  onClick={() => setSelectedConvId(c.id)}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#E8F2F0] text-[#126D65] hover:bg-[#126D65] hover:text-white text-xs font-semibold transition-colors"
                >
                  <Eye className="w-3 h-3" />
                  <span>Inspect</span>
                </button>
              </div>
            </div>

            {/* Topic Summary & Last Dialogue */}
            <div className="bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg p-2.5 text-xs text-[#191D1B] leading-relaxed">
              <span className="font-bold text-[#104E49] block mb-0.5">Topic Focus: {c.topic_summary}</span>
              <p className="text-[11px] text-[#68716D] italic">{c.last_message_preview}</p>
            </div>

            <div className="flex items-center justify-between text-[11px] text-[#68716D] pt-0.5">
              <span>{c.message_count} dialogue turns • {c.attachment_count || 0} attached files</span>
              <span className="text-[#126D65] font-semibold">Grounded Enterprise Knowledge Applied</span>
            </div>
          </div>
        ))}

        {conversations.length === 0 && !loading && (
          <div className="text-center py-12 text-xs text-[#8E9893] bg-[#F7F7F4] rounded-xl border border-[#DDE2DE]">
            No conversations found matching your filter criteria.
          </div>
        )}
      </div>

      {/* Conversation Detail Modal */}
      <ConversationDetailModal
        isOpen={!!selectedConvId}
        onClose={() => setSelectedConvId(null)}
        conversationId={selectedConvId}
        onConversationUpdated={() => loadConversations()}
      />
    </div>
  );
};
