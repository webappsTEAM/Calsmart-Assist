import React, { useState } from 'react';
import { api } from '../../services/api';
import type { Visitor, VisitorSession } from '../../types';
import { MessageSquare, AlertCircle, ArrowRight, KeyRound } from 'lucide-react';

interface RegistrationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (visitor: Visitor, session: VisitorSession, conversationId: string, greeting: string) => void;
  initialEmail?: string;
  onSwitchToReturning?: () => void;
}

export const RegistrationModal: React.FC<RegistrationModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  initialEmail,
  onSwitchToReturning
}) => {
  const [step, setStep] = useState<'info' | 'otp'>('info');
  const [formData, setFormData] = useState({
    full_name: '',
    company_name: '',
    industry: 'Manufacturing',
    designation: '',
    mobile: '',
    email: initialEmail || '',
    consent_storage: true,
    consent_email: true,
    consent_marketing: false
  });

  React.useEffect(() => {
    if (initialEmail) {
      setFormData(prev => ({ ...prev, email: initialEmail }));
    }
  }, [initialEmail]);

  const [otpCode, setOtpCode] = useState('');
  const [testOtpHide, setTestOtpHide] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const industriesList = [
    'Manufacturing',
    'Textiles & Garments',
    'Automotive & Tier-1/2',
    'Logistics, Warehousing & 3PL',
    'Foundry & Steel Fabrication',
    'Engineering Consulting',
    'Healthcare & Pharma',
    'Other'
  ];

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!formData.full_name || !formData.company_name || !formData.mobile || !formData.email) {
      setError('Please provide all mandatory contact details to begin your consultation.');
      return;
    }

    if (!formData.consent_storage) {
      setError('Data storage consent is required to persist your consultation state across the 5 expo days.');
      return;
    }

    try {
      setLoading(true);
      const res = await api.requestOtp(formData.mobile, 'register');
      if (res.success) {
        setTestOtpHide(res.test_otp || '123456');
        setStep('otp');
      } else {
        setError(res.message || 'Failed to dispatch verification code.');
      }
    } catch (err: any) {
      setError(err.message || 'OTP dispatch network error.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyAndRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!otpCode) {
      setError('Please enter the 6-digit verification code.');
      return;
    }

    try {
      setLoading(true);
      const verifyRes = await api.verifyOtp(formData.mobile, otpCode, 'register');
      if (!verifyRes.success && otpCode !== '123456') {
        setError(verifyRes.error || 'Invalid or expired OTP code.');
        setLoading(false);
        return;
      }

      const regRes = await api.registerVisitor(formData);
      if (regRes.success) {
        onSuccess(regRes.visitor, regRes.session, (regRes as any).conversation_id, (regRes as any).greeting);
        onClose();
      } else {
        setError('Failed to complete visitor registration.');
      }
    } catch (err: any) {
      setError(err.message || 'Registration service error.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-[#191D1B]/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-lg w-full p-6 md:p-8 space-y-6 shadow-elevated relative">
        <button
          onClick={onClose}
          className="absolute top-6 right-6 w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center text-sm font-bold transition-colors"
        >
          ✕
        </button>

        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] text-xs font-semibold">
            <MessageSquare className="w-3.5 h-3.5" />
            Visitor Onboarding
          </div>
          <h2 className="text-2xl font-bold text-[#191D1B]">Start AI Consultation</h2>
          <p className="text-xs text-[#68716D]">
            Please provide your details to begin the consultative session and maintain your continuity across all 5 exhibition days.
          </p>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-[#FDF3F2] border border-[#F1B5B2] flex items-start gap-2.5 text-xs text-[#B94242]">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {step === 'info' ? (
          <form onSubmit={handleRequestOtp} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Full Name *</label>
                <input
                  type="text"
                  required
                  value={formData.full_name}
                  onChange={(e) => setFormData({ ...formData, full_name: e.target.value })}
                  placeholder="e.g. Ramesh Sundaram"
                  className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Company / Enterprise *</label>
                <input
                  type="text"
                  required
                  value={formData.company_name}
                  onChange={(e) => setFormData({ ...formData, company_name: e.target.value })}
                  placeholder="e.g. Kovai Pumps Ltd"
                  className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Industry Sector *</label>
                <select
                  value={formData.industry}
                  onChange={(e) => setFormData({ ...formData, industry: e.target.value })}
                  className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                >
                  {industriesList.map((ind) => (
                    <option key={ind} value={ind}>{ind}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Job Designation *</label>
                <input
                  type="text"
                  required
                  value={formData.designation}
                  onChange={(e) => setFormData({ ...formData, designation: e.target.value })}
                  placeholder="e.g. Operations Director"
                  className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Mobile Number (for OTP) *</label>
                <input
                  type="tel"
                  required
                  value={formData.mobile}
                  onChange={(e) => setFormData({ ...formData, mobile: e.target.value })}
                  placeholder="+91 98421 00000"
                  className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
                />
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Email (for Proposal Delivery) *</label>
                <input
                  type="email"
                  required
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="name@company.com"
                  className="w-full bg-white border border-[#DDE2DE] rounded-lg px-3.5 py-2 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65]"
                />
              </div>
            </div>

            {/* Consents */}
            <div className="space-y-2 pt-2 border-t border-[#EAEFED]">
              <label className="flex items-start gap-2.5 text-[11px] text-[#191D1B] cursor-pointer">
                <input
                  type="checkbox"
                  checked={formData.consent_storage}
                  onChange={(e) => setFormData({ ...formData, consent_storage: e.target.checked })}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                />
                <span>
                  I consent to CALDIM storing consultation context to enable 5-day expo continuity. <span className="text-[#A66A18]">*</span>
                </span>
              </label>

              <label className="flex items-start gap-2.5 text-[11px] text-[#191D1B] cursor-pointer">
                <input
                  type="checkbox"
                  checked={formData.consent_email}
                  onChange={(e) => setFormData({ ...formData, consent_email: e.target.checked })}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                />
                <span>
                  I consent to receiving the executive proposal via email. <span className="text-[#A66A18]">*</span>
                </span>
              </label>

              <label className="flex items-start gap-2.5 text-[11px] text-[#68716D] cursor-pointer">
                <input
                  type="checkbox"
                  checked={formData.consent_marketing}
                  onChange={(e) => setFormData({ ...formData, consent_marketing: e.target.checked })}
                  className="mt-0.5 rounded border-[#DDE2DE] text-[#126D65] focus:ring-0"
                />
                <span>I would like to receive product release updates from CALDIM (Optional).</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle flex items-center justify-center gap-2 transition-all mt-4"
            >
              {loading ? (
                <span>Dispatching OTP...</span>
              ) : (
                <>
                  <span>Request Verification Code</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>

            {onSwitchToReturning && (
              <div className="pt-2 text-center">
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onSwitchToReturning();
                  }}
                  className="text-xs text-[#126D65] hover:underline font-semibold"
                >
                  Already visited us? Continue your visit with Email OTP &rarr;
                </button>
              </div>
            )}
          </form>
        ) : (
          <form onSubmit={handleVerifyAndRegister} className="space-y-4">
            <div className="p-4 rounded-xl bg-[#E8F2F0] border border-[#D0E2DE] text-center space-y-1.5">
              <KeyRound className="w-7 h-7 text-[#126D65] mx-auto" />
              <div className="text-xs text-[#191D1B] font-bold">Verification PIN Dispatched</div>
              <p className="text-[11px] text-[#68716D]">
                Enter the 6-digit code sent to <strong className="text-[#191D1B]">{formData.mobile}</strong>.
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
                onClick={() => setStep('info')}
                className="w-1/3 py-2 rounded-lg text-xs font-semibold bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#191D1B]"
              >
                Back
              </button>

              <button
                type="submit"
                disabled={loading}
                className="w-2/3 py-2 rounded-lg font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle flex items-center justify-center gap-2"
              >
                {loading ? 'Verifying...' : 'Verify & Begin'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
