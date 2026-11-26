import React, { useState, useEffect } from 'react';
import { 
  X, 
  User, 
  Building, 
  Phone, 
  Mail, 
  Clock, 
  MessageSquare, 
  FileText, 
  Send, 
  CheckCircle2, 
  Calendar,
  Edit3,
  Save,
  Check,
  Briefcase
} from 'lucide-react';
import { api } from '../../services/api';

interface VisitorDetailModalProps {
  isOpen: boolean;
  onClose: () => void;
  visitorId: string | null;
  onVisitorUpdated?: () => void;
}

export const VisitorDetailModal: React.FC<VisitorDetailModalProps> = ({
  isOpen,
  onClose,
  visitorId,
  onVisitorUpdated
}) => {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'profile' | 'edit'>('profile');
  
  // Edit Form State
  const [companyName, setCompanyName] = useState('');
  const [designation, setDesignation] = useState('');
  const [industry, setIndustry] = useState('');
  const [leadStatus, setLeadStatus] = useState('new');
  const [priority, setPriority] = useState('medium');
  const [assignedStaff, setAssignedStaff] = useState('');
  const [notes, setNotes] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const loadDetails = async () => {
    if (!visitorId) return;
    try {
      setLoading(true);
      const res = await api.getDashboardVisitorDetail(visitorId);
      setData(res);
      if (res) {
        setCompanyName(res.company_name || '');
        setDesignation(res.designation || '');
        setIndustry(res.industry || 'Manufacturing');
        setLeadStatus(res.lead_status || 'new');
        setPriority(res.priority || 'medium');
        setAssignedStaff(res.assigned_staff_name || '');
        setNotes(res.notes || '');
        setIsActive(res.is_active !== false);
      }
    } catch (err) {
      console.error('Failed to load visitor details:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen && visitorId) {
      loadDetails();
    }
  }, [isOpen, visitorId]);

  if (!isOpen || !visitorId) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!visitorId) return;

    try {
      setSaving(true);
      await api.updateDashboardVisitor(visitorId, {
        company_name: companyName,
        designation,
        industry,
        lead_status: leadStatus,
        priority,
        assigned_staff_name: assignedStaff,
        notes,
        is_active: isActive
      });
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 2000);
      loadDetails();
      if (onVisitorUpdated) onVisitorUpdated();
      setActiveTab('profile');
    } catch (err) {
      console.error('Failed to update visitor:', err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="p-5 border-b border-[#DDE2DE] flex items-center justify-between bg-white shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center font-bold text-base">
              {data?.full_name ? data.full_name.charAt(0).toUpperCase() : 'V'}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-[#191D1B]">{data?.full_name || 'Visitor Details'}</h3>
                {data?.industry && (
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20">
                    {data.industry}
                  </span>
                )}
              </div>
              <p className="text-xs text-[#68716D] mt-0.5">{data?.company_name} • {data?.designation}</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] p-0.5 text-xs font-semibold">
              <button
                onClick={() => setActiveTab('profile')}
                className={`px-3 py-1 rounded-md transition-all ${
                  activeTab === 'profile' ? 'bg-white text-[#126D65] shadow-xs font-bold' : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Profile & History
              </button>
              <button
                onClick={() => setActiveTab('edit')}
                className={`px-3 py-1 rounded-md flex items-center gap-1 transition-all ${
                  activeTab === 'edit' ? 'bg-white text-[#126D65] shadow-xs font-bold' : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                <Edit3 className="w-3 h-3" />
                <span>Edit Info</span>
              </button>
            </div>

            <button
              onClick={onClose}
              className="w-8 h-8 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto space-y-6">
          {loading ? (
            <div className="text-center py-12 text-xs text-[#68716D]">
              Loading operational history...
            </div>
          ) : activeTab === 'edit' ? (
            /* Edit Form Tab */
            <form onSubmit={handleSave} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Company / Enterprise</label>
                  <input
                    type="text"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                    required
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Job Designation</label>
                  <input
                    type="text"
                    value={designation}
                    onChange={(e) => setDesignation(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                    required
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Industry Sector</label>
                  <select
                    value={industry}
                    onChange={(e) => setIndustry(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  >
                    <option value="Manufacturing">Manufacturing</option>
                    <option value="Textiles & Garments">Textiles & Garments</option>
                    <option value="Automotive & Tier-1/2">Automotive & Tier-1/2</option>
                    <option value="Logistics, Warehousing & 3PL">Logistics, Warehousing & 3PL</option>
                    <option value="Foundry & Steel Fabrication">Foundry & Steel Fabrication</option>
                    <option value="Engineering Consulting">Engineering Consulting</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Assigned Staff Specialist</label>
                  <input
                    type="text"
                    placeholder="e.g. Ramesh K. (Solutions Lead)"
                    value={assignedStaff}
                    onChange={(e) => setAssignedStaff(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Pipeline Stage</label>
                  <select
                    value={leadStatus}
                    onChange={(e) => setLeadStatus(e.target.value)}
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
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Priority</label>
                  <select
                    value={priority}
                    onChange={(e) => setPriority(e.target.value)}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  >
                    <option value="high">High Priority</option>
                    <option value="medium">Medium Priority</option>
                    <option value="low">Low Priority</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Account Administrative Status</label>
                  <select
                    value={isActive ? 'active' : 'inactive'}
                    onChange={(e) => setIsActive(e.target.value === 'active')}
                    className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                  >
                    <option value="active">Active Account</option>
                    <option value="inactive">Disabled / Deactivated Account</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Internal Staff Advisory Notes</label>
                <textarea
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Record enterprise requirements, operational bottlenecks, or specific timeline constraints..."
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg p-3 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setActiveTab('profile')}
                  className="px-3 py-1.5 text-xs font-semibold text-[#68716D] hover:bg-[#F0F2EF] rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold shadow-xs transition-colors"
                >
                  {saveSuccess ? (
                    <>
                      <Check className="w-3.5 h-3.5" />
                      <span>Changes Saved</span>
                    </>
                  ) : (
                    <>
                      <Save className="w-3.5 h-3.5" />
                      <span>{saving ? 'Saving...' : 'Save Profile'}</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          ) : (
            /* Profile & History Tab */
            <>
              {/* Contact & Status Card */}
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl p-3.5 text-xs">
                <div>
                  <span className="text-[10px] text-[#68716D] block">Mobile (Verified)</span>
                  <span className="font-bold text-[#191D1B] mt-0.5 block truncate">{data?.primary_mobile || '—'}</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#68716D] block">Email</span>
                  <span className="font-bold text-[#191D1B] mt-0.5 block truncate">{data?.primary_email || '—'}</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#68716D] block">Account Status</span>
                  <span className={`inline-block mt-0.5 px-2 py-0.5 rounded text-[10px] font-bold ${
                    data?.is_active !== false ? 'bg-emerald-50 text-emerald-800 border border-emerald-200' : 'bg-red-50 text-red-700 border border-red-200'
                  }`}>
                    {data?.is_active !== false ? 'Active' : 'Disabled'}
                  </span>
                </div>
                <div>
                  <span className="text-[10px] text-[#68716D] block">Pipeline Stage</span>
                  <span className="font-bold text-[#126D65] mt-0.5 block capitalize">{data?.lead_status?.replace('_', ' ') || 'New'}</span>
                </div>
                <div>
                  <span className="text-[10px] text-[#68716D] block">Priority</span>
                  <span className="font-bold text-emerald-700 mt-0.5 block capitalize">{data?.priority || 'medium'}</span>
                </div>
              </div>

              {/* Attributable API Consumption */}
              {data?.api_consumption && (
                <div className="bg-[#F0F7F4] border border-[#CDE5D8] rounded-xl p-3.5 text-xs">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[11px] font-bold text-[#0B5A42] uppercase tracking-wider">Attributable API Consumption</span>
                    <span className="text-[10px] text-[#557D6E]">Session &amp; Consultation Telemetry</span>
                  </div>
                  <div className="grid grid-cols-3 gap-3">
                    <div className="bg-white/80 rounded-lg p-2 border border-[#BCE0CE]">
                      <span className="text-[10px] text-[#557D6E] block">Inference Calls</span>
                      <span className="text-sm font-bold text-[#0B5A42]">{data.api_consumption.total_requests}</span>
                    </div>
                    <div className="bg-white/80 rounded-lg p-2 border border-[#BCE0CE]">
                      <span className="text-[10px] text-[#557D6E] block">Tokens Consumed</span>
                      <span className="text-sm font-bold text-[#0B5A42]">{data.api_consumption.total_tokens.toLocaleString()}</span>
                    </div>
                    <div className="bg-white/80 rounded-lg p-2 border border-[#BCE0CE]">
                      <span className="text-[10px] text-[#557D6E] block">Avg Response Latency</span>
                      <span className="text-sm font-bold text-[#0B5A42]">{data.api_consumption.avg_latency_ms}ms</span>
                    </div>
                  </div>
                </div>
              )}

              {/* Consultation Sessions */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
                  <MessageSquare className="w-3.5 h-3.5 text-[#126D65]" />
                  <span>Consultations ({data?.conversations?.length || 0})</span>
                </h4>
                <div className="space-y-2">
                  {data?.conversations?.map((c: any) => (
                    <div key={c.id} className="p-3 rounded-xl border border-[#DDE2DE] bg-white text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-[#191D1B]">{c.title}</span>
                        <span className="text-[10px] text-[#68716D]">{c.updated_at}</span>
                      </div>
                      <p className="text-[#68716D] text-[11px]">{c.topic_summary}</p>
                      <span className="text-[10px] font-semibold text-[#126D65]">
                        {c.messages_count} dialogue turns
                      </span>
                    </div>
                  ))}
                  {(!data?.conversations || data.conversations.length === 0) && (
                    <div className="text-xs text-[#8E9893] p-3 bg-white border border-[#DDE2DE] rounded-xl text-center">
                      No consultations initiated yet.
                    </div>
                  )}
                </div>
              </div>

              {/* Uploaded Files */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
                  <FileText className="w-3.5 h-3.5 text-[#126D65]" />
                  <span>Uploaded Files & Images ({data?.uploaded_files?.length || 0})</span>
                </h4>
                <div className="space-y-2">
                  {data?.uploaded_files?.map((f: any) => (
                    <div key={f.id} className="p-3 rounded-xl border border-[#DDE2DE] bg-white text-xs flex items-center justify-between">
                      <div>
                        <span className="font-bold text-[#191D1B] block">{f.filename}</span>
                        <span className="text-[11px] text-[#68716D]">{f.summary || f.file_size_formatted}</span>
                      </div>
                      <span className="text-[10px] text-[#8E9893]">{f.uploaded_at}</span>
                    </div>
                  ))}
                  {(!data?.uploaded_files || data.uploaded_files.length === 0) && (
                    <div className="text-xs text-[#8E9893] p-3 bg-white border border-[#DDE2DE] rounded-xl text-center">
                      No files uploaded.
                    </div>
                  )}
                </div>
              </div>

              {/* Dispatched Emails */}
              <div className="space-y-2">
                <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
                  <Mail className="w-3.5 h-3.5 text-[#126D65]" />
                  <span>Dispatched Notifications ({data?.emails?.length || 0})</span>
                </h4>
                <div className="space-y-2">
                  {data?.emails?.map((em: any) => (
                    <div key={em.id} className="p-3 rounded-xl border border-[#DDE2DE] bg-white text-xs flex items-center justify-between">
                      <div>
                        <span className="font-bold text-[#191D1B] block">{em.subject}</span>
                        <span className="text-[11px] text-[#68716D]">{em.recipient}</span>
                      </div>
                      <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-[#E8F8F0] text-emerald-800 border border-emerald-200">
                        {em.status}
                      </span>
                    </div>
                  ))}
                  {(!data?.emails || data.emails.length === 0) && (
                    <div className="text-xs text-[#8E9893] p-3 bg-white border border-[#DDE2DE] rounded-xl text-center">
                      No emails dispatched yet.
                    </div>
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="p-3.5 border-t border-[#DDE2DE] bg-[#F7F7F4] flex items-center justify-between shrink-0">
          <div className="text-[11px] text-[#68716D]">
            {data?.assigned_staff_name ? `Assigned to: ${data.assigned_staff_name}` : 'Unassigned'}
          </div>
          <button
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
