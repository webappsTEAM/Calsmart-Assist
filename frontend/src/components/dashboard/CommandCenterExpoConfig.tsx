import React, { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Settings,
  Calendar,
  Save,
  Check,
  Clock,
  ShieldCheck,
  Activity,
  RefreshCw,
  Users,
  Plus,
  Edit3,
  Trash2,
  AlertCircle,
  QrCode,
  Copy,
  ListChecks,
  BarChart3,
  ArrowUp,
  ArrowDown,
  XCircle,
  CheckCircle2,
  Globe,
  UserCheck,
  Sliders,
  Search,
  X,
  FileText,
  Lock,
} from 'lucide-react';
import { api } from '../../services/api';
import type {
  ExpoConfigData,
  ExpoEventDayConfig,
  RegistrationAnalyticsData,
  RegistrationFieldConfig,
  RegistrationMode,
  VisitorRegistrationItem,
} from '../../types';
import { AdminSectionCard, AdminStatusBadge } from './AdminUI';
import { SpeechVocabularySettings } from './SpeechVocabularySettings';

const COMMON_TIMEZONES = [
  'Asia/Kolkata',
  'UTC',
  'Asia/Singapore',
  'Asia/Dubai',
  'Europe/London',
  'America/New_York',
  'America/Los_Angeles',
];

