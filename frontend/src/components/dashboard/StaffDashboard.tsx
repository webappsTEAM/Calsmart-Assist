import React, { useState, useEffect } from 'react';
import { ExpoMetrics, LeadItem } from '../../types';
import { api } from '../../services/api';
import { 
  Users, 
  Layers, 
  FileCheck, 
  Mail, 
  Download, 
  Search, 
  Sparkles,
  TrendingUp,
  BarChart2,
  Filter
} from 'lucide-react';
import { 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  Tooltip, 
  ResponsiveContainer, 
  CartesianGrid 
} from 'recharts';

export const StaffDashboard: React.FC = () => {
  const [metrics, setMetrics] = useState<ExpoMetrics | null>(null);
  const [leads, setLeads] = useState<LeadItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedStatus, setSelectedStatus] = useState<string>('all');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [m, l] = await Promise.all([
        api.getDashboardMetrics(),
        api.getLeads()
      ]);
      setMetrics(m);
      setLeads(l);
    } catch (e) {
      console.error('Failed to load dashboard data:', e);
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateStatus = async (leadId: string, newStatus: string) => {
    try {
      await api.updateLeadStatus(leadId, newStatus);
      setLeads(leads.map(l => l.id === leadId ? { ...l, status: newStatus as any } : l));
    } catch (e) {
      console.error(e);
    }
  };

  const filteredLeads = leads.filter(lead => {
    const matchesSearch = lead.visitor_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          lead.company_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          lead.industry.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesStatus = selectedStatus === 'all' || lead.status === selectedStatus;
    return matchesSearch && matchesStatus;
  });

  const industryChartData = metrics ? Object.entries(metrics.industry_distribution || {}).map(([key, val]) => ({
    name: key,
    count: val
  })) : [];

  const productChartData = metrics ? Object.entries(metrics.product_interest || {}).map(([key, val]) => ({
    name: key.length > 20 ? key.substring(0, 20) + '...' : key,
    fullName: key,
    count: val
  })) : [];

  return (
    <div className="space-y-6 pb-16">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#DDE2DE] pb-5">
        <div>
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded text-[11px] font-semibold bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20 mb-2">
            <Sparkles className="w-3 h-3 text-[#126D65]" />
            Expo Operations & Lead Intelligence
          </div>
          <h2 className="text-2xl font-bold text-[#191D1B] tracking-tight">PSG Alumni Expo 2026 Analytics</h2>
          <p className="text-xs text-[#68716D] mt-0.5">
            Real-time multi-day visitor tracking, lead conversion pipeline, and industrial solution interest metrics.
          </p>
        </div>

        <a
          href={api.getExportLeadsUrl('csv')}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold bg-white hover:bg-[#F0F2EF] text-[#191D1B] border border-[#DDE2DE] transition-colors shadow-xs"
        >
          <Download className="w-3.5 h-3.5 text-[#126D65]" />
          Export All Leads (CSV/Excel)
        </a>
      </div>

      {/* Metrics Cards Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Unique Visitors */}
        <div className="p-4 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-1.5">
          <div className="flex items-center justify-between text-[#68716D]">
            <span className="text-[11px] font-semibold uppercase tracking-wider">Unique Visitors</span>
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] flex items-center justify-center text-[#126D65]">
              <Users className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-[#191D1B] font-mono">
            {metrics?.total_unique_visitors || 0}
          </div>
          <p className="text-[11px] text-[#68716D]">Deduplicated across all 5 Expo Days</p>
        </div>

        {/* Total Visits & Sessions */}
        <div className="p-4 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-1.5">
          <div className="flex items-center justify-between text-[#68716D]">
            <span className="text-[11px] font-semibold uppercase tracking-wider">Total Consultations</span>
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] flex items-center justify-center text-[#126D65]">
              <Layers className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-[#191D1B] font-mono">
            {metrics?.total_visits || 0}
          </div>
          <p className="text-[11px] text-[#126D65] font-semibold">
            {metrics?.returning_visitors_count || 0} Returning Visitors
          </p>
        </div>

        {/* Proposals Generated */}
        <div className="p-4 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-1.5">
          <div className="flex items-center justify-between text-[#68716D]">
            <span className="text-[11px] font-semibold uppercase tracking-wider">Proposals Built</span>
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] flex items-center justify-center text-[#126D65]">
              <FileCheck className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-[#191D1B] font-mono">
            {metrics?.proposals_generated_count || 0}
          </div>
          <p className="text-[11px] text-[#68716D]">TCO & Architecture Whitepapers</p>
        </div>

        {/* Emails Dispatched */}
        <div className="p-4 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-1.5">
          <div className="flex items-center justify-between text-[#68716D]">
            <span className="text-[11px] font-semibold uppercase tracking-wider">Zoho SMTP Sent</span>
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] flex items-center justify-center text-[#126D65]">
              <Mail className="w-3.5 h-3.5" />
            </div>
          </div>
          <div className="text-2xl font-bold text-[#191D1B] font-mono">
            {metrics?.emails_sent_count || 0}
          </div>
          <p className="text-[11px] text-[#68716D]">Official PDF Dispatches</p>
        </div>
      </div>

      {/* Analytics Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Industry Distribution Chart */}
        <div className="p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#DDE2DE] pb-3">
            <div className="flex items-center gap-2">
              <BarChart2 className="w-4 h-4 text-[#126D65]" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">Visitor Industry Breakdown</h3>
            </div>
          </div>
          <div className="h-60 w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={industryChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E9E6" vertical={false} />
                <XAxis dataKey="name" stroke="#68716D" fontSize={11} tickLine={false} />
                <YAxis stroke="#68716D" fontSize={11} tickLine={false} allowDecimals={false} />
                <Tooltip 
                  contentStyle={{ 
                    backgroundColor: '#FFFFFF', 
                    borderColor: '#DDE2DE', 
                    borderRadius: '8px', 
                    fontSize: '11px',
                    color: '#191D1B',
                    boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.05)'
                  }} 
                />
                <Bar dataKey="count" fill="#126D65" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Product Interest Rankings */}
        <div className="p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#DDE2DE] pb-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-[#104E49]" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">CALDIM Product Recommendations</h3>
            </div>
          </div>
          <div className="h-60 w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={productChartData} layout="vertical" margin={{ left: 24 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E9E6" horizontal={false} />
                <XAxis type="number" stroke="#68716D" fontSize={11} tickLine={false} allowDecimals={false} />
                <YAxis type="category" dataKey="name" stroke="#68716D" fontSize={11} tickLine={false} />
                <Tooltip 
                  contentStyle={{ 
                    backgroundColor: '#FFFFFF', 
                    borderColor: '#DDE2DE', 
                    borderRadius: '8px', 
                    fontSize: '11px',
                    color: '#191D1B',
                    boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.05)'
                  }} 
                />
                <Bar dataKey="count" fill="#104E49" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Lead Management Table */}
      <div className="p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#DDE2DE] pb-4">
          <div>
            <h3 className="text-sm font-bold text-[#191D1B]">Registered Leads & Follow-Up Pipeline</h3>
            <p className="text-xs text-[#68716D]">Track and manage business owners and executives who conducted consultations.</p>
          </div>

          <div className="flex items-center gap-2.5 w-full sm:w-auto">
            <div className="relative flex-1 sm:w-60">
              <Search className="w-3.5 h-3.5 text-[#68716D] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Search leads, companies..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg pl-8 pr-3 py-1.5 text-xs text-[#191D1B] placeholder-[#9CA3AF] focus:outline-none focus:border-[#126D65]"
              />
            </div>

            <select
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              className="bg-white border border-[#DDE2DE] rounded-lg px-3 py-1.5 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
            >
              <option value="all">All Status</option>
              <option value="new">New Lead</option>
              <option value="contacted">Contacted</option>
              <option value="demo_scheduled">Demo Scheduled</option>
              <option value="qualified">Qualified</option>
            </select>
          </div>
        </div>

        {/* Table */}
        <div className="overflow-x-auto border border-[#DDE2DE] rounded-lg">
          <table className="w-full text-left text-xs text-[#191D1B]">
            <thead className="text-[11px] uppercase tracking-wider text-[#68716D] bg-[#F0F2EF] border-b border-[#DDE2DE]">
              <tr>
                <th className="py-2.5 px-3 font-semibold">Visitor / Contact</th>
                <th className="py-2.5 px-3 font-semibold">Company & Sector</th>
                <th className="py-2.5 px-3 font-semibold">Visits</th>
                <th className="py-2.5 px-3 font-semibold">Recommended Platform</th>
                <th className="py-2.5 px-3 font-semibold">Priority</th>
                <th className="py-2.5 px-3 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DE] bg-white">
              {filteredLeads.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-xs text-[#68716D]">
                    No leads found matching current filter.
                  </td>
                </tr>
              ) : (
                filteredLeads.map((lead) => (
                  <tr key={lead.id} className="hover:bg-[#F7F7F4] transition-colors">
                    <td className="py-3 px-3">
                      <div className="font-semibold text-[#191D1B]">{lead.visitor_name}</div>
                      <div className="text-[11px] text-[#68716D]">{lead.designation}</div>
                      <div className="text-[10px] text-[#8E9893] mt-0.5">{lead.mobile} • {lead.email}</div>
                    </td>
                    <td className="py-3 px-3">
                      <div className="text-[#191D1B] font-medium">{lead.company_name}</div>
                      <div className="text-[11px] text-[#126D65] font-medium">{lead.industry}</div>
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded bg-[#F0F2EF] text-[#191D1B] border border-[#DDE2DE] text-[11px] font-mono">
                        {lead.visits_count} {lead.visits_count > 1 ? 'visits (Returning)' : 'visit'}
                      </span>
                    </td>
                    <td className="py-3 px-3">
                      <div className="flex flex-wrap gap-1">
                        {lead.recommended_products.length > 0 ? (
                          lead.recommended_products.map((p, i) => (
                            <span key={i} className="px-2 py-0.5 rounded text-[10px] font-semibold bg-[#E8F2F0] text-[#104E49] border border-[#126D65]/20">
                              {p}
                            </span>
                          ))
                        ) : (
                          <span className="text-[#8E9893] italic text-[11px]">Exploratory</span>
                        )}
                      </div>
                    </td>
                    <td className="py-3 px-3">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wide border ${
                        lead.priority === 'high' 
                          ? 'bg-rose-50 text-rose-700 border-rose-200' 
                          : lead.priority === 'medium'
                          ? 'bg-amber-50 text-amber-700 border-amber-200'
                          : 'bg-[#F0F2EF] text-[#68716D] border-[#DDE2DE]'
                      }`}>
                        {lead.priority}
                      </span>
                    </td>
                    <td className="py-3 px-3">
                      <select
                        value={lead.status}
                        onChange={(e) => handleUpdateStatus(lead.id, e.target.value)}
                        className="bg-white border border-[#DDE2DE] rounded-lg px-2 py-1 text-[11px] text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                      >
                        <option value="new">New Lead</option>
                        <option value="contacted">Contacted</option>
                        <option value="demo_scheduled">Demo Scheduled</option>
                        <option value="qualified">Qualified</option>
                      </select>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
