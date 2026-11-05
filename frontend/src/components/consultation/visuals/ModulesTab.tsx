import React, { useState, useMemo } from 'react';
import { ChevronDown, ChevronRight, Search, Boxes, Folder, FolderOpen, ArrowRight, CheckCircle2 } from 'lucide-react';
import type { SolutionPresentationTabSpec, ModulePillar } from '../../../types';

interface ModulesTabProps {
  spec: SolutionPresentationTabSpec;
  onSelectPrompt?: (promptText: string) => void;
}

export const ModulesTab: React.FC<ModulesTabProps> = ({
  spec,
  onSelectPrompt
}) => {
  const pillars: ModulePillar[] = spec.pillars || [];
  const [expandedPillars, setExpandedPillars] = useState<Record<string, boolean>>(() => {
    // Expand all by default
    const init: Record<string, boolean> = {};
    pillars.forEach(p => { init[p.id] = true; });
    return init;
  });
  const [searchQuery, setSearchQuery] = useState('');

  const togglePillar = (id: string) => {
    setExpandedPillars(prev => ({ ...prev, [id]: !prev[id] }));
  };

  const expandAll = () => {
    const all: Record<string, boolean> = {};
    pillars.forEach(p => { all[p.id] = true; });
    setExpandedPillars(all);
  };

  const collapseAll = () => {
    setExpandedPillars({});
  };

  // Filtered pillars based on search
  const filteredPillars = useMemo(() => {
    if (!searchQuery.trim()) return pillars;
    const q = searchQuery.toLowerCase();
    return pillars.map(p => {
      const matchPillar = p.name.toLowerCase().includes(q) || (p.description && p.description.toLowerCase().includes(q));
      const filteredSubs = p.submodules.filter(
        s => s.name.toLowerCase().includes(q) || (s.details && s.details.toLowerCase().includes(q))
      );
      if (matchPillar || filteredSubs.length > 0) {
        return {
          ...p,
          submodules: matchPillar ? p.submodules : filteredSubs
        };
      }
      return null;
    }).filter(Boolean) as ModulePillar[];
  }, [pillars, searchQuery]);

  return (
    <div className="space-y-4">
      {/* Search and Expand/Collapse Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3">
        <div className="relative flex-1 max-w-sm">
          <Search className="w-3.5 h-3.5 text-[#8E9893] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search enterprise modules & capabilities..."
            className="w-full pl-8 pr-3 py-1.5 text-xs bg-white border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] text-[#191D1B]"
          />
        </div>

        <div className="flex items-center gap-1.5 shrink-0 self-end sm:self-auto">
          <button
            type="button"
            onClick={expandAll}
            className="px-2.5 py-1 text-[11px] font-medium text-[#68716D] hover:text-[#191D1B] bg-white border border-[#DDE2DE] rounded-md hover:bg-[#F0F2EF] cursor-pointer"
          >
            Expand All
          </button>
          <button
            type="button"
            onClick={collapseAll}
            className="px-2.5 py-1 text-[11px] font-medium text-[#68716D] hover:text-[#191D1B] bg-white border border-[#DDE2DE] rounded-md hover:bg-[#F0F2EF] cursor-pointer"
          >
            Collapse All
          </button>
        </div>
      </div>

      {/* Module Pillars Hierarchy Tree */}
      <div className="space-y-3">
        {filteredPillars.map((pillar) => {
          const isExpanded = !!expandedPillars[pillar.id];
          return (
            <div
              key={pillar.id}
              className="bg-white border border-[#DDE2DE] rounded-xl overflow-hidden shadow-2xs hover:border-[#C2DCD7] transition-all"
            >
              {/* Pillar Header Bar */}
              <button
                type="button"
                onClick={() => togglePillar(pillar.id)}
                className="w-full px-4 py-3 flex items-center justify-between bg-[#F7F7F4] hover:bg-[#F0F2EF] transition-colors cursor-pointer text-left"
              >
                <div className="flex items-center gap-2.5">
                  <div className="p-1 rounded-md bg-white border border-[#DDE2DE] text-[#126D65]">
                    {isExpanded ? <FolderOpen className="w-4 h-4" /> : <Folder className="w-4 h-4" />}
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-[#191D1B]">{pillar.name}</span>
                      {pillar.badge && (
                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-[#E8F2F0] text-[#104E49] border border-[#C2DCD7]">
                          {pillar.badge}
                        </span>
                      )}
                    </div>
                    {pillar.description && (
                      <p className="text-[11px] text-[#68716D] mt-0.5">{pillar.description}</p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2 text-[#68716D]">
                  <span className="text-[11px] font-mono font-medium hidden sm:inline">
                    {pillar.submodules.length} submodules
                  </span>
                  {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                </div>
              </button>

              {/* Submodules Grid */}
              {isExpanded && (
                <div className="p-3 sm:p-4 bg-white grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2.5 border-t border-[#EAEFED]">
                  {pillar.submodules.map((sub, sIdx) => (
                    <div
                      key={sIdx}
                      className="p-3 rounded-lg bg-[#FBFBFA] border border-[#EAEFED] hover:border-[#126D65] hover:bg-[#E8F2F0]/20 transition-all flex flex-col justify-between group"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-[#191D1B]">
                          <Boxes className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                          <span className="leading-tight">{sub.name}</span>
                        </div>
                        <p className="text-[11px] text-[#4A5550] leading-relaxed">
                          {sub.details}
                        </p>
                      </div>

                      {onSelectPrompt && (
                        <button
                          type="button"
                          onClick={() => onSelectPrompt(`Explain functional details and architecture for module: ${sub.name}`)}
                          className="mt-2.5 pt-1.5 border-t border-[#EAEFED] text-[10px] font-semibold text-[#126D65] hover:underline flex items-center justify-between opacity-80 group-hover:opacity-100 cursor-pointer"
                        >
                          <span>Explore Capability</span>
                          <ArrowRight className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" />
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}

        {filteredPillars.length === 0 && (
          <div className="text-center py-8 text-xs text-[#8E9893] bg-[#FBFBFA] border border-[#DDE2DE] rounded-xl">
            No modules match the filter &quot;{searchQuery}&quot;. Clear search to view all pillars.
          </div>
        )}
      </div>

      {/* Key Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Enterprise Hierarchy Architecture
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

