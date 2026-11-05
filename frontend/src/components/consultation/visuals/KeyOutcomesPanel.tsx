import React from 'react';
import { TrendingUp, ShieldCheck } from 'lucide-react';

interface KeyOutcomesPanelProps {
  metrics?: Array<{
    label: string;
    value: string;
    change?: string;
    source?: string;
  }>;
  title?: string;
}

export const KeyOutcomesPanel: React.FC<KeyOutcomesPanelProps> = ({
  metrics,
  title = "Verified Key Operational Outcomes"
}) => {
  if (!metrics || metrics.length === 0) return null;

  return (
    <div className="bg-[#F7F7F4] border border-[#EAEFED] rounded-xl p-3.5 space-y-2.5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#104E49]">
          <TrendingUp className="w-3.5 h-3.5 text-[#126D65]" />
          <span>{title}</span>
        </div>
        <div className="flex items-center gap-1 text-[10px] text-[#8E9893] font-medium">
          <ShieldCheck className="w-3 h-3 text-[#126D65]" />
          <span>Evidence-Based Projections</span>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        {metrics.map((m, idx) => (
          <div
            key={idx}
            className="p-2.5 rounded-lg bg-white border border-[#DDE2DE] space-y-1 shadow-2xs hover:border-[#C2DCD7] transition-colors"
          >
            <span className="text-[10px] font-medium text-[#68716D] block truncate" title={m.label}>
              {m.label}
            </span>
            <div className="flex items-baseline justify-between gap-1.5">
              <span className="text-base font-extrabold text-[#191D1B] tracking-tight">{m.value}</span>
              {m.change && (
                <span className="text-[10px] font-bold text-[#16A34A] bg-[#E8F8F0] px-1.5 py-0.5 rounded shrink-0">
                  {m.change}
                </span>
              )}
            </div>
            {m.source && (
              <span className="text-[9px] text-[#8E9893] block truncate italic" title={m.source}>
                Source: {m.source}
              </span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

