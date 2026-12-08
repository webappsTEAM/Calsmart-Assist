import React, { useState, useEffect, useMemo } from 'react';
import { api } from '../../services/api';
import type {
  PublicAccessConfigData,
  RegistrationFieldConfig,
  Visitor,
  VisitorRegistrationItem,
  VisitorSession,
} from '../../types';
import {
  Mail,
  KeyRound,
  UserCheck,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  ArrowLeft,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

interface RegistrationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (
    visitor: Visitor,
    session: VisitorSession,
    conversationId: string,
    greeting: string
  ) => void;
  initialEmail?: string;
  onSwitchToReturning?: () => void;
}

type RegisteredStep = 'email' | 'otp' | 'details' | 'confirmed';

export const RegistrationModal: React.FC<RegistrationModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  initialEmail,
}) => {
  const [modeLoading, setModeLoading] = useState(false);
  const [accessConfig, setAccessConfig] = useState<PublicAccessConfigData | null>(null);
  const [step, setStep] = useState<RegisteredStep>('email');

  // Step 1 & 2: Email & OTP
  const [email, setEmail] = useState(initialEmail || '');
  const [otpCode, setOtpCode] = useState('');
  const [devOtp, setDevOtp] = useState<string | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);

  // Authenticated state after Step 2
  const [isExistingVisitor, setIsExistingVisitor] = useState(false);
  const [dynamicFields, setDynamicFields] = useState<RegistrationFieldConfig[]>([]);

  // Step 3: New visitor profile fields
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [consentStorage, setConsentStorage] = useState(true);
  const [consentEmail, setConsentEmail] = useState(false);
  const [consentMarketing, setConsentMarketing] = useState(false);

  // Step 4: Confirmed registration payload
  const [bookingResult, setBookingResult] = useState<{
    registration?: VisitorRegistrationItem;
    visitor: Visitor;
    session: VisitorSession;
    conversation_id: string;
    greeting: string;
  } | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;
    (async () => {
      try {
        setModeLoading(true);
        setError(null);
        setOtpCode('');
        setDevOtp(null);
        setBookingResult(null);
        setIsExistingVisitor(false);
        if (initialEmail) setEmail(initialEmail);

        const cfg = await api.getPublicAccessConfig();
        if (!active) return;
        setAccessConfig(cfg);
        setStep('email');
      } catch (err: any) {
        if (active) {
          setError(err?.message || 'Unable to load registration configuration.');
        }
      } finally {
        if (active) setModeLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [isOpen, initialEmail]);

  useEffect(() => {
    if (resendCooldown > 0) {
      const t = setTimeout(() => setResendCooldown((c) => c - 1), 1000);
      return () => clearTimeout(t);
    }
  }, [resendCooldown]);

  const handleCancelAndClose = () => {
    if (!bookingResult) {
      api.setSessionToken(null);
    }
    onClose();
  };

  const editableNewVisitorFields = useMemo(
    () =>
      dynamicFields.filter(
        (f) => f.is_enabled && f.field_key !== 'email'
      ),
    [dynamicFields]
  );

  if (!isOpen) return null;

  const progressSteps = isExistingVisitor
    ? [
        { id: 'email', label: 'Email' },
        { id: 'otp', label: 'Verify OTP' },
        { id: 'confirmed', label: 'Verified' },
      ]
    : [
        { id: 'email', label: 'Email' },
        { id: 'otp', label: 'Verify OTP' },
        { id: 'details', label: 'Visitor Details' },
        { id: 'confirmed', label: 'Confirmed' },
      ];
  const currentStepIdx = progressSteps.findIndex((s) => s.id === step);

  // Step 1: Request Email OTP
  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const cleanEmail = email.trim().toLowerCase();
    if (!cleanEmail || !cleanEmail.includes('@') || !cleanEmail.includes('.')) {
      setError('Please enter a valid email address.');
      return;
    }
    try {
      setLoading(true);
      const res = await api.requestOtp(cleanEmail, 'registered_auth');
      if (res.success) {
        setResendCooldown(res.cooldown_seconds || 30);
        setDevOtp(res.dev_otp || null);
        setOtpCode('');
        setStep('otp');
      } else {
        setError(res.message || 'Failed to send verification code.');
      }
    } catch (err: any) {
      setError(err?.message || 'Unable to dispatch OTP.');
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    setError(null);
    const cleanEmail = email.trim().toLowerCase();
    try {
      setLoading(true);
      const res = await api.requestOtp(cleanEmail, 'registered_auth');
      if (res.success) {
        setResendCooldown(res.cooldown_seconds || 30);
        setDevOtp(res.dev_otp || null);
        setOtpCode('');
      } else {
        setError(res.message || 'Failed to resend verification code.');
      }
    } catch (err: any) {
      setError(err?.message || 'Unable to resend verification code.');
    } finally {
      setLoading(false);
    }
  };

  // Step 2: Verify OTP & Identify Existing vs New Visitor
  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!otpCode || otpCode.trim().length !== 6) {
      setError('Please enter the 6-digit verification code.');
      return;
    }
    const cleanEmail = email.trim().toLowerCase();
    try {
      setLoading(true);
      const verRes = await api.verifyOtp(cleanEmail, otpCode.trim(), 'registered_auth');
      if (!verRes.success || !verRes.session) {
        setError(verRes.error || 'Invalid or expired OTP.');
        return;
      }

      api.setSessionToken(verRes.session.session_token || verRes.session.id);
      const existing = Boolean(verRes.is_existing_visitor);
      setIsExistingVisitor(existing);

      const fieldsFromServer = verRes.registration_fields || [];
      setDynamicFields(fieldsFromServer);

      const initialVals: Record<string, string> = {};
      fieldsFromServer.forEach((f) => {
        if (f.field_key === 'email') {
          initialVals[f.field_key] = cleanEmail;
        } else if (f.field_type === 'select' && f.options?.length) {
          initialVals[f.field_key] = f.options[0];
        } else {
          initialVals[f.field_key] = '';
        }
      });
      setFieldValues(initialVals);

      if (existing) {
        // Existing visitor: skip details form, confirm check-in preserving continuity
        const regRes = await api.createScheduledRegistration({
          event_slug: accessConfig?.event.slug,
          entry_channel: 'kiosk',
        });
        if (regRes.success) {
          setBookingResult(regRes);
          setStep('confirmed');
        }
      } else {
        setStep('details');
      }
    } catch (err: any) {
      setError(err?.message || 'OTP verification failed.');
    } finally {
      setLoading(false);
    }
  };

  // Step 3: Save New Visitor Profile & Confirm Registration
  const handleSaveNewVisitorDetails = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    for (const f of editableNewVisitorFields) {
      const val = (fieldValues[f.field_key] || '').trim();
      if (f.is_required && !val) {
        setError(`${f.label} is required.`);
        return;
      }
    }
    if (!consentStorage) {
      setError('Data storage consent is required to proceed.');
      return;
    }

    try {
      setLoading(true);
      const cleanEmail = email.trim().toLowerCase();
      await api.completeScheduledProfile({
        event_slug: accessConfig?.event.slug,
        ...fieldValues,
        email: cleanEmail,
        field_values: { ...fieldValues, email: cleanEmail },
        consent_storage: consentStorage,
        consent_email: consentEmail,
        consent_marketing: consentMarketing,
      });

      const regRes = await api.createScheduledRegistration({
        event_slug: accessConfig?.event.slug,
        ...fieldValues,
        email: cleanEmail,
        field_values: { ...fieldValues, email: cleanEmail },
        consent_storage: consentStorage,
        consent_email: consentEmail,
        consent_marketing: consentMarketing,
        entry_channel: 'kiosk',
      });
      if (regRes.success) {
        setBookingResult(regRes);
        setStep('confirmed');
      }
    } catch (err: any) {
      setError(err?.message || 'Unable to save visitor details.');
    } finally {
      setLoading(false);
    }
  };

  const handleEnterConsultation = () => {
    if (!bookingResult) return;
    onSuccess(
      bookingResult.visitor,
      bookingResult.session,
      bookingResult.conversation_id,
      bookingResult.greeting
    );
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 bg-[#191D1B]/45 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-xl w-full p-6 md:p-7 space-y-5 shadow-elevated relative max-h-[92vh] overflow-y-auto">
        <button
          type="button"
          onClick={handleCancelAndClose}
          className="absolute top-5 right-5 w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center text-sm font-bold transition-colors cursor-pointer"
          aria-label="Close"
        >
          ✕
        </button>

        {/* Header */}
        <div className="space-y-1.5 pr-8">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] text-xs font-semibold">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>Registered Expo Access · Email OTP Required</span>
          </div>
          <h2 className="text-xl font-bold text-[#191D1B]">
            {step === 'email' && 'Sign In with Email'}
            {step === 'otp' && 'Verify Email OTP'}
            {step === 'details' && 'Complete Your Visitor Profile'}
            {step === 'confirmed' && (isExistingVisitor ? 'Welcome Back' : 'Registration Confirmed')}
          </h2>
          {accessConfig?.event && (
            <p className="text-xs text-[#68716D]">
              {accessConfig.event.name} • Timezone: {accessConfig.event.timezone}
            </p>
          )}
        </div>

        {/* Step Progress Indicator */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
          {progressSteps.map((st, idx) => {
            const isDone = idx < currentStepIdx || step === 'confirmed';
            const isActive = idx === currentStepIdx;
            return (
              <div key={st.id} className="flex items-center gap-1.5 shrink-0">
                <div
                  className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
                    isActive
                      ? 'bg-[#126D65] text-white border-[#126D65]'
                      : isDone
                      ? 'bg-[#E8F5EE] text-[#0B5A42] border-[#BCE0CB]'
                      : 'bg-[#F7F7F4] text-[#8E9893] border-[#DDE2DE]'
                  }`}
                >
                  <span>{idx + 1}.</span>
                  <span>{st.label}</span>
                </div>
                {idx < progressSteps.length - 1 && (
                  <span className="text-[#CBD5D0] text-xs">›</span>
                )}
              </div>
            );
          })}
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-[#FDF3F2] border border-[#F1B5B2] flex items-start gap-2.5 text-xs text-[#B94242]">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {modeLoading ? (
          <div className="py-12 text-center space-y-2">
            <RefreshCw className="w-5 h-5 animate-spin text-[#126D65] mx-auto" />
            <p className="text-xs text-[#68716D]">Checking event access configuration...</p>
          </div>
        ) : step === 'email' ? (
          /* STEP 1 — EMAIL AUTHENTICATION */
          <form onSubmit={handleSendOtp} className="space-y-4">
            <p className="text-xs text-[#5E6763] leading-relaxed">
              Enter your email address to receive a one-time verification code. Returning visitors will be recognized automatically without re-entering profile details.
            </p>
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1.5">
                Email Address *
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#8E9893] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  className="w-full pl-10 pr-3.5 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65] font-medium"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] disabled:opacity-60 text-white shadow-subtle flex items-center justify-center gap-2 transition-all cursor-pointer"
            >
              <span>{loading ? 'Sending Verification Code...' : 'Continue with Email OTP'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        ) : step === 'otp' ? (
          /* STEP 2 — EMAIL OTP VERIFICATION */
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div className="p-4 rounded-xl bg-[#E8F2F0] border border-[#D0E2DE] text-center space-y-1">
              <KeyRound className="w-6 h-6 text-[#126D65] mx-auto" />
              <div className="text-xs text-[#191D1B] font-bold">Verification Code Sent</div>
              <p className="text-[11px] text-[#5E6763]">
                Enter the 6-digit OTP sent to <strong className="text-[#191D1B]">{email.trim().toLowerCase()}</strong>.
              </p>
            </div>

            {devOtp && (
              <div className="p-3 rounded-xl bg-[#FEF9EE] border border-[#F6DE95] text-xs text-[#7A4B04] flex items-center justify-between gap-2">
                <span>
                  Development PIN:{' '}
                  <strong className="font-mono tracking-widest bg-white px-2 py-0.5 rounded border border-[#F6DE95]">
                    {devOtp}
                  </strong>
                </span>
                <button
                  type="button"
                  onClick={() => setOtpCode(devOtp)}
                  className="text-[#126D65] font-bold underline cursor-pointer"
                >
                  Auto-fill
                </button>
              </div>
            )}

            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">
                6-Digit Verification Code *
              </label>
              <input
                type="text"
                maxLength={6}
                required
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                placeholder="123456"
                className="w-full bg-white border border-[#DDE2DE] rounded-xl px-4 py-2.5 text-center text-lg font-mono tracking-widest text-[#191D1B] focus:outline-none focus:border-[#126D65]"
              />
            </div>

            <div className="flex items-center justify-between text-[11px] text-[#68716D]">
              <span>Didn&apos;t receive the code?</span>
              <button
                type="button"
                disabled={resendCooldown > 0 || loading}
                onClick={handleResendOtp}
                className="text-[#126D65] font-semibold hover:underline disabled:text-[#8E9893] disabled:no-underline cursor-pointer"
              >
                {resendCooldown > 0 ? `Resend in ${resendCooldown}s` : 'Resend OTP'}
              </button>
            </div>

            <div className="flex items-center gap-2.5 pt-1">
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setStep('email');
                }}
                className="w-1/3 py-2.5 rounded-xl text-xs font-semibold bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#191D1B] flex items-center justify-center gap-1 cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back</span>
              </button>
              <button
                type="submit"
                disabled={loading}
                className="w-2/3 py-2.5 rounded-xl font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] disabled:opacity-60 text-white shadow-subtle flex items-center justify-center gap-2 cursor-pointer"
              >
                <span>{loading ? 'Verifying...' : 'Verify & Continue'}</span>
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </form>
        ) : step === 'details' ? (
          /* STEP 3 — NEW VISITOR DETAILS (DYNAMICALLY CONFIGURED FIELDS) */
          <form onSubmit={handleSaveNewVisitorDetails} className="space-y-4">
            <div className="p-3 rounded-xl bg-[#EDF5F1] border border-[#C6E5D3] flex items-center justify-between text-xs">
              <div className="flex items-center gap-2 text-[#0B5A42] font-semibold">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>Verified Email: {email.trim().toLowerCase()}</span>
              </div>
              <span className="text-[10px] font-bold uppercase text-[#126D65]">New Visitor</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {editableNewVisitorFields.map((f) => {
                const isWide = f.field_type === 'textarea';
                return (
                  <div key={f.field_key} className={isWide ? 'sm:col-span-2' : ''}>
                    <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">
                      {f.label}{' '}
                      {f.is_required ? (
                        <span className="text-[#126D65] font-bold">*</span>
                      ) : (
                        <span className="text-[#8E9893] font-normal">(Optional)</span>
                      )}
                    </label>
                    {f.field_type === 'select' ? (
                      <select
                        value={fieldValues[f.field_key] || ''}
                        onChange={(e) =>
                          setFieldValues({ ...fieldValues, [f.field_key]: e.target.value })
                        }
                        required={f.is_required}
                        className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                      >
                        {(f.options || []).map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </select>
                    ) : f.field_type === 'textarea' ? (
                      <textarea
                        rows={2}
                        value={fieldValues[f.field_key] || ''}
                        onChange={(e) =>
                          setFieldValues({ ...fieldValues, [f.field_key]: e.target.value })
                        }
                        placeholder={f.placeholder}
                        required={f.is_required}
                        className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
                      />
                    ) : (
                      <input
                        type={f.field_type}
                        value={fieldValues[f.field_key] || ''}
                        onChange={(e) =>
                          setFieldValues({ ...fieldValues, [f.field_key]: e.target.value })
                        }
                        placeholder={f.placeholder}
                        required={f.is_required}
                        className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
                      />
                    )}
                  </div>
                );
              })}
            </div>

            <div className="space-y-2 pt-2 border-t border-[#EAEFED] text-[11px]">
              <label className="flex items-start gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentStorage}
                  onChange={(e) => setConsentStorage(e.target.checked)}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65]"
                />
                <span>
                  I consent to CALDIM storing my registration and consultation context across exhibition days. *
                </span>
              </label>
              <label className="flex items-start gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentEmail}
                  onChange={(e) => setConsentEmail(e.target.checked)}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65]"
                />
                <span>I consent to receiving consultation proposals and summaries via email.</span>
              </label>
              <label className="flex items-start gap-2.5 text-[#68716D] cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentMarketing}
                  onChange={(e) => setConsentMarketing(e.target.checked)}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65]"
                />
                <span>I would like to receive product release updates from CALDIM (Optional).</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] disabled:opacity-60 text-white shadow-subtle flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>{loading ? 'Completing Registration...' : 'Complete Registration'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        ) : step === 'confirmed' && bookingResult ? (
          /* FINAL STEP — CONFIRMATION & ENTER CONSULTATION */
          <div className="space-y-4">
            <div className="p-5 rounded-2xl bg-[#EDF5F1] border border-[#C6E5D3] text-center space-y-2">
              {isExistingVisitor ? (
                <UserCheck className="w-10 h-10 text-[#0B5A42] mx-auto" />
              ) : (
                <CheckCircle2 className="w-10 h-10 text-[#0B5A42] mx-auto" />
              )}
              <h3 className="text-base font-bold text-[#191D1B]">
                {isExistingVisitor ? `Welcome back, ${bookingResult.visitor.full_name}` : 'Registration Confirmed'}
              </h3>
              <p className="text-xs text-[#5E6763]">
                {isExistingVisitor
                  ? 'Your existing visitor profile and previous consultation history are ready.'
                  : 'Your registration is saved and your AI consultation session is ready.'}
              </p>
            </div>

            <div className="p-4 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] space-y-2 text-xs">
              <div className="flex justify-between gap-2">
                <span className="text-[#68716D]">Visitor</span>
                <span className="font-bold text-[#191D1B]">{bookingResult.visitor.full_name}</span>
              </div>
              {bookingResult.visitor.company_name && (
                <div className="flex justify-between gap-2">
                  <span className="text-[#68716D]">Company</span>
                  <span className="font-semibold text-[#191D1B]">{bookingResult.visitor.company_name}</span>
                </div>
              )}
              <div className="flex justify-between gap-2">
                <span className="text-[#68716D]">Verified Email</span>
                <span className="font-medium text-[#191D1B]">{bookingResult.visitor.email}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-[#68716D]">Event &amp; Day</span>
                <span className="font-semibold text-[#191D1B]">
                  {bookingResult.session.expo_event_name} · Day {bookingResult.session.expo_day_number}
                </span>
              </div>
            </div>

            <button
              type="button"
              onClick={handleEnterConsultation}
              className="w-full py-3 rounded-xl font-bold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle flex items-center justify-center gap-2 cursor-pointer"
            >
              <Sparkles className="w-4 h-4 text-[#A7F3D0]" />
              <span>Continue to CAL SmartAssist Consultation</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
};
