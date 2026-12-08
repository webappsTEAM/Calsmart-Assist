import React, { useState } from 'react';
import type { GeneratedProposal, Visitor } from '../../types';
import { api } from '../../services/api';
import { 
  FileText, 
  Download, 
  Mail, 
  AlertCircle, 
  Clock, 
  TrendingUp, 
  CheckCircle2
} from 'lucide-react';

interface ProposalModalProps {
  isOpen: boolean;
  onClose: () => void;
  proposal: GeneratedProposal | null;
  visitor: Visitor | null;
  conversationId: string;
}

export const ProposalModal: React.FC<ProposalModalProps> = ({
  isOpen,
  onClose,
  proposal,
  visitor,
  conversationId
}) => {
  const [emailSending, setEmailSending] = useState(false);
  const [emailStatus, setEmailStatus] = useState<{ success?: boolean; message?: string } | null>(null);

  if (!isOpen || !proposal) return null;

  const handleSendEmail = async () => {
    if (!visitor?.email && !visitor?.primary_email) {
      setEmailStatus({ success: false, message: 'No registered email found on profile.' });
      return;
    }
    const targetEmail = visitor.email || visitor.primary_email || '';

    try {
      setEmailSending(true);
      setEmailStatus(null);
      const res = await api.sendProposalEmail(conversationId, targetEmail);
      if (res.success) {
        setEmailStatus({ success: true, message: `Proposal and summary delivered to ${targetEmail} via CALDIM Zoho SMTP.` });
      } else {
        setEmailStatus({ success: false, message: res.message || 'SMTP delivery failed.' });
      }
    } catch (err: any) {
      setEmailStatus({ success: false, message: err.message || 'Email delivery failed.' });
    } finally {
      setEmailSending(false);
    }
  };

  const downloadUrl = api.resolveBackendUrl(
    `${import.meta.env.BASE_URL || '/'}api/v1/proposals/${proposal.id}/download/?token=${encodeURIComponent(proposal.access_token)}`
  );

  return (
    <div className="fixed inset-0 z-50 bg-[#191D1B]/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 md:p-8 space-y-6 shadow-elevated relative">
        <button
          onClick={onClose}
          className="absolute top-6 right-6 w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center text-sm font-bold transition-colors"
        >
          ✕
        </button>

        <div className="flex items-start gap-4">
          <div className="w-11 h-11 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0 border border-[#D0E2DE]">
            <FileText className="w-6 h-6" />
          </div>
          <div>
            <div className="text-[11px] font-bold text-[#126D65] uppercase tracking-wider">Executive Proposal</div>
            <h3 className="text-2xl font-bold text-[#191D1B]">{proposal.title}</h3>
            <p className="text-xs text-[#68716D] mt-0.5">
              Prepared for <strong>{visitor?.full_name}</strong> • {visitor?.company_name} ({visitor?.industry})
            </p>
          </div>
        </div>

        {/* Status Alert */}
        {emailStatus && (
          <div className={`p-3 rounded-lg border flex items-start gap-2.5 text-xs ${
            emailStatus.success 
              ? 'bg-[#EBF5EE] border-[#C5E3D0] text-[#237A52]' 
              : 'bg-[#FDF3F2] border-[#F1B5B2] text-[#B94242]'
          }`}>
            {emailStatus.success ? <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" /> : <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />}
            <span>{emailStatus.message}</span>
          </div>
        )}

        {/* Section 1: Executive Summary */}
        <div className="space-y-1.5 p-4 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
          <h4 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">1. Executive Summary</h4>
          <p className="text-xs text-[#68716D] leading-relaxed">{proposal.executive_summary}</p>
        </div>

        {/* Section 2: Identified Operational Bottleneck */}
        <div className="space-y-1.5 p-4 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
          <h4 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">2. Operational Bottleneck & Business Context</h4>
          <p className="text-xs text-[#68716D] leading-relaxed">{proposal.business_problem}</p>
        </div>

        {/* Section 3: Recommended Architecture */}
        <div className="space-y-1.5 p-4 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]">
          <h4 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">3. Recommended Architecture & Fit</h4>
          <p className="text-xs text-[#68716D] leading-relaxed">{proposal.proposed_solution}</p>
          {proposal.caldim_fit_summary && (
            <p className="text-xs text-[#68716D] leading-relaxed whitespace-pre-line mt-2 pl-3 border-l-2 border-[#126D65]">
              {proposal.caldim_fit_summary}
            </p>
          )}
        </div>

        {/* Section 4: Metrics Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="p-3.5 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] text-center">
            <span className="text-[10px] text-[#68716D] uppercase font-semibold">Deployment Timeline</span>
            <div className="text-sm font-bold text-[#191D1B] mt-1 flex items-center justify-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-[#126D65]" />
              {proposal.implementation_timeline_weeks} Weeks
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] text-center">
            <span className="text-[10px] text-[#68716D] uppercase font-semibold">Indicative Annual TCO</span>
            <div className="text-sm font-bold text-[#126D65] mt-1">
              {proposal.estimated_tco || '₹2,20,000'}
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE] text-center">
            <span className="text-[10px] text-[#68716D] uppercase font-semibold">Projected Payback</span>
            <div className="text-sm font-bold text-[#237A52] mt-1 flex items-center justify-center gap-1.5">
              <TrendingUp className="w-3.5 h-3.5" />
              {proposal.estimated_roi || '~5 Months'}
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="pt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#DDE2DE]">
          <a
            href={downloadUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-white hover:bg-[#F0F2EF] text-[#191D1B] border border-[#DDE2DE] shadow-subtle transition-colors"
          >
            <Download className="w-4 h-4 text-[#126D65]" />
            Download Protected PDF
          </a>

          <div className="flex items-center gap-2">
            <button
              onClick={handleSendEmail}
              disabled={emailSending}
              className="flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle transition-all disabled:opacity-50"
            >
              <Mail className="w-4 h-4" />
              {emailSending ? 'Dispatching via Zoho SMTP...' : 'Email to Me (Official Zoho)'}
            </button>

            <button
              onClick={onClose}
              className="px-3.5 py-2 rounded-lg text-xs font-semibold text-[#68716D] hover:text-[#191D1B]"
            >
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
