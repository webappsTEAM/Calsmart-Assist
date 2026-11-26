import React, { useState } from 'react';
import type { ProductRecommendation } from '../../types';
import { api } from '../../services/api';
import { 
  CheckCircle2, 
  AlertTriangle, 
  Calendar, 
  HelpCircle, 
  ArrowRight, 
  Sparkles,
  Check
} from 'lucide-react';

interface RecommendationCardProps {
  rec: ProductRecommendation;
  conversationId: string;
}

export const RecommendationCard: React.FC<RecommendationCardProps> = ({ rec, conversationId }) => {
  const [demoRequested, setDemoRequested] = useState(false);
  const [loading, setLoading] = useState(false);

  const getFitBadge = (classification: string) => {
    switch (classification) {
      case 'direct_fit':
        return {
          label: 'Direct Fit (Verified)',
          style: 'bg-[#E8F2F0] text-[#126D65] border-[#D0E2DE]',
          icon: <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
        };
      case 'fit_with_customization':
        return {
          label: 'Fit with Customization',
          style: 'bg-[#EFF6F8] text-[#0E7490] border-[#CCE7EE]',
          icon: <Sparkles className="w-3.5 h-3.5 text-[#0E7490]" />
        };
      case 'partial_fit':
        return {
          label: 'Partial Fit',
          style: 'bg-[#FDF6E2] text-[#A66A18] border-[#F7E5B5]',
          icon: <AlertTriangle className="w-3.5 h-3.5 text-[#A66A18]" />
        };
      case 'supporting_product':
        return {
          label: 'Supporting Product',
          style: 'bg-[#F0FDF4] text-[#15803D] border-[#DCFCE7]',
          icon: <Check className="w-3.5 h-3.5 text-[#15803D]" />
        };
      case 'not_suitable':
      case 'no_appropriate_fit':
        return {
          label: 'Not Suitable (Gaps)',
          style: 'bg-[#FEF2F2] text-[#B91C1C] border-[#FEE2E2]',
          icon: <AlertTriangle className="w-3.5 h-3.5 text-[#B91C1C]" />
        };
      case 'insufficient_documentation':
        return {
          label: 'Insufficient Documentation',
          style: 'bg-[#F8FAFC] text-[#64748B] border-[#E2E8F0]',
          icon: <HelpCircle className="w-3.5 h-3.5 text-[#64748B]" />
        };
      case 'future_planned':
        return {
          label: 'Planned Capability',
          style: 'bg-[#F5F3FF] text-[#6D28D9] border-[#DDD6FE]',
          icon: <Calendar className="w-3.5 h-3.5 text-[#6D28D9]" />
        };
      default:
        return {
          label: 'Alternative Needed',
          style: 'bg-[#F0F2EF] text-[#68716D] border-[#DDE2DE]',
          icon: <HelpCircle className="w-3.5 h-3.5 text-[#68716D]" />
        };
    }
  };

  const badge = getFitBadge(rec.fit_classification);

  const handleRequestDemo = async () => {
    try {
      setLoading(true);
      await api.requestDemo(conversationId, rec.product_name, 'During PSG Alumni Expo 2026');
      setDemoRequested(true);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="my-3 rounded-xl bg-white border border-[#DDE2DE] p-4 md:p-5 shadow-subtle space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EAEFED] pb-3">
        <div>
          <span className="text-[11px] font-bold text-[#126D65] uppercase tracking-wider">Solution Assessment</span>
          <h4 className="text-base font-bold text-[#191D1B] mt-0.5">{rec.product_name}</h4>
        </div>

        <div className={`flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-semibold border ${badge.style}`}>
          {badge.icon}
          <span>{badge.label}</span>
        </div>
      </div>

      <p className="text-xs text-[#68716D] leading-relaxed">
        {rec.rationale}
      </p>

      {rec.evidence_points && rec.evidence_points.length > 0 && (
        <div className="space-y-1.5 pt-1">
          <div className="text-[11px] font-bold text-[#191D1B]">Verified System Evidence:</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
            {rec.evidence_points.map((pt, i) => (
              <div key={i} className="flex items-start gap-1.5 text-[11px] text-[#68716D]">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65] shrink-0 mt-0.5" />
                <span>{pt}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {rec.gaps && rec.gaps.length > 0 && (
        <div className="p-2.5 rounded-lg bg-[#FDF6E2] border border-[#F7E5B5] space-y-1">
          <div className="text-[11px] font-bold text-[#A66A18] flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5" />
            Boundary / Customization Needed:
          </div>
          {rec.gaps.map((gap, i) => (
            <div key={i} className="text-[11px] text-[#68716D] pl-4">
              • {gap}
            </div>
          ))}
        </div>
      )}

      <div className="pt-2 flex items-center justify-between border-t border-[#EAEFED]">
        <span className="text-[11px] text-[#68716D] font-medium">
          Evidence Confidence: <strong className="text-[#191D1B]">{Math.round((rec.confidence_score || 0.9) * 100)}%</strong>
        </span>

        {demoRequested ? (
          <span className="flex items-center gap-1 text-xs text-[#237A52] font-semibold bg-[#EBF5EE] px-3 py-1.5 rounded-lg border border-[#C5E3D0]">
            <Check className="w-3.5 h-3.5" /> Demo Scheduled with Staff
          </span>
        ) : (
          <button
            onClick={handleRequestDemo}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle transition-all"
          >
            {loading ? 'Scheduling...' : (
              <>
                <span>Request Live Demo</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </>
            )}
          </button>
        )}
      </div>
    </div>
  );
};