export const CommandCenterExpoConfig: React.FC = () => {
  const [savedConfig, setSavedConfig] = useState<ExpoConfigData | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  // Draft Config State (compared against savedConfig for "Unsaved Changes" indicator)
  const [eventName, setEventName] = useState('');
  const [eventTimezone, setEventTimezone] = useState('Asia/Kolkata');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [currentDay, setCurrentDay] = useState(1);

  // Registration & Access Mode State
  const [registrationMode, setRegistrationMode] = useState<RegistrationMode>('walk_in');
  const [requireOtp, setRequireOtp] = useState(true);
  const [qrEntryEnabled, setQrEntryEnabled] = useState(true);
  const [registeredInstructions, setRegisteredInstructions] = useState('');
  const [walkInInstructions, setWalkInInstructions] = useState('');

  // Kiosk Safeguards & Dynamic Branding State
  const [brandName, setBrandName] = useState('CAL SmartAssist');
  const [supportEmail, setSupportEmail] = useState('');
  const [inactivitySeconds, setInactivitySeconds] = useState(60);
  const [idleCountdownSeconds, setIdleCountdownSeconds] = useState(15);
  const [activeModel, setActiveModel] = useState('gemini-3.5-flash-lite');
  const [qrUploadEnabled, setQrUploadEnabled] = useState(true);
  const [multimodalVisionEnabled, setMultimodalVisionEnabled] = useState(true);
  const [autoCleanup, setAutoCleanup] = useState(true);

  // Retention & Temp Upload Governance State
  const [retentionHours, setRetentionHours] = useState(120);
  const [retentionNoticeText, setRetentionNoticeText] = useState('');
  const [retentionSaving, setRetentionSaving] = useState(false);
  const [uploadedDocs, setUploadedDocs] = useState<any[]>([]);
  const [uploadFilter, setUploadFilter] = useState('all');

  // Staff Accounts & Sessions Governance State
  const [staffAccounts, setStaffAccounts] = useState<any[]>([]);
  const [newStaffForm, setNewStaffForm] = useState({
    username: '',
    password: '',
    full_name: '',
    email: '',
    role: 'sales' as 'admin' | 'manager' | 'sales',
  });
  const [staffStatusMsg, setStaffStatusMsg] = useState<string | null>(null);

  // Multi-day, Fields, Analytics, Visitors
  const [days, setDays] = useState<ExpoEventDayConfig[]>([]);
  const [fields, setFields] = useState<RegistrationFieldConfig[]>([]);
  const [fieldsDirty, setFieldsDirty] = useState(false);

  const [analytics, setAnalytics] = useState<RegistrationAnalyticsData | null>(null);
  const [analyticsDayScope, setAnalyticsDayScope] = useState<string>('all');
  const [registrations, setRegistrations] = useState<VisitorRegistrationItem[]>([]);
  const [regSearch, setRegSearch] = useState('');
  const [regStatusFilter, setRegStatusFilter] = useState('all');

  // Modals: Day Add/Edit, Custom Field Add
  const [dayModalOpen, setDayModalOpen] = useState(false);
  const [editingDay, setEditingDay] = useState<ExpoEventDayConfig | null>(null);
  const [dayForm, setDayForm] = useState({
    day_number: 1,
    date: '',
    theme: '',
    is_current: false,
  });
  const [dayModalError, setDayModalError] = useState<string | null>(null);

  const [customFieldOpen, setCustomFieldOpen] = useState(false);
  const [customFieldForm, setCustomFieldForm] = useState({
    label: '',
    field_type: 'text' as RegistrationFieldConfig['field_type'],
    placeholder: '',
    optionsText: '',
    is_required: false,
  });

  // QR Entry Preview
  const [qrEntryData, setQrEntryData] = useState<{
    qr_code_data_url: string;
    entry_url: string;
    registration_mode: RegistrationMode;
    channel_token: string;
  } | null>(null);
  const [qrGenerating, setQrGenerating] = useState(false);
  const [qrCopied, setQrCopied] = useState(false);

  // Diagnostics State
  const [diagnostics, setDiagnostics] = useState<any[]>([]);
  const [diagnosticsLoading, setDiagnosticsLoading] = useState(false);
  const [overallHealth, setOverallHealth] = useState<string>('Healthy');

  const hydrateFromConfig = useCallback((res: ExpoConfigData) => {
    setSavedConfig(res);
    setEventName(res.event_name || '');
    setEventTimezone(res.timezone || 'Asia/Kolkata');
    setStartDate(res.start_date || '');
    setEndDate(res.end_date || '');
    setCurrentDay(res.current_day_number || 1);
    setRegistrationMode(res.registration_mode || 'walk_in');
    setRequireOtp(res.require_otp_verification !== false);
    setQrEntryEnabled(res.qr_entry_enabled !== false);
    setRegisteredInstructions(res.registered_instructions || '');
    setWalkInInstructions(res.walk_in_instructions || '');
    setBrandName(res.brand_name || 'CAL SmartAssist');
    setSupportEmail(res.support_email || '');
    setInactivitySeconds(res.kiosk_inactivity_seconds || 60);
    setIdleCountdownSeconds(res.idle_countdown_seconds || 15);
    setActiveModel(res.active_gemini_model || 'gemini-3.5-flash-lite');
    setQrUploadEnabled(res.qr_upload_enabled !== false);
    setMultimodalVisionEnabled(res.multimodal_vision_enabled !== false);
    setAutoCleanup(res.auto_cleanup_visitor !== false);
    setDays(res.days || []);
    setFields(res.registration_fields || []);
    setFieldsDirty(false);
  }, []);

  const loadAnalyticsAndRegistrations = useCallback(
    async (scope = analyticsDayScope) => {
      try {
        const [analyticsRes, regRes] = await Promise.all([
          api.getAdminRegistrationAnalytics(scope),
          api.getAdminRegistrations({
            dayNumber: scope,
            status: regStatusFilter !== 'all' ? regStatusFilter : undefined,
            search: regSearch || undefined,
          }),
        ]);
        setAnalytics(analyticsRes);
        setRegistrations(regRes.results || []);
      } catch (err) {
        console.error('Failed to load registration analytics:', err);
      }
    },
    [analyticsDayScope, regStatusFilter, regSearch]
  );

  const loadConfig = useCallback(async () => {
    try {
      setLoading(true);
      setErrorBanner(null);
      const res = await api.getExpoConfig();
      if (res) {
        hydrateFromConfig(res);
      }
    } catch (err: any) {
      setErrorBanner(err?.message || 'Failed to load Expo Configuration.');
    } finally {
      setLoading(false);
    }
  }, [hydrateFromConfig]);

  const runDiagnostics = useCallback(async () => {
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
  }, []);

  const loadRetentionAndStaff = useCallback(async () => {
    try {
      const [retRes, uploadsRes, staffRes] = await Promise.all([
        api.getAdminUploadRetention().catch(() => null),
        api.getAdminUploads(uploadFilter).catch(() => null),
        api.getStaffAccounts().catch(() => null),
      ]);
      if (retRes) {
        setRetentionHours(retRes.retention_hours || 120);
        setRetentionNoticeText(retRes.notice_text || '');
      }
      if (uploadsRes?.results) {
        setUploadedDocs(uploadsRes.results);
      }
      const staffList = Array.isArray(staffRes) ? staffRes : (staffRes as any)?.results;
      if (Array.isArray(staffList)) {
        setStaffAccounts(staffList);
      }
    } catch {}
  }, [uploadFilter]);

  useEffect(() => {
    loadConfig();
    runDiagnostics();
  }, [loadConfig, runDiagnostics]);

  useEffect(() => {
    loadRetentionAndStaff();
  }, [loadRetentionAndStaff]);

  useEffect(() => {
    loadAnalyticsAndRegistrations();
  }, [loadAnalyticsAndRegistrations]);

  const hasUnsavedChanges = useMemo(() => {
    if (!savedConfig) return false;
    return (
      fieldsDirty ||
      eventName !== (savedConfig.event_name || '') ||
      eventTimezone !== (savedConfig.timezone || 'Asia/Kolkata') ||
      startDate !== (savedConfig.start_date || '') ||
      endDate !== (savedConfig.end_date || '') ||
      currentDay !== (savedConfig.current_day_number || 1) ||
      registrationMode !== (savedConfig.registration_mode || 'walk_in') ||
      requireOtp !== (savedConfig.require_otp_verification !== false) ||
      qrEntryEnabled !== (savedConfig.qr_entry_enabled !== false) ||
      registeredInstructions !== (savedConfig.registered_instructions || '') ||
      walkInInstructions !== (savedConfig.walk_in_instructions || '') ||
      brandName !== (savedConfig.brand_name || 'CAL SmartAssist') ||
      supportEmail !== (savedConfig.support_email || '') ||
      inactivitySeconds !== (savedConfig.kiosk_inactivity_seconds || 60) ||
      idleCountdownSeconds !== (savedConfig.idle_countdown_seconds || 15) ||
      activeModel !== (savedConfig.active_gemini_model || 'gemini-3.5-flash-lite') ||
      qrUploadEnabled !== (savedConfig.qr_upload_enabled !== false) ||
      multimodalVisionEnabled !== (savedConfig.multimodal_vision_enabled !== false) ||
      autoCleanup !== (savedConfig.auto_cleanup_visitor !== false)
    );
  }, [
    savedConfig,
    fieldsDirty,
    eventName,
    eventTimezone,
    startDate,
    endDate,
    currentDay,
    registrationMode,
    requireOtp,
    qrEntryEnabled,
    registeredInstructions,
    walkInInstructions,
    brandName,
    supportEmail,
    inactivitySeconds,
    idleCountdownSeconds,
    activeModel,
    qrUploadEnabled,
    multimodalVisionEnabled,
    autoCleanup,
  ]);

  const activeSavedMode: RegistrationMode = savedConfig?.registration_mode || 'walk_in';

  const handleSaveAll = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setErrorBanner(null);

    if (!eventName.trim()) {
      setErrorBanner('Exhibition Event Name is required.');
      return;
    }
    if (registrationMode === 'registered') {
      const enabledFieldsCount = fields.filter((f) => f.is_enabled).length;
      if (enabledFieldsCount === 0) {
        setErrorBanner('At least one visitor registration field must be enabled in Registered mode.');
        return;
      }
    }

    try {
      setSaving(true);
      if (fieldsDirty) {
        await api.updateAdminRegistrationFields(
          fields.map((f, idx) => ({ ...f, display_order: idx + 1 }))
        );
      }
      await api.updateExpoConfig({
        event_name: eventName.trim(),
        timezone: eventTimezone.trim(),
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        current_day_number: currentDay,
        registration_mode: registrationMode,
        require_otp_verification: requireOtp,
        qr_entry_enabled: qrEntryEnabled,
        registered_instructions: registeredInstructions,
        walk_in_instructions: walkInInstructions,
        brand_name: brandName.trim() || undefined,
        support_email: supportEmail.trim() || undefined,
        kiosk_inactivity_seconds: inactivitySeconds,
        idle_countdown_seconds: idleCountdownSeconds,
        active_gemini_model: activeModel,
        qr_upload_enabled: qrUploadEnabled,
        multimodal_vision_enabled: multimodalVisionEnabled,
        auto_cleanup_visitor: autoCleanup,
      });

      await loadConfig();
      await loadAnalyticsAndRegistrations();
      setSaveMessage('Configuration saved and applied to new visitor sessions.');
      setTimeout(() => setSaveMessage(null), 3500);
    } catch (err: any) {
      setErrorBanner(err?.message || 'Failed to save configuration.');
    } finally {
      setSaving(false);
    }
  };

  const handleDiscardChanges = () => {
    if (savedConfig) {
      hydrateFromConfig(savedConfig);
      setErrorBanner(null);
    }
  };

  // --- Event Day CRUD ---
  const openCreateDayModal = () => {
    const nextNum = days.length > 0 ? Math.max(...days.map((d) => d.day_number)) + 1 : 1;
    setEditingDay(null);
    setDayForm({
      day_number: nextNum,
      date: '',
      theme: '',
      is_current: false,
    });
    setDayModalError(null);
    setDayModalOpen(true);
  };

  const openEditDayModal = (d: ExpoEventDayConfig) => {
    setEditingDay(d);
    setDayForm({
      day_number: d.day_number,
      date: d.date || '',
      theme: d.theme || '',
      is_current: d.is_current,
    });
    setDayModalError(null);
    setDayModalOpen(true);
  };

  const handleSubmitDay = async (e: React.FormEvent) => {
    e.preventDefault();
    setDayModalError(null);
    try {
      if (editingDay?.id) {
        await api.updateAdminExpoDay(editingDay.id, dayForm);
      } else {
        await api.createAdminExpoDay(dayForm);
      }
      setDayModalOpen(false);
      await loadConfig();
      await loadAnalyticsAndRegistrations();
    } catch (err: any) {
      setDayModalError(err?.message || 'Failed to save event day.');
    }
  };

  const handleDeleteDay = async (d: ExpoEventDayConfig) => {
    if (!d.id) return;
    try {
      setErrorBanner(null);
      await api.deleteAdminExpoDay(d.id);
      await loadConfig();
      await loadAnalyticsAndRegistrations();
    } catch (err: any) {
      setErrorBanner(err?.message || 'Unable to delete event day.');
    }
  };

  // --- Fields Editing ---
  const updateFieldItem = (idx: number, patch: Partial<RegistrationFieldConfig>) => {
    setFields((prev) =>
      prev.map((item, i) => {
        if (i !== idx) return item;
        const next = { ...item, ...patch };
        if (!next.is_enabled) next.is_required = false;
        return next;
      })
    );
    setFieldsDirty(true);
  };

  const moveField = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= fields.length) return;
    const copy = [...fields];
    const [moved] = copy.splice(idx, 1);
    copy.splice(target, 0, moved);
    setFields(copy.map((f, i) => ({ ...f, display_order: i + 1 })));
    setFieldsDirty(true);
  };

  const handleAddCustomField = (e: React.FormEvent) => {
    e.preventDefault();
    if (!customFieldForm.label.trim()) return;
    const slug = customFieldForm.label
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_|_$/g, '');
    const key = slug || `custom_${Date.now()}`;
    if (fields.some((f) => f.field_key === key)) {
      setErrorBanner(`A field with key '${key}' already exists.`);
      return;
    }
    const options =
      customFieldForm.field_type === 'select'
        ? customFieldForm.optionsText
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean)
        : [];
    setFields((prev) => [
      ...prev,
      {
        field_key: key,
        label: customFieldForm.label.trim(),
        field_type: customFieldForm.field_type,
        placeholder: customFieldForm.placeholder.trim(),
        options,
        is_enabled: true,
        is_required: customFieldForm.is_required,
        is_system: false,
        display_order: prev.length + 1,
      },
    ]);
    setFieldsDirty(true);
    setCustomFieldOpen(false);
    setCustomFieldForm({
      label: '',
      field_type: 'text',
      placeholder: '',
      optionsText: '',
      is_required: false,
    });
  };

  const removeCustomField = (fieldKey: string) => {
    setFields((prev) => prev.filter((f) => f.field_key !== fieldKey));
    setFieldsDirty(true);
  };

  const handleCancelRegistration = async (regId: string) => {
    try {
      await api.cancelAdminRegistration(regId, 'Cancelled by administrator');
      await loadConfig();
      await loadAnalyticsAndRegistrations();
    } catch (err: any) {
      setErrorBanner(err?.message || 'Failed to cancel registration.');
    }
  };

  const handleGenerateQrEntry = async () => {
    try {
      setQrGenerating(true);
      const res = await api.createQrEntry();
      setQrEntryData({
        qr_code_data_url: res.qr_code_data_url,
        entry_url: res.entry_url,
        registration_mode: res.registration_mode,
        channel_token: res.channel_token,
      });
    } catch (err: any) {
      setErrorBanner(err?.message || 'Failed to generate Expo Entry QR code.');
    } finally {
      setQrGenerating(false);
    }
  };

  if (loading && !savedConfig) {
    return (
      <AdminSectionCard className="p-8 text-center text-xs text-[#5E6763]">
        <RefreshCw className="w-5 h-5 animate-spin text-[#126D65] mx-auto mb-2" />
        Loading dynamic Expo Configuration...
      </AdminSectionCard>
    );
  }

  return (
    <div className="space-y-6 pb-8">
      {/* Top Action Bar: Active Mode + Unsaved Indicator + Save Configuration */}
      <AdminSectionCard className="p-4 sm:p-5 sticky top-2 z-20 border-[#CBE0D6]">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <Settings className="w-5 h-5 text-[#126D65]" />
              <h2 className="text-base font-bold text-[#191D1B]">
                Expo Configuration &amp; Visitor Access Control
              </h2>
              <AdminStatusBadge tone={activeSavedMode === 'registered' ? 'brand' : 'success'}>
                Active Saved Mode:{' '}
                {activeSavedMode === 'registered'
                  ? 'Registered Access (Email OTP)'
                  : 'Open / Walk-in Access'}
              </AdminStatusBadge>
              {hasUnsavedChanges ? (
                <AdminStatusBadge tone="warning">Unsaved Changes</AdminStatusBadge>
              ) : (
                <AdminStatusBadge tone="neutral">All Changes Saved</AdminStatusBadge>
              )}
            </div>
            <p className="text-xs text-[#68716D]">
              Changes apply to new visitor sessions without interrupting active or already-registered visitors. Historical records are always preserved.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {hasUnsavedChanges && (
              <button
                type="button"
                onClick={handleDiscardChanges}
                className="px-3.5 py-2 rounded-xl border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-xs font-semibold text-[#5E6763] cursor-pointer"
              >
                Discard Draft
              </button>
            )}
            <button
              type="button"
              onClick={() => handleSaveAll()}
              disabled={saving}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#126D65] hover:bg-[#104E49] disabled:opacity-60 text-white text-xs font-bold shadow-xs transition-colors cursor-pointer"
            >
              {saving ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span>Saving Configuration...</span>
                </>
              ) : (
                <>
                  <Save className="w-4 h-4" />
                  <span>Save Configuration</span>
                </>
              )}
            </button>
          </div>
        </div>

        {errorBanner && (
          <div className="mt-3 p-3 rounded-xl bg-[#FDF0F0] border border-[#F3C8C8] text-xs text-[#9B2C2C] flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorBanner}</span>
            </div>
            <button type="button" onClick={() => setErrorBanner(null)} className="underline font-semibold cursor-pointer">
              Dismiss
            </button>
          </div>
        )}

        {saveMessage && (
          <div className="mt-3 p-3 rounded-xl bg-[#E8F5EE] border border-[#BCE0CB] text-xs text-[#0B5A42] flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span className="font-semibold">{saveMessage}</span>
          </div>
        )}
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* SECTION 1: VISITOR ACCESS & REGISTRATION (MODE SELECTOR)            */}
      {/* =================================================================== */}
      <AdminSectionCard className="p-5 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-[#DDE2DE]">
          <div>
            <h3 className="text-sm font-bold text-[#191D1B] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[#126D65]" />
              <span>1. Visitor Registration &amp; Access Mode</span>
            </h3>
            <p className="text-xs text-[#68716D] mt-0.5">
              Select how visitors enter the CAL SmartAssist consultation experience. Settings for both modes are preserved when switching.
            </p>
          </div>
          {registrationMode !== activeSavedMode && (
            <AdminStatusBadge tone="warning">
              Pending switch to {registrationMode === 'registered' ? 'Registered' : 'Walk-in'} (click Save)
            </AdminStatusBadge>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Mode 1: Registered (Email OTP) */}
          <button
            type="button"
            onClick={() => setRegistrationMode('registered')}
            className={`text-left p-4 rounded-xl border-2 transition-all cursor-pointer ${
              registrationMode === 'registered'
                ? 'border-[#126D65] bg-[#EDF5F1] shadow-xs'
                : 'border-[#DDE2DE] bg-[#F9FAF8] hover:bg-white'
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-[#126D65]" />
                <span className="text-sm font-bold text-[#191D1B]">
                  Registered Access (Email OTP)
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                {activeSavedMode === 'registered' && (
                  <AdminStatusBadge tone="success">Active</AdminStatusBadge>
                )}
                {registrationMode === 'registered' && activeSavedMode !== 'registered' && (
                  <AdminStatusBadge tone="warning">Selected (Unsaved)</AdminStatusBadge>
                )}
              </div>
            </div>
            <p className="text-xs text-[#5E6763] mt-2 leading-relaxed">
              Visitors verify their email with a one-time code and complete the configured registration fields before starting an AI consultation. Returning visitors are automatically recognized with conversation continuity.
            </p>
          </button>

          {/* Mode 2: Open / Walk-in */}
          <button
            type="button"
            onClick={() => setRegistrationMode('walk_in')}
            className={`text-left p-4 rounded-xl border-2 transition-all cursor-pointer ${
              registrationMode === 'walk_in'
                ? 'border-[#126D65] bg-[#EDF5F1] shadow-xs'
                : 'border-[#DDE2DE] bg-[#F9FAF8] hover:bg-white'
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <UserCheck className="w-5 h-5 text-[#126D65]" />
                <span className="text-sm font-bold text-[#191D1B]">
                  Open / Walk-in Access
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                {activeSavedMode === 'walk_in' && (
                  <AdminStatusBadge tone="success">Active</AdminStatusBadge>
                )}
                {registrationMode === 'walk_in' && activeSavedMode !== 'walk_in' && (
                  <AdminStatusBadge tone="warning">Selected (Unsaved)</AdminStatusBadge>
                )}
              </div>
            </div>
            <p className="text-xs text-[#5E6763] mt-2 leading-relaxed">
              Visitors start AI consultations directly without mandatory registration or OTP gates. Preserves existing returning-user OTP recovery and progressive contact capture.
            </p>
          </button>
        </div>

        {/* Mode-specific Rules & Instructions */}
        <div className="p-4 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] space-y-4">
          {registrationMode === 'registered' ? (
            <>
              <div className="p-3 rounded-lg bg-[#E8F5EE] border border-[#BCE0CB] flex items-center gap-2.5 text-xs text-[#0B5A42]">
                <ShieldCheck className="w-4 h-4 shrink-0" />
                <span>
                  <strong>Mandatory Email OTP Authentication:</strong> Always enforced for both new and returning visitors in Registered mode (cannot be bypassed).
                </span>
              </div>
              <div>
                <label className="flex items-center gap-2.5 text-xs text-[#191D1B] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={qrEntryEnabled}
                    onChange={(e) => setQrEntryEnabled(e.target.checked)}
                    className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                  />
                  <span>Allow QR-based mobile visitor entry &amp; registration</span>
                </label>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                  Registered Access Visitor Prompt
                </label>
                <input
                  type="text"
                  value={registeredInstructions}
                  onChange={(e) => setRegisteredInstructions(e.target.value)}
                  className="w-full text-xs px-3 py-2 bg-white border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
                />
              </div>
            </>
          ) : (
            <div className="space-y-3">
              <label className="flex items-center gap-2.5 text-xs text-[#191D1B] cursor-pointer">
                <input
                  type="checkbox"
                  checked={qrEntryEnabled}
                  onChange={(e) => setQrEntryEnabled(e.target.checked)}
                  className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                />
                <span>Allow QR-based mobile walk-in entry synchronized with kiosk</span>
              </label>
              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                  Walk-in Visitor Notice
                </label>
                <input
                  type="text"
                  value={walkInInstructions}
                  onChange={(e) => setWalkInInstructions(e.target.value)}
                  className="w-full text-xs px-3 py-2 bg-white border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
                />
              </div>
            </div>
          )}
        </div>
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* SECTION 2: EVENT SCHEDULE & MULTI-DAY CONFIGURATION                 */}
      {/* =================================================================== */}
      <AdminSectionCard className="p-5 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <h3 className="text-sm font-bold text-[#191D1B] flex items-center gap-2">
              <Calendar className="w-4 h-4 text-[#126D65]" />
              <span>2. Event Schedule &amp; Multi-Day Configuration</span>
            </h3>
            <p className="text-xs text-[#68716D] mt-0.5">
              Configure event metadata, timezone, active expo day, and dynamic event days (supports any number of days).
            </p>
          </div>
          <button
            type="button"
            onClick={openCreateDayModal}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#E8F4ED] hover:bg-[#D8EDE1] text-[#0B5A42] border border-[#BCE0CB] text-xs font-bold cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Event Day</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="lg:col-span-2">
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Exhibition Event Name
            </label>
            <input
              type="text"
              value={eventName}
              onChange={(e) => setEventName(e.target.value)}
              className="w-full text-xs px-3.5 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-semibold text-[#191D1B]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Start Date
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full text-xs px-3 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              End Date
            </label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full text-xs px-3 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-medium"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1 flex items-center gap-1.5">
              <Globe className="w-3.5 h-3.5 text-[#126D65]" />
              <span>Event Timezone (IANA)</span>
            </label>
            <div className="flex gap-2">
              <select
                value={COMMON_TIMEZONES.includes(eventTimezone) ? eventTimezone : 'custom'}
                onChange={(e) => {
                  if (e.target.value !== 'custom') setEventTimezone(e.target.value);
                }}
                className="w-1/2 text-xs px-3 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-semibold"
              >
                {COMMON_TIMEZONES.map((tz) => (
                  <option key={tz} value={tz}>{tz}</option>
                ))}
                <option value="custom">Custom IANA Timezone</option>
              </select>
              <input
                type="text"
                value={eventTimezone}
                onChange={(e) => setEventTimezone(e.target.value)}
                placeholder="e.g. Asia/Kolkata"
                className="w-1/2 text-xs px-3 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl focus:outline-none focus:border-[#126D65] font-mono"
              />
            </div>
          </div>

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

        {/* Dynamic Event Days Grid */}
        <div>
          <label className="block text-xs font-semibold text-[#191D1B] mb-2">
            Configured Event Days ({days.length}) — Click a day to set as Active Day
          </label>
          {days.length === 0 ? (
            <div className="p-6 text-center rounded-xl border border-dashed border-[#DDE2DE] text-xs text-[#68716D]">
              No event days configured yet. Click &ldquo;Add Event Day&rdquo; to create your first event date.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3">
              {days.map((d) => {
                const isSelected = currentDay === d.day_number;
                return (
                  <div
                    key={d.id || d.day_number}
                    onClick={() => setCurrentDay(d.day_number)}
                    className={`p-3.5 rounded-xl border transition-all cursor-pointer flex flex-col justify-between gap-2 ${
                      isSelected
                        ? 'bg-[#104E49] text-white border-[#104E49] shadow-xs'
                        : 'bg-[#F9FAF8] border-[#DDE2DE] text-[#191D1B] hover:bg-white'
                    }`}
                  >
                    <div>
                      <div className="flex items-center justify-between gap-1 mb-1">
                        <span className="font-bold text-xs">Day {d.day_number}</span>
                        <span className={`text-[10px] font-mono ${isSelected ? 'text-white/80' : 'text-[#68716D]'}`}>
                          {d.date || 'No date'}
                        </span>
                      </div>
                      <p className={`text-[11px] line-clamp-2 leading-snug ${isSelected ? 'text-white/90' : 'text-[#5E6763]'}`}>
                        {d.theme || 'No theme specified'}
                      </p>
                    </div>

                    <div className="flex items-center justify-between pt-2 border-t border-black/10">
                      <span className={`text-[10px] font-semibold ${isSelected ? 'text-[#A7F3D0]' : 'text-[#126D65]'}`}>
                        {d.registered_count ?? 0} registered
                      </span>
                      <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                        <button
                          type="button"
                          onClick={() => openEditDayModal(d)}
                          title="Edit Day"
                          className={`p-1 rounded ${isSelected ? 'hover:bg-white/15 text-white' : 'hover:bg-[#E8ECE9] text-[#5E6763]'} cursor-pointer`}
                        >
                          <Edit3 className="w-3.5 h-3.5" />
                        </button>
                        {days.length > 1 && (
                          <button
                            type="button"
                            onClick={() => handleDeleteDay(d)}
                            title="Delete Day"
                            className={`p-1 rounded ${isSelected ? 'hover:bg-white/15 text-rose-200' : 'hover:bg-rose-50 text-rose-600'} cursor-pointer`}
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* SECTION 3: VISITOR INFORMATION FIELD CONFIGURATION                  */}
      {/* =================================================================== */}
      <AdminSectionCard className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <h3 className="text-sm font-bold text-[#191D1B] flex items-center gap-2">
              <ListChecks className="w-4 h-4 text-[#126D65]" />
              <span>3. Visitor Information Field Configuration</span>
            </h3>
            <p className="text-xs text-[#68716D] mt-0.5">
              Control which registration fields are collected in Registered Access mode and whether each field is mandatory or optional.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {fieldsDirty && <AdminStatusBadge tone="warning">Fields Modified (Save Configuration)</AdminStatusBadge>}
            <button
              type="button"
              onClick={() => setCustomFieldOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#E8F4ED] hover:bg-[#D8EDE1] text-[#0B5A42] border border-[#BCE0CB] text-xs font-bold cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Custom Field</span>
            </button>
          </div>
        </div>

        <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase tracking-wider text-[10px] border-b border-[#DDE2DE]">
              <tr>
                <th className="p-3">Order</th>
                <th className="p-3">Field Label</th>
                <th className="p-3">Key / Type</th>
                <th className="p-3 text-center">Enabled</th>
                <th className="p-3 text-center">Requirement</th>
                <th className="p-3">Options / Placeholder</th>
                <th className="p-3 text-right">Remove</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DE]">
              {fields.map((f, idx) => (
                <tr key={f.field_key} className={!f.is_enabled ? 'bg-[#F9FAF8] opacity-70' : 'bg-white'}>
                  <td className="p-3">
                    <div className="inline-flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => moveField(idx, -1)}
                        disabled={idx === 0}
                        className="p-1 rounded hover:bg-[#F0F2EF] disabled:opacity-30 cursor-pointer"
                      >
                        <ArrowUp className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => moveField(idx, 1)}
                        disabled={idx === fields.length - 1}
                        className="p-1 rounded hover:bg-[#F0F2EF] disabled:opacity-30 cursor-pointer"
                      >
                        <ArrowDown className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </td>
                  <td className="p-3">
                    <input
                      type="text"
                      value={f.label}
                      onChange={(e) => updateFieldItem(idx, { label: e.target.value })}
                      className="w-full min-w-[140px] px-2.5 py-1.5 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg font-semibold text-[#191D1B]"
                    />
                  </td>
                  <td className="p-3">
                    <div className="font-mono text-[11px] text-[#191D1B]">{f.field_key}</div>
                    <div className="text-[10px] text-[#68716D] uppercase">{f.field_type}</div>
                  </td>
                  <td className="p-3 text-center">
                    <input
                      type="checkbox"
                      checked={f.is_enabled}
                      onChange={(e) => updateFieldItem(idx, { is_enabled: e.target.checked })}
                      className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0 cursor-pointer"
                    />
                  </td>
                  <td className="p-3 text-center">
                    <button
                      type="button"
                      disabled={!f.is_enabled}
                      onClick={() => updateFieldItem(idx, { is_required: !f.is_required })}
                      className={`px-2.5 py-1 rounded-md text-[11px] font-bold border transition-colors cursor-pointer disabled:opacity-40 ${
                        f.is_required
                          ? 'bg-[#E8F4ED] text-[#0B5A42] border-[#BCE0CB]'
                          : 'bg-[#F2F4F2] text-[#5E6763] border-[#DDE2DE]'
                      }`}
                    >
                      {f.is_required ? 'Mandatory' : 'Optional'}
                    </button>
                  </td>
                  <td className="p-3">
                    {f.field_type === 'select' ? (
                      <input
                        type="text"
                        value={(f.options || []).join(', ')}
                        onChange={(e) =>
                          updateFieldItem(idx, {
                            options: e.target.value
                              .split(',')
                              .map((s) => s.trim())
                              .filter(Boolean),
                          })
                        }
                        placeholder="Comma-separated options"
                        className="w-full min-w-[180px] px-2.5 py-1.5 text-[11px] bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                      />
                    ) : (
                      <input
                        type="text"
                        value={f.placeholder}
                        onChange={(e) => updateFieldItem(idx, { placeholder: e.target.value })}
                        placeholder="Input placeholder"
                        className="w-full min-w-[160px] px-2.5 py-1.5 text-[11px] bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                      />
                    )}
                  </td>
                  <td className="p-3 text-right">
                    {!f.is_system ? (
                      <button
                        type="button"
                        onClick={() => removeCustomField(f.field_key)}
                        className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 cursor-pointer"
                        title="Remove custom field"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    ) : (
                      <span className="text-[10px] text-[#8E9893]">Core</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* SECTION 6: EXPO QR ENTRY & REGISTRATION ANALYTICS                   */}
      {/* =================================================================== */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* QR Entry Card */}
        <AdminSectionCard className="xl:col-span-4 p-5 space-y-4">
          <div className="pb-3 border-b border-[#DDE2DE]">
            <h3 className="text-sm font-bold text-[#191D1B] flex items-center gap-2">
              <QrCode className="w-4 h-4 text-[#126D65]" />
              <span>4. Mobile QR Entry Code</span>
            </h3>
            <p className="text-xs text-[#68716D] mt-0.5">
              Visitors scanning this QR enter via the active mode ({activeSavedMode === 'registered' ? 'Registered Access (Email OTP)' : 'Direct Walk-in'}).
            </p>
          </div>

          {!qrEntryEnabled ? (
            <div className="p-4 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] text-xs text-[#68716D]">
              QR-based mobile entry is currently disabled in your configuration.
            </div>
          ) : qrEntryData ? (
            <div className="space-y-3 text-center">
              <div className="inline-block p-3 bg-white border border-[#DDE2DE] rounded-xl shadow-xs">
                <img
                  src={qrEntryData.qr_code_data_url}
                  alt="Expo Entry QR Code"
                  className="w-44 h-44 object-contain mx-auto"
                />
              </div>
              <div className="text-[11px] font-mono text-[#5E6763] break-all bg-[#F7F7F4] p-2 rounded-lg border border-[#DDE2DE]">
                {qrEntryData.entry_url}
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard.writeText(qrEntryData.entry_url);
                    setQrCopied(true);
                    setTimeout(() => setQrCopied(false), 2000);
                  }}
                  className="flex-1 py-2 px-3 rounded-lg border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  {qrCopied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5 text-[#126D65]" />}
                  <span>{qrCopied ? 'Copied' : 'Copy Link'}</span>
                </button>
                <button
                  type="button"
                  onClick={handleGenerateQrEntry}
                  className="py-2 px-3 rounded-lg bg-[#126D65] text-white text-xs font-semibold cursor-pointer"
                >
                  Regenerate
                </button>
              </div>
            </div>
          ) : (
            <div className="py-6 text-center space-y-3">
              <p className="text-xs text-[#5E6763]">
                Generate a live QR code for booth standees or visitor mobile check-in.
              </p>
              <button
                type="button"
                onClick={handleGenerateQrEntry}
                disabled={qrGenerating}
                className="px-4 py-2 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer"
              >
                <QrCode className="w-4 h-4" />
                <span>{qrGenerating ? 'Generating...' : 'Generate Expo Entry QR'}</span>
              </button>
            </div>
          )}
        </AdminSectionCard>

        {/* Real-Time Registration Analytics */}
        <AdminSectionCard className="xl:col-span-8 p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-[#DDE2DE]">
            <div>
              <h3 className="text-sm font-bold text-[#191D1B] flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-[#126D65]" />
                <span>5. Live Registration Analytics</span>
              </h3>
              <p className="text-xs text-[#68716D] mt-0.5">
                Real-time telemetry computed from actual database registrations and sessions.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <select
                value={analyticsDayScope}
                onChange={(e) => setAnalyticsDayScope(e.target.value)}
                className="text-xs px-3 py-1.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg font-semibold"
              >
                <option value="all">All Event Days</option>
                {days.map((d) => (
                  <option key={d.day_number} value={String(d.day_number)}>
                    Day {d.day_number} {d.date ? `(${d.date})` : ''}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => loadAnalyticsAndRegistrations(analyticsDayScope)}
                className="p-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] cursor-pointer"
                title="Refresh analytics"
              >
                <RefreshCw className="w-3.5 h-3.5 text-[#126D65]" />
              </button>
            </div>
          </div>

          {!analytics ? (
            <div className="py-8 text-center text-xs text-[#68716D]">Loading analytics...</div>
          ) : analytics.registration_mode === 'walk_in' ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3.5 rounded-xl bg-[#EDF5F1] border border-[#C6E5D3]">
                  <div className="text-[11px] font-medium text-[#0B5A42]">Active Access Mode</div>
                  <div className="text-sm font-extrabold text-[#191D1B] mt-1">Open / Walk-in</div>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
                  <div className="text-[11px] font-medium text-[#5E6763]">Walk-in Visitors</div>
                  <div className="text-xl font-extrabold text-[#191D1B] mt-1 tabular-nums">
                    {analytics.walk_in_visitor_count}
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
                  <div className="text-[11px] font-medium text-[#5E6763]">Walk-in Sessions</div>
                  <div className="text-xl font-extrabold text-[#191D1B] mt-1 tabular-nums">
                    {analytics.walk_in_session_count}
                  </div>
                </div>
                <div className="p-3.5 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
                  <div className="text-[11px] font-medium text-[#5E6763]">Saved Historical Regs</div>
                  <div className="text-xl font-extrabold text-[#191D1B] mt-1 tabular-nums">
                    {analytics.total_active_registrations}
                  </div>
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-[#F9FAF8] border border-[#DDE2DE] text-xs text-[#5E6763]">
                Open / Walk-in mode is active. Switch to Registered Access (Email OTP) above to enforce verified visitor registration before consultation.
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 rounded-xl bg-[#EDF5F1] border border-[#C6E5D3]">
                  <div className="text-[10px] font-semibold text-[#0B5A42]">Registered Visitors</div>
                  <div className="text-xl font-extrabold text-[#191D1B] mt-1 tabular-nums">
                    {analytics.total_registered_visitors}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
                  <div className="text-[10px] font-semibold text-[#5E6763]">Active Registrations</div>
                  <div className="text-xl font-extrabold text-[#191D1B] mt-1 tabular-nums">
                    {analytics.total_active_registrations}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
                  <div className="text-[10px] font-semibold text-[#5E6763]">Cancelled</div>
                  <div className="text-xl font-extrabold text-[#94560E] mt-1 tabular-nums">
                    {analytics.cancelled_registrations}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
                  <div className="text-[10px] font-semibold text-[#5E6763]">Consultation Conv.</div>
                  <div className="text-xl font-extrabold text-[#191D1B] mt-1 tabular-nums">
                    {analytics.registration_conversion_pct}%
                  </div>
                </div>
              </div>

              {/* Per-day summary */}
              {analytics.per_day.length > 0 && (
                <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase text-[10px] border-b border-[#DDE2DE]">
                      <tr>
                        <th className="p-2.5">Event Day</th>
                        <th className="p-2.5 text-center">Registered</th>
                        <th className="p-2.5 text-center">Cancelled</th>
                        <th className="p-2.5 text-center">Walk-ins</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#DDE2DE]">
                      {analytics.per_day.map((pd) => (
                        <tr key={pd.day_number}>
                          <td className="p-2.5 font-semibold text-[#191D1B]">
                            Day {pd.day_number} {pd.date ? `(${pd.date})` : ''}
                          </td>
                          <td className="p-2.5 text-center font-bold text-[#126D65] tabular-nums">{pd.registered_count}</td>
                          <td className="p-2.5 text-center tabular-nums text-[#68716D]">{pd.cancelled}</td>
                          <td className="p-2.5 text-center tabular-nums text-[#68716D]">{pd.walk_in_visitors}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </AdminSectionCard>
      </div>

      {/* =================================================================== */}
      {/* REGISTERED VISITORS DIRECTORY (WITH CANCELLATION)                   */}
      {/* =================================================================== */}
      <AdminSectionCard className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <h3 className="text-sm font-bold text-[#191D1B] flex items-center gap-2">
              <Users className="w-4 h-4 text-[#126D65]" />
              <span>Registered Visitors ({registrations.length})</span>
            </h3>
            <p className="text-xs text-[#68716D] mt-0.5">
              Verified visitor registrations captured in Registered Access mode. Cancelling preserves the historical record.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-[#8E9893] absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={regSearch}
                onChange={(e) => setRegSearch(e.target.value)}
                placeholder="Search visitor/company..."
                className="pl-8 pr-3 py-1.5 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
              />
            </div>
            <select
              value={regStatusFilter}
              onChange={(e) => setRegStatusFilter(e.target.value)}
              className="text-xs px-2.5 py-1.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg font-medium"
            >
              <option value="all">All Statuses</option>
              <option value="confirmed">Confirmed</option>
              <option value="checked_in">Checked In</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
        </div>

        {registrations.length === 0 ? (
          <div className="py-8 text-center text-xs text-[#68716D] bg-[#F9FAF8] rounded-xl border border-[#DDE2DE]">
            No visitor registrations recorded for the current filter.
          </div>
        ) : (
          <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase text-[10px] border-b border-[#DDE2DE]">
                <tr>
                  <th className="p-3">Visitor</th>
                  <th className="p-3">Contact</th>
                  <th className="p-3">Event Day</th>
                  <th className="p-3">Channel</th>
                  <th className="p-3">Status</th>
                  <th className="p-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DE]">
                {registrations.map((r) => (
                  <tr key={r.id}>
                    <td className="p-3">
                      <div className="font-bold text-[#191D1B]">{r.visitor_name}</div>
                      <div className="text-[11px] text-[#68716D]">
                        {r.company_name || '—'} {r.designation ? `• ${r.designation}` : ''}
                      </div>
                    </td>
                    <td className="p-3 text-[11px]">
                      <div>{r.email || '—'}</div>
                      <div className="text-[#68716D]">{r.mobile || '—'}</div>
                    </td>
                    <td className="p-3">
                      <div className="font-semibold text-[#191D1B]">
                        Day {r.day_number || '—'}
                      </div>
                    </td>
                    <td className="p-3 uppercase text-[10px] font-semibold text-[#5E6763]">
                      {r.entry_channel.replace('_', ' ')}
                    </td>
                    <td className="p-3">
                      <AdminStatusBadge
                        tone={
                          r.status === 'cancelled'
                            ? 'danger'
                            : r.status === 'checked_in'
                            ? 'brand'
                            : 'success'
                        }
                      >
                        {r.status}
                      </AdminStatusBadge>
                    </td>
                    <td className="p-3 text-right">
                      {r.status !== 'cancelled' ? (
                        <button
                          type="button"
                          onClick={() => handleCancelRegistration(r.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#F3C8C8] bg-[#FDF0F0] hover:bg-rose-100 text-[#B43C3C] text-[11px] font-semibold cursor-pointer"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          <span>Cancel</span>
                        </button>
                      ) : (
                        <span className="text-[11px] text-[#8E9893]">Released</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* KIOSK SAFEGUARDS & LIVE SYSTEM DIAGNOSTICS                          */}
      {/* =================================================================== */}
      <AdminSectionCard className="p-5 space-y-4">
        <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wider flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4 text-[#126D65]" />
          <span>Kiosk Privacy &amp; Operational Safeguards</span>
        </h4>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Display Brand Name
            </label>
            <input
              type="text"
              value={brandName}
              onChange={(e) => setBrandName(e.target.value)}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Support / Contact Email
            </label>
            <input
              type="email"
              value={supportEmail}
              onChange={(e) => setSupportEmail(e.target.value)}
              placeholder="support@caldimengg.in"
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Inactivity Timeout Before Warning
            </label>
            <select
              value={inactivitySeconds}
              onChange={(e) => setInactivitySeconds(Number(e.target.value))}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
            >
              <option value={30}>30 Seconds (High Traffic Mode)</option>
              <option value={60}>60 Seconds (Recommended Exhibition Default)</option>
              <option value={90}>90 Seconds (Deep Consultation Mode)</option>
              <option value={120}>120 Seconds (Extended Mode)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Warning Countdown Duration (Seconds)
            </label>
            <input
              type="number"
              min={5}
              max={60}
              value={idleCountdownSeconds}
              onChange={(e) => setIdleCountdownSeconds(Math.max(5, Number(e.target.value)))}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
            />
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
              <span>Enable QR-based mobile phone document &amp; image upload</span>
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
      </AdminSectionCard>

      {/* Live System Diagnostics Panel */}
      <AdminSectionCard className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-3 border-b border-[#DDE2DE]">
          <div>
            <div className="flex items-center gap-2">
              <Activity className="w-5 h-5 text-[#126D65]" />
              <h3 className="text-sm font-bold text-[#191D1B]">Live System &amp; Gateway Diagnostics</h3>
            </div>
            <p className="text-xs text-[#68716D] mt-0.5">
              Live ping validation of database locks, storage volumes, AI inference keys, Zoho SMTP relay, and FIFO task queue
            </p>
          </div>

          <div className="flex items-center gap-3">
            <AdminStatusBadge tone={overallHealth === 'Healthy' ? 'success' : 'warning'}>
              System: {overallHealth}
            </AdminStatusBadge>

            <button
              type="button"
              onClick={runDiagnostics}
              disabled={diagnosticsLoading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-[#126D65] ${diagnosticsLoading ? 'animate-spin' : ''}`} />
              <span>Run Diagnostics</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
          {diagnostics.map((diag, idx) => (
            <div key={idx} className="border border-[#EAEFED] rounded-xl p-3.5 bg-[#F9FAF8] space-y-2">
              <div className="flex items-start justify-between">
                <span className="font-bold text-xs text-[#191D1B]">{diag.component}</span>
                <AdminStatusBadge tone={diag.is_healthy ? 'success' : 'danger'}>
                  {diag.status}
                </AdminStatusBadge>
              </div>
              <p className="text-[11px] text-[#68716D] leading-tight">{diag.details}</p>
              <div className="pt-1 border-t border-[#EAEFED] flex items-center justify-between text-[10px] text-[#8E9893] font-mono">
                <span>Latency Ping:</span>
                <span className="font-bold text-[#191D1B]">{diag.latency}</span>
              </div>
            </div>
          ))}
        </div>
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* TEMPORARY DOCUMENT RETENTION & VISITOR UPLOADS GOVERNANCE            */}
      {/* =================================================================== */}
      <AdminSectionCard className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-[#DDE2DE]">
          <div>
            <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wider flex items-center gap-1.5">
              <FileText className="w-4 h-4 text-[#126D65]" />
              <span>Temporary Upload Retention &amp; Document Lifecycle</span>
            </h4>
            <p className="text-[11px] text-[#68716D] mt-0.5">
              Changes apply to future uploads without retroactively extending existing expired items.
            </p>
          </div>
          <select
            value={uploadFilter}
            onChange={(e) => setUploadFilter(e.target.value)}
            className="text-xs px-2.5 py-1.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
          >
            <option value="all">All Uploads</option>
            <option value="active">Active Only</option>
            <option value="expired">Expired Only</option>
            <option value="deleted">Deleted Only</option>
          </select>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Retention Duration (Hours, e.g. 120 = 5 days)
            </label>
            <input
              type="number"
              min={1}
              max={720}
              value={retentionHours}
              onChange={(e) => setRetentionHours(Math.max(1, Number(e.target.value)))}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
            />
          </div>
          <div className="sm:col-span-2 flex gap-2">
            <input
              type="text"
              value={retentionNoticeText}
              onChange={(e) => setRetentionNoticeText(e.target.value)}
              placeholder="Visitor retention notice copy"
              className="flex-1 text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
            />
            <button
              type="button"
              disabled={retentionSaving}
              onClick={async () => {
                try {
                  setRetentionSaving(true);
                  await api.updateAdminUploadRetention({
                    retention_hours: retentionHours,
                    notice_text: retentionNoticeText,
                  });
                  await loadRetentionAndStaff();
                  setSaveMessage('Retention policy updated for subsequent uploads.');
                } catch (err: any) {
                  setErrorBanner(err?.message || 'Unable to update retention policy (Admin role required).');
                } finally {
                  setRetentionSaving(false);
                }
              }}
              className="px-3.5 py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              {retentionSaving ? 'Saving...' : 'Update Retention'}
            </button>
          </div>
        </div>

        <div className="overflow-x-auto border border-[#DDE2DE] rounded-xl">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F7F7F4] text-[#68716D] font-bold uppercase tracking-wider text-[10px] border-b border-[#DDE2DE]">
              <tr>
                <th className="p-2.5">File</th>
                <th className="p-2.5">Visitor</th>
                <th className="p-2.5">Expires At</th>
                <th className="p-2.5">Status</th>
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
                    {d.expires_at ? new Date(d.expires_at).toLocaleString() : '—'}
                  </td>
                  <td className="p-2.5">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      d.status === 'active' ? 'bg-[#E8F8F0] text-emerald-800' :
                      'bg-rose-50 text-rose-700'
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
                          await loadRetentionAndStaff();
                        }}
                        className="px-2 py-1 rounded text-[11px] font-semibold text-rose-700 hover:bg-rose-50 cursor-pointer"
                      >
                        Delete Now
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {uploadedDocs.length === 0 && (
                <tr>
                  <td colSpan={5} className="p-4 text-center text-[11px] text-[#8E9893]">
                    No uploaded visitor documents in this view.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* INDIVIDUAL STAFF ACCOUNTS & RBAC GOVERNANCE                          */}
      {/* =================================================================== */}
      <AdminSectionCard className="p-5 space-y-4">
        <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
          <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wider flex items-center gap-1.5">
            <Lock className="w-4 h-4 text-[#126D65]" />
            <span>Staff Accounts, RBAC &amp; Session Revocation</span>
          </h4>
          {staffStatusMsg && (
            <span className="text-[11px] text-[#126D65] font-semibold">{staffStatusMsg}</span>
          )}
        </div>

        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              setStaffStatusMsg(null);
              await api.createStaffAccount(newStaffForm);
              setNewStaffForm({ username: '', password: '', full_name: '', email: '', role: 'sales' });
              setStaffStatusMsg('Staff account created.');
              await loadRetentionAndStaff();
            } catch (err: any) {
              setStaffStatusMsg(err?.message || 'Admin permission required.');
            }
          }}
          className="grid grid-cols-1 sm:grid-cols-6 gap-2"
        >
          <input
            type="text"
            required
            placeholder="Username"
            value={newStaffForm.username}
            onChange={(e) => setNewStaffForm({ ...newStaffForm, username: e.target.value })}
            className="text-xs px-2.5 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
          />
          <input
            type="password"
            required
            placeholder="Password (10+ chars)"
            value={newStaffForm.password}
            onChange={(e) => setNewStaffForm({ ...newStaffForm, password: e.target.value })}
            className="text-xs px-2.5 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
          />
          <input
            type="text"
            placeholder="Full Name"
            value={newStaffForm.full_name}
            onChange={(e) => setNewStaffForm({ ...newStaffForm, full_name: e.target.value })}
            className="text-xs px-2.5 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
          />
          <input
            type="email"
            placeholder="Email"
            value={newStaffForm.email}
            onChange={(e) => setNewStaffForm({ ...newStaffForm, email: e.target.value })}
            className="text-xs px-2.5 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
          />
          <select
            value={newStaffForm.role}
            onChange={(e) => setNewStaffForm({ ...newStaffForm, role: e.target.value as any })}
            className="text-xs px-2.5 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
          >
            <option value="sales">Sales</option>
            <option value="manager">Manager</option>
            <option value="admin">Admin</option>
          </select>
          <button
            type="submit"
            className="px-3 py-2 rounded-lg bg-[#0B3D2E] hover:bg-[#082E22] text-white text-xs font-semibold cursor-pointer"
          >
            Add Staff
          </button>
        </form>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
          {staffAccounts.map((acc) => (
            <div key={acc.assignment_id} className="p-3 rounded-xl border border-[#DDE2DE] bg-[#F9FAF8] flex items-center justify-between gap-2 text-xs">
              <div>
                <div className="font-bold text-[#191D1B]">
                  {acc.full_name || acc.username} <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] uppercase">{acc.role}</span>
                </div>
                <div className="text-[11px] text-[#68716D]">
                  @{acc.username} • {acc.active_session_count || 0} active session(s)
                </div>
              </div>
              <button
                type="button"
                onClick={async () => {
                  await api.revokeStaffAccountSessions(acc.assignment_id, false);
                  setStaffStatusMsg(`Revoked sessions for ${acc.username}.`);
                  await loadRetentionAndStaff();
                }}
                className="px-2.5 py-1 rounded-lg border border-rose-200 text-rose-700 hover:bg-rose-50 text-[11px] font-semibold cursor-pointer"
              >
                Revoke Sessions
              </button>
            </div>
          ))}
        </div>
      </AdminSectionCard>

      {/* =================================================================== */}
      {/* MODAL: ADD / EDIT EVENT DAY                                         */}
      {/* =================================================================== */}
      {dayModalOpen && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/45 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-[#191D1B]">
                {editingDay ? `Edit Day ${editingDay.day_number}` : 'Add Event Day'}
              </h3>
              <button
                type="button"
                onClick={() => setDayModalOpen(false)}
                className="p-1.5 rounded-lg hover:bg-[#F0F2EF] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {dayModalError && (
              <div className="p-3 rounded-lg bg-[#FDF0F0] border border-[#F3C8C8] text-xs text-[#9B2C2C]">
                {dayModalError}
              </div>
            )}

            <form onSubmit={handleSubmitDay} className="space-y-3.5">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#191D1B] mb-1">Day Number *</label>
                  <input
                    type="number"
                    min={1}
                    value={dayForm.day_number}
                    onChange={(e) => setDayForm({ ...dayForm, day_number: Math.max(1, Number(e.target.value)) })}
                    className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#191D1B] mb-1">Event Date</label>
                  <input
                    type="date"
                    value={dayForm.date}
                    onChange={(e) => setDayForm({ ...dayForm, date: e.target.value })}
                    className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Day Theme</label>
                <input
                  type="text"
                  value={dayForm.theme}
                  onChange={(e) => setDayForm({ ...dayForm, theme: e.target.value })}
                  placeholder="e.g. Industrial Automation & Smart Operations"
                  className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                />
              </div>

              <label className="flex items-center gap-2 text-xs text-[#191D1B] cursor-pointer">
                <input
                  type="checkbox"
                  checked={dayForm.is_current}
                  onChange={(e) => setDayForm({ ...dayForm, is_current: e.target.checked })}
                  className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                />
                <span>Mark as active exhibition day</span>
              </label>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setDayModalOpen(false)}
                  className="px-4 py-2 rounded-lg border border-[#DDE2DE] text-xs font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold cursor-pointer"
                >
                  Save Day
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* =================================================================== */}
      {/* MODAL: ADD CUSTOM VISITOR FIELD                                     */}
      {/* =================================================================== */}
      {customFieldOpen && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/45 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-[#191D1B]">Add Custom Registration Field</h3>
              <button
                type="button"
                onClick={() => setCustomFieldOpen(false)}
                className="p-1.5 rounded-lg hover:bg-[#F0F2EF] cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleAddCustomField} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Field Label *</label>
                <input
                  type="text"
                  value={customFieldForm.label}
                  onChange={(e) => setCustomFieldForm({ ...customFieldForm, label: e.target.value })}
                  placeholder="e.g. Plant Location"
                  className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#191D1B] mb-1">Field Type</label>
                <select
                  value={customFieldForm.field_type}
                  onChange={(e) =>
                    setCustomFieldForm({
                      ...customFieldForm,
                      field_type: e.target.value as RegistrationFieldConfig['field_type'],
                    })
                  }
                  className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                >
                  <option value="text">Short Text</option>
                  <option value="textarea">Long Text</option>
                  <option value="select">Dropdown Select</option>
                  <option value="email">Email</option>
                  <option value="tel">Phone Number</option>
                </select>
              </div>
              {customFieldForm.field_type === 'select' ? (
                <div>
                  <label className="block text-xs font-semibold text-[#191D1B] mb-1">
                    Dropdown Options (comma-separated)
                  </label>
                  <input
                    type="text"
                    value={customFieldForm.optionsText}
                    onChange={(e) => setCustomFieldForm({ ...customFieldForm, optionsText: e.target.value })}
                    placeholder="Option 1, Option 2, Option 3"
                    className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                  />
                </div>
              ) : (
                <div>
                  <label className="block text-xs font-semibold text-[#191D1B] mb-1">Placeholder</label>
                  <input
                    type="text"
                    value={customFieldForm.placeholder}
                    onChange={(e) => setCustomFieldForm({ ...customFieldForm, placeholder: e.target.value })}
                    placeholder="Optional helper text"
                    className="w-full px-3 py-2 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg"
                  />
                </div>
              )}
              <label className="flex items-center gap-2 text-xs text-[#191D1B] cursor-pointer">
                <input
                  type="checkbox"
                  checked={customFieldForm.is_required}
                  onChange={(e) => setCustomFieldForm({ ...customFieldForm, is_required: e.target.checked })}
                  className="rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                />
                <span>Mandatory field</span>
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setCustomFieldOpen(false)}
                  className="px-4 py-2 rounded-lg border border-[#DDE2DE] text-xs font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold cursor-pointer"
                >
                  Add Field
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <SpeechVocabularySettings />
    </div>
  );
};
