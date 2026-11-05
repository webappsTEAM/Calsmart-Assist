import React, { useState, useEffect } from 'react';
import { 
  Settings, 
  Calendar, 
  Save, 
  Check, 
  Clock, 
  ShieldCheck, 
  Activity,
  Server,
  Database,
  Cpu,
  Mail,
  RefreshCw,
  Sliders,
  CheckCircle2,
  AlertTriangle
} from 'lucide-react';
import { api } from '../../services/api';
import type { ExpoConfigData } from '../../types';

export const CommandCenterExpoConfig: React.FC = () => {
  const [config, setConfig] = useState<ExpoConfigData | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState(false);

  // Form State
  const [eventName, setEventName] = useState('');
  const [currentDay, setCurrentDay] = useState(1);
  const [inactivitySeconds, setInactivitySeconds] = useState(60);
  const [activeModel, setActiveModel] = useState('gemini-3.5-flash-lite');
  const [qrUploadEnabled, setQrUploadEnabled] = useState(true);
  const [multimodalVisionEnabled, setMultimodalVisionEnabled] = useState(true);
  const [autoCleanup, setAutoCleanup] = useState(true);

  // Diagnostics State
  const [diagnostics, setDiagnostics] = useState<any[]>([]);
  const [diagnosticsLoading, setDiagnosticsLoading] = useState(false);
  const [overallHealth, setOverallHealth] = useState<string>('Healthy');

  useEffect(() => {
    loadConfig();
    runDiagnostics();
  }, []);

  const loadConfig = async () => {
    try {
      setLoading(true);
      const res = await api.getExpoConfig();
      if (res) {
        setConfig(res);
        setEventName(res.event_name);
        setCurrentDay(res.current_day_number);
        setInactivitySeconds(res.kiosk_inactivity_seconds || 60);
        setActiveModel(res.active_gemini_model || 'gemini-3.5-flash-lite');
        setQrUploadEnabled(res.qr_upload_enabled !== false);
        setMultimodalVisionEnabled(res.multimodal_vision_enabled !== false);
        setAutoCleanup(res.auto_cleanup_visitor !== false);
      }
    } catch (e) {
      console.error('Failed to load expo config:', e);
    } finally {
      setLoading(false);
    }
  };

  const runDiagnostics = async () => {
    try {
      setDiagnosticsLoading(true);
      const res = await api.getSystemDiagnostics();
      if (res) {
        setDiagnostics(res.diagnostics || []);
        setOverallHealth(res.overall_status || 'Healthy');
      }
    } catch (e) {
      console.error('Failed to run diagnostics:', e);
    } finally {
      setDiagnosticsLoading(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSaving(true);
      await api.updateExpoConfig({
        event_name: eventName,
        current_day_number: currentDay,
        kiosk_inactivity_seconds: inactivitySeconds,
        active_gemini_model: activeModel,
        qr_upload_enabled: qrUploadEnabled,
        multimodal_vision_enabled: multimodalVisionEnabled,
        auto_cleanup_visitor: autoCleanup
      });
      setSuccess(true);
      setTimeout(() => setSuccess(false), 2000);
    } catch (err) {
      console.error('Failed to save expo config:', err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. Expo & Kiosk Configuration Form */}
      <div className="bg-white border border-[#DDE2DE] rounded-2xl p-5 shadow-2xs space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <div className="flex items-center gap-2">
              <Settings className="w-5 h-5 text-[#126D65]" />
              <h2 className="text-base font-bold text-[#191D1B]">Exhibition Environment & Kiosk Controls</h2>
            </div>
            <p className="text-xs text-[#68716D] mt-0.5">
              Control active exhibition day, kiosk inactivity privacy safeguard, multimodal inference models, and peripheral features
            </p>
          </div>

          <button
            onClick={handleSave}
            disabled={saving}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold shadow-xs transition-colors"
          >
            {success ? (
              <>
                <Check className="w-4 h-4" />
                <span>Saved!</span>
              </>
            ) : (
              <>
                <Save className="w-4 h-4" />
                <span>{saving ? 'Saving...' : 'Save Configuration'}</span>
              </>
            )}
          </button>
        </div>

        <form onSubmit={handleSave} className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Event Name */}
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                Exhibition Event Name
              </label>
              <input
                type="text"
                value={eventName}
                onChange={(e) => setEventName(e.target.value)}
                className="w-full text-xs px-3.5 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-semibold text-[#191D1B]"
                required
              />
            </div>

            {/* Active Gemini Model */}
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                Active Gemini Inference Model
              </label>
              <select
                value={activeModel}
                onChange={(e) => setActiveModel(e.target.value)}
                className="w-full text-xs px-3.5 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-semibold text-[#191D1B]"
              >
                <option value="gemini-3.5-flash-lite">gemini-3.5-flash-lite (Ultra-fast, lowest latency)</option>
                <option value="gemini-2.5-flash">gemini-2.5-flash (Standard Multimodal Balanced)</option>
                <option value="gemini-1.5-pro">gemini-1.5-pro (Deep Industrial Reasoning)</option>
              </select>
            </div>
          </div>

          {/* 5-Day Event Manager */}
          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1.5">
              5-Day Exhibition Schedule (Active Expo Day)
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5">
              {(config?.days || [
                { day_number: 1, date: '2026-01-24', theme: 'Industrial Automation & Smart Operations' },
                { day_number: 2, date: '2026-01-25', theme: 'Warehouse Digital Twins & Supply Chain' },
                { day_number: 3, date: '2026-01-26', theme: 'Workforce Empowerment & Geofenced Payroll' },
                { day_number: 4, date: '2026-01-27', theme: 'Predictive Maintenance & Vision AI' },
                { day_number: 5, date: '2026-01-28', theme: 'Enterprise Transformation Roadmaps' }
              ]).map((d) => (
                <button
                  key={d.day_number}
                  type="button"
                  onClick={() => setCurrentDay(d.day_number)}
                  className={`p-3 rounded-xl border text-left transition-all flex flex-col justify-between ${
                    currentDay === d.day_number
                      ? 'bg-[#104E49] text-white border-[#104E49] shadow-xs'
                      : 'bg-[#F9FAF8] border-[#DDE2DE] text-[#68716D] hover:bg-white hover:text-[#191D1B]'
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-bold text-xs">Day {d.day_number}</span>
                      <span className={`text-[10px] ${currentDay === d.day_number ? 'text-white/80' : 'text-[#8E9893]'}`}>
                        Jan {23 + d.day_number}
                      </span>
                    </div>
                    <p className={`text-[10px] line-clamp-2 leading-tight ${
                      currentDay === d.day_number ? 'text-white/90 font-medium' : 'text-[#68716D]'
                    }`}>
                      {d.theme}
                    </p>
                  </div>
                  {currentDay === d.day_number && (
                    <div className="mt-2 text-[9px] font-bold uppercase tracking-wider text-[#66C1B6]">
                      ● Active Now
                    </div>
                  )}
                </button>
              ))}
            </div>
            <p className="text-[11px] text-[#68716D] mt-1.5">
              Directly influences default reporting filters, multi-day visitor continuity tagging, and conversation timestamps.
            </p>
          </div>

          {/* Kiosk Safeguards & Toggles */}
          <div className="p-4 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl space-y-4">
            <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wider flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-[#126D65]" />
              <span>Kiosk Privacy & Operational Safeguards</span>
            </h4>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                  Inactivity Timeout Before Warning
                </label>
                <select
                  value={inactivitySeconds}
                  onChange={(e) => setInactivitySeconds(Number(e.target.value))}
                  className="w-full text-xs px-3 py-2 bg-white border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
                >
                  <option value={30}>30 Seconds (High Traffic Mode)</option>
                  <option value={60}>60 Seconds (Recommended Exhibition Default)</option>
                  <option value={90}>90 Seconds (Deep Consultation Mode)</option>
                  <option value={120}>120 Seconds (Extended Mode)</option>
                </select>
              </div>

              <div className="space-y-2 pt-1">
                <label className="flex items-center gap-2.5 text-xs text-[#191D1B] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={autoCleanup}
                    onChange={(e) => setAutoCleanup(e.target.checked)}
                    className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                  />
                  <span>Auto-clear visitor credentials upon session expiry</span>
                </label>

                <label className="flex items-center gap-2.5 text-xs text-[#191D1B] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={qrUploadEnabled}
                    onChange={(e) => setQrUploadEnabled(e.target.checked)}
                    className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                  />
                  <span>Enable QR-based mobile phone document & image upload</span>
                </label>

                <label className="flex items-center gap-2.5 text-xs text-[#191D1B] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={multimodalVisionEnabled}
                    onChange={(e) => setMultimodalVisionEnabled(e.target.checked)}
                    className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                  />
                  <span>Enable Gemini Multimodal Vision analysis on uploaded photos</span>
                </label>
              </div>
            </div>
          </div>
        </form>
      </div>

      {/* 2. Live System Diagnostics Panel */}
      <div className="bg-white border border-[#DDE2DE] rounded-2xl p-5 shadow-2xs space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <div className="flex items-center gap-2">
              <Activity className="w-5 h-5 text-[#126D65]" />
              <h3 className="text-sm font-bold text-[#191D1B]">Live System & Gateway Diagnostics</h3>
            </div>
            <p className="text-xs text-[#68716D] mt-0.5">
              Live ping validation of database locks, storage volumes, AI inference keys, Zoho SMTP relay, and FIFO task queue
            </p>
          </div>

          <div className="flex items-center gap-3">
            <span className={`px-2.5 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 ${
              overallHealth === 'Healthy' 
                ? 'bg-[#E8F8F0] text-emerald-800 border border-emerald-200'
                : 'bg-amber-50 text-amber-800 border border-amber-200'
            }`}>
              <span className={`w-2 h-2 rounded-full ${overallHealth === 'Healthy' ? 'bg-emerald-600' : 'bg-amber-600'}`}></span>
              <span>System: {overallHealth}</span>
            </span>

            <button
              onClick={runDiagnostics}
              disabled={diagnosticsLoading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-[#126D65] ${diagnosticsLoading ? 'animate-spin' : ''}`} />
              <span>Run Diagnostics</span>
            </button>
          </div>
        </div>

        {/* Diagnostic Results Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
          {diagnostics.map((diag, idx) => (
            <div key={idx} className="border border-[#EAEFED] rounded-xl p-3.5 bg-[#F9FAF8] space-y-2">
              <div className="flex items-start justify-between">
                <span className="font-bold text-xs text-[#191D1B]">{diag.component}</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                  diag.is_healthy 
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : 'bg-rose-50 text-rose-700 border border-rose-200'
                }`}>
                  {diag.status}
                </span>
              </div>

              <p className="text-[11px] text-[#68716D] leading-tight">
                {diag.details}
              </p>

              <div className="pt-1 border-t border-[#EAEFED] flex items-center justify-between text-[10px] text-[#8E9893] font-mono">
                <span>Latency Ping:</span>
                <span className="font-bold text-[#191D1B]">{diag.latency}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
