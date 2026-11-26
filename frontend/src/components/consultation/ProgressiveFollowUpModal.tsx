import React, { useState } from 'react';
import { X, CheckCircle2, ShieldCheck, AlertCircle, Loader2, Mail, UserCheck } from 'lucide-react';
import type { Visitor } from '../../types';
import { api } from '../../services/api';

interface ProgressiveFollowUpModalProps {
  isOpen: boolean;
  onClose: () => void;
  visitor: Visitor;
  conversationId: string;
  discoveredIndustry?: string;
  onUpgraded: (updatedVisitor: Visitor) => void;
}

export const ProgressiveFollowUpModal: React.FC<ProgressiveFollowUpModalProps> = ({
  isOpen,
  onClose,
  visitor,
  conversationId,
  discoveredIndustry,
  onUpgraded,
}) => {
  const [fullName, setFullName] = useState(
    visitor.full_name && visitor.full_name !== 'Expo Visitor' ? visitor.full_name : ''
  );
  const [companyName, setCompanyName] = useState(visitor.company_name || '');
  const [industry, setIndustry] = useState(visitor.industry || discoveredIndustry || '');
  const [designation, setDesignation] = useState(visitor.designation || '');
  const [email, setEmail] = useState(visitor.email || '');
  const [mobile, setMobile] = useState(visitor.mobile || '');
  const [preferredMethod, setPreferredMethod] = useState<'email' | 'mobile'>('email');
  const [consentFollowUp, setConsentFollowUp] = useState(true);
  const [consentEmailSummary, setConsentEmailSummary] = useState(true);
  const [consentMarketing, setConsentMarketing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!fullName.trim()) {
      setError('Please enter your name so our specialist knows who to address.');
      return;
    }
    if (!email.trim() && !mobile.trim()) {
      setError('Please provide an email address or phone number.');
      return;
    }
    if (!consentFollowUp) {
      setError('Please confirm consent for business follow-up before submitting contact details.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await api.upgradeVisitorContact({
        full_name: fullName.trim(),
        company_name: companyName.trim(),
        industry: industry.trim(),
        designation: designation.trim(),
        email: email.trim(),
        mobile: mobile.trim(),
        preferred_contact_method: preferredMethod,
        conversation_id: conversationId,
        consent_storage: true,
        consent_followup: consentFollowUp,
        consent_email: consentEmailSummary,
        consent_marketing: consentMarketing,
        policy_version: 'v1.0_expo_2026',
      });
      if (res.success && res.visitor) {
        onUpgraded(res.visitor);
        onClose();
      }
    } catch (err: any) {
      setError(err?.message || 'Unable to save follow-up preferences right now.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden">
        <div className="bg-[#0B3D2E] text-white px-5 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-white/10 flex items-center justify-center">
              <UserCheck className="w-4 h-4 text-[#A7E6C5]" />
            </div>
            <div>
              <h3 className="text-sm font-bold">Request Tailored CALDIM Business Proposal &amp; Follow-Up</h3>
              <p className="text-[11px] text-white/75">
                Conference Follow-Up — Our engineering solutions team will prepare a formal proposal for your organization
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close follow-up dialog"
            className="w-8 h-8 rounded-lg hover:bg-white/10 flex items-center justify-center cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-3.5 max-h-[82vh] overflow-y-auto">
          {error && (
            <div className="p-3 rounded-lg bg-[#FDF3F2] border border-[#F1B5B2] flex items-start gap-2 text-xs text-[#B94242]">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Full Name *</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Karthik Subramanian"
                className="w-full border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-[#126D65]"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Organization / Company</label>
              <input
                type="text"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                placeholder="e.g. PSG Castings Pvt Ltd"
                className="w-full border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-[#126D65]"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Industry Sector</label>
              <input
                type="text"
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
                placeholder="e.g. Manufacturing / Textiles"
                className="w-full border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-[#126D65]"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Role / Designation</label>
              <input
                type="text"
                value={designation}
                onChange={(e) => setDesignation(e.target.value)}
                placeholder="e.g. Plant Operations Head"
                className="w-full border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-[#126D65]"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">
                Work Email <span className="text-[#126D65] font-normal">(recommended)</span>
              </label>
              <div className="relative">
                <Mail className="w-3.5 h-3.5 text-[#8E9893] absolute left-3 top-2.5" />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  className="w-full border border-[#DDE2DE] rounded-lg pl-8 pr-3 py-2 text-xs focus:outline-none focus:border-[#126D65]"
                />
              </div>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Phone Number (Optional)</label>
              <input
                type="tel"
                value={mobile}
                onChange={(e) => setMobile(e.target.value)}
                placeholder="+91 98XXXXXXXX"
                className="w-full border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-[#126D65]"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Preferred Contact Method</label>
            <div className="flex gap-2">
              {(['email', 'mobile'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setPreferredMethod(m)}
                  className={`flex-1 py-2 px-3 rounded-lg border text-xs font-semibold cursor-pointer ${
                    preferredMethod === m
                      ? 'bg-[#E9F5EE] border-[#0B3D2E] text-[#0B3D2E]'
                      : 'bg-white border-[#DDE2DE] text-[#4E5A54]'
                  }`}
                >
                  {m === 'email' ? 'Email Summary & Follow-Up' : 'Phone Call Follow-Up'}
                </button>
              ))}
            </div>
          </div>

          <div className="p-3 rounded-xl bg-[#F6F8F6] border border-[#DDE2DE] space-y-2 text-[11px] text-[#4E5A54]">
            <div className="flex items-center gap-1.5 font-semibold text-[#0B3D2E]">
              <ShieldCheck className="w-3.5 h-3.5 text-[#126D65]" />
              <span>Privacy &amp; Explicit Consent Notice (v1.0)</span>
            </div>
            <label className="flex items-start gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={consentFollowUp}
                onChange={(e) => setConsentFollowUp(e.target.checked)}
                className="mt-0.5 accent-[#0B3D2E]"
              />
              <span>
                I consent for CALDIM Engineering specialists to contact me regarding the operational solutions discussed today.
              </span>
            </label>
            <label className="flex items-start gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={consentEmailSummary}
                onChange={(e) => setConsentEmailSummary(e.target.checked)}
                className="mt-0.5 accent-[#0B3D2E]"
              />
              <span>Send me a tailored consultation summary &amp; proposal when requested (after email verification).</span>
            </label>
            <label className="flex items-start gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={consentMarketing}
                onChange={(e) => setConsentMarketing(e.target.checked)}
                className="mt-0.5 accent-[#0B3D2E]"
              />
              <span>Optional: Receive occasional CALDIM product release notes (you may opt out anytime).</span>
            </label>
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="min-h-[40px] px-4 py-2 rounded-lg border border-[#DDE2DE] text-xs font-semibold text-[#4E5A54] hover:bg-[#F3F6F3] cursor-pointer"
            >
              Continue Without Sharing
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="min-h-[40px] px-5 py-2 rounded-lg bg-[#0B3D2E] hover:bg-[#0D4A38] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Saving...</span>
                </>
              ) : (
                <>
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>Save Follow-Up Preferences</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

