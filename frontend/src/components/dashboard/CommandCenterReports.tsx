import React, { useState, useEffect } from 'react';
import { 
  BarChart2, 
  Download, 
  FileSpreadsheet, 
  FileText, 
  Users, 
  MessageSquare, 
  Briefcase, 
  Mail, 
  Code,
  RefreshCw,
  Clock,
  CheckCircle2,
  Table,
  Layers,
  ChevronRight,
  TrendingUp,
  PieChart,
  DollarSign,
  Activity,
  Calendar
} from 'lucide-react';
import { api } from '../../services/api';

export const CommandCenterReports: React.FC = () => {
  const [selectedReport, setSelectedReport] = useState<string>('visitors');
  const [previewData, setPreviewData] = useState<{
    columns: string[];
    rows: any[][];
    summary: Record<string, any>;
  } | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [exportHistory, setExportHistory] = useState<any[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const reportTypes = [
    { id: 'visitors', label: '1. User Registration Report', icon: Users, desc: 'Verified attendees, contact credentials, company, and visit continuity' },
    { id: 'user_engagement', label: '2. User Engagement Report', icon: Activity, desc: 'Session continuity, consultations volume, attachments, and proposal milestones' },
    { id: 'industry_distribution', label: '3. Industry Distribution Report', icon: PieChart, desc: 'Cross-sector breakdown, market representation, and conversion share' },
    { id: 'conversations', label: '4. Conversation Activity Report', icon: MessageSquare, desc: 'Consultation transcripts, dialogue depth, diagnostic summaries, and status' },
    { id: 'api', label: '5. AI Usage Report', icon: Code, desc: 'Model inference, endpoint telemetry, latencies, tokens, and response status codes' },
    { id: 'api_cost', label: '6. API Cost & Token Report', icon: DollarSign, desc: 'Token consumption breakdown, prompt vs. completion, and estimated USD expenditure' },
    { id: 'emails', label: '7. Email Communication Report', icon: Mail, desc: 'Transactional Zoho SMTP deliveries, accepted attempts, and retry events' },
    { id: 'leads', label: '8. Lead Conversion Report', icon: Briefcase, desc: '9-stage commercial pipeline, priority weighting, staff ownership, and win rates' },
    { id: 'expo_performance', label: '9. Expo Performance Report', icon: Calendar, desc: 'Day-by-day attendance, cross-channel engagement, and holistic expo KPIs' }
  ];

  useEffect(() => {
    loadReportPreview(selectedReport);
    loadExportHistory();
  }, [selectedReport]);

  const loadReportPreview = async (type: string) => {
    try {
      setPreviewLoading(true);
      const res = await api.getReportsPreview(type);
      if (res) {
        setPreviewData({
          columns: res.columns || [],
          rows: res.rows || [],
          summary: res.summary || {}
        });
      }
    } catch (e) {
      console.error('Failed to load report preview:', e);
    } finally {
      setPreviewLoading(false);
    }
  };

  const loadExportHistory = async () => {
    try {
      setHistoryLoading(true);
      const res = await api.getReportsExportHistory();
      if (res) setExportHistory(res);
    } catch (e) {
      console.error('Failed to load export audit history:', e);
    } finally {
      setHistoryLoading(false);
    }
  };

  const handleTriggerExport = async (format: 'csv' | 'json') => {
    try {
      await api.downloadDashboardExport(selectedReport, format);
      setTimeout(() => {
        loadExportHistory();
      }, 600);
    } catch (err) {
      console.error('Export failed:', err);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] space-y-5">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <div className="flex items-center gap-2">
              <BarChart2 className="w-5 h-5 text-[#126D65]" />
              <h2 className="text-base font-bold text-[#191D1B]">Executive Reports & Compliance Exports</h2>
            </div>
            <p className="text-xs text-[#68716D] mt-0.5">
              Live database reporting workspace with interactive tabular previews and verified CSV/JSON export generation
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => handleTriggerExport('csv')}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold shadow-2xs transition-colors"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </button>
            <button
              onClick={() => handleTriggerExport('json')}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors"
            >
              <FileText className="w-3.5 h-3.5 text-[#126D65]" />
              <span>Export JSON</span>
            </button>
          </div>
        </div>

        {/* Report Selector Cards (9 Structured Domain Reports) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
          {reportTypes.map((r) => {
            const Icon = r.icon;
            const isSelected = selectedReport === r.id;

            return (
              <button
                key={r.id}
                onClick={() => setSelectedReport(r.id)}
                className={`p-3 rounded-xl border text-left transition-all flex flex-col justify-between ${
                  isSelected
                    ? 'bg-[#E8F2F0] border-[#126D65] shadow-2xs'
                    : 'bg-[#F9FAF8] border-[#DDE2DE] hover:border-[#B8C2BC]'
                }`}
              >
                <div className="flex items-center gap-2 mb-1">
                  <Icon className={`w-4 h-4 ${isSelected ? 'text-[#126D65]' : 'text-[#68716D]'}`} />
                  <span className={`text-xs font-bold ${isSelected ? 'text-[#104E49]' : 'text-[#191D1B]'}`}>
                    {r.label}
                  </span>
                </div>
                <p className="text-[10px] text-[#68716D] line-clamp-2 leading-tight">
                  {r.desc}
                </p>
              </button>
            );
          })}
        </div>

        {/* Summary Metric Chips */}
        {previewData?.summary && Object.keys(previewData.summary).length > 0 && (
          <div className="flex flex-wrap items-center gap-3 p-3 rounded-xl bg-[#F7F7F4] border border-[#EAEFED]">
            <span className="text-xs font-bold text-[#68716D] uppercase tracking-wider text-[10px]">
              Live Dataset Summary:
            </span>
            {Object.entries(previewData.summary).map(([key, val]) => (
              <div key={key} className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white border border-[#DDE2DE] text-xs">
                <span className="text-[#68716D] capitalize">{key.replace(/_/g, ' ')}:</span>
                <strong className="text-[#191D1B] font-mono">{String(val)}</strong>
              </div>
            ))}
          </div>
        )}

        {/* Tabular Preview */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-[#68716D]">
            <span className="font-semibold text-[#191D1B] flex items-center gap-1.5">
              <Table className="w-3.5 h-3.5 text-[#126D65]" />
              <span>Live Dataset Preview ({previewData?.rows.length || 0} sample rows)</span>
            </span>
            <button
              onClick={() => loadReportPreview(selectedReport)}
              className="text-[#126D65] hover:underline flex items-center gap-1 text-[11px]"
            >
              <RefreshCw className="w-3 h-3" />
              <span>Refresh Preview</span>
            </button>
          </div>

          <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl max-h-96">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase tracking-wider text-[10px] border-b border-[#DDE2DE] sticky top-0 z-10">
                <tr>
                  {previewData?.columns.map((col, idx) => (
                    <th key={idx} className="p-2.5 whitespace-nowrap bg-[#F7F7F4]">{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EAEFED]">
                {previewLoading ? (
                  <tr>
                    <td colSpan={previewData?.columns.length || 4} className="py-8 text-center text-[#68716D]">
                      <div className="flex items-center justify-center gap-2">
                        <RefreshCw className="w-4 h-4 animate-spin text-[#126D65]" />
                        <span>Querying live database records...</span>
                      </div>
                    </td>
                  </tr>
                ) : !previewData || previewData.rows.length === 0 ? (
                  <tr>
                    <td colSpan={previewData?.columns.length || 4} className="py-8 text-center text-[#8E9893]">
                      No records found for this report scope.
                    </td>
                  </tr>
                ) : (
                  previewData.rows.map((row, rIdx) => (
                    <tr key={rIdx} className="hover:bg-[#F9FAF8] transition-colors">
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="p-2.5 text-[#191D1B] whitespace-nowrap font-sans">
                          {typeof cell === 'boolean' ? (cell ? 'Yes' : 'No') : String(cell ?? '—')}
                        </td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Export Audit History Table */}
      <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-[#DDE2DE]">
          <div>
            <h3 className="text-sm font-bold text-[#191D1B] flex items-center gap-2">
              <Clock className="w-4 h-4 text-[#126D65]" />
              <span>Export & Compliance Audit History</span>
            </h3>
            <p className="text-xs text-[#68716D] mt-0.5">
              Auditable timestamped record of administrative dataset downloads generated from this console
            </p>
          </div>

          <button
            onClick={loadExportHistory}
            className="p-1.5 rounded-lg border border-[#DDE2DE] text-[#68716D] hover:bg-[#F0F2EF] transition-colors"
            title="Refresh Export History"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="overflow-x-auto border border-[#EAEFED] rounded-xl">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F7F7F4] text-[#68716D] font-semibold border-b border-[#EAEFED]">
              <tr>
                <th className="py-2.5 px-3">Exported At (IST)</th>
                <th className="py-2.5 px-3">Report Scope</th>
                <th className="py-2.5 px-3">File Format</th>
                <th className="py-2.5 px-3 text-right">Records</th>
                <th className="py-2.5 px-3 text-right">File / Size</th>
                <th className="py-2.5 px-3 text-center">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EAEFED]">
              {historyLoading ? (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-[#68716D]">
                    Loading export history...
                  </td>
                </tr>
              ) : exportHistory.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-[#8E9893]">
                    No export events recorded yet in this session.
                  </td>
                </tr>
              ) : (
                exportHistory.map((item) => (
                  <tr key={item.id} className="hover:bg-[#F9FAF8]">
                    <td className="py-2.5 px-3 font-mono text-[#191D1B]">
                      {item.exported_at || item.created_at || '—'}
                    </td>
                    <td className="py-2.5 px-3 capitalize font-semibold text-[#191D1B]">
                      {(item.report_type || '').replace(/_/g, ' ')}
                    </td>
                    <td className="py-2.5 px-3 uppercase font-mono text-[11px]">
                      {item.file_format || item.export_format || 'CSV'}
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono">
                      {(item.record_count ?? 0).toLocaleString()}
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono text-[#68716D]">
                      {item.file_size_kb ? `${item.file_size_kb} KB` : (item.file_name || '—')}
                    </td>
                    <td className="py-2.5 px-3 text-center">
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                        Completed
                      </span>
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
