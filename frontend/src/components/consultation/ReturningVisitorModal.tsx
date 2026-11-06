import React, { useState } from 'react';
import { api } from '../../services/api';
import type { Visitor, VisitorSession } from '../../types';
import { Clock, KeyRound, AlertCircle, ArrowRight, UserPlus, Mail, RotateCw } from 'lucide-react';

interface ReturningVisitorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (visitor: Visitor, session: VisitorSession, activeConversationId: string, greeting: string) => void;
  onSwitchToRegister?: (prefillEmail: string) => void;
}

export const ReturningVisitorModal: React.FC<ReturningVisitorModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  onSwitchToRegister
}) => {
  const [step, setStep] = useState<'identifier' | 'otp'>('identifier');
  const [identifier, setIdentifier] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notRegistered, setNotRegistered] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [devOtp, setDevOtp] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotRegistered(false);

    const cleanEmail = identifier.trim().toLowerCase();
    if (!cleanEmail || !cleanEmail.includes('@')) {
      setError('Please provide a valid registered email address.');
      return;
    }

    try {
      setLoading(true);
      const res = await api.requestOtp(cleanEmail, 'return_visit');
      if (res.success) {
        setCooldown(res.cooldown_seconds || 45);
        if ((res as any).dev_otp) {
          setDevOtp((res as any).dev_otp);
        } else {
          setDevOtp(null);
        }
        setStep('otp');
      } else {
        if ((res as any).is_registered === false) {
          setNotRegistered(true);
        }
        setError(res.message || 'No prior visitor record found. Please register first.');
      }
    } catch (err: any) {
      const msg = err.message || '';
      if (msg.includes('No prior visit record') || msg.includes('404') || msg.includes('register')) {
        setNotRegistered(true);
        setError('No prior visit record found for this email. Would you like to register as a new visitor?');
      } else {
        setError(msg || 'Verification service error.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!otpCode) {
      setError('Please enter the 6-digit verification code.');
      return;
    }

    try {
      setLoading(true);
      const res = await api.restoreVisitorSession(identifier.trim(), otpCode.trim());
      if (res.success) {
        onSuccess(res.visitor, res.session, res.active_conversation_id || '', res.greeting);
        onClose();
      } else {
        setError('Failed to restore previous visit session.');
      }
    } catch (err: any) {
      setError(err.message || 'Invalid or expired OTP code.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-[#191D1B]/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-md w-full p-6 md:p-8 space-y-5 shadow-elevated relative">
        <button
          onClick={onClose}
          className="absolute top-6 right-6 w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center text-sm font-bold transition-colors"
        >
          ✕
        </button>

        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] text-xs font-semibold">
            <Clock className="w-3.5 h-3.5" />
            5-Day Expo Continuity
          </div>
          <h2 className="text-xl md:text-2xl font-bold text-[#191D1B]">Continue Previous Visit</h2>
          <p className="text-xs text-[#68716D] leading-relaxed">
            Welcome back to CALDIM. Enter your registered email address to receive an access code and restore your previous consultations, solutions, and roadmaps.
          </p>
        </div>

        {error && (
          <div className="p-3.5 rounded-xl bg-[#FDF3F2] border border-[#F1B5B2] space-y-2 text-xs text-[#B94242]">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
            {notRegistered && onSwitchToRegister && (
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onSwitchToRegister(identifier.trim());
                }}
                className="w-full mt-2 py-2 px-3 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold flex items-center justify-center gap-2 transition-colors"
              >
                <UserPlus className="w-3.5 h-3.5" />
                <span>Register as New Visitor</span>
              </button>
            )}
          </div>
        )}

        {step === 'identifier' ? (
          <form onSubmit={handleRequestOtp} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1.5">
                Registered Email Address *
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[#8E9893]" />
                <input
                  type="email"
                  required
                  value={identifier}
                  onChange={(e) => {
                    setIdentifier(e.target.value);
                    setNotRegistered(false);
                    setError(null);
                  }}
                  placeholder="e.g. name@company.com"
                  className="w-full pl-9 pr-3.5 py-2.5 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65] font-medium"
                />
              </div>
              <p className="text-[11px] text-[#8E9893] mt-1">
                We'll dispatch a secure one-time passcode to your email to verify your identity.
              </p>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle flex items-center justify-center gap-2 transition-all mt-2"
            >
              {loading ? (
                <>
                  <RotateCw className="w-3.5 h-3.5 animate-spin" />
                  <span>Checking Registration...</span>
                </>
              ) : (
                <>
                  <span>Send One-Time Access Code</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>

            {onSwitchToRegister && (
              <div className="pt-2 text-center">
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onSwitchToRegister(identifier.trim());
                  }}
                  className="text-xs text-[#126D65] hover:underline font-semibold"
                >
                  First-time visitor? Register here &rarr;
                </button>
              </div>
            )}
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div className="p-4 rounded-xl bg-[#E8F2F0] border border-[#D0E2DE] text-center space-y-1.5">
              <KeyRound className="w-6 h-6 text-[#126D65] mx-auto" />
              <div className="text-xs text-[#191D1B] font-bold">Verification PIN Dispatched</div>
              <p className="text-[11px] text-[#68716D]">
                Enter the 6-digit code sent to <strong className="text-[#191D1B]">{identifier}</strong>.
              </p>
            </div>

            {devOtp && (
              <div className="p-3 rounded-xl bg-[#FEF9EE] border border-[#F6DE95] text-xs text-[#7A4B04] space-y-1">
                <div className="font-semibold flex items-center justify-between">
                  <span>Development Mode PIN Available:</span>
                  <button
                    type="button"
                    onClick={() => setOtpCode(devOtp)}
                    className="text-[#126D65] font-bold underline hover:opacity-80"
                  >
                    Auto-fill PIN
                  </button>
                </div>
                <p className="text-[11px] text-[#8C5D07]">
                  Backend SMTP password not configured in <code>.env</code>. Test PIN: <strong className="font-mono text-xs tracking-widest text-[#191D1B] bg-white px-2 py-0.5 rounded border border-[#F6DE95]">{devOtp}</strong>
                </p>
              </div>
            )}

            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">6-Digit Verification Code</label>
              <input
                type="text"
                maxLength={6}
                required
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                placeholder="123456"
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl px-4 py-2.5 text-center text-lg font-mono tracking-widest text-[#191D1B] focus:outline-none focus:border-[#126D65]"
              />
            </div>

            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => setStep('identifier')}
                className="w-1/3 py-2 rounded-xl text-xs font-semibold bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#191D1B] transition-colors"
              >
                Back
              </button>

              <button
                type="submit"
                disabled={loading}
                className="w-2/3 py-2 rounded-xl font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle flex items-center justify-center gap-2 transition-all"
              >
                {loading ? 'Verifying...' : 'Verify & Continue'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
