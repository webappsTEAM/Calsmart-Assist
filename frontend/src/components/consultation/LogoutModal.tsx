import React, { useEffect, useState } from 'react';
import { CheckCircle2, Loader2, LogOut, Mail, ShieldCheck, X } from 'lucide-react';
import type { Visitor } from '../../types';

interface LogoutModalProps {
  isOpen: boolean;
  visitor: Visitor;
  onContinueConsultation: () => void;
  onConfirmLogout: (options: { sendReportEmail: boolean }) => Promise<void>;
}

function maskEmailFallback(email?: string): string {
  if (!email || !email.includes('@')) return '';
  const [local, domain] = email.split('@', 2);
  if (local.length <= 2) return `${local[0] || '*'}***@${domain}`;
  return `${local.slice(0, 2)}***${local.slice(-1)}@${domain}`;
}

export const LogoutModal: React.FC<LogoutModalProps> = ({
  isOpen,
  visitor,
  onContinueConsultation,
  onConfirmLogout,
}) => {
  const isVerifiedEmail =
    visitor.visitor_mode !== 'anonymous' &&
    visitor.email_verification_status === 'VERIFIED' &&
    Boolean(visitor.email_masked || visitor.primary_email || visitor.email);

  const displayEmail =
    visitor.primary_email ||
    visitor.email ||
    visitor.email_masked ||
    maskEmailFallback(visitor.primary_email || visitor.email);

  const [sendReportEmail, setSendReportEmail] = useState<boolean>(
    Boolean(visitor.has_email_summary_consent)
  );
  const [submittingAction, setSubmittingAction] = useState<'send' | 'logout' | null>(null);

  useEffect(() => {
    if (isOpen) {
      setSendReportEmail(Boolean(visitor.has_email_summary_consent));
      setSubmittingAction(null);
    }
  }, [isOpen, visitor.has_email_summary_consent]);

  if (!isOpen) return null;

  const isBusy = submittingAction !== null;

  const handleAction = async (sendEmail: boolean) => {
    try {
      setSubmittingAction(sendEmail ? 'send' : 'logout');
      await onConfirmLogout({
        sendReportEmail: isVerifiedEmail ? sendEmail : false,
      });
    } finally {
      setSubmittingAction(null);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/55 backdrop-blur-xs flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="logout-modal-title"
    >
      <div className="w-full max-w-lg bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl overflow-hidden text-[#191D1B]">
        <div className="px-6 py-4 bg-gradient-to-r from-[#05291E] to-[#0D513E] text-white flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <LogOut className="w-5 h-5 text-[#7AE0BC]" />
            <h3 id="logout-modal-title" className="text-base font-bold">
              End your consultation?
            </h3>
          </div>
          <button
            type="button"
            onClick={onContinueConsultation}
            disabled={isBusy}
            aria-label="Close"
            className="p-1.5 rounded-lg text-white/80 hover:text-white hover:bg-white/10 transition-colors cursor-pointer disabled:opacity-50"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-6 space-y-4 text-xs">
          <p className="text-[#4E5954] leading-relaxed text-[13px]">
            Receive a personalized report containing your discussion summary, identified business challenges, suggested solutions and relevant CALDIM products.
          </p>

          {isVerifiedEmail ? (
            <div className="rounded-xl border border-[#CBE2D6] bg-[#F4F9F6] p-4 space-y-3">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2 font-semibold text-[#0B3D2E]">
                  <Mail className="w-4 h-4 text-[#126D65]" />
                  <span>Verified Email Address</span>
                </div>
                <span className="font-mono text-[11px] px-2.5 py-0.5 rounded bg-white border border-[#DDE2DE] text-[#191D1B]">
                  {displayEmail}
                </span>
              </div>

              <label className="flex items-start gap-2.5 cursor-pointer select-none pt-1">
                <input
                  type="checkbox"
                  checked={sendReportEmail}
                  onChange={(e) => setSendReportEmail(e.target.checked)}
                  className="mt-0.5 rounded border-[#9CB8AC] text-[#126D65] focus:ring-[#126D65]"
                />
                <span className="text-[#191D1B] leading-snug">
                  <strong className="font-semibold">
                    I consent to receive my personalized Business Consultation Report PDF at {displayEmail}
                  </strong>
                  <span className="block text-[11px] text-[#5E6763] mt-0.5">
                    Your report will be generated and emailed asynchronously so your kiosk data clears immediately.
                  </span>
                </span>
              </label>
            </div>
          ) : (
            <div className="rounded-xl border border-[#DDE2DE] bg-[#F7F7F4] p-3.5 flex items-start gap-2.5 text-[#5E6763]">
              <ShieldCheck className="w-4 h-4 text-[#126D65] shrink-0 mt-0.5" />
              <div>
                Personalized consultation report emails are delivered only to registered visitors with a verified email address and explicit consent.
              </div>
            </div>
          )}

          <div className="flex flex-col-reverse sm:flex-row items-stretch sm:items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onContinueConsultation}
              disabled={isBusy}
              className="px-3.5 py-2.5 rounded-xl border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-[#191D1B] font-semibold text-xs cursor-pointer disabled:opacity-50"
            >
              Continue Consultation
            </button>

            <button
              type="button"
              onClick={() => handleAction(false)}
              disabled={isBusy}
              className="px-3.5 py-2.5 rounded-xl border border-[#CED7D2] bg-[#F4F6F5] hover:bg-[#E7ECEA] text-[#191D1B] font-semibold text-xs inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              {submittingAction === 'logout' ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Clearing Session...</span>
                </>
              ) : (
                <>
                  <LogOut className="w-3.5 h-3.5" />
                  <span>Logout Without Report</span>
                </>
              )}
            </button>

            {isVerifiedEmail && (
              <button
                type="button"
                onClick={() => handleAction(true)}
                disabled={isBusy || !sendReportEmail}
                title={!sendReportEmail ? 'Check the consent box above to email your consultation report' : undefined}
                className="px-4 py-2.5 rounded-xl bg-[#0B3D2E] hover:bg-[#082E22] text-white font-semibold text-xs inline-flex items-center justify-center gap-2 cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
              >
                {submittingAction === 'send' ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    <span>Queuing Report...</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#7AE0BC]" />
                    <span>Send Report &amp; Logout</span>
                  </>
                )}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
