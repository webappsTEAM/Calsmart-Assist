import React from 'react';
import { Sparkles, ArrowRight } from 'lucide-react';

interface ContextualFollowUpsProps {
  followUps?: string[];
  onSelectPrompt?: (promptText: string) => void;
  title?: string;
}

export const ContextualFollowUps: React.FC<ContextualFollowUpsProps> = ({
  followUps,
  onSelectPrompt,
  title = "Explore Solution Dimensions:"
}) => {
  if (!followUps || followUps.length === 0) return null;

  return (
    <div className="pt-2 border-t border-[#EAEFED] space-y-2">
      <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#68716D]">
        <Sparkles className="w-3.5 h-3.5 text-[#126D65]" />
        <span>{title}</span>
      </div>
      <div className="flex flex-wrap gap-2">
        {followUps.map((q, idx) => (
          <button
            key={idx}
            type="button"
            onClick={() => onSelectPrompt && onSelectPrompt(q)}
            className="px-3 py-1.5 rounded-lg bg-[#F0F2EF] hover:bg-[#E8F2F0] border border-[#DDE2DE] hover:border-[#126D65] text-[#191D1B] hover:text-[#104E49] text-xs font-medium transition-all flex items-center gap-1.5 shadow-2xs hover:shadow-xs group cursor-pointer"
          >
            <span>{q}</span>
            <ArrowRight className="w-3 h-3 text-[#68716D] group-hover:text-[#126D65] group-hover:translate-x-0.5 transition-transform" />
          </button>
        ))}
      </div>
    </div>
  );
};

