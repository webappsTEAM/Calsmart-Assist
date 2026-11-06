import React from 'react';
import { User, AlertTriangle, CheckCircle2, ArrowRight, Network, Sparkles, TrendingUp } from 'lucide-react';
import type { SolutionPresentationTabSpec, UseCaseScenario } from '../../../types';

interface UseCasesTabProps {
  spec: SolutionPresentationTabSpec;
  onSelectPrompt?: (promptText: string) => void;
}

export const UseCasesTab: React.FC<UseCasesTabProps> = ({
  spec,
  onSelectPrompt
}) => {
  const scenarios: UseCaseScenario[] = spec.scenarios || [];

  return (
    <div className="space-y-4">
      {scenarios.map((scenario, idx) => (
        <div
          key={idx}
          className="bg-white border border-[#DDE2DE] rounded-xl p-4 sm:p-5 space-y-3.5 shadow-2xs hover:border-[#126D65] transition-all"
        >
          {/* Header: Actor & Badge */}
          <div className="flex items-center justify-between pb-2.5 border-b border-[#F0F2EF]">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-full bg-[#E8F2F0] border border-[#C2DCD7] flex items-center justify-center text-[#126D65]">
                <User className="w-4 h-4" />
              </div>
              <div>
                <h4 className="text-xs font-bold text-[#191D1B]">{scenario.actor}</h4>
                <span className="text-[10px] text-[#68716D]">Operational Stakeholder</span>
              </div>
            </div>

            {scenario.role_badge && (
              <span className="text-[10px] font-semibold px-2.5 py-0.5 rounded-full bg-[#E8F2F0] text-[#104E49] border border-[#C2DCD7]">
                {scenario.role_badge}
              </span>
            )}
          </div>

          {/* Side-by-side Problem & Proposed Process */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            {/* Existing Problem */}
            <div className="p-3.5 rounded-xl bg-[#FDF3F2] border border-[#F1B5B2] space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-[#B91C1C] text-[11px]">
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>Existing Operational Friction:</span>
              </div>
              <p className="text-[11px] text-[#7F1D1D] leading-relaxed">
                {scenario.existing_problem}
              </p>
            </div>

            {/* Proposed Process */}
            <div className="p-3.5 rounded-xl bg-[#E8F2F0] border border-[#C2DCD7] space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-[#104E49] text-[11px]">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
                <span>Proposed Automated Process:</span>
              </div>
              <p className="text-[11px] text-[#134E48] leading-relaxed">
                {scenario.proposed_process}
              </p>
            </div>
          </div>

          {/* System Interaction Stream */}
          {scenario.system_interaction && (
            <div className="p-3 rounded-lg bg-[#F7F7F4] border border-[#EAEFED] space-y-1">
              <span className="text-[10px] font-bold text-[#68716D] uppercase tracking-wider flex items-center gap-1">
                <Network className="w-3 h-3 text-[#126D65]" />
                Technical Interaction Flow:
              </span>
              <p className="text-[11px] font-mono text-[#191D1B] bg-white p-2 rounded border border-[#EAEFED]">
                {scenario.system_interaction}
              </p>
            </div>
          )}

          {/* Expected Outcome */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-2 border-t border-[#F0F2EF]">
            <div className="flex items-start gap-1.5 text-xs text-[#16A34A]">
              <TrendingUp className="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span className="text-[11px] font-medium leading-snug">
                <strong className="font-bold text-[#191D1B]">Expected Impact:</strong> {scenario.expected_outcome}
              </span>
            </div>

            {onSelectPrompt && (
              <button
                type="button"
                onClick={() => onSelectPrompt(`How does CALDIM solve the use case for ${scenario.actor}?`)}
                className="text-[11px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer shrink-0"
              >
                <span>Drill down use case</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            )}
          </div>
        </div>
      ))}

      {/* Key Architectural Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3.5">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Business Value Projections
          </div>
          <div className="space-y-1">
            {spec.key_takeaways.map((point, idx) => (
              <div key={idx} className="flex items-start gap-2 text-xs text-[#4A5550]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#126D65] shrink-0 mt-1.5" />
                <span className="leading-snug">{point}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
