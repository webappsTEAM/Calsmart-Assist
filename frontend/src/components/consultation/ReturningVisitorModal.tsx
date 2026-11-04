import React, { useState } from 'react';
import { api } from '../../services/api';
import type { Visitor, VisitorSession } from '../../types';
import { Clock, KeyRound, AlertCircle, ArrowRight } from 'lucide-react';

interface ReturningVisitorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (visitor: Visitor, session: VisitorSession, activeConversationId: string, greeting: string) => void;
}

export const ReturningVisitorModal: React.FC<ReturningVisitorModalProps> = ({
  isOpen,
  onClose,
  onSuccess
}) => {
  const [step, setStep] = useState<'identifier' | 'otp'>('identifier');
  const [identifier, setIdentifier] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [testOtpHide, setTestOtpHide] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!identifier) {
      setError('Please provide your registered mobile number or email address.');
      return;
    }

    try {
      setLoading(true);
      const res = await api.requestOtp(identifier, 'return_visit');
      if (res.success) {
        setTestOtpHide(res.test_otp || '123456');
        setStep('otp');
      } else {
        setError(res.message || 'No prior visitor record found. Please register first.');
      }
    } catch (err: any) {
      setError(err.message || 'Verification service error.');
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
      const res = await api.restoreVisitorSession(identifier, otpCode);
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
      <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-md w-full p-6 md:p-8 space-y-6 shadow-elevated relative">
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
          <h2 className="text-2xl font-bold text-[#191D1B]">Continue Previous Visit</h2>
          <p className="text-xs text-[#68716D]">
            Welcome back to CALDIM. Enter your registered contact details to restore your previous diagnostic state, recommendations, and discussion notes.
          </p>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-[#FDF3F2] border border-[#F1B5B2] flex items-start gap-2.5 text-xs text-[#B94242]">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {step === 'identifier' ? (
          <form onSubmit={handleRequestOtp} className="space-y-4">
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Registered Mobile or Email</label>
              <input
                type="text"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="e.g. 9842100111 or ramesh@kovaipumps.com"
                className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2.5 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
              />
              <p className="text-[10px] text-[#68716D] mt-1.5">
                Seed visitor shortcut: <strong className="text-[#191D1B]">9842100111</strong> (Ramesh Sundaram, Kovai Pumps)
              </p>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle flex items-center justify-center gap-2 transition-all mt-4"
            >
              {loading ? 'Locating Record...' : (
                <>
                  <span>Request Return Verification PIN</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div className="p-4 rounded-xl bg-[#E8F2F0] border border-[#D0E2DE] text-center space-y-1.5">
              <KeyRound className="w-7 h-7 text-[#126D65] mx-auto" />
              <div className="text-xs text-[#191D1B] font-bold">Verification PIN Dispatched</div>
              <p className="text-[11px] text-[#68716D]">
                Enter the code sent to <strong className="text-[#191D1B]">{identifier}</strong>.
              </p>
              {testOtpHide && (
                <div className="inline-block mt-1 px-2.5 py-0.5 rounded bg-white text-[11px] text-[#126D65] border border-[#DDE2DE] font-mono">
                  Test OTP: <strong>{testOtpHide}</strong> (or 123456)
                </div>
              )}
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">6-Digit Code</label>
              <input
                type="text"
                maxLength={6}
                required
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                placeholder="123456"
                className="w-full bg-white border border-[#DDE2DE] rounded-lg px-4 py-2.5 text-center text-lg font-mono tracking-widest text-[#191D1B] focus:outline-none focus:border-[#126D65]"
              />
            </div>

            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => setStep('identifier')}
                className="w-1/3 py-2 rounded-lg text-xs font-semibold bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#191D1B]"
              >
                Back
              </button>

              <button
                type="submit"
                disabled={loading}
                className="w-2/3 py-2 rounded-lg font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle flex items-center justify-center gap-2"
              >
                {loading ? 'Restoring...' : 'Verify & Restore'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
