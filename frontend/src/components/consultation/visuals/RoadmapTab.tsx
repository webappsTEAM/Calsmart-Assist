import React, { useState } from 'react';
import { Calendar, CheckCircle2, Clock, FileText, Link2, ArrowRight, ChevronDown, ChevronRight } from 'lucide-react';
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
      case 'completed':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#16A34A] bg-[#E8F8F0] px-2 py-0.5 rounded-full border border-[#BBF7D0]">
            <CheckCircle2 className="w-3 h-3" />
            <span>Completed</span>
          </span>
        );
      case 'in_progress':
        return (
          <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#D97706] bg-[#FFFBEB] px-2 py-0.5 rounded-full border border-[#FDE68A]">
            <Clock className="w-3 h-3" />
            <span>In Progress</span>
          </span>
        );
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

                <div className="text-[#68716D] shrink-0 pl-2">
                  {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                </div>
              </button>

              {/* Expanded Phase Content */}
              {isExpanded && (
                <div className="p-4 bg-white border-t border-[#EAEFED] space-y-3 text-xs">
                  {/* Activities Checklist */}
                  {phase.activities && phase.activities.length > 0 && (
                    <div className="space-y-1.5">
                      <span className="text-[10px] font-bold text-[#104E49] uppercase tracking-wider block">
                        Core Activities & Milestones:
                      </span>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {phase.activities.map((act, aIdx) => (
                          <div key={aIdx} className="flex items-start gap-2 p-2 rounded-lg bg-[#FBFBFA] border border-[#EAEFED] text-[11px] text-[#323B36]">
                            <span className="w-1.5 h-1.5 rounded-full bg-[#126D65] shrink-0 mt-1.5" />
                            <span className="leading-snug">{act}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Deliverables & Dependencies */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-[#F0F2EF]">
                    {/* Deliverables */}
                    {phase.deliverables && phase.deliverables.length > 0 && (
                      <div className="space-y-1">
                        <span className="text-[10px] font-bold text-[#68716D] uppercase flex items-center gap-1">
                          <FileText className="w-3 h-3 text-[#126D65]" />
                          Deliverables & Signoffs:
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {phase.deliverables.map((deliv, dIdx) => (
                            <span key={dIdx} className="px-2 py-0.5 rounded-md bg-[#E8F2F0] text-[#104E49] text-[10px] font-medium border border-[#C2DCD7]">
                              {deliv}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Dependencies */}
                    {phase.dependencies && phase.dependencies.length > 0 && (
                      <div className="space-y-1">
                        <span className="text-[10px] font-bold text-[#68716D] uppercase flex items-center gap-1">
                          <Link2 className="w-3 h-3 text-[#D97706]" />
                          Prerequisites & Dependencies:
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {phase.dependencies.map((dep, depIdx) => (
                            <span key={depIdx} className="px-2 py-0.5 rounded-md bg-[#FFFBEB] text-[#B45309] text-[10px] font-medium border border-[#FDE68A]">
                              {dep}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Drill-down prompt */}
                  {onSelectPrompt && (
                    <div className="pt-2 border-t border-[#F0F2EF] flex justify-end">
                      <button
                        type="button"
                        onClick={() => onSelectPrompt(`Deep-dive into Phase ${phase.phase_number} (${phase.name}): activities and schedule details`)}
                        className="text-[10px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer"
                      >
                        <span>Drill down into Phase {phase.phase_number} scope</span>
                        <ArrowRight className="w-3 h-3" />
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Key Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Rollout Governance & Best Practices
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

