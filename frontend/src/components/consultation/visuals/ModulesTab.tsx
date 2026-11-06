import React, { useState, useMemo } from 'react';
import { ChevronDown, ChevronRight, Search, Boxes, Folder, FolderOpen, ArrowRight, CheckCircle2, ShieldCheck, AlertCircle } from 'lucide-react';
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
                      <h4 className="text-xs font-bold text-[#191D1B]">{pillar.name}</h4>
                      {pillar.badge && (
                        <span className="text-[10px] font-medium px-2 py-0.5 rounded bg-[#E8F2F0] text-[#104E49] border border-[#C2DCD7]">
                          {pillar.badge}
                        </span>
                      )}
                    </div>
                    {pillar.description && (
                      <p className="text-[11px] text-[#68716D] mt-0.5">{pillar.description}</p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-mono text-[#8E9893] hidden sm:inline">
                    {pillar.submodules.length} submodules
                  </span>
                  {isExpanded ? (
                    <ChevronDown className="w-4 h-4 text-[#68716D]" />
                  ) : (
                    <ChevronRight className="w-4 h-4 text-[#68716D]" />
                  )}
                </div>
              </button>

              {/* Submodules Grid */}
              {isExpanded && (
                <div className="p-3.5 bg-white border-t border-[#EAEFED] space-y-2.5">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    {pillar.submodules.map((sub, sIdx) => (
                      <div
                        key={sIdx}
                        className="p-3 rounded-lg border border-[#EAEFED] bg-[#FBFBFA] hover:border-[#126D65] hover:bg-[#F9FBFA] transition-all space-y-2 flex flex-col justify-between"
                      >
                        <div className="space-y-1">
                          <div className="flex items-start justify-between gap-2">
                            <span className="font-bold text-xs text-[#191D1B] flex items-center gap-1.5">
                              <span className="w-1.5 h-1.5 rounded-full bg-[#126D65]" />
                              {sub.name}
                            </span>
                            {sub.standalone !== undefined && (
                              <span className={`text-[9px] font-medium px-1.5 py-0.5 rounded border shrink-0 ${
                                sub.standalone
                                  ? 'bg-[#E8F8F0] text-[#16A34A] border-[#BBF7D0]'
                                  : 'bg-[#FFFBEB] text-[#D97706] border-[#FDE68A]'
                              }`}>
                                {sub.standalone ? 'Verified Standalone' : 'Requires Suite'}
                              </span>
                            )}
                          </div>
                          <p className="text-[11px] text-[#4A5550] leading-relaxed pl-3">
                            {sub.details}
                          </p>
                        </div>

                        <div className="pt-2 border-t border-[#EAEFED] flex items-center justify-between text-[10px]">
                          {sub.dependencies && sub.dependencies.length > 0 ? (
                            <span className="text-[#68716D] truncate max-w-[180px]">
                              <strong>Dep:</strong> {sub.dependencies.join(', ')}
                            </span>
                          ) : (
                            <span className="text-[#8E9893]">No hard prerequisites</span>
                          )}

                          {onSelectPrompt && (
                            <button
                              type="button"
                              onClick={() => onSelectPrompt(`Tell me more about the capabilities and deployment of module: ${sub.name}`)}
                              className="text-[10px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer shrink-0"
                            >
                              <span>Explore</span>
                              <ArrowRight className="w-2.5 h-2.5" />
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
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
            Module Architecture Takeaways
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
