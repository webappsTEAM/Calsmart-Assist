import React, { useState, useEffect, useCallback } from 'react';
import { 
  Users, 
  Search, 
  Eye, 
  Download
} from 'lucide-react';
import { api } from '../../services/api';
import type { CommandCenterVisitor } from '../../types';

interface CommandCenterVisitorsProps {
  onSelectVisitor: (visitorId: string) => void;
}

export const CommandCenterVisitors: React.FC<CommandCenterVisitorsProps> = ({
  onSelectVisitor
}) => {
  const [visitors, setVisitors] = useState<CommandCenterVisitor[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedIndustry, setSelectedIndustry] = useState('all');
  const [selectedStatus, setSelectedStatus] = useState('all');
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [totalCount, setTotalCount] = useState(0);

  const loadVisitors = useCallback(async (reset = false, targetPage?: number) => {
    try {
      setLoading(true);
      const currentPage = reset ? 1 : (targetPage ?? page);
      const res = await api.getDashboardVisitors({
        search: searchQuery,
        industry: selectedIndustry,
        status: selectedStatus,
        page: currentPage,
        page_size: 10
      });
      if (res && res.results) {
        setVisitors(res.results);
        setTotalCount(res.count);
        setHasMore(res.has_more);
        if (reset) setPage(1);
      }
    } catch (e) {
      console.error('Failed to load visitors:', e);
    } finally {
      setLoading(false);
    }
  }, [page, searchQuery, selectedIndustry, selectedStatus]);

  useEffect(() => {
    loadVisitors(true, 1);
  }, [searchQuery, selectedIndustry, selectedStatus]);

  return (
    <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] space-y-4">
      {/* Header & Controls */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
        <div>
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-[#126D65]" />
            <h2 className="text-base font-bold text-[#191D1B]">Visitors & User Intelligence</h2>
          </div>
          <p className="text-xs text-[#68716D] mt-0.5">
            Verified visitor identities, visit continuity across expo days, and consultation engagements ({totalCount} total)
          </p>
        </div>

        <button
          type="button"
          onClick={() => api.downloadDashboardExport('visitors', 'csv').catch((err) => console.error('Export failed:', err))}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors cursor-pointer"
        >
          <Download className="w-3.5 h-3.5 text-[#0B5A42]" />
          <span>Export Directory (CSV)</span>
        </button>
      </div>

      {/* Search & Filter Bar */}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
        <div className="sm:col-span-6 relative">
          <Search className="w-4 h-4 text-[#8E9893] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by visitor name, enterprise company, or contact info..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65]"
          />
        </div>

        <div className="sm:col-span-3">
          <select
            value={selectedIndustry}
            onChange={(e) => setSelectedIndustry(e.target.value)}
            className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
          >
            <option value="all">All Industry Sectors</option>
            <option value="Manufacturing">Manufacturing</option>
            <option value="Logistics">Logistics &amp; Supply Chain</option>
            <option value="Engineering">Engineering</option>
            <option value="Retail">Retail Distribution</option>
            <option value="Healthcare">Healthcare</option>
          </select>
        </div>

        <div className="sm:col-span-3">
          <select
            value={selectedStatus}
            onChange={(e) => setSelectedStatus(e.target.value)}
            className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
          >
            <option value="all">All Account Statuses</option>
            <option value="active">Active Accounts</option>
            <option value="inactive">Disabled Accounts</option>
            <option value="anonymized">Anonymized / Purged</option>
          </select>
        </div>
      </div>

      {/* Visitors Data Table */}
      <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
        <table className="w-full text-left text-xs">
          <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase tracking-wider text-[10px] border-b border-[#DDE2DE]">
            <tr>
              <th className="p-3">Visitor &amp; Enterprise</th>
              <th className="p-3">Industry</th>
              <th className="p-3">Status</th>
              <th className="p-3">Verified Contact</th>
              <th className="p-3 text-center">Visits</th>
              <th className="p-3 text-center">Consultations</th>
              <th className="p-3">Lead Status</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#DDE2DE]">
            {visitors.map((v) => (
              <tr 
                key={v.id} 
                className="hover:bg-[#F7F7F4]/50 transition-colors cursor-pointer"
                onClick={() => onSelectVisitor(v.id)}
              >
                <td className="p-3">
                  <div className="font-bold text-[#191D1B]">{v.full_name}</div>
                  <div className="text-[11px] text-[#68716D]">{v.company_name} • {v.designation}</div>
                </td>
                <td className="p-3">
                  <span className="px-2 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] font-semibold text-[10px] border border-[#126D65]/20">
                    {v.industry}
                  </span>
                </td>
                <td className="p-3">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                    (v as any).is_active !== false 
                      ? 'bg-emerald-50 text-emerald-800 border border-emerald-200' 
                      : 'bg-red-50 text-red-700 border border-red-200'
                  }`}>
                    {(v as any).is_active !== false ? 'Active' : 'Disabled'}
                  </span>
                </td>
                <td className="p-3 text-[11px]">
                  <div className="font-mono text-[#191D1B]">{v.primary_mobile || '—'}</div>
                  <div className="text-[#68716D] truncate max-w-[150px]">{v.primary_email || '—'}</div>
                </td>
                <td className="p-3 text-center">
                  <span className="font-bold text-[#191D1B]">{v.visits_count}</span>
                </td>
                <td className="p-3 text-center">
                  <span className="font-bold text-[#126D65]">{v.conversations_count}</span>
                </td>
                <td className="p-3">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold capitalize ${
                    v.lead_status === 'converted' ? 'bg-[#E8F8F0] text-emerald-800' :
                    v.lead_status === 'qualified' ? 'bg-[#E8F2F0] text-[#126D65]' :
                    'bg-[#F0F2EF] text-[#68716D]'
                  }`}>
                    {v.lead_status.replace('_', ' ')}
                  </span>
                </td>
                <td className="p-3 text-right">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelectVisitor(v.id);
                    }}
                    className="p-1 rounded text-[#68716D] hover:text-[#126D65] hover:bg-[#F0F2EF]"
                    title="View details"
                  >
                    <Eye className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}

            {visitors.length === 0 && !loading && (
              <tr>
                <td colSpan={8} className="text-center py-8 text-xs text-[#8E9893]">
                  No visitors found matching your search criteria.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between text-xs text-[#68716D] pt-2">
        <span>Page {page} of {Math.ceil(totalCount / 10) || 1}</span>
        <div className="flex items-center gap-2">
          <button
            onClick={() => {
              if (page > 1) {
                const nextPage = page - 1;
                setPage(nextPage);
                loadVisitors(false, nextPage);
              }
            }}
            disabled={page <= 1}
            className="px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] disabled:opacity-50 cursor-pointer"
          >
            Previous
          </button>
          <button
            onClick={() => {
              if (hasMore) {
                const nextPage = page + 1;
                setPage(nextPage);
                loadVisitors(false, nextPage);
              }
            }}
            disabled={!hasMore}
            className="px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] disabled:opacity-50 cursor-pointer"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
};

