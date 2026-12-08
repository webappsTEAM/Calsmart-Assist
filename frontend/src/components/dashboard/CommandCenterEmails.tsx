import React, { useState, useEffect } from 'react';
import { 
  Mail, 
  Search, 
  Filter, 
  RotateCw, 
  CheckCircle2, 
  AlertCircle, 
  Clock, 
  Download, 
  Check,
  Eye,
  Edit3,
  FileText,
  Tag,
  Code,
  Layers,
  X,
  ExternalLink
} from 'lucide-react';
import { api, formatLocalTimestamp } from '../../services/api';
import type { CommandCenterEmail } from '../../types';

export const CommandCenterEmails: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'audit' | 'transcripts' | 'templates'>('audit');

  // Email Audit State
  const [emails, setEmails] = useState<CommandCenterEmail[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [retrySuccessId, setRetrySuccessId] = useState<string | null>(null);
  const [selectedEmail, setSelectedEmail] = useState<CommandCenterEmail | null>(null);

  // Transcript Report Jobs State
  const [transcriptJobs, setTranscriptJobs] = useState<any[]>([]);
  const [jobsLoading, setJobsLoading] = useState(false);
  const [resendingJobId, setResendingJobId] = useState<string | null>(null);
  const [jobNotice, setJobNotice] = useState<string | null>(null);

  // Template Management State
  const [templates, setTemplates] = useState<any[]>([]);
  const [templatesLoading, setTemplatesLoading] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState<any | null>(null);
  const [editSubject, setEditSubject] = useState('');
  const [editBodyHtml, setEditBodyHtml] = useState('');
  const [editBodyText, setEditBodyText] = useState('');
  const [saveTemplateLoading, setSaveTemplateLoading] = useState(false);
  const [saveTemplateSuccess, setSaveTemplateSuccess] = useState<string | null>(null);

  useEffect(() => {
    loadEmails();
  }, [searchQuery, statusFilter]);

  useEffect(() => {
    if (activeTab === 'templates') {
      loadTemplates();
    } else if (activeTab === 'transcripts') {
      loadTranscriptJobs();
    }
  }, [activeTab]);

  const loadTranscriptJobs = async () => {
    try {
      setJobsLoading(true);
      const res = await api.getTranscriptJobs();
      setTranscriptJobs(res?.results || []);
    } catch (e) {
      console.error('Failed to load transcript jobs:', e);
    } finally {
      setJobsLoading(false);
    }
  };

  const handleResendTranscriptJob = async (jobId: string) => {
    try {
      setResendingJobId(jobId);
      setJobNotice(null);
      let res;
      try {
        res = await api.resendTranscriptJob(jobId);
      } catch (e: any) {
        if (!String(e?.message || '').startsWith('Delivery outcome unknown')) throw e;
        const confirmed = window.confirm(
          `${e.message}

Resend anyway? The visitor may receive a duplicate report.`
        );
        if (!confirmed) {
          setJobNotice('Resend cancelled: delivery outcome still unknown.');
          return;
        }
        res = await api.resendTranscriptJob(jobId, true);
      }
      setJobNotice(res?.success ? 'Transcript email resent successfully.' : `Resend outcome: ${res?.status || 'queued'}`);
      await loadTranscriptJobs();
    } catch (e: any) {
      setJobNotice(e?.message || 'Failed to resend transcript email.');
    } finally {
      setResendingJobId(null);
    }
  };

  const loadEmails = async () => {
    try {
      setLoading(true);
      const res = await api.getDashboardEmails({
        search: searchQuery,
        status: statusFilter
      });
      if (res) setEmails(res);
    } catch (e) {
      console.error('Failed to load email logs:', e);
    } finally {
      setLoading(false);
    }
  };

  const loadTemplates = async () => {
    try {
      setTemplatesLoading(true);
      const res = await api.getDashboardEmailTemplates();
      if (res) setTemplates(res);
    } catch (e) {
      console.error('Failed to load email templates:', e);
    } finally {
      setTemplatesLoading(false);
    }
  };

  const handleRetry = async (emailId: string) => {
    try {
      setRetryingId(emailId);
      const res = await api.retryEmail(emailId);
      if (res.success) {
        setRetrySuccessId(emailId);
        loadEmails();
      }
    } catch (err) {
      console.error('Failed to retry email delivery:', err);
    } finally {
      setRetryingId(null);
    }
  };

  const handleOpenEditTemplate = (tmpl: any) => {
    setEditingTemplate(tmpl);
    setEditSubject(tmpl.subject || '');
    setEditBodyHtml(tmpl.body_html || '');
    setEditBodyText(tmpl.body_text || '');
    setSaveTemplateSuccess(null);
  };

  const handleSaveTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingTemplate) return;

    try {
      setSaveTemplateLoading(true);
      const res = await api.updateDashboardEmailTemplate(editingTemplate.id, {
        subject: editSubject,
        body_html: editBodyHtml,
        body_text: editBodyText
      });
      if (res.success) {
        setSaveTemplateSuccess(`Saved version ${res.version} successfully!`);
        setTimeout(() => {
          setEditingTemplate(null);
          loadTemplates();
        }, 1200);
      }
    } catch (err) {
      console.error('Failed to save email template:', err);
    } finally {
      setSaveTemplateLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Tab Switcher & Header */}
      <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)]">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <div className="flex items-center gap-2">
              <Mail className="w-5 h-5 text-[#126D65]" />
              <h2 className="text-base font-bold text-[#191D1B]">Email Communications & Template Engine</h2>
            </div>
            <p className="text-xs text-[#68716D] mt-0.5">
              Supervise transactional Zoho SMTP delivery, review full email payload transcripts, and edit branded email templates
            </p>
          </div>

          <div className="flex items-center gap-2">
            <div className="inline-flex rounded-lg border border-[#DDE2DE] p-0.5 bg-[#F7F7F4]">
              <button
                onClick={() => setActiveTab('audit')}
                className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all ${
                  activeTab === 'audit'
                    ? 'bg-white text-[#191D1B] shadow-2xs'
                    : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Dispatch Audit Log
              </button>
              <button
                onClick={() => setActiveTab('transcripts')}
                className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all ${
                  activeTab === 'transcripts'
                    ? 'bg-white text-[#191D1B] shadow-2xs'
                    : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Consultation Reports
              </button>
              <button
                onClick={() => setActiveTab('templates')}
                className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all ${
                  activeTab === 'templates'
                    ? 'bg-white text-[#191D1B] shadow-2xs'
                    : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Template Catalog
              </button>
            </div>

            {activeTab === 'audit' && (
              <button
                type="button"
                onClick={() => api.downloadDashboardExport('emails', 'csv').catch((err) => console.error('Export failed:', err))}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors cursor-pointer"
              >
                <Download className="w-3.5 h-3.5 text-[#0B5A42]" />
                <span>Export (CSV)</span>
              </button>
            )}
          </div>
        </div>

        {/* Tab 1: Email Dispatch Audit Log */}
        {activeTab === 'audit' && (
          <div className="space-y-4 pt-4">
            {/* Filter Bar */}
            <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
              <div className="sm:col-span-8 relative">
                <Search className="w-4 h-4 text-[#8E9893] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search email logs by subject, recipient email, or visitor name..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div className="sm:col-span-4">
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
                >
                  <option value="all">All Delivery Statuses</option>
                  <option value="sent">Delivered (Sent)</option>
                  <option value="failed">Failed Delivery</option>
                  <option value="queued">Queued / Pending</option>
                </select>
              </div>
            </div>

            {/* Email Table */}
            <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase tracking-wider text-[10px] border-b border-[#DDE2DE]">
                  <tr>
                    <th className="p-3">Subject & Category</th>
                    <th className="p-3">Recipient & Delegate</th>
                    <th className="p-3">Sent Timestamp</th>
                    <th className="p-3">Delivery Status</th>
                    <th className="p-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DDE2DE]">
                  {emails.map((em) => (
                    <tr key={em.id} className="hover:bg-[#F7F7F4]/50 transition-colors">
                      <td className="p-3">
                        <div className="font-bold text-[#191D1B]">{em.subject}</div>
                        <div className="text-[11px] text-[#68716D] capitalize">{em.category.replace('_', ' ')}</div>
                      </td>
                      <td className="p-3 text-[11px]">
                        <div className="font-mono text-[#191D1B]">{em.recipient}</div>
                        <div className="text-[#68716D]">{em.visitor_name}</div>
                      </td>
                      <td className="p-3 text-[11px] text-[#68716D]">
                        {em.created_at}
                      </td>
                      <td className="p-3">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold inline-flex items-center gap-1 ${
                          em.status === 'sent' ? 'bg-[#E8F8F0] text-emerald-800 border border-emerald-200' :
                          em.status === 'failed' ? 'bg-rose-50 text-rose-700 border border-rose-200' :
                          'bg-[#F0F2EF] text-[#68716D]'
                        }`}>
                          {em.status === 'sent' && <CheckCircle2 className="w-3 h-3 text-emerald-600" />}
                          {em.status === 'failed' && <AlertCircle className="w-3 h-3 text-rose-600" />}
                          <span className="capitalize">{em.status}</span>
                        </span>
                      </td>
                      <td className="p-3 text-right space-x-2">
                        <button
                          onClick={() => setSelectedEmail(em)}
                          className="px-2.5 py-1 rounded-md text-[11px] font-semibold border border-[#DDE2DE] hover:bg-[#F0F2EF] text-[#191D1B] inline-flex items-center gap-1 transition-colors"
                        >
                          <Eye className="w-3 h-3 text-[#126D65]" />
                          <span>Inspect</span>
                        </button>

                        {em.status === 'failed' ? (
                          <button
                            onClick={() => handleRetry(em.id)}
                            disabled={retryingId === em.id}
                            className="px-2.5 py-1 rounded-md text-[11px] font-semibold bg-[#126D65] hover:bg-[#104E49] text-white inline-flex items-center gap-1 transition-colors disabled:opacity-50"
                          >
                            <RotateCw className={`w-3 h-3 ${retryingId === em.id ? 'animate-spin' : ''}`} />
                            <span>{retryingId === em.id ? 'Retrying...' : 'Retry'}</span>
                          </button>
                        ) : retrySuccessId === em.id ? (
                          <span className="text-[10px] font-bold text-emerald-600 inline-flex items-center gap-1">
                            <Check className="w-3 h-3" /> Sent!
                          </span>
                        ) : null}
                      </td>
                    </tr>
                  ))}

                  {emails.length === 0 && !loading && (
                    <tr>
                      <td colSpan={5} className="text-center py-8 text-xs text-[#8E9893]">
                        No email delivery records found matching your filter criteria.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Tab 1B: Post-Consultation PDF Transcript Delivery Jobs */}
        {activeTab === 'transcripts' && (
          <div className="space-y-4 pt-4">
            <div className="flex items-center justify-between gap-2">
              <div className="text-xs text-[#68716D]">
                Consent-verified consultation transcript PDF email queue, retry attempts, and audited staff resend controls.
              </div>
              <button
                type="button"
                onClick={loadTranscriptJobs}
                className="px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] inline-flex items-center gap-1.5 cursor-pointer"
              >
                <RotateCw className={`w-3.5 h-3.5 text-[#126D65] ${jobsLoading ? 'animate-spin' : ''}`} />
                <span>Refresh</span>
              </button>
            </div>

            {jobNotice && (
              <div className="p-2.5 rounded-lg bg-[#E9F5EE] border border-[#C3E1D1] text-xs text-[#0B3D2E] font-medium">
                {jobNotice}
              </div>
            )}

            <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase tracking-wider text-[10px] border-b border-[#DDE2DE]">
                  <tr>
                    <th className="p-3">Visitor &amp; Ref</th>
                    <th className="p-3">Recipient Email</th>
                    <th className="p-3">Report Gen / Email Status</th>
                    <th className="p-3">Retries</th>
                    <th className="p-3">Created / Sent Date</th>
                    <th className="p-3">Failure Reason</th>
                    <th className="p-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DDE2DE]">
                  {transcriptJobs.map((job) => (
                    <tr key={job.id} className="hover:bg-[#F7F7F4]/50">
                      <td className="p-3">
                        <div className="font-bold text-[#191D1B]">{job.visitor_name}</div>
                        <div className="font-mono text-[10.5px] text-[#126D65]">{job.consultation_reference || '—'}</div>
                      </td>
                      <td className="p-3 font-mono text-[11px] text-[#191D1B]">
                        {job.recipient_email}
                      </td>
                      <td className="p-3 space-y-1">
                        <div>
                          <span className="text-[10px] text-[#68716D] mr-1">Report:</span>
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-[#F0F2EF] text-[#191D1B] border border-[#DDE2DE]">
                            {job.report_generation_status || 'pending'}
                          </span>
                        </div>
                        <div>
                          <span className="text-[10px] text-[#68716D] mr-1">Email:</span>
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold inline-block ${
                            job.status === 'sent' || job.status === 'accepted_by_provider' ? 'bg-[#E8F8F0] text-emerald-800 border border-emerald-200' :
                            job.status === 'failed' || job.status === 'bounced' || job.status === 'cancelled' ? 'bg-rose-50 text-rose-700 border border-rose-200' :
                            'bg-amber-50 text-amber-800 border border-amber-200'
                          }`}>
                            {job.email_delivery_status || job.status}
                          </span>
                        </div>
                      </td>
                      <td className="p-3 text-[11px] font-mono text-[#191D1B]">
                        {job.attempt_count ?? 0} / {job.max_attempts ?? 4}
                        {job.has_pending_ai_turns && (
                          <span className="block text-[10px] text-amber-700 font-sans">Pending turn noted</span>
                        )}
                      </td>
                      <td className="p-3 text-[11px] text-[#68716D]">
                        <div>Created: {job.created_at ? formatLocalTimestamp(job.created_at) : '—'}</div>
                        <div>Sent: {job.sent_at ? formatLocalTimestamp(job.sent_at) : '—'}</div>
                      </td>
                      <td className="p-3 text-[11px] text-rose-700 max-w-[180px] truncate" title={job.last_error || job.report_error || ''}>
                        {job.last_error || job.report_error || '—'}
                      </td>
                      <td className="p-3 text-right">
                        {job.status !== 'cancelled' && (
                          <button
                            type="button"
                            onClick={() => handleResendTranscriptJob(job.id)}
                            disabled={resendingJobId === job.id}
                            className="px-2.5 py-1 rounded-md text-[11px] font-semibold bg-[#126D65] hover:bg-[#104E49] text-white inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                          >
                            <RotateCw className={`w-3 h-3 ${resendingJobId === job.id ? 'animate-spin' : ''}`} />
                            <span>{resendingJobId === job.id ? 'Sending...' : 'Resend'}</span>
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                  {transcriptJobs.length === 0 && !jobsLoading && (
                    <tr>
                      <td colSpan={7} className="text-center py-8 text-xs text-[#8E9893]">
                        No consultation report jobs recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Tab 2: Template Management Catalog */}
        {activeTab === 'templates' && (
          <div className="space-y-4 pt-4">
            <div className="text-xs text-[#68716D]">
              Manage transactional email templates used across all 5 exhibition days. Changes take effect immediately upon saving.
            </div>

            {templatesLoading ? (
              <div className="py-12 text-center text-[#68716D]">
                <RotateCw className="w-5 h-5 animate-spin text-[#126D65] mx-auto mb-2" />
                <p className="text-xs">Loading email templates...</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {templates.map((tmpl) => (
                  <div key={tmpl.id} className="border border-[#DDE2DE] rounded-xl p-4 bg-[#F9FAF8] space-y-3 flex flex-col justify-between">
                    <div className="space-y-2">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h4 className="text-sm font-bold text-[#191D1B]">{tmpl.name}</h4>
                          <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-[#E8F2F0] text-[#126D65] border border-[#D0E2DE]">
                            {tmpl.category}
                          </span>
                        </div>
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-white border border-[#DDE2DE] text-[#68716D]">
                          v{tmpl.version}
                        </span>
                      </div>

                      <div className="text-xs text-[#191D1B]">
                        <strong className="text-[#68716D]">Subject: </strong>
                        <span className="font-mono text-[11px]">{tmpl.subject}</span>
                      </div>

                      <div>
                        <div className="text-[10px] font-bold uppercase text-[#68716D] mb-1">Available Variables:</div>
                        <div className="flex flex-wrap gap-1">
                          {tmpl.variables?.map((v: string) => (
                            <span key={v} className="px-1.5 py-0.5 rounded bg-white text-[10px] font-mono text-[#104E49] border border-[#EAEFED]">
                              {'{{' + v + '}}'}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>

                    <div className="pt-3 border-t border-[#EAEFED] flex items-center justify-between">
                      <span className="text-[10px] text-[#8E9893]">
                        Updated {tmpl.updated_at}
                      </span>
                      <button
                        onClick={() => handleOpenEditTemplate(tmpl)}
                        className="px-3 py-1.5 rounded-lg bg-[#126D65] text-white text-xs font-semibold hover:bg-[#104E49] inline-flex items-center gap-1.5 transition-colors shadow-2xs"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                        <span>Edit Template</span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Email Inspection Modal */}
      {selectedEmail && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/40 backdrop-blur-xs flex items-center justify-center p-4">
        <div className="bg-white border border-[#DDE2DE] rounded-xl max-w-xl w-full p-6 space-y-4 shadow-xl relative">
            <button
              type="button"
              onClick={() => setSelectedEmail(null)}
              aria-label="Close email inspector"
              className="absolute top-5 right-5 w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-2">
              <Mail className="w-5 h-5 text-[#126D65]" />
              <h3 className="text-base font-bold text-[#191D1B]">Email Dispatch Inspector</h3>
            </div>

            <div className="border border-[#EAEFED] rounded-xl p-3.5 bg-[#F9FAF8] space-y-2 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <span className="text-[#68716D] block">Recipient:</span>
                  <strong className="text-[#191D1B] font-mono">{selectedEmail.recipient}</strong>
                </div>
                <div>
                  <span className="text-[#68716D] block">Visitor Name:</span>
                  <strong className="text-[#191D1B]">{selectedEmail.visitor_name}</strong>
                </div>
                <div>
                  <span className="text-[#68716D] block">Dispatch Time:</span>
                  <span className="text-[#191D1B]">{selectedEmail.created_at}</span>
                </div>
                <div>
                  <span className="text-[#68716D] block">Delivery Status:</span>
                  <span className={`inline-flex px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                    selectedEmail.status === 'sent' ? 'bg-emerald-50 text-emerald-800 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'
                  }`}>
                    {selectedEmail.status}
                  </span>
                </div>
              </div>

              <div className="pt-2 border-t border-[#EAEFED]">
                <span className="text-[#68716D] block mb-0.5">Subject:</span>
                <div className="font-semibold text-[#191D1B]">{selectedEmail.subject}</div>
              </div>
            </div>

            <div className="space-y-1.5">
              <span className="text-xs font-bold text-[#191D1B]">Email Body Transcript:</span>
              <div className="p-3.5 rounded-xl border border-[#DDE2DE] bg-white text-xs text-[#191D1B] font-sans whitespace-pre-wrap max-h-56 overflow-y-auto">
                {selectedEmail.body_preview ? (
                  <p>{selectedEmail.body_preview}</p>
                ) : (
                  <p className="text-[#5E6763] italic">
                    Dispatched to {selectedEmail.recipient} ({selectedEmail.category?.replace('_', ' ') || 'notification'}).
                  </p>
                )}
              </div>
            </div>

            <div className="pt-2 flex justify-end gap-2">
              <button
                onClick={() => setSelectedEmail(null)}
                className="px-4 py-2 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-xs font-semibold text-[#191D1B] transition-colors"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Template Modal */}
      {editingTemplate && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-xl max-w-2xl w-full p-6 space-y-4 shadow-xl relative max-h-[90vh] overflow-y-auto">
            <button
              type="button"
              onClick={() => setEditingTemplate(null)}
              aria-label="Close template editor"
              className="absolute top-5 right-5 w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center transition-colors cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>

            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Edit3 className="w-5 h-5 text-[#126D65]" />
                <h3 className="text-base font-bold text-[#191D1B]">Edit Email Template</h3>
              </div>
              <p className="text-xs text-[#68716D]">
                Editing <strong className="text-[#191D1B]">{editingTemplate.name}</strong> (v{editingTemplate.version})
              </p>
            </div>

            {saveTemplateSuccess && (
              <div className="p-3 rounded-lg bg-[#E8F8F0] border border-emerald-200 text-xs text-emerald-800 font-semibold flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                <span>{saveTemplateSuccess}</span>
              </div>
            )}

            <form onSubmit={handleSaveTemplate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Subject Line</label>
                <input
                  type="text"
                  required
                  value={editSubject}
                  onChange={(e) => setEditSubject(e.target.value)}
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">HTML Template Body</label>
                <textarea
                  rows={6}
                  value={editBodyHtml}
                  onChange={(e) => setEditBodyHtml(e.target.value)}
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs font-mono text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Plain Text Fallback Body</label>
                <textarea
                  rows={3}
                  value={editBodyText}
                  onChange={(e) => setEditBodyText(e.target.value)}
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs font-mono text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div className="pt-2 flex items-center justify-between border-t border-[#EAEFED]">
                <div className="text-[11px] text-[#8E9893]">
                  Available tokens: {editingTemplate.variables?.join(', ')}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setEditingTemplate(null)}
                    className="px-3.5 py-1.5 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-xs font-semibold text-[#191D1B] transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={saveTemplateLoading}
                    className="px-4 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-xs font-semibold text-white shadow-2xs transition-colors disabled:opacity-50"
                  >
                    {saveTemplateLoading ? 'Saving...' : 'Save & Publish Version'}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
