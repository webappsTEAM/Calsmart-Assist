import React from 'react';
import { 
  TrendingUp, 
  ShieldCheck, 
  Target, 
  Clock, 
  AlertOctagon, 
  Zap, 
  CheckCircle2 
} from 'lucide-react';

interface KeyOutcomesPanelProps {
  metrics?: Array<{
    label: string;
    value: string;
    change?: string;
    source?: string;
    evidence_type?: string;
    evidence_label?: string;
  }>;
  title?: string;
}

export const KeyOutcomesPanel: React.FC<KeyOutcomesPanelProps> = ({
  metrics,
  title = "Evidence-Based Operational Projections"
}) => {
  if (!metrics || metrics.length === 0) return null;

  const getMetricIcon = (label: string, idx: number) => {
    const l = label.toLowerCase();
    if (l.includes('accuracy') || idx === 0) return <Target className="w-4 h-4 text-emerald-600" />;
    if (l.includes('time') || l.includes('cycle') || idx === 1) return <Clock className="w-4 h-4 text-blue-600" />;
    if (l.includes('incident') || l.includes('stockout') || l.includes('fail') || idx === 2) return <AlertOctagon className="w-4 h-4 text-amber-600" />;
    return <TrendingUp className="w-4 h-4 text-teal-600" />;
  };

  const getEvidenceBadge = (type?: string, label?: string) => {
    if (!type && !label) return null;
    const isBenchmark = type === 'source_supported_benchmark' || (label && label.includes('Benchmark'));
    const isVerified = type === 'verified_actual' || (label && label.includes('Verified'));
    return (
      <span className={`text-[9px] px-1.5 py-0.2 rounded font-medium block truncate mt-0.5 border ${
        isVerified
          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
          : isBenchmark
          ? 'bg-blue-50 text-blue-700 border-blue-200'
          : 'bg-amber-50 text-amber-700 border-amber-200'
      }`}>
        {label || (isBenchmark ? 'Industry Benchmark' : 'Estimated Projection')}
      </span>
    );
  };

  return (
    <div className="bg-[#F7F7F4] border border-[#EAEFED] rounded-xl p-3.5 space-y-2.5">
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        {metrics.map((m, idx) => (
          <div
            key={idx}
            className="p-3 rounded-xl bg-white border border-[#DDE2DE] space-y-1.5 shadow-2xs hover:border-[#C2DCD7] transition-colors flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center gap-1.5">
                <div className="w-5 h-5 rounded-md bg-[#F0F4F2] flex items-center justify-center shrink-0">
                  {getMetricIcon(m.label, idx)}
                </div>
                <span className="text-[11px] font-semibold text-[#68716D] truncate" title={m.label}>
                  {m.label}
                </span>
              </div>

              <div className="flex items-baseline justify-between gap-1.5 pt-1">
                <span className="text-base sm:text-lg font-black text-[#191D1B] tracking-tight">{m.value}</span>
                {m.change && (
                  <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded shrink-0">
                    {m.change}
                  </span>
                )}
              </div>
            </div>

            <div>
              {getEvidenceBadge(m.evidence_type, m.evidence_label)}
              {m.source && (
                <span className="text-[9px] text-[#8E9893] block truncate italic mt-0.5" title={m.source}>
                  {m.source}
                </span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

