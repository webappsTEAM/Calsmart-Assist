import React, { useState, useEffect } from 'react';
import { 
  Briefcase, 
  Search, 
  Filter, 
  Download, 
  Check, 
  Save, 
  Star, 
  Calendar, 
  Phone, 
  Mail, 
  UserCheck,
  Plus,
  Edit2,
  X,
  Clock,
  ArrowRight
} from 'lucide-react';
import { api } from '../../services/api';
import type { LeadItem } from '../../types';

export const CommandCenterLeads: React.FC = () => {
  const [leads, setLeads] = useState<LeadItem[]>([]);
  const [stageCounts, setStageCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [stageFilter, setStageFilter] = useState('all');
  const [priorityFilter, setPriorityFilter] = useState('all');
  
  // Modals
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [editingLead, setEditingLead] = useState<any | null>(null);

  // New Lead Form
  const [newFullName, setNewFullName] = useState('');
  const [newCompany, setNewCompany] = useState('');
  const [newIndustry, setNewIndustry] = useState('Manufacturing');
  const [newDesignation, setNewDesignation] = useState('');
  const [newStaff, setNewStaff] = useState('');
  const [newPriority, setNewPriority] = useState('medium');
  const [newStage, setNewStage] = useState('new');
  const [newNotes, setNewNotes] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Edit Lead Form
  const [editStatus, setEditStatus] = useState('new');
  const [editPriority, setEditPriority] = useState('medium');
  const [editStaff, setEditStaff] = useState('');
  const [editNotes, setEditNotes] = useState('');
  const [editLossReason, setEditLossReason] = useState('');
  const [editFollowUpDate, setEditFollowUpDate] = useState('');
  const [isSavingEdit, setIsSavingEdit] = useState(false);

  useEffect(() => {
    loadLeads();
  }, [stageFilter, priorityFilter, searchQuery]);

  const loadLeads = async () => {
    try {
      setLoading(true);
      const res = await api.getDashboardLeads({
        stage: stageFilter,
        priority: priorityFilter,
        search: searchQuery
      });
      if (res) {
        setLeads(res.leads || []);
        if (res.stage_counts) setStageCounts(res.stage_counts);
      }
    } catch (e) {
      console.error('Failed to load leads:', e);
    } finally {
      setLoading(false);
    }
  };

  const handleOpenEdit = (lead: any) => {
    setEditingLead(lead);
    setEditStatus(lead.status || 'new');
    setEditPriority(lead.priority || 'medium');
    setEditStaff(lead.assigned_staff_name || '');
    setEditNotes(lead.notes || '');
    setEditLossReason(lead.loss_reason || '');
    setEditFollowUpDate(lead.next_follow_up_date || '');
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingLead) return;

    try {
      setIsSavingEdit(true);
      await api.updateLeadStatus(
        editingLead.id,
        editStatus,
        editPriority,
        editNotes,
        editStaff,
        editLossReason,
        editFollowUpDate
      );
      setEditingLead(null);
      loadLeads();
    } catch (err) {
      console.error('Failed to update lead:', err);
    } finally {
      setIsSavingEdit(false);
    }
  };

  const handleCreateLead = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setIsSubmitting(true);
      await api.createDashboardLead({
        full_name: newFullName,
        company_name: newCompany,
        industry: newIndustry,
        designation: newDesignation,
        assigned_staff_name: newStaff,
        priority: newPriority,
        status: newStage,
        notes: newNotes,
        lead_source: 'Direct Kiosk / Staff Entry'
      });
      setIsAddModalOpen(false);
      setNewFullName('');
      setNewCompany('');
      setNewDesignation('');
      setNewNotes('');
      loadLeads();
    } catch (err) {
      console.error('Failed to create lead:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const stages = [
    { id: 'all', label: 'All Stages' },
    { id: 'new', label: 'New' },
    { id: 'qualified', label: 'Qualified' },
    { id: 'discovery', label: 'Discovery' },
    { id: 'solution_proposed', label: 'Solution Proposed' },
    { id: 'demo_requested', label: 'Demo Requested' },
    { id: 'proposal_sent', label: 'Proposal Sent' },
    { id: 'negotiation', label: 'Negotiation' },
    { id: 'won', label: 'Won' },
    { id: 'lost', label: 'Lost' }
  ];

  return (
    <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
        <div>
          <div className="flex items-center gap-2">
            <Briefcase className="w-5 h-5 text-[#126D65]" />
            <h2 className="text-base font-bold text-[#191D1B]">Leads & Opportunity Pipeline</h2>
          </div>
          <p className="text-xs text-[#68716D] mt-0.5">
            Convert consultative AI dialogues into trackable industrial commercial opportunities and track enterprise conversions
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setIsAddModalOpen(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold shadow-xs transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Create Opportunity</span>
          </button>

          <button
            type="button"
            onClick={() => api.downloadDashboardExport('leads', 'csv').catch((err) => console.error('Export failed:', err))}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-[#0B5A42]" />
            <span>Export CSV</span>
          </button>
        </div>
      </div>

      {/* Pipeline Stage Pills Bar */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1 text-xs select-none">
        {stages.map((st) => {
          const count = st.id === 'all' ? leads.length : (stageCounts[st.id] || 0);
          const isSelected = stageFilter === st.id;

          return (
            <button
              key={st.id}
              onClick={() => setStageFilter(st.id)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border whitespace-nowrap transition-all ${
                isSelected
                  ? 'bg-[#104E49] text-white border-[#104E49] font-bold shadow-xs'
                  : 'bg-[#F7F7F4] text-[#68716D] border-[#DDE2DE] hover:bg-white hover:text-[#191D1B]'
              }`}
            >
              <span>{st.label}</span>
              <span className={`text-[10px] px-1.5 py-0.2 rounded-full ${
                isSelected ? 'bg-white/20 text-white' : 'bg-[#DDE2DE] text-[#191D1B]'
              }`}>
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Search & Priority Filter Bar */}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
        <div className="sm:col-span-8 relative">
          <Search className="w-4 h-4 text-[#8E9893] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search leads by decision-maker, enterprise company, or industry..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65]"
          />
        </div>

        <div className="sm:col-span-4">
          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
          >
            <option value="all">All Priority Levels</option>
            <option value="high">High Priority Only</option>
            <option value="medium">Medium Priority</option>
            <option value="low">Low Priority</option>
          </select>
        </div>
      </div>

      {/* Leads Table */}
      <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
        <table className="w-full text-left text-xs text-[#191D1B]">
          <thead className="bg-[#F7F7F4] border-b border-[#DDE2DE] text-[11px] font-semibold text-[#68716D]">
            <tr>
              <th className="p-3">Decision Maker & Enterprise</th>
              <th className="p-3">Industry</th>
              <th className="p-3">Pipeline Stage</th>
              <th className="p-3">Priority</th>
              <th className="p-3">Assigned Staff</th>
              <th className="p-3">Next Follow-Up</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#DDE2DE]/60">
            {leads.map((l: any) => (
              <tr key={l.id} className="hover:bg-[#F7F7F4]/50 transition-colors">
                <td className="p-3">
                  <div className="font-bold text-[#191D1B]">{l.visitor_name}</div>
                  <div className="text-[11px] text-[#68716D]">{l.company_name} • {l.designation}</div>
                  <div className="text-[10px] text-[#8E9893] mt-0.5">{l.email || l.mobile}</div>
                </td>
                <td className="p-3">
                  <span className="text-[11px] font-medium">{l.industry}</span>
                </td>
                <td className="p-3">
                  <span className={`inline-block px-2 py-0.5 rounded-md text-[10px] font-bold capitalize border ${
                    l.status === 'won' ? 'bg-[#E8F5EE] text-[#0B5A42] border-[#BCE0CB]' :
                    l.status === 'lost' ? 'bg-[#FDF0F0] text-[#B43C3C] border-[#F3C8C8]' :
                    l.status === 'proposal_sent' ? 'bg-[#E6F1ED] text-[#0D4F3C] border-[#C5DDD3]' :
                    'bg-[#F2F4F2] text-[#4E5A54] border-[#DCE2DE]'
                  }`}>
                    {l.status?.replace('_', ' ')}
                  </span>
                </td>
                <td className="p-3">
                  <span className={`inline-block px-2 py-0.5 rounded text-[10px] font-bold capitalize ${
                    l.priority === 'high' ? 'bg-amber-100 text-amber-900' :
                    l.priority === 'medium' ? 'bg-emerald-100 text-emerald-900' :
                    'bg-slate-100 text-slate-800'
                  }`}>
                    {l.priority}
                  </span>
                </td>
                <td className="p-3 text-[11px]">
                  {l.assigned_staff_name ? (
                    <span className="font-semibold text-[#104E49]">{l.assigned_staff_name}</span>
                  ) : (
                    <span className="text-[#8E9893] italic">Unassigned</span>
                  )}
                </td>
                <td className="p-3 text-[11px] text-[#68716D]">
                  {l.next_follow_up_date || 'Not scheduled'}
                </td>
                <td className="p-3 text-right">
                  <button
                    onClick={() => handleOpenEdit(l)}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#DDE2DE] hover:bg-white text-xs font-semibold text-[#126D65] transition-colors ml-auto"
                  >
                    <Edit2 className="w-3 h-3" />
                    <span>Manage</span>
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {leads.length === 0 && !loading && (
          <div className="text-center py-12 text-xs text-[#8E9893]">
            No leads found matching the filter criteria.
          </div>
        )}
      </div>

      {/* ========================================================================= */}
      {/* CREATE LEAD MODAL                                                         */}
      {/* ========================================================================= */}
      {isAddModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-xl shadow-2xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-[#DDE2DE]">
              <h3 className="text-sm font-bold text-[#191D1B]">Create Commercial Opportunity</h3>
              <button onClick={() => setIsAddModalOpen(false)} className="text-[#68716D] hover:text-[#191D1B]">
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateLead} className="space-y-3.5">
              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Decision-Maker Full Name *</label>
                <input
                  type="text"
                  required
                  value={newFullName}
                  onChange={(e) => setNewFullName(e.target.value)}
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  placeholder="e.g. Ramesh Sundaram"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Enterprise Company *</label>
                  <input
                    type="text"
                    required
                    value={newCompany}
                    onChange={(e) => setNewCompany(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                    placeholder="e.g. Apex Industrial"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Job Designation</label>
                  <input
                    type="text"
                    value={newDesignation}
                    onChange={(e) => setNewDesignation(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                    placeholder="e.g. Operations Director"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Industry Sector</label>
                  <select
                    value={newIndustry}
                    onChange={(e) => setNewIndustry(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  >
                    <option value="Manufacturing">Manufacturing</option>
                    <option value="Textiles & Garments">Textiles & Garments</option>
                    <option value="Automotive & Tier-1/2">Automotive & Tier-1/2</option>
                    <option value="Logistics, Warehousing & 3PL">Logistics & Warehousing</option>
                    <option value="Engineering Consulting">Engineering Consulting</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Initial Priority</label>
                  <select
                    value={newPriority}
                    onChange={(e) => setNewPriority(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  >
                    <option value="high">High Priority</option>
                    <option value="medium">Medium Priority</option>
                    <option value="low">Low Priority</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Assigned Solutions Specialist</label>
                <input
                  type="text"
                  placeholder="e.g. K. Arvind (Senior Architect)"
                  value={newStaff}
                  onChange={(e) => setNewStaff(e.target.value)}
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Initial Discovery Notes</label>
                <textarea
                  rows={2}
                  value={newNotes}
                  onChange={(e) => setNewNotes(e.target.value)}
                  placeholder="Operational bottleneck, project timeline, or interested CALDIM solution..."
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg p-2.5 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsAddModalOpen(false)}
                  className="px-3 py-1.5 text-xs font-semibold text-[#68716D] hover:bg-[#F0F2EF] rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-4 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold shadow-xs transition-colors"
                >
                  {isSubmitting ? 'Registering...' : 'Create Lead'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* MANAGE LEAD / OPPORTUNITY MODAL                                           */}
      {/* ========================================================================= */}
      {editingLead && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-xl shadow-2xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-[#DDE2DE]">
              <div>
                <h3 className="text-sm font-bold text-[#191D1B]">{editingLead.visitor_name}</h3>
                <p className="text-xs text-[#68716D]">{editingLead.company_name} ({editingLead.industry})</p>
              </div>
              <button onClick={() => setEditingLead(null)} className="text-[#68716D] hover:text-[#191D1B]">
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveEdit} className="space-y-3.5">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Pipeline Stage</label>
                  <select
                    value={editStatus}
                    onChange={(e) => setEditStatus(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  >
                    <option value="new">New</option>
                    <option value="qualified">Qualified</option>
                    <option value="discovery">Discovery</option>
                    <option value="solution_proposed">Solution Proposed</option>
                    <option value="demo_requested">Demo Requested</option>
                    <option value="proposal_sent">Proposal Sent</option>
                    <option value="negotiation">Negotiation</option>
                    <option value="won">Won</option>
                    <option value="lost">Lost</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Priority Rating</label>
                  <select
                    value={editPriority}
                    onChange={(e) => setEditPriority(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  >
                    <option value="high">High Priority</option>
                    <option value="medium">Medium Priority</option>
                    <option value="low">Low Priority</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Assigned Specialist</label>
                  <input
                    type="text"
                    value={editStaff}
                    onChange={(e) => setEditStaff(e.target.value)}
                    placeholder="e.g. Ramesh S."
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Next Follow-Up Date</label>
                  <input
                    type="date"
                    value={editFollowUpDate}
                    onChange={(e) => setEditFollowUpDate(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  />
                </div>
              </div>

              {editStatus === 'lost' && (
                <div>
                  <label className="block text-[11px] font-semibold text-[#B94242] mb-1">Reason for Loss</label>
                  <input
                    type="text"
                    value={editLossReason}
                    onChange={(e) => setEditLossReason(e.target.value)}
                    placeholder="e.g. Budget constraints, selected existing ERP add-on"
                    className="w-full bg-rose-50 border border-rose-200 rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-rose-500"
                  />
                </div>
              )}

              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Consultative & Opportunity Notes</label>
                <textarea
                  rows={3}
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg p-2.5 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  placeholder="Record commercial milestones, demo details, or decision-maker feedback..."
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingLead(null)}
                  className="px-3 py-1.5 text-xs font-semibold text-[#68716D] hover:bg-[#F0F2EF] rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSavingEdit}
                  className="flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold shadow-xs transition-colors"
                >
                  <Save className="w-3.5 h-3.5" />
                  <span>{isSavingEdit ? 'Saving...' : 'Save Updates'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
