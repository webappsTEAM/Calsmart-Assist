import React from 'react';
import { Boxes, ArrowRight, CheckCircle2, Link2, Download, Upload } from 'lucide-react';
import type { SolutionPresentationTabSpec, FeatureGroup } from '../../../types';

interface FeaturesTabProps {
  spec: SolutionPresentationTabSpec;
  onSelectPrompt?: (promptText: string) => void;
}

export const FeaturesTab: React.FC<FeaturesTabProps> = ({
  spec,
  onSelectPrompt
}) => {
  const groups: FeatureGroup[] = spec.feature_groups || [];

  return (
    <div className="space-y-4">
      {groups.map((group, gIdx) => (
        <div key={gIdx} className="space-y-2.5">
          {/* Category Header */}
          <div className="flex items-center gap-2 text-xs font-bold text-[#104E49] border-b border-[#EAEFED] pb-1.5">
            <Boxes className="w-4 h-4 text-[#126D65]" />
            <span>{group.category}</span>
          </div>

          {/* Features Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {group.features.map((feat, fIdx) => (
              <div
                key={fIdx}
                className="bg-white border border-[#DDE2DE] rounded-xl p-4 space-y-3 hover:border-[#126D65] transition-all shadow-2xs flex flex-col justify-between"
              >
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-xs font-bold text-[#191D1B] leading-snug">{feat.name}</h4>
                    <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-[#E8F2F0] text-[#104E49] border border-[#C2DCD7] shrink-0">
                      {feat.module}
                    </span>
                  </div>

                  <p className="text-[11px] text-[#4A5550] leading-relaxed">
                    {feat.purpose}
                  </p>
                </div>

                {/* Structured Metadata (Inputs, Outputs, Dependencies) */}
                <div className="space-y-2 pt-2.5 border-t border-[#F0F2EF] text-[10px]">
                  {feat.inputs && feat.inputs.length > 0 && (
                    <div className="flex items-start gap-1.5">
                      <Upload className="w-3 h-3 text-[#0284C7] shrink-0 mt-0.5" />
                      <div className="flex flex-wrap gap-1">
                        <span className="font-semibold text-[#68716D]">Inputs:</span>
                        {feat.inputs.map((inp, idx) => (
                          <span key={idx} className="px-1.5 py-0.2 rounded bg-[#F0F9FF] text-[#0369A1] border border-[#BAE6FD]">
                            {inp}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {feat.outputs && feat.outputs.length > 0 && (
                    <div className="flex items-start gap-1.5">
                      <Download className="w-3 h-3 text-[#16A34A] shrink-0 mt-0.5" />
                      <div className="flex flex-wrap gap-1">
                        <span className="font-semibold text-[#68716D]">Outputs:</span>
                        {feat.outputs.map((out, idx) => (
                          <span key={idx} className="px-1.5 py-0.2 rounded bg-[#F0FDF4] text-[#15803D] border border-[#BBF7D0]">
                            {out}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {feat.dependencies && feat.dependencies.length > 0 && (
                    <div className="flex items-start gap-1.5">
                      <Link2 className="w-3 h-3 text-[#D97706] shrink-0 mt-0.5" />
                      <div className="flex flex-wrap gap-1">
                        <span className="font-semibold text-[#68716D]">Depends on:</span>
                        {feat.dependencies.map((dep, idx) => (
                          <span key={idx} className="px-1.5 py-0.2 rounded bg-[#FFFBEB] text-[#B45309] border border-[#FDE68A]">
                            {dep}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {onSelectPrompt && (
                    <div className="pt-1 flex justify-end">
                      <button
                        type="button"
                        onClick={() => onSelectPrompt(`Explain technical implementation and integration for feature: ${feat.name}`)}
                        className="text-[11px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer"
                      >
                        <span>Ask AI about this feature</span>
                        <ArrowRight className="w-3 h-3" />
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}

      {/* Key Architectural Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3.5">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Feature Matrix Highlights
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
