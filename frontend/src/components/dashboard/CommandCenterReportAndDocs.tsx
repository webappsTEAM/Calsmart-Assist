import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  FileText,
  Mail,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api, formatExactExpiry } from '../../services/api';
import { AdminSectionCard } from './AdminUI';

const ALL_EXTENSIONS = ['.pdf', '.docx', '.xlsx', '.pptx', '.csv', '.txt', '.png', '.jpg', '.jpeg', '.webp'];

export const CommandCenterReportAndDocs: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [savingReport, setSavingReport] = useState(false);
  const [savingPolicy, setSavingPolicy] = useState(false);
  const [savingTemplate, setSavingTemplate] = useState(false);
  const [banner, setBanner] = useState<{ tone: 'ok' | 'err'; text: string } | null>(null);

  // Consultation Reports config state (§10)
  const [autoReportsEnabled, setAutoReportsEnabled] = useState(true);
  const [reportTitle, setReportTitle] = useState('Business Consultation Report');
  const [companyBranding, setCompanyBranding] = useState('CALDIM IntelliSolve AI');
  const [logoUrl, setLogoUrl] = useState('');
  const [companyWebsite, setCompanyWebsite] = useState('https://caldimproducts.com/');
  const [supportContact, setSupportContact] = useState('support@caldimengg.in');
  const [pdfFooterText, setPdfFooterText] = useState('');
  const [reportRetentionDays, setReportRetentionDays] = useState(30);
  const [sectionVis, setSectionVis] = useState<Record<string, boolean>>({
    summary: true,
    problem_statements: true,
    suggested_solutions: true,
    available_products: true,
    next_steps: false,
    document_privacy: true,
  });
  const [aiConfig, setAiConfig] = useState<{
    enabled: boolean;
    temperature: number;
    max_batch_messages: number;
    include_diagnostic_findings: boolean;
  }>({
    enabled: true,
    temperature: 0.15,
    max_batch_messages: 12,
    include_diagnostic_findings: true,
  });

  // Report Email Template state
  const [emailTplId, setEmailTplId] = useState<string | null>(null);
  const [emailSubject, setEmailSubject] = useState('');
  const [emailBodyText, setEmailBodyText] = useState('');

  // Document Management config state (§10)
  const [retentionHours, setRetentionHours] = useState(120);
  const [noticeText, setNoticeText] = useState('');
  const [allowManualDeletion, setAllowManualDeletion] = useState(true);
  const [autoCleanupEnabled] = useState(true);
  const [maxFileSizeMb, setMaxFileSizeMb] = useState(25);
  const [allowedExtensions, setAllowedExtensions] = useState<string[]>(ALL_EXTENSIONS);
  const [cleanupMaxRetries, setCleanupMaxRetries] = useState(5);
  const [cleanupRetryDelayMinutes, setCleanupRetryDelayMinutes] = useState(15);
  const [uploadedDocs, setUploadedDocs] = useState<any[]>([]);
  const [uploadStatusFilter, setUploadStatusFilter] = useState('all');

  const loadAll = useCallback(async () => {
    try {
      setLoading(true);
      const [repRes, retRes, docsRes, tplRes] = await Promise.all([
        api.getReportConfig().catch(() => null),
        api.getAdminUploadRetention().catch(() => null),
        api.getAdminUploads(uploadStatusFilter).catch(() => null),
        api.getDashboardEmailTemplates().catch(() => []),
      ]);

      if (repRes) {
        setAutoReportsEnabled(repRes.auto_reports_enabled !== false);
        setReportTitle(repRes.report_title || 'Business Consultation Report');
        setCompanyBranding(repRes.company_branding || 'CALDIM IntelliSolve AI');
        setLogoUrl(repRes.logo_url || '');
        setCompanyWebsite(repRes.company_website || 'https://caldimproducts.com/');
        setSupportContact(repRes.support_contact || 'support@caldimengg.in');
        setPdfFooterText(repRes.pdf_footer_text || '');
        setReportRetentionDays(repRes.report_retention_days || 30);
        if (repRes.section_visibility) setSectionVis(repRes.section_visibility);
        if (repRes.ai_report_config) setAiConfig(repRes.ai_report_config);
      }

      if (retRes) {
        setRetentionHours(retRes.retention_hours || 120);
        setNoticeText(retRes.notice_text || '');
        setAllowManualDeletion(retRes.allow_manual_deletion !== false);
        setMaxFileSizeMb(retRes.max_file_size_mb || 25);
        setAllowedExtensions(
          Array.isArray(retRes.allowed_extensions) && retRes.allowed_extensions.length > 0
            ? retRes.allowed_extensions
            : ALL_EXTENSIONS
        );
        setCleanupMaxRetries(retRes.cleanup_max_retries || 5);
        setCleanupRetryDelayMinutes(retRes.cleanup_retry_delay_minutes || 15);
      }

      if (docsRes?.results) setUploadedDocs(docsRes.results);

      const tpl = Array.isArray(tplRes)
        ? tplRes.find((t: any) => t.name === 'consultation_transcript_report')
        : null;
      if (tpl) {
        setEmailTplId(tpl.id);
        setEmailSubject(tpl.subject || '');
        setEmailBodyText(tpl.body_text || '');
      }
    } finally {
      setLoading(false);
    }
  }, [uploadStatusFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveReportConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSavingReport(true);
      setBanner(null);
      await api.updateReportConfig({
        auto_reports_enabled: autoReportsEnabled,
        report_title: reportTitle,
        company_branding: companyBranding,
        logo_url: logoUrl,
        company_website: companyWebsite,
        support_contact: supportContact,
        pdf_footer_text: pdfFooterText,
        section_visibility: sectionVis,
        ai_report_config: aiConfig,
        report_retention_days: reportRetentionDays,
      });
      setBanner({ tone: 'ok', text: 'Consultation report settings saved and audited.' });
      await loadAll();
    } catch (err: any) {
      setBanner({ tone: 'err', text: err?.message || 'Admin permission required to update report settings.' });
    } finally {
      setSavingReport(false);
    }
  };

  const handleSaveEmailTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailTplId) return;
    try {
      setSavingTemplate(true);
      setBanner(null);
      await api.updateDashboardEmailTemplate(emailTplId, {
        subject: emailSubject,
        body_text: emailBodyText,
      });
      setBanner({ tone: 'ok', text: 'Consultation report email template saved (new version recorded).' });
      await loadAll();
    } catch (err: any) {
      setBanner({ tone: 'err', text: err?.message || 'Unable to update email template.' });
    } finally {
      setSavingTemplate(false);
    }
  };

  const handleSaveDocPolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSavingPolicy(true);
      setBanner(null);
      await api.updateAdminUploadRetention({
        retention_hours: retentionHours,
        notice_text: noticeText,
        allow_manual_deletion: allowManualDeletion,
        auto_cleanup_enabled: autoCleanupEnabled,
        max_file_size_mb: maxFileSizeMb,
        allowed_extensions: allowedExtensions,
        cleanup_max_retries: cleanupMaxRetries,
        cleanup_retry_delay_minutes: cleanupRetryDelayMinutes,
      });
      setBanner({ tone: 'ok', text: 'Document management & 5-day retention policy saved prospectively.' });
      await loadAll();
    } catch (err: any) {
      setBanner({ tone: 'err', text: err?.message || 'Unable to save document policy.' });
    } finally {
      setSavingPolicy(false);
    }
  };

  return (
    <div className="space-y-6 pb-10">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-[#191D1B]">Consultation Report &amp; Document Management</h2>
          <p className="text-xs text-[#68716D]">
            Configure automated AI consultation PDF reports, email templates, temporary 5-day document retention, and cleanup policies.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          disabled={loading}
          className="px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-xs font-semibold inline-flex items-center gap-1.5 cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-[#126D65] ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {banner && (
        <div
          className={`p-3 rounded-xl border text-xs font-medium ${
            banner.tone === 'ok'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-rose-50 border-rose-200 text-rose-800'
          }`}
        >
          {banner.text}
        </div>
      )}

      {/* Section A: Consultation Report Configuration */}
      <AdminSectionCard className="p-5 space-y-4">
        <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
          <h3 className="text-xs font-bold text-[#104E49] uppercase tracking-wider flex items-center gap-1.5">
            <Sparkles className="w-4 h-4 text-[#126D65]" />
            <span>Consultation Reports &amp; PDF Branding</span>
          </h3>
          <label className="flex items-center gap-2 text-xs font-semibold text-[#191D1B] cursor-pointer">
            <input
              type="checkbox"
              checked={autoReportsEnabled}
              onChange={(e) => setAutoReportsEnabled(e.target.checked)}
              className="rounded border-[#DDE2DE] text-[#126D65]"
            />
            <span>Enable Automatic Consultation Reports</span>
          </label>
        </div>

        <form onSubmit={handleSaveReportConfig} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Report Title</label>
              <input
                type="text"
                value={reportTitle}
                onChange={(e) => setReportTitle(e.target.value)}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Company Branding</label>
              <input
                type="text"
                value={companyBranding}
                onChange={(e) => setCompanyBranding(e.target.value)}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Logo URL (Optional Override)</label>
              <input
                type="text"
                value={logoUrl}
                onChange={(e) => setLogoUrl(e.target.value)}
                placeholder="Uses bundled CALDIM logo when blank"
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Company Website</label>
              <input
                type="url"
                value={companyWebsite}
                onChange={(e) => setCompanyWebsite(e.target.value)}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Support Contact</label>
              <input
                type="text"
                value={supportContact}
                onChange={(e) => setSupportContact(e.target.value)}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Report Snapshot Retention (Days)</label>
              <input
                type="number"
                min={1}
                max={365}
                value={reportRetentionDays}
                onChange={(e) => setReportRetentionDays(Math.max(1, Number(e.target.value)))}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
          </div>

          <div>
            <label className="block font-semibold text-[#191D1B] mb-1">PDF Footer &amp; Confidentiality Disclaimer</label>
            <textarea
              rows={2}
              value={pdfFooterText}
              onChange={(e) => setPdfFooterText(e.target.value)}
              className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-1">
            <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#DDE2DE] space-y-2">
              <div className="font-bold text-[11px] uppercase tracking-wider text-[#104E49]">Report Section Visibility</div>
              <div className="grid grid-cols-2 gap-2">
                {(
                  [
                    ['summary', '1. Summary of the Chat'],
                    ['problem_statements', '2. Problem Statements'],
                    ['suggested_solutions', '3. Suggested Solutions'],
                    ['available_products', '4. CALDIM Products'],
                    ['document_privacy', '5. Document Privacy & Retention'],
                  ] as const
                ).map(([k, lbl]) => (
                  <label key={k} className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={sectionVis[k] !== false}
                      onChange={(e) => setSectionVis((prev) => ({ ...prev, [k]: e.target.checked }))}
                      className="rounded border-[#DDE2DE] text-[#126D65]"
                    />
                    <span>{lbl}</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="p-3 rounded-xl bg-[#F8FAF8] border border-[#DDE2DE] space-y-2">
              <div className="font-bold text-[11px] uppercase tracking-wider text-[#104E49]">AI Report Generation Settings</div>
              <div className="grid grid-cols-2 gap-3">
                <label className="flex items-center gap-2 cursor-pointer col-span-2">
                  <input
                    type="checkbox"
                    checked={aiConfig.enabled}
                    onChange={(e) => setAiConfig((p) => ({ ...p, enabled: e.target.checked }))}
                    className="rounded border-[#DDE2DE] text-[#126D65]"
                  />
                  <span>Use Gemini structured report synthesis (falls back deterministically when offline)</span>
                </label>
                <div>
                  <label className="block text-[11px] font-semibold mb-1">Hierarchical Window Size</label>
                  <input
                    type="number"
                    min={6}
                    max={30}
                    value={aiConfig.max_batch_messages}
                    onChange={(e) => setAiConfig((p) => ({ ...p, max_batch_messages: Number(e.target.value) }))}
                    className="w-full px-2.5 py-1.5 bg-white border border-[#DDE2DE] rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold mb-1">Temperature (0.0 – 1.0)</label>
                  <input
                    type="number"
                    step={0.05}
                    min={0}
                    max={1}
                    value={aiConfig.temperature}
                    onChange={(e) => setAiConfig((p) => ({ ...p, temperature: Number(e.target.value) }))}
                    className="w-full px-2.5 py-1.5 bg-white border border-[#DDE2DE] rounded-lg"
                  />
                </div>
              </div>
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={savingReport}
              className="px-4 py-2 rounded-lg bg-[#0B3D2E] hover:bg-[#082E22] text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{savingReport ? 'Saving Report Config...' : 'Save Consultation Report Settings'}</span>
            </button>
          </div>
        </form>
      </AdminSectionCard>

      {/* Section B: Consultation Report Email Template */}
      {emailTplId && (
        <AdminSectionCard className="p-5 space-y-3 text-xs">
          <h3 className="text-xs font-bold text-[#104E49] uppercase tracking-wider flex items-center gap-1.5 pb-2 border-b border-[#DDE2DE]">
            <Mail className="w-4 h-4 text-[#126D65]" />
            <span>Consultation Report Email Subject &amp; Body Template</span>
          </h3>
          <form onSubmit={handleSaveEmailTemplate} className="space-y-3">
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Email Subject</label>
              <input
                type="text"
                value={emailSubject}
                onChange={(e) => setEmailSubject(e.target.value)}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">
                Email Body Template (Variables: <code>{'{{visitor_name}}'}</code>, <code>{'{{company_website}}'}</code>, <code>{'{{document_retention_block}}'}</code>, <code>{'{{brand_name}}'}</code>)
              </label>
              <textarea
                rows={6}
                value={emailBodyText}
                onChange={(e) => setEmailBodyText(e.target.value)}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg font-mono text-[11px]"
              />
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={savingTemplate}
                className="px-4 py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>{savingTemplate ? 'Saving Template...' : 'Save Email Template'}</span>
              </button>
            </div>
          </form>
        </AdminSectionCard>
      )}

      {/* Section C: Document Management & Mandatory 5-Day Retention */}
      <AdminSectionCard className="p-5 space-y-4 text-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-[#DDE2DE]">
          <div>
            <h3 className="text-xs font-bold text-[#104E49] uppercase tracking-wider flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-[#126D65]" />
              <span>Document Management, Storage Policy &amp; Automatic Cleanup</span>
            </h3>
            <p className="text-[11px] text-[#68716D] mt-0.5">
              Five days (120 hours) default temporary storage. Policy changes are audited and never silently extend existing promised document expiry.
            </p>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-[11px] font-semibold">
            Mandatory Auto-Cleanup: Active
          </span>
        </div>

        <form onSubmit={handleSaveDocPolicy} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Retention Period (Hours)</label>
              <input
                type="number"
                min={1}
                max={720}
                value={retentionHours}
                onChange={(e) => setRetentionHours(Math.max(1, Number(e.target.value)))}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Max File Size (MB)</label>
              <input
                type="number"
                min={1}
                max={50}
                value={maxFileSizeMb}
                onChange={(e) => setMaxFileSizeMb(Math.max(1, Number(e.target.value)))}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Cleanup Max Retries</label>
              <input
                type="number"
                min={1}
                max={20}
                value={cleanupMaxRetries}
                onChange={(e) => setCleanupMaxRetries(Math.max(1, Number(e.target.value)))}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-semibold text-[#191D1B] mb-1">Retry Delay (Minutes)</label>
              <input
                type="number"
                min={1}
                max={120}
                value={cleanupRetryDelayMinutes}
                onChange={(e) => setCleanupRetryDelayMinutes(Math.max(1, Number(e.target.value)))}
                className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
              />
            </div>
          </div>

          <div>
            <label className="block font-semibold text-[#191D1B] mb-1">Visitor Pre-Upload Retention Notice</label>
            <input
              type="text"
              value={noticeText}
              onChange={(e) => setNoticeText(e.target.value)}
              className="w-full px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
            />
          </div>

          <div className="space-y-1.5">
            <div className="font-semibold text-[#191D1B]">Allowed File Types</div>
            <div className="flex flex-wrap gap-2">
              {ALL_EXTENSIONS.map((ext) => (
                <label key={ext} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#F7F7F4] border border-[#DDE2DE] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={allowedExtensions.includes(ext)}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setAllowedExtensions((prev) => Array.from(new Set([...prev, ext])));
                      } else if (allowedExtensions.length > 1) {
                        setAllowedExtensions((prev) => prev.filter((item) => item !== ext));
                      }
                    }}
                    className="rounded border-[#DDE2DE] text-[#126D65]"
                  />
                  <span className="font-mono text-[11px]">{ext}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={allowManualDeletion}
                onChange={(e) => setAllowManualDeletion(e.target.checked)}
                className="rounded border-[#DDE2DE] text-[#126D65]"
              />
              <span>Allow visitors to manually delete uploaded documents before expiry</span>
            </label>

            <button
              type="submit"
              disabled={savingPolicy}
              className="px-4 py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white font-semibold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{savingPolicy ? 'Saving Policy...' : 'Save Document Policy'}</span>
            </button>
          </div>
        </form>

        {/* Live Uploaded Document Retention Table */}
        <div className="pt-3 border-t border-[#DDE2DE] space-y-2.5">
          <div className="flex items-center justify-between">
            <div className="font-bold text-[#191D1B] flex items-center gap-1.5">
              <FileText className="w-4 h-4 text-[#126D65]" />
              <span>Tracked Visitor Documents</span>
            </div>
            <select
              value={uploadStatusFilter}
              onChange={(e) => setUploadStatusFilter(e.target.value)}
              className="px-2.5 py-1 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
            >
              <option value="all">All Statuses</option>
              <option value="active">Active</option>
              <option value="expired">Expired</option>
              <option value="deleted">Deleted</option>
              <option value="deletion_failed">Deletion Failed</option>
            </select>
          </div>

          <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase tracking-wider text-[10px] border-b border-[#DDE2DE]">
                <tr>
                  <th className="p-2.5">Document &amp; Size</th>
                  <th className="p-2.5">Visitor</th>
                  <th className="p-2.5">Expires At</th>
                  <th className="p-2.5">Lifecycle Status</th>
                  <th className="p-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DE]">
                {uploadedDocs.map((d) => (
                  <tr key={d.id}>
                    <td className="p-2.5 font-medium text-[#191D1B]">
                      {d.original_filename} <span className="text-[#68716D]">({d.file_size_formatted})</span>
                    </td>
                    <td className="p-2.5 text-[#5E6763]">{d.visitor_name}</td>
                    <td className="p-2.5 font-mono text-[11px] text-[#5E6763]">
                      {d.expires_at ? formatExactExpiry(d.expires_at) : '—'}
                    </td>
                    <td className="p-2.5">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        d.status === 'active' ? 'bg-[#E8F8F0] text-emerald-800' : 'bg-rose-50 text-rose-700'
                      }`}>
                        {d.status}
                      </span>
                    </td>
                    <td className="p-2.5 text-right">
                      {d.status !== 'deleted' && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.deleteDocumentDirect(d.id);
                            await loadAll();
                          }}
                          className="px-2 py-1 rounded text-[11px] font-semibold text-rose-700 hover:bg-rose-50 inline-flex items-center gap-1 cursor-pointer"
                        >
                          <Trash2 className="w-3 h-3" />
                          <span>Delete</span>
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {uploadedDocs.length === 0 && (
                  <tr>
                    <td colSpan={5} className="p-4 text-center text-[#8E9893]">
                      No visitor uploads recorded for this filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </AdminSectionCard>
    </div>
  );
};
