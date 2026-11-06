import React, { useState } from 'react';
import { Calendar, CheckCircle2, Clock, FileText, Link2, ArrowRight, ChevronDown, ChevronRight, AlertTriangle, ShieldCheck } from 'lucide-react';
import type { SolutionPresentationTabSpec, RoadmapPhase } from '../../../types';

interface RoadmapTabProps {
  spec: SolutionPresentationTabSpec;
  onSelectPrompt?: (promptText: string) => void;
}

export const RoadmapTab: React.FC<RoadmapTabProps> = ({
  spec,
  onSelectPrompt
}) => {
  const phases: RoadmapPhase[] = spec.phases || [];
  const [expandedPhases, setExpandedPhases] = useState<Record<number, boolean>>(() => {
    const init: Record<number, boolean> = {};
    phases.forEach(p => { init[p.phase_number] = true; });
    return init;
  });

  const togglePhase = (num: number) => {
    setExpandedPhases(prev => ({ ...prev, [num]: !prev[num] }));
  };

  const getStatusBadge = (status?: string) => {
    switch (status) {
      case 'in_progress':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#D97706] bg-[#FFFBEB] px-2 py-0.5 rounded-full border border-[#FDE68A]">
            <Clock className="w-3 h-3" />
            <span>Active Implementation</span>
          </span>
        );
      case 'planned':
      case 'upcoming':
      default:
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#126D65] bg-[#E8F2F0] px-2 py-0.5 rounded-full border border-[#C2DCD7]">
            <Calendar className="w-3 h-3" />
            <span>Planned Phase</span>
          </span>
        );
    }
  };

  return (
    <div className="space-y-4">
      {/* Scope & Grounding Notice Banner */}
      <div className="p-3 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl flex items-start gap-2.5 text-xs text-[#68716D]">
        <ShieldCheck className="w-4 h-4 text-[#126D65] shrink-0 mt-0.5" />
        <div>
          <span className="font-bold text-[#191D1B]">Estimated Engineering Roadmap:</span>{' '}
          Durations and phase boundaries represent consultative implementation estimates tailored to your enterprise scale. Formal delivery schedules are finalized during technical onboarding.
        </div>
      </div>

      {/* Phased Roadmap Cards */}
      <div className="space-y-3">
        {phases.map((phase) => {
          const isExpanded = !!expandedPhases[phase.phase_number];
          return (
            <div
              key={phase.phase_number}
              className="bg-white border border-[#DDE2DE] rounded-xl overflow-hidden shadow-2xs hover:border-[#126D65] transition-all"
            >
              {/* Header */}
              <button
                type="button"
                onClick={() => togglePhase(phase.phase_number)}
                className="w-full px-4 py-3 flex items-center justify-between bg-[#F7F7F4] hover:bg-[#F0F2EF] transition-colors cursor-pointer text-left"
              >
                <div className="flex items-center gap-3">
                  <div className="w-7 h-7 rounded-full bg-[#126D65] text-white flex items-center justify-center text-xs font-bold shrink-0">
                    {phase.phase_number}
                  </div>
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h4 className="text-xs font-bold text-[#191D1B]">{phase.name}</h4>
                      <span className="text-[10px] font-mono text-[#68716D] bg-white border border-[#DDE2DE] px-2 py-0.5 rounded">
                        {phase.duration}
                      </span>
                      {getStatusBadge(phase.status)}
                    </div>
                    {phase.description && (
                      <p className="text-[11px] text-[#68716D] mt-0.5">{phase.description}</p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-1 text-[#68716D]">
                  {isExpanded ? (
                    <ChevronDown className="w-4 h-4" />
                  ) : (
                    <ChevronRight className="w-4 h-4" />
                  )}
                </div>
              </button>

              {/* Expanded Phase Content */}
              {isExpanded && (
                <div className="p-4 bg-white border-t border-[#EAEFED] space-y-3 text-xs">
                  {/* Activities & Deliverables Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {/* Key Activities */}
                    {phase.activities && phase.activities.length > 0 && (
                      <div className="space-y-2 bg-[#FBFBFA] p-3 rounded-lg border border-[#EAEFED]">
                        <span className="font-bold text-[11px] text-[#191D1B] flex items-center gap-1.5">
                          <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
                          Key Operational Activities:
                        </span>
                        <div className="space-y-1">
                          {phase.activities.map((act, idx) => (
                            <div key={idx} className="flex items-start gap-1.5 text-[11px] text-[#4A5550]">
                              <span className="w-1 h-1 rounded-full bg-[#126D65] shrink-0 mt-1.5" />
                              <span>{act}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Deliverables */}
                    {phase.deliverables && phase.deliverables.length > 0 && (
                      <div className="space-y-2 bg-[#E8F2F0]/40 p-3 rounded-lg border border-[#C2DCD7]">
                        <span className="font-bold text-[11px] text-[#104E49] flex items-center gap-1.5">
                          <FileText className="w-3.5 h-3.5 text-[#126D65]" />
                          Milestone Deliverables:
                        </span>
                        <div className="space-y-1">
                          {phase.deliverables.map((del, idx) => (
                            <div key={idx} className="flex items-start gap-1.5 text-[11px] text-[#134E48]">
                              <span className="w-1 h-1 rounded-full bg-[#16A34A] shrink-0 mt-1.5" />
                              <span>{del}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Dependencies & Risks */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-2 border-t border-[#F0F2EF] text-[10px]">
                    <div className="flex items-center gap-3 flex-wrap">
                      {phase.dependencies && phase.dependencies.length > 0 && (
                        <div className="flex items-center gap-1 text-[#68716D]">
                          <Link2 className="w-3 h-3 text-[#126D65]" />
                          <span>Prerequisites: <strong>{phase.dependencies.join(', ')}</strong></span>
                        </div>
                      )}
                      {phase.risks && phase.risks.length > 0 && (
                        <div className="flex items-center gap-1 text-[#B45309]">
                          <AlertTriangle className="w-3 h-3 text-[#D97706]" />
                          <span>Risk Mitigation: <strong>{phase.risks.join(', ')}</strong></span>
                        </div>
                      )}
                    </div>

                    {onSelectPrompt && (
                      <button
                        type="button"
                        onClick={() => onSelectPrompt(`What are the prerequisites, deliverables, and team requirements for ${phase.name}?`)}
                        className="text-[11px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer shrink-0"
                      >
                        <span>Drill down phase</span>
                        <ArrowRight className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Key Architectural Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3.5">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Rollout Strategy Highlights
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
