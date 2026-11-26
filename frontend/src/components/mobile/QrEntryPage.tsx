import React, { useState, useEffect, useMemo } from 'react';
import {
  Mail,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  ArrowLeft,
  KeyRound,
  Sparkles,
  UserCheck,
  ShieldCheck,
  RefreshCw,
} from 'lucide-react';
import { api } from '../../services/api';
import type {
  PublicAccessConfigData,
  RegistrationFieldConfig,
  Visitor,
  VisitorSession,
} from '../../types';

interface QrEntryPageProps {
  onConsultationReady: (
    visitor: Visitor,
    session: VisitorSession,
    conversationId: string,
    greeting: string
  ) => void;
  onOpenReturningModal: () => void;
}

type QrRegisteredStep = 'email' | 'otp' | 'details' | 'confirmed';

export const QrEntryPage: React.FC<QrEntryPageProps> = ({
  onConsultationReady,
  onOpenReturningModal,
}) => {
  const params = new URLSearchParams(window.location.search);
  const eventSlug = params.get('event') || undefined;
  const channelToken = params.get('channel') || undefined;

  const [config, setConfig] = useState<PublicAccessConfigData | null>(null);
  const [loading, setLoading] = useState(true);
  const [configError, setConfigError] = useState<string | null>(null);

  // Registered Flow State: Email -> OTP -> Details (new only) -> Confirmed
  const [step, setStep] = useState<QrRegisteredStep>('email');
  const [email, setEmail] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [devOtp, setDevOtp] = useState<string | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);

  const [isExistingVisitor, setIsExistingVisitor] = useState(false);
  const [dynamicFields, setDynamicFields] = useState<RegistrationFieldConfig[]>([]);

  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [consentStorage, setConsentStorage] = useState(true);
  const [consentEmail, setConsentEmail] = useState(true);

  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [confirmedPayload, setConfirmedPayload] = useState<{
    visitor: Visitor;
    session: VisitorSession;
    conversationId: string;
    greeting: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setLoading(true);
        setConfigError(null);
        const cfg = await api.getPublicAccessConfig(eventSlug);
        if (!active) return;
        setConfig(cfg);
        if (!cfg.qr_entry_enabled) {
          setConfigError('QR-based mobile access is currently disabled by the event administrator.');
          return;
        }
        if (channelToken) {
          api.connectQrEntry(channelToken).catch(() => {});
        }
      } catch (err: any) {
        if (active) {
          setConfigError(err?.message || 'Unable to validate expo QR configuration.');
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [eventSlug, channelToken]);

  useEffect(() => {
    if (resendCooldown > 0) {
      const t = setTimeout(() => setResendCooldown((c) => c - 1), 1000);
      return () => clearTimeout(t);
    }
  }, [resendCooldown]);

  const editableNewFields = useMemo(
    () => dynamicFields.filter((f) => f.is_enabled && f.field_key !== 'email'),
    [dynamicFields]
  );

  const handleWalkInStart = async () => {
    setFormError(null);
    try {
      setSubmitting(true);
      const res = channelToken
        ? await api.completeQrWalkIn(channelToken, eventSlug)
        : await api.startAnonymousSession();
      onConsultationReady(res.visitor, res.session, res.conversation_id, res.greeting);
    } catch (err: any) {
      setFormError(err?.message || 'Unable to start consultation right now.');
    } finally {
      setSubmitting(false);
    }
  };

  // Step 1: Send Email OTP
  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const cleanEmail = email.trim().toLowerCase();
    if (!cleanEmail || !cleanEmail.includes('@') || !cleanEmail.includes('.')) {
      setFormError('Please enter a valid email address.');
      return;
    }
    try {
      setSubmitting(true);
      const res = await api.requestOtp(cleanEmail, 'registered_auth');
      if (res.success) {
        setResendCooldown(res.cooldown_seconds || 30);
        setDevOtp(res.dev_otp || null);
        setOtpCode('');
        setStep('otp');
      } else {
        setFormError(res.message || 'Failed to send verification code.');
      }
    } catch (err: any) {
      setFormError(err?.message || 'Unable to send OTP.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendOtp = async () => {
    setFormError(null);
    const cleanEmail = email.trim().toLowerCase();
    try {
      setSubmitting(true);
      const res = await api.requestOtp(cleanEmail, 'registered_auth');
      if (res.success) {
        setResendCooldown(res.cooldown_seconds || 30);
        setDevOtp(res.dev_otp || null);
        setOtpCode('');
      } else {
        setFormError(res.message || 'Failed to resend OTP.');
      }
    } catch (err: any) {
      setFormError(err?.message || 'Failed to resend OTP.');
    } finally {
      setSubmitting(false);
    }
  };

  // Step 2: Verify OTP
  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!otpCode || otpCode.trim().length !== 6) {
      setFormError('Please enter the 6-digit verification code.');
      return;
    }
    const cleanEmail = email.trim().toLowerCase();
    try {
      setSubmitting(true);
      const verRes = await api.verifyOtp(cleanEmail, otpCode.trim(), 'registered_auth');
      if (!verRes.success || !verRes.session) {
        setFormError(verRes.error || 'Invalid or expired verification code.');
        return;
      }

      api.setSessionToken(verRes.session.session_token || verRes.session.id);
      const existing = Boolean(verRes.is_existing_visitor);
      setIsExistingVisitor(existing);

      const fieldsFromServer = verRes.registration_fields || [];
      setDynamicFields(fieldsFromServer);

      const defaults: Record<string, string> = {};
      fieldsFromServer.forEach((f) => {
        if (f.field_key === 'email') {
          defaults[f.field_key] = cleanEmail;
        } else if (f.field_type === 'select' && f.options?.length) {
          defaults[f.field_key] = f.options[0];
        } else {
          defaults[f.field_key] = '';
        }
      });
      setFieldValues(defaults);

      if (existing) {
        const res = await api.createScheduledRegistration({
          event_slug: config?.event.slug,
          entry_channel: 'qr_mobile',
          qr_channel_token: channelToken,
        });
        setConfirmedPayload({
          visitor: res.visitor,
          session: res.session,
          conversationId: res.conversation_id,
          greeting: res.greeting,
        });
        setStep('confirmed');
      } else {
        setStep('details');
      }
    } catch (err: any) {
      setFormError(err?.message || 'Verification failed.');
    } finally {
      setSubmitting(false);
    }
  };

  // Step 3: Save new visitor details -> Step 4 confirmed
  const handleSaveDetails = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    for (const f of editableNewFields) {
      const val = (fieldValues[f.field_key] || '').trim();
      if (f.is_required && !val) {
        setFormError(`${f.label} is required.`);
        return;
      }
    }
    if (!consentStorage) {
      setFormError('Data storage consent is required.');
      return;
    }

    try {
      setSubmitting(true);
      const cleanEmail = email.trim().toLowerCase();
      await api.completeScheduledProfile({
        event_slug: config?.event.slug,
        ...fieldValues,
        email: cleanEmail,
        field_values: { ...fieldValues, email: cleanEmail },
        consent_storage: consentStorage,
        consent_email: consentEmail,
      });

      const res = await api.createScheduledRegistration({
        event_slug: config?.event.slug,
        ...fieldValues,
        email: cleanEmail,
        field_values: { ...fieldValues, email: cleanEmail },
        consent_storage: consentStorage,
        consent_email: consentEmail,
        entry_channel: 'qr_mobile',
        qr_channel_token: channelToken,
      });
      setConfirmedPayload({
        visitor: res.visitor,
        session: res.session,
        conversationId: res.conversation_id,
        greeting: res.greeting,
      });
      setStep('confirmed');
    } catch (err: any) {
      setFormError(err?.message || 'Failed to save visitor details.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#F7F7F4] flex items-center justify-center p-6">
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-6 max-w-sm w-full text-center space-y-3">
          <RefreshCw className="w-6 h-6 animate-spin text-[#126D65] mx-auto" />
          <p className="text-xs text-[#68716D]">Validating exhibition configuration...</p>
        </div>
      </div>
    );
  }

  if (configError || !config) {
    return (
      <div className="min-h-screen bg-[#F7F7F4] flex items-center justify-center p-6">
        <div className="bg-white border border-[#F3C8C8] rounded-2xl p-6 max-w-md w-full text-center space-y-3">
          <AlertCircle className="w-8 h-8 text-[#B43C3C] mx-auto" />
          <h2 className="text-base font-bold text-[#191D1B]">Expo Access Unavailable</h2>
          <p className="text-xs text-[#68716D]">{configError || 'Configuration not available.'}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F7F7F4] text-[#191D1B] flex flex-col font-sans">
      <header className="sticky top-0 z-30 bg-[#05291E] text-white px-4 py-3 shadow-xs">
        <div className="max-w-lg mx-auto flex items-center justify-between gap-2">
          <div>
            <div className="font-extrabold text-sm tracking-tight">CALDIM IntelliSolve AI</div>
            <div className="text-[11px] text-white/80">{config.event.name}</div>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-white/15 text-[10px] font-bold flex items-center gap-1">
            <ShieldCheck className="w-3 h-3 text-[#6EE7B7]" />
            {config.registration_mode === 'registered' ? 'Registered OTP Entry' : 'Walk-in Direct Access'}
          </span>
        </div>
      </header>

      <main className="flex-1 max-w-lg w-full mx-auto p-4 space-y-4">
        {formError && (
          <div className="p-3 rounded-xl bg-[#FDF0F0] border border-[#F3C8C8] text-xs text-[#9B2C2C] flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{formError}</span>
          </div>
        )}

        {/* WALK-IN MODE */}
        {config.registration_mode === 'walk_in' && (
          <div className="bg-white border border-[#DDE2DE] rounded-2xl p-6 space-y-4 shadow-xs">
            <div className="space-y-1">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-[#E8F4ED] text-[#0B5A42] text-xs font-semibold">
                <Sparkles className="w-3.5 h-3.5" />
                Open / Walk-in Access
              </div>
              <h1 className="text-xl font-bold text-[#191D1B]">Welcome to CALDIM AI</h1>
              <p className="text-xs text-[#68716D] leading-relaxed">
                {config.walk_in_instructions ||
                  'Start your AI business consultation immediately without mandatory registration.'}
              </p>
            </div>

            <button
              type="button"
              onClick={handleWalkInStart}
              disabled={submitting}
              className="w-full py-3 px-4 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white text-sm font-bold flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>{submitting ? 'Starting Consultation...' : 'Start Direct Consultation'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={onOpenReturningModal}
              className="w-full py-2.5 px-4 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-white text-xs font-semibold text-[#191D1B] flex items-center justify-center gap-2 cursor-pointer"
            >
              <UserCheck className="w-4 h-4 text-[#126D65]" />
              <span>Returning Visitor — Continue with Email OTP</span>
            </button>
          </div>
        )}

        {/* REGISTERED MODE — STEP 1: EMAIL LOGIN */}
        {config.registration_mode === 'registered' && step === 'email' && (
          <form onSubmit={handleSendOtp} className="bg-white border border-[#DDE2DE] rounded-2xl p-6 space-y-4 shadow-xs">
            <div className="space-y-1">
              <div className="text-[11px] font-bold text-[#126D65] uppercase tracking-wider">
                Step 1 · Visitor Authentication
              </div>
              <h1 className="text-lg font-bold text-[#191D1B]">Sign In with Email</h1>
              <p className="text-xs text-[#68716D]">
                Verify your email address with a one-time code to register or resume your AI consultation.
              </p>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">Email Address *</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#8E9893] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  className="w-full pl-9 pr-3 py-2.5 text-xs bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 px-4 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>{submitting ? 'Sending OTP...' : 'Continue with Email OTP'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        )}

        {/* REGISTERED MODE — STEP 2: OTP VERIFICATION */}
        {config.registration_mode === 'registered' && step === 'otp' && (
          <form onSubmit={handleVerifyOtp} className="bg-white border border-[#DDE2DE] rounded-2xl p-5 space-y-4 shadow-xs">
            <div className="text-center space-y-1">
              <KeyRound className="w-7 h-7 text-[#126D65] mx-auto" />
              <div className="text-[11px] font-bold text-[#126D65] uppercase tracking-wider">
                Step 2 · Email OTP Verification
              </div>
              <h2 className="text-base font-bold">Enter 6-Digit Code</h2>
              <p className="text-xs text-[#68716D]">
                Sent to <strong>{email.trim().toLowerCase()}</strong>
              </p>
            </div>

            {devOtp && (
              <div className="p-3 rounded-xl bg-[#FEF9EE] border border-[#F6DE95] text-xs text-[#7A4B04] flex items-center justify-between">
                <span>Dev PIN: <strong className="font-mono">{devOtp}</strong></span>
                <button
                  type="button"
                  onClick={() => setOtpCode(devOtp)}
                  className="text-[#126D65] font-bold underline cursor-pointer"
                >
                  Auto-fill
                </button>
              </div>
            )}

            <input
              type="text"
              maxLength={6}
              required
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value)}
              placeholder="123456"
              className="w-full border border-[#DDE2DE] rounded-xl px-4 py-2.5 text-center text-lg font-mono tracking-widest"
            />

            <div className="flex items-center justify-between text-[11px] text-[#68716D]">
              <span>Didn&apos;t receive code?</span>
              <button
                type="button"
                disabled={resendCooldown > 0 || submitting}
                onClick={handleResendOtp}
                className="text-[#126D65] font-semibold hover:underline disabled:text-[#8E9893] cursor-pointer"
              >
                {resendCooldown > 0 ? `Resend in ${resendCooldown}s` : 'Resend OTP'}
              </button>
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setStep('email')}
                className="w-1/3 py-2.5 rounded-xl bg-[#F0F2EF] text-xs font-semibold flex items-center justify-center gap-1 cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back</span>
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="w-2/3 py-2.5 rounded-xl bg-[#126D65] text-white text-xs font-bold cursor-pointer"
              >
                {submitting ? 'Verifying...' : 'Verify & Continue'}
              </button>
            </div>
          </form>
        )}

        {/* REGISTERED MODE — STEP 3: NEW VISITOR DETAILS */}
        {config.registration_mode === 'registered' && step === 'details' && (
          <form onSubmit={handleSaveDetails} className="bg-white border border-[#DDE2DE] rounded-2xl p-5 space-y-4 shadow-xs">
            <div className="border-b border-[#DDE2DE] pb-3 space-y-1">
              <div className="text-[11px] font-bold text-[#126D65] uppercase tracking-wider">
                Step 3 · New Visitor Registration
              </div>
              <h2 className="text-base font-bold text-[#191D1B]">Your Details</h2>
              <div className="text-[11px] text-[#0B5A42] font-semibold">
                Verified Email: {email.trim().toLowerCase()}
              </div>
            </div>

            {editableNewFields.map((f) => (
              <div key={f.field_key}>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">
                  {f.label} {f.is_required ? '*' : <span className="text-[#8E9893] font-normal">(Optional)</span>}
                </label>
                {f.field_type === 'select' ? (
                  <select
                    value={fieldValues[f.field_key] || ''}
                    onChange={(e) => setFieldValues({ ...fieldValues, [f.field_key]: e.target.value })}
                    required={f.is_required}
                    className="w-full px-3 py-2 text-xs bg-white border border-[#DDE2DE] rounded-lg"
                  >
                    {(f.options || []).map((opt) => (
                      <option key={opt} value={opt}>{opt}</option>
                    ))}
                  </select>
                ) : f.field_type === 'textarea' ? (
                  <textarea
                    rows={2}
                    value={fieldValues[f.field_key] || ''}
                    onChange={(e) => setFieldValues({ ...fieldValues, [f.field_key]: e.target.value })}
                    placeholder={f.placeholder}
                    required={f.is_required}
                    className="w-full px-3 py-2 text-xs bg-white border border-[#DDE2DE] rounded-lg"
                  />
                ) : (
                  <input
                    type={f.field_type}
                    value={fieldValues[f.field_key] || ''}
                    onChange={(e) => setFieldValues({ ...fieldValues, [f.field_key]: e.target.value })}
                    placeholder={f.placeholder}
                    required={f.is_required}
                    className="w-full px-3 py-2 text-xs bg-white border border-[#DDE2DE] rounded-lg"
                  />
                )}
              </div>
            ))}

            <div className="space-y-2 pt-2 border-t border-[#EAEFED] text-[11px]">
              <label className="flex items-start gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentStorage}
                  onChange={(e) => setConsentStorage(e.target.checked)}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65]"
                />
                <span>I consent to CALDIM storing my registration and consultation details. *</span>
              </label>
              <label className="flex items-start gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentEmail}
                  onChange={(e) => setConsentEmail(e.target.checked)}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65]"
                />
                <span>I consent to receiving consultation summaries via email.</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 px-4 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-bold flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>{submitting ? 'Completing...' : 'Complete Registration'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        )}

        {/* REGISTERED MODE — CONFIRMATION */}
        {step === 'confirmed' && confirmedPayload && (
          <div className="bg-white border border-[#C6E5D3] rounded-2xl p-6 text-center space-y-4 shadow-xs">
            {isExistingVisitor ? (
              <UserCheck className="w-10 h-10 text-[#0B5A42] mx-auto" />
            ) : (
              <CheckCircle2 className="w-10 h-10 text-[#0B5A42] mx-auto" />
            )}
            <div className="space-y-1">
              <h2 className="text-lg font-bold text-[#191D1B]">
                {isExistingVisitor ? `Welcome back, ${confirmedPayload.visitor.full_name}` : 'Registration Confirmed'}
              </h2>
              <p className="text-xs text-[#5E6763]">
                {confirmedPayload.visitor.company_name
                  ? `${confirmedPayload.visitor.company_name} • Day ${confirmedPayload.session.expo_day_number}`
                  : `Day ${confirmedPayload.session.expo_day_number}`}
              </p>
              {channelToken && (
                <p className="text-[11px] text-[#126D65] font-medium">
                  Synchronized with the exhibition kiosk display.
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={() =>
                onConsultationReady(
                  confirmedPayload.visitor,
                  confirmedPayload.session,
                  confirmedPayload.conversationId,
                  confirmedPayload.greeting
                )
              }
              className="w-full py-3 px-4 rounded-xl bg-[#126D65] hover:bg-[#104E49] text-white text-sm font-bold flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>Continue to IntelliSolve AI Consultation</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        )}
      </main>
    </div>
  );
};
