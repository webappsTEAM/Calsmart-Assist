import React, { useState } from 'react';
import { X, Save, Check, AlertCircle } from 'lucide-react';
import { api } from '../../services/api';

interface ManageLimitModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentQuota: number;
  currentWarningPct: number;
  onUpdated: (newQuota: number, newWarningPct: number) => void;
}

export const ManageLimitModal: React.FC<ManageLimitModalProps> = ({
  isOpen,
  onClose,
  currentQuota,
  currentWarningPct,
  onUpdated
}) => {
  const [provider, setProvider] = useState<'global' | 'gemini' | 'smtp' | 'otp'>('global');
  const [totalQuota, setTotalQuota] = useState(currentQuota || 100000);
  const [tokenQuota, setTokenQuota] = useState(1000000);
  const [warningPct, setWarningPct] = useState(currentWarningPct || 75);
  const [criticalPct, setCriticalPct] = useState(90);
  const [perSessionLimit, setPerSessionLimit] = useState(25);
  const [alertsEnabled, setAlertsEnabled] = useState(true);
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  if (!isOpen) return null;

  // What the backend actually enforces for each ApiLimitConfig row
  // (apps/ai/provider_quota.py). Everything else is recorded for review only.
  const enforcementNote: Record<typeof provider, string> = {
    gemini: 'Enforced for AI generations: request quota, token budget, per-session cap and the per-visitor daily cap.',
    global: 'Enforced: the request quota caps total AI generations. Token budget and per-session cap on this row are recorded only (the Gemini row is enforced).',
    smtp: 'Recorded for monitoring only; not enforced. Email sending is protected by OTP and endpoint rate limits.',
    otp: 'Recorded for monitoring only; not enforced. OTP requests and verifications are rate limited separately.',
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      setSaving(true);
      const res = await api.updateApiLimits({
        provider,
        total_quota: totalQuota,
        token_quota: tokenQuota,
        warning_threshold_pct: warningPct,
        critical_threshold_pct: criticalPct,
        per_session_limit: perSessionLimit,
        alerts_enabled: alertsEnabled
      });
      if (res && (res as any).error) {
        setErrorMsg((res as any).error);
        return;
      }
      onUpdated(totalQuota, warningPct);
      setSuccess(true);
      setTimeout(() => {
        setSuccess(false);
        onClose();
      }, 700);
    } catch (err: any) {
      console.error('Failed to update API limits:', err);
      setErrorMsg(err?.message || 'Server validation failed. Please check inputs.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-xl shadow-2xl max-w-md w-full p-6">
        <div className="flex items-center justify-between pb-4 border-b border-[#DDE2DE]">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center font-mono font-bold text-xs">
              &lt;/&gt;
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#191D1B]">Manage API Limits &amp; Quotas</h3>
              <p className="text-[11px] text-[#68716D]">Provider quotas, token budgets &amp; per-session caps</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-7 h-7 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {errorMsg && (
          <div className="mt-3 p-3 bg-red-50 border border-red-200 rounded-lg flex items-center gap-2 text-xs text-red-700">
            <AlertCircle className="w-4 h-4 shrink-0 text-red-600" />
            <span>{errorMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Target Provider / Subsystem
            </label>
            <select
              value={provider}
              onChange={(e) => {
                const p = e.target.value as any;
                setProvider(p);
                if (p === 'gemini') {
                  setTotalQuota(60000);
                  setTokenQuota(2000000);
                } else if (p === 'smtp') {
                  setTotalQuota(10000);
                  setTokenQuota(100000);
                } else if (p === 'otp') {
                  setTotalQuota(30000);
                  setTokenQuota(500000);
                } else {
                  setTotalQuota(100000);
                  setTokenQuota(5000000);
                }
              }}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-semibold text-[#191D1B]"
            >
              <option value="global">Global Platform Total Quota</option>
              <option value="gemini">Google Gemini AI (Multimodal Inference)</option>
              <option value="smtp">Zoho Mail Transactional SMTP</option>
              <option value="otp">SMS / Email OTP Verification Service</option>
            </select>
            <p className="text-[10px] text-[#68716D] mt-1" data-testid="limit-enforcement-note">
              {enforcementNote[provider]}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                Request Quota (Calls)
              </label>
              <input
                type="number"
                value={totalQuota}
                onChange={(e) => setTotalQuota(Number(e.target.value))}
                min={100}
                step={500}
                className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-semibold text-[#191D1B]"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                Token Budget (Tokens)
              </label>
              <input
                type="number"
                value={tokenQuota}
                onChange={(e) => setTokenQuota(Number(e.target.value))}
                min={1000}
                step={50000}
                className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-semibold text-[#191D1B]"
                required
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                Warning Threshold (%)
              </label>
              <input
                type="number"
                value={warningPct}
                onChange={(e) => setWarningPct(Number(e.target.value))}
                min={1}
                max={99}
                className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                Critical Threshold (%)
              </label>
              <input
                type="number"
                value={criticalPct}
                onChange={(e) => setCriticalPct(Number(e.target.value))}
                min={warningPct}
                max={100}
                className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Per-Session Request Cap
            </label>
            <input
                type="number"
                value={perSessionLimit}
                onChange={(e) => setPerSessionLimit(Number(e.target.value))}
                min={1}
                max={100}
                className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
                required
              />
            <p className="text-[10px] text-[#68716D] mt-1">
              {provider === 'gemini'
                ? 'Enforced server-side per visitor consultation session.'
                : "Recorded only for this row; the Gemini row's cap is enforced."}
            </p>
          </div>

          <div className="p-3 bg-[#E8F8F0] border border-emerald-200 rounded-xl flex items-center justify-between">
            <span className="text-xs font-semibold text-emerald-900">
              Alert preference
              <span className="block text-[10px] font-normal text-[#68716D]">Recorded only; no automatic email or dashboard alerts are sent in this release.</span>
            </span>
            <input
              type="checkbox"
              checked={alertsEnabled}
              onChange={(e) => setAlertsEnabled(e.target.checked)}
              className="w-4 h-4 text-[#126D65] rounded"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#DDE2DE]">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-medium text-[#68716D] hover:bg-[#F0F2EF] rounded-lg cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg shadow-xs transition-colors cursor-pointer"
            >
              {success ? (
                <>
                  <Check className="w-3.5 h-3.5" />
                  <span>Saved!</span>
                </>
              ) : (
                <>
                  <Save className="w-3.5 h-3.5" />
                  <span>{saving ? 'Saving...' : 'Save Limits'}</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

