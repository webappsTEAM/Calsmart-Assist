import React, { useState } from 'react';
import { X, Code, Save, Check, AlertTriangle } from 'lucide-react';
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
  if (!isOpen) return null;

  const [totalQuota, setTotalQuota] = useState(currentQuota || 100000);
  const [warningPct, setWarningPct] = useState(currentWarningPct || 75);
  const [criticalPct, setCriticalPct] = useState(90);
  const [perSessionLimit, setPerSessionLimit] = useState(25);
  const [alertsEnabled, setAlertsEnabled] = useState(true);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSaving(true);
      await api.updateApiLimits({
        provider: 'global',
        total_quota: totalQuota,
        warning_threshold_pct: warningPct,
        critical_threshold_pct: criticalPct,
        per_session_limit: perSessionLimit,
        alerts_enabled: alertsEnabled
      });
      onUpdated(totalQuota, warningPct);
      setSuccess(true);
      setTimeout(() => {
        setSuccess(false);
        onClose();
      }, 700);
    } catch (err) {
      console.error('Failed to update API limits:', err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-md w-full p-6 animate-in fade-in zoom-in-95 duration-150">
        <div className="flex items-center justify-between pb-4 border-b border-[#DDE2DE]">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center font-mono font-bold text-xs">
              &lt;/&gt;
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#191D1B]">Manage API Limits & Quotas</h3>
              <p className="text-[11px] text-[#68716D]">Application-side request throttling & budget control</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-7 h-7 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Global Request Quota (Total Calls)
            </label>
            <input
              type="number"
              value={totalQuota}
              onChange={(e) => setTotalQuota(Number(e.target.value))}
              min={1000}
              step={5000}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-semibold text-[#191D1B]"
              required
            />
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
                min={50}
                max={95}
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
                min={80}
                max={99}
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
              min={5}
              max={100}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
              required
            />
            <p className="text-[10px] text-[#68716D] mt-1">
              Protects against rapid prompt looping during kiosk consultations.
            </p>
          </div>

          <div className="p-3 bg-[#E8F8F0] border border-emerald-200 rounded-xl flex items-center justify-between">
            <span className="text-xs font-semibold text-emerald-900">Email & Dashboard Alert Notifications</span>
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
              className="px-4 py-2 text-xs font-medium text-[#68716D] hover:bg-[#F0F2EF] rounded-lg"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg shadow-xs transition-colors"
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

