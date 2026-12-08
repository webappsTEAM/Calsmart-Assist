import React, { useState, useEffect } from 'react';
import { 
  Code, 
  Server, 
  AlertTriangle, 
  Clock, 
  CheckCircle2, 
  Settings, 
  ShieldCheck, 
  Zap, 
  Database,
  Search,
  RefreshCw,
  Filter,
  Activity,
  Layers,
  ChevronLeft,
  ChevronRight
} from 'lucide-react';
import { api, formatLocalTimestamp } from '../../services/api';
import type { ApiLimitDetails } from '../../types';

interface CommandCenterApiUsageProps {
  onOpenManageLimit: () => void;
}

export const CommandCenterApiUsage: React.FC<CommandCenterApiUsageProps> = ({
  onOpenManageLimit
}) => {
  const [limits, setLimits] = useState<Record<string, ApiLimitDetails>>({});
  const [loading, setLoading] = useState(true);

  // API Request Logs State
  const [logs, setLogs] = useState<any[]>([]);
  const [logsCount, setLogsCount] = useState(0);
  const [logsPage, setLogsPage] = useState(1);
  const [logsPageSize, setLogsPageSize] = useState(15);
  const [logsHasMore, setLogsHasMore] = useState(false);
  const [logsLoading, setLogsLoading] = useState(false);
  const [selectedProvider, setSelectedProvider] = useState<string>('all');
  const [selectedStatus, setSelectedStatus] = useState<string>('all');
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    loadLimits();
  }, []);

  useEffect(() => {
    loadLogs(1);
  }, [selectedProvider, selectedStatus]);

  const loadLimits = async () => {
    try {
      setLoading(true);
      const res = await api.getApiLimits();
      if (res) setLimits(res);
    } catch (e) {
      console.error('Failed to load API limits:', e);
    } finally {
      setLoading(false);
    }
  };

  const loadLogs = async (page: number = 1) => {
    try {
      setLogsLoading(true);
      const res = await api.getDashboardApiLogs({
        provider: selectedProvider === 'all' ? undefined : selectedProvider,
        status: selectedStatus === 'all' ? undefined : selectedStatus,
        search: searchTerm || undefined,
        page
      });
      setLogs(res.results || []);
      setLogsCount(res.count || 0);
      setLogsPage(res.page || 1);
      setLogsPageSize(res.page_size || 15);
      setLogsHasMore(res.has_more || false);
    } catch (e) {
      console.error('Failed to load API logs:', e);
    } finally {
      setLogsLoading(false);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadLogs(1);
  };

  const geminiData = limits['gemini'] || { total_quota: 60000, used_requests: 0, usage_pct: 0, status: 'Healthy', avg_latency_ms: 240 };
  const smtpData = limits['smtp'] || { total_quota: 10000, used_requests: 0, usage_pct: 0, status: 'Connected', avg_latency_ms: 380 };
  const otpData = limits['otp'] || { total_quota: 30000, used_requests: 0, usage_pct: 0, status: 'Active', avg_latency_ms: 120 };

  const providers = [
    {
      key: 'gemini',
      name: 'Google Gemini Multimodal AI',
      service: 'gemini-3.5-flash-lite (Active Inference)',
      quota: geminiData.total_quota,
      used: geminiData.used_requests,
      latency: `${geminiData.avg_latency_ms || 240}ms`,
      status: geminiData.status || 'Active',
      color: 'teal'
    },
    {
      key: 'smtp',
      name: 'Zoho Mail SMTP Gateway',
      service: 'smtp.zoho.com (Port 587 TLS)',
      quota: smtpData.total_quota,
      used: smtpData.used_requests,
      latency: `${smtpData.avg_latency_ms || 380}ms`,
      status: smtpData.status || 'Connected',
      color: 'blue'
    },
    {
      key: 'otp',
      name: 'SMS/Email OTP Verification Gateway',
      service: 'Multi-channel Token Authenticator',
      quota: otpData.total_quota,
      used: otpData.used_requests,
      latency: `${otpData.avg_latency_ms || 120}ms`,
      status: otpData.status || 'Active',
      color: 'emerald'
    }
  ];

  const totalPages = Math.ceil(logsCount / logsPageSize) || 1;

  return (
    <div className="space-y-6">
      {/* Top Card: Provider Quotas & Infrastructure */}
      <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <div className="flex items-center gap-2">
              <div className="w-5 h-5 text-[#126D65] font-mono font-bold text-sm">&lt;/&gt;</div>
              <h2 className="text-base font-bold text-[#191D1B]">API Usage, Quotas & Infrastructure Health</h2>
            </div>
            <p className="text-xs text-[#68716D] mt-0.5">
              Real-time monitoring of Gemini multimodal inference, Zoho transactional email delivery, and OTP verification quotas
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => { loadLimits(); loadLogs(logsPage); }}
              className="p-2 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#191D1B] transition-colors"
              title="Refresh Quotas & Logs"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={onOpenManageLimit}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold shadow-xs transition-colors"
            >
              <Settings className="w-3.5 h-3.5" />
              <span>Manage Quotas & Alert Limits</span>
            </button>
          </div>
        </div>

        {/* Provider Quota Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {providers.map((p) => {
            const usagePct = p.quota > 0 ? Math.round((p.used / p.quota) * 100) : 0;

            return (
              <div key={p.key} className="border border-[#DDE2DE] rounded-xl p-4 bg-[#F7F7F4]/50 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-xs text-[#191D1B]">{p.name}</span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-[#E8F8F0] text-emerald-800 border border-emerald-200">
                    {p.status}
                  </span>
                </div>

                <div className="text-[11px] text-[#68716D] font-mono truncate">
                  {p.service}
                </div>

                <div className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-[#68716D]">Consumed:</span>
                    <span className="font-bold text-[#191D1B]">{p.used.toLocaleString()} / {p.quota.toLocaleString()}</span>
                  </div>
                  <div className="w-full h-2 bg-[#DDE2DE] rounded-full overflow-hidden">
                    <div
                      className="h-full bg-[#126D65] rounded-full transition-all"
                      style={{ width: `${Math.min(100, usagePct)}%` }}
                    ></div>
                  </div>
                  <div className="flex items-center justify-between text-[10px] text-[#8E9893] pt-0.5">
                    <span>Usage: {usagePct}%</span>
                    <span>Avg Latency: {p.latency}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Rate Limits, FIFO Queue & Fallback Resilience Info */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="border border-[#DDE2DE] rounded-xl p-4 bg-white space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold text-[#104E49]">
              <Clock className="w-4 h-4 text-[#126D65]" />
              <span>FIFO Queue & Sequential Processing</span>
            </div>
            <ul className="text-xs text-[#68716D] space-y-1.5 list-disc pl-4">
              <li><strong>Strict Ingestion Order:</strong> Monotonic sequential IDs per conversation.</li>
              <li><strong>Context Serialization:</strong> Turn N completes before Turn N+1 begins.</li>
              <li><strong>Worker Status:</strong> In-process queue worker active (Async processing).</li>
            </ul>
          </div>

          <div className="border border-[#DDE2DE] rounded-xl p-4 bg-white space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold text-[#104E49]">
              <ShieldCheck className="w-4 h-4 text-[#126D65]" />
              <span>Active Rate Limiting & Safety</span>
            </div>
            <ul className="text-xs text-[#68716D] space-y-1.5 list-disc pl-4">
              <li><strong>Session Prompt Throttle:</strong> {limits['gemini']?.per_session_limit ?? 25} AI generations per consultation session (enforced server-side).</li>
              <li><strong>Kiosk Safeguard:</strong> 60s idle modal auto-clears sensitive state.</li>
              <li><strong>Model Cascade:</strong> Cascades from <code>gemini-3.5-flash-lite</code> on spike.</li>
            </ul>
          </div>

          <div className="border border-[#DDE2DE] rounded-xl p-4 bg-white space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold text-[#104E49]">
              <Zap className="w-4 h-4 text-[#126D65]" />
              <span>Thresholds & Budget</span>
            </div>
            <ul className="text-xs text-[#68716D] space-y-1.5 list-disc pl-4">
              <li><strong>Warning / Critical:</strong> {limits['gemini']?.warning_threshold_pct ?? 75}% / {limits['gemini']?.critical_threshold_pct ?? 90}% of quota. Recorded for review; no automatic alerts are sent in this release.</li>
              <li><strong>Daily Budget (USD):</strong> Recorded only, not enforced. Spend is bounded by the enforced request and token quotas.</li>
            </ul>
          </div>
        </div>
      </div>

      {/* Real-time API Request Logs Table */}
      <div className="bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-[#126D65]" />
              <h3 className="text-sm font-bold text-[#191D1B]">API Request & Inference Audit Log</h3>
            </div>
            <p className="text-xs text-[#68716D] mt-0.5">
              Live chronological record of all external API calls with latency, token consumption, and HTTP response codes
            </p>
          </div>

          <div className="text-xs font-semibold text-[#68716D]">
            Total Logged Requests: <span className="font-bold text-[#191D1B]">{logsCount.toLocaleString()}</span>
          </div>
        </div>

        {/* Filter & Search Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1.5 text-xs text-[#68716D]">
              <Filter className="w-3.5 h-3.5" />
              <span>Provider:</span>
            </div>
            <select
              value={selectedProvider}
              onChange={(e) => setSelectedProvider(e.target.value)}
              className="bg-white border border-[#DDE2DE] rounded-lg px-2.5 py-1.5 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
            >
              <option value="all">All Providers</option>
              <option value="gemini">Google Gemini AI</option>
              <option value="smtp">Zoho Mail SMTP</option>
              <option value="otp">OTP Verification Gateway</option>
            </select>

            <div className="flex items-center gap-1.5 text-xs text-[#68716D] ml-2">
              <span>Status:</span>
            </div>
            <select
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              className="bg-white border border-[#DDE2DE] rounded-lg px-2.5 py-1.5 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
            >
              <option value="all">All Statuses</option>
              <option value="200">200 OK</option>
              <option value="400">4xx Client Error</option>
              <option value="500">5xx Server / Gateway Error</option>
            </select>
          </div>

          <form onSubmit={handleSearch} className="flex items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-[#68716D]" />
              <input
                type="text"
                placeholder="Search endpoint or model..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-8 pr-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-white text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65] w-56"
              />
            </div>
            <button
              type="submit"
              className="px-3 py-1.5 rounded-lg bg-[#126D65] text-white text-xs font-semibold hover:bg-[#104E49] transition-colors"
            >
              Search
            </button>
          </form>
        </div>

        {/* Logs Table */}
        <div className="overflow-x-auto border border-[#EAEFED] rounded-xl">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F7F7F4] text-[#68716D] font-semibold border-b border-[#EAEFED]">
              <tr>
                <th className="py-2.5 px-3">Timestamp (IST)</th>
                <th className="py-2.5 px-3">Provider</th>
                <th className="py-2.5 px-3">Model / Service</th>
                <th className="py-2.5 px-3">Endpoint</th>
                <th className="py-2.5 px-3 text-right">Latency</th>
                <th className="py-2.5 px-3 text-right">Tokens</th>
                <th className="py-2.5 px-3 text-center">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EAEFED]">
              {logsLoading ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-[#68716D]">
                    <div className="flex items-center justify-center gap-2">
                      <RefreshCw className="w-4 h-4 animate-spin text-[#126D65]" />
                      <span>Loading API request records...</span>
                    </div>
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-[#68716D]">
                    No API request logs matching the selected filters.
                  </td>
                </tr>
              ) : (
                logs.map((log) => {
                  const isSuccess = log.status_code >= 200 && log.status_code < 300;
                  const isClientErr = log.status_code >= 400 && log.status_code < 500;
                  const isServerErr = log.status_code >= 500;

                  return (
                    <tr key={log.id} className="hover:bg-[#F9FAF8] transition-colors">
                      <td className="py-2.5 px-3 text-[#191D1B] font-mono whitespace-nowrap">
                        {log.created_at || 'Just now'}
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={`px-2 py-0.5 rounded text-[11px] font-semibold uppercase ${
                          log.provider === 'gemini' 
                            ? 'bg-teal-50 text-teal-800 border border-teal-200' 
                            : log.provider === 'smtp'
                            ? 'bg-[#E6F1ED] text-[#0D4F3C] border border-[#C5DDD3]'
                            : 'bg-amber-50 text-amber-800 border border-amber-200'
                        }`}>
                          {log.provider}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-[#191D1B] font-medium">
                        {log.model_or_service}
                      </td>
                      <td className="py-2.5 px-3 text-[#68716D] font-mono text-[11px] truncate max-w-[200px]" title={log.endpoint}>
                        {log.endpoint}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-[#191D1B]">
                        {log.latency_ms ? `${log.latency_ms.toFixed(1)} ms` : '—'}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-[#191D1B]">
                        {log.tokens_consumed > 0 ? log.tokens_consumed.toLocaleString() : '—'}
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-mono font-bold ${
                          isSuccess 
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : isClientErr
                            ? 'bg-amber-50 text-amber-700 border border-amber-200'
                            : 'bg-rose-50 text-rose-700 border border-rose-200'
                        }`}>
                          {log.status_code}
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="flex items-center justify-between pt-2">
          <div className="text-xs text-[#68716D]">
            Showing page <strong className="text-[#191D1B]">{logsPage}</strong> of <strong className="text-[#191D1B]">{totalPages}</strong>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => loadLogs(logsPage - 1)}
              disabled={logsPage <= 1 || logsLoading}
              className="p-1.5 rounded-lg border border-[#DDE2DE] text-[#191D1B] hover:bg-[#F0F2EF] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              onClick={() => loadLogs(logsPage + 1)}
              disabled={!logsHasMore || logsLoading}
              className="p-1.5 rounded-lg border border-[#DDE2DE] text-[#191D1B] hover:bg-[#F0F2EF] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
