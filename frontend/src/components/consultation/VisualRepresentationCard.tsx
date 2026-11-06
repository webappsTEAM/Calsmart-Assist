import React, { useState, useEffect, useRef } from 'react';
import mermaid from 'mermaid';
import { 
  Network, 
  Layers, 
  Calendar, 
  Boxes, 
  Users, 
  FolderTree, 
  Maximize2, 
  X, 
  Sparkles,
  ShieldCheck,
  Compass,
  Check
} from 'lucide-react';
import type { VisualRepresentationSpec, SolutionPresentationTabSpec } from '../../types';
import { WorkflowTab } from './visuals/WorkflowTab';
import { ArchitectureTab } from './visuals/ArchitectureTab';
import { ModulesTab } from './visuals/ModulesTab';
import { FeaturesTab } from './visuals/FeaturesTab';
import { UseCasesTab } from './visuals/UseCasesTab';
import { RoadmapTab } from './visuals/RoadmapTab';
import { KeyOutcomesPanel } from './visuals/KeyOutcomesPanel';
import { ContextualFollowUps } from './visuals/ContextualFollowUps';

// Initialize Mermaid with calm CALDIM industrial styling tokens once
let mermaidInitialized = false;
function ensureMermaidInitialized() {
  if (mermaidInitialized) return;
  try {
    mermaid.initialize({
      startOnLoad: false,
      theme: 'base',
      securityLevel: 'loose',
      fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
      fontSize: 13,
      flowchart: {
        useMaxWidth: false,
        htmlLabels: true,
        curve: 'basis',
        nodeSpacing: 50,
        rankSpacing: 65,
        padding: 16
      },
      themeVariables: {
        fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
        fontSize: '13px',
        primaryColor: '#E8F2F0',
        primaryTextColor: '#104E49',
        primaryBorderColor: '#126D65',
        lineColor: '#126D65',
        secondaryColor: '#F7F7F4',
        secondaryTextColor: '#191D1B',
        secondaryBorderColor: '#CBD5E1',
        tertiaryColor: '#FFFFFF',
        tertiaryBorderColor: '#DDE2DE',
        edgeLabelBackground: '#FFFFFF',
        clusterBkg: '#F8FAFC',
        clusterBorder: '#CBD5E1',
        titleColor: '#104E49'
      }
    });
    mermaidInitialized = true;
  } catch (e) {
    console.warn('Mermaid initialization warning:', e);
  }
}

interface VisualRepresentationCardProps {
  visual: VisualRepresentationSpec;
  onSelectPrompt?: (promptText: string) => void;
}

export const VisualRepresentationCard: React.FC<VisualRepresentationCardProps> = ({
  visual,
  onSelectPrompt
}) => {
  // Determine initially active tab
  const [activeTabKey, setActiveTabKey] = useState<string>(() => {
    if (visual.active_tab) return visual.active_tab;
    if (visual.type && ['workflow', 'architecture', 'modules', 'features', 'use_cases', 'roadmap'].includes(visual.type)) {
      return visual.type;
    }
    if (visual.type === 'feature_breakdown') return 'features';
    if (visual.type === 'use_case') return 'use_cases';
    return 'workflow';
  });

  const [svgContent, setSvgContent] = useState<string>('');
  const [renderError, setRenderError] = useState<string | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const uniqueIdRef = useRef(`mermaid-${Math.random().toString(36).substring(2, 9)}`);

  // Multi-tab data resolution
  const tabsData = visual.tabs_data || {};
  const hasMultiTab = Object.keys(tabsData).length > 0;

  // Active tab specification
  const currentTabSpec: SolutionPresentationTabSpec = hasMultiTab && tabsData[activeTabKey]
    ? tabsData[activeTabKey]
    : {
        type: (visual.type as any) || 'workflow',
        title: visual.title,
        subtitle: visual.subtitle,
        description: visual.description,
        format: visual.format,
        mermaid_code: visual.mermaid_code,
        nodes: visual.nodes,
        key_takeaways: visual.key_takeaways,
        comparison_data: visual.comparison_data,
        evidence_badge: visual.evidence_badge
      };

  // Re-render Mermaid whenever active tab's mermaid code changes
  useEffect(() => {
    ensureMermaidInitialized();
    const codeToRender = currentTabSpec.mermaid_code || visual.mermaid_code;
    if (!codeToRender) {
      setSvgContent('');
      return;
    }

    let isMounted = true;
    const renderDiagram = async () => {
      try {
        setRenderError(null);
        const code = codeToRender.trim();
        const renderId = `${uniqueIdRef.current}-${activeTabKey}-${Date.now().toString(36)}`;
        const { svg } = await mermaid.render(renderId, code);
        if (isMounted) {
          setSvgContent(svg);
        }
      } catch (err: any) {
        console.warn('Mermaid rendering notice:', err);
        if (isMounted) {
          setRenderError(err?.message || 'Diagram syntax parsing note');
        }
      }
    };

    renderDiagram();
    return () => {
      isMounted = false;
    };
  }, [currentTabSpec.mermaid_code, visual.mermaid_code, activeTabKey]);

  // Handle ESC key for closing fullscreen
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isFullscreen) {
        setIsFullscreen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isFullscreen]);

  // Tab definitions with icons
  const allTabs = [
    { key: 'workflow', label: 'Workflow', icon: <Network className="w-3.5 h-3.5" /> },
    { key: 'architecture', label: 'Architecture', icon: <Layers className="w-3.5 h-3.5" /> },
    { key: 'modules', label: 'Modules', icon: <FolderTree className="w-3.5 h-3.5" /> },
    { key: 'features', label: 'Features', icon: <Boxes className="w-3.5 h-3.5" /> },
    { key: 'use_cases', label: 'Use Cases', icon: <Users className="w-3.5 h-3.5" /> },
    { key: 'roadmap', label: 'Roadmap', icon: <Calendar className="w-3.5 h-3.5" /> },
  ];

  // Filter available tabs
  const availableTabs = hasMultiTab
    ? allTabs.filter(t => !!tabsData[t.key])
    : allTabs.filter(t => t.key === activeTabKey || ['workflow', 'architecture', 'modules', 'features', 'roadmap'].includes(t.key));

  // Evidence badge formatting
  const evidenceBadgeText = currentTabSpec.evidence_badge || visual.evidence_badge || 'Verified Solution Blueprint';
  const isVerifiedDoc = visual.is_verified || currentTabSpec.is_verified || evidenceBadgeText.includes('Verified');

  const renderActiveTabContent = () => {
    switch (activeTabKey) {
      case 'workflow':
        return (
          <WorkflowTab
            spec={currentTabSpec}
            svgContent={svgContent}
            renderError={renderError}
            onSelectPrompt={onSelectPrompt}
          />
        );
      case 'architecture':
        return (
          <ArchitectureTab
            spec={currentTabSpec}
            svgContent={svgContent}
            renderError={renderError}
            onSelectPrompt={onSelectPrompt}
          />
        );
      case 'modules':
        return (
          <ModulesTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        );
      case 'features':
        return (
          <FeaturesTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        );
      case 'use_cases':
        return (
          <UseCasesTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        );
      case 'roadmap':
        return (
          <RoadmapTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        );
      default:
        return (
          <WorkflowTab
            spec={currentTabSpec}
            svgContent={svgContent}
            renderError={renderError}
            onSelectPrompt={onSelectPrompt}
          />
        );
    }
  };

  return (
    <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 sm:p-5 shadow-xs w-full max-w-full space-y-4 my-3 text-left">
      {/* 1. AI Response Introduction (Contextual consultative text) */}
      {visual.ai_introduction && (
        <div className="p-3.5 rounded-xl bg-[#F7F7F4] border border-[#EAEFED] text-xs text-[#323B36] leading-relaxed flex items-start gap-2.5">
          <Sparkles className="w-4 h-4 text-[#126D65] shrink-0 mt-0.5" />
          <p className="font-normal">{visual.ai_introduction}</p>
        </div>
      )}

      {/* 2. Horizontal Visualization Navigation Tabs */}
      {availableTabs.length > 1 && (
        <div className="border-b border-[#EAEFED] pb-2 overflow-x-auto scrollbar-thin">
          <div className="flex items-center gap-1.5 min-w-max">
            {availableTabs.map((tab) => {
              const isActive = activeTabKey === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  onClick={() => setActiveTabKey(tab.key)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
                    isActive
                      ? 'bg-[#126D65] text-white shadow-2xs'
                      : 'bg-[#F7F7F4] hover:bg-[#EAEFED] text-[#68716D] hover:text-[#191D1B]'
                  }`}
                >
                  {tab.icon}
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* 3. Main Visualization Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#EAEFED] pb-3">
        <div className="space-y-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-bold border ${
              isVerifiedDoc
                ? 'bg-[#E8F2F0] border-[#C2DCD7] text-[#104E49]'
                : 'bg-[#F0F9FF] border-[#BAE6FD] text-[#0369A1]'
            }`}>
              {isVerifiedDoc ? <ShieldCheck className="w-3.5 h-3.5 text-[#126D65]" /> : <Sparkles className="w-3.5 h-3.5 text-[#0284C7]" />}
              {currentTabSpec.type ? currentTabSpec.type.toUpperCase() : 'SOLUTION ARCHITECTURE'}
            </span>
            <span className="text-[10px] text-[#68716D] font-medium bg-[#F7F7F4] border border-[#EAEFED] px-2 py-0.5 rounded">
              {evidenceBadgeText}
            </span>
          </div>
          <h3 className="text-base font-bold text-[#191D1B] leading-tight truncate">
            {currentTabSpec.title || visual.title}
          </h3>
          {(currentTabSpec.subtitle || visual.subtitle) && (
            <p className="text-xs text-[#68716D]">
              {currentTabSpec.subtitle || visual.subtitle}
            </p>
          )}
        </div>

        {/* Global Fullscreen Trigger */}
        <div className="flex items-center gap-1.5 shrink-0 self-end sm:self-center">
          <button
            type="button"
            onClick={() => setIsFullscreen(true)}
            title="Expand Fullscreen Presentation View"
            className="px-2.5 py-1.5 rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-[#EAEFED] text-[#68716D] hover:text-[#191D1B] text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
          >
            <Maximize2 className="w-3.5 h-3.5 text-[#126D65]" />
            <span>Fullscreen View</span>
          </button>
        </div>
      </div>

      {/* Description text */}
      {(currentTabSpec.description || visual.description) && (
        <p className="text-xs text-[#4A5550] leading-relaxed">
          {currentTabSpec.description || visual.description}
        </p>
      )}

      {/* 4. Active Tab Content Canvas (Rendered cleanly without outer transform distortion) */}
      <div className="w-full">
        {renderActiveTabContent()}

        {/* Fallback Comparison Matrix Table (For comparison type) */}
        {visual.comparison_data && visual.comparison_data.length > 0 && activeTabKey !== 'workflow' && (
          <div className="border border-[#DDE2DE] rounded-xl overflow-hidden shadow-subtle my-3">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-[#F7F7F4] border-b border-[#DDE2DE] text-[#191D1B] font-bold">
                    <th className="py-2.5 px-3 w-1/4">Evaluation Parameter</th>
                    <th className="py-2.5 px-3 w-1/4 text-[#8E9893]">Current Manual Process</th>
                    <th className="py-2.5 px-3 w-1/4 text-[#126D65] bg-[#E8F2F0]/50 font-bold">CALDIM Proposed Solution</th>
                    <th className="py-2.5 px-3 w-1/4 text-[#191D1B]">Operational Impact</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EAEFED]">
                  {visual.comparison_data.map((row, idx) => (
                    <tr key={idx} className="hover:bg-[#F9FBFA] transition-colors">
                      <td className="py-2.5 px-3 font-semibold text-[#191D1B]">{row.parameter}</td>
                      <td className="py-2.5 px-3 text-[#68716D]">{row.current_manual}</td>
                      <td className="py-2.5 px-3 text-[#104E49] font-medium bg-[#E8F2F0]/30">{row.caldim_proposed}</td>
                      <td className="py-2.5 px-3 text-[#237A52] font-semibold">{row.impact}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* 5. Key Outcomes Panel (Verified metrics & qualitative projections) */}
      <KeyOutcomesPanel metrics={visual.metrics} title={visual.outcomes_label} />

      {/* 5b. Key Solution Highlights & Recommended Approach (2 Columns matching Reference Image) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 pt-1">
        {/* Left Column: Key Solution Highlights */}
        <div className="p-3.5 rounded-xl border border-[#DDE2DE] bg-white space-y-2.5 shadow-2xs">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-[#126D65]" />
            <h4 className="text-xs font-bold text-[#191D1B]">Key Solution Highlights</h4>
          </div>
          <ul className="space-y-1.5 text-xs text-[#323B36]">
            {(visual.key_highlights && visual.key_highlights.length > 0 ? visual.key_highlights : [
              'End-to-end automation from receiving to dispatch',
              'Real-time inventory and material traceability',
              'Optimized storage and picking operations',
              'Integration with ERP, QC and production systems'
            ]).map((hl, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-[#126D65] mt-1.5 shrink-0" />
                <span className="font-medium leading-relaxed">{hl}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Right Column: Recommended System Approach */}
        <div className="p-3.5 rounded-xl border border-[#DDE2DE] bg-white space-y-2.5 flex flex-col justify-between shadow-2xs">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Layers className="w-4 h-4 text-[#126D65]" />
              <h4 className="text-xs font-bold text-[#191D1B]">Recommended System Approach</h4>
            </div>
            <p className="text-[11px] text-[#68716D] leading-relaxed">
              Standard modular industrial deployment configured for your facility's operational throughput.
            </p>
          </div>

          <div className="flex items-center gap-2 flex-wrap pt-2">
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 border border-emerald-300 text-emerald-800 text-xs font-bold shadow-2xs">
              <Check className="w-3.5 h-3.5 text-emerald-600" />
              <span>{visual.recommended_approach?.product_name || 'CALDIM - CAL Logistics (WMS)'}</span>
            </div>
            {(visual.recommended_approach?.extension_label || 'Extend with TMS & Fleet') && (
              <>
                <span className="text-[11px] text-[#8E9893] font-medium">or</span>
                <button
                  type="button"
                  onClick={() => onSelectPrompt && onSelectPrompt(`Explore ${visual.recommended_approach?.extension_label || 'Extend with TMS & Fleet'}`)}
                  className="px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-white text-xs font-semibold text-[#191D1B] transition-colors cursor-pointer"
                >
                  {visual.recommended_approach?.extension_label || 'Extend with TMS & Fleet'}
                </button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* 5c. Explore Further Row (Matching Reference Image) */}
      <div className="p-3 rounded-xl border border-[#DDE2DE] bg-[#FBFBFA] space-y-2">
        <div className="flex items-center gap-2">
          <Compass className="w-4 h-4 text-[#126D65]" />
          <h4 className="text-xs font-bold text-[#191D1B]">Explore Further</h4>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            onClick={() => setActiveTabKey('architecture')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-white hover:border-[#126D65] hover:text-[#126D65] text-xs font-semibold text-[#191D1B] transition-all cursor-pointer shadow-2xs"
          >
            <Layers className="w-3.5 h-3.5 text-[#126D65]" />
            <span>View Detailed Architecture</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTabKey('modules')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-white hover:border-[#126D65] hover:text-[#126D65] text-xs font-semibold text-[#191D1B] transition-all cursor-pointer shadow-2xs"
          >
            <FolderTree className="w-3.5 h-3.5 text-[#126D65]" />
            <span>Explore Module Breakdown</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTabKey('use_cases')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-white hover:border-[#126D65] hover:text-[#126D65] text-xs font-semibold text-[#191D1B] transition-all cursor-pointer shadow-2xs"
          >
            <Users className="w-3.5 h-3.5 text-[#126D65]" />
            <span>See Use Cases</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTabKey('roadmap')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-white hover:border-[#126D65] hover:text-[#126D65] text-xs font-semibold text-[#191D1B] transition-all cursor-pointer shadow-2xs"
          >
            <Calendar className="w-3.5 h-3.5 text-[#126D65]" />
            <span>View Implementation Roadmap</span>
          </button>
        </div>
      </div>

      {/* 6. Contextual Follow-Up Actions (FIFO queue integration) */}
      <ContextualFollowUps
        followUps={visual.follow_up_questions}
        onSelectPrompt={onSelectPrompt}
      />

      {/* 7. Fullscreen Interactive Modal */}
      {isFullscreen && (
        <div className="fixed inset-0 z-50 bg-[#0F172A]/85 backdrop-blur-md flex flex-col p-2 sm:p-4 md:p-6 animate-in fade-in duration-200">
          <div className="bg-white rounded-2xl flex-1 flex flex-col border border-[#DDE2DE] shadow-2xl overflow-hidden">
            {/* Modal Top Bar */}
            <div className="px-5 py-3 border-b border-[#DDE2DE] flex items-center justify-between bg-[#FBFBFA]">
              <div className="flex items-center gap-3">
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-bold border bg-[#E8F2F0] border-[#C2DCD7] text-[#104E49]">
                  <Sparkles className="w-3.5 h-3.5 text-[#126D65]" />
                  {currentTabSpec.type?.toUpperCase()}
                </span>
                <div>
                  <h4 className="text-sm font-bold text-[#191D1B] leading-tight">
                    {currentTabSpec.title || visual.title}
                  </h4>
                  <span className="text-[11px] text-[#68716D]">
                    {currentTabSpec.subtitle || visual.subtitle || 'Enterprise Visual Presentation'}
                  </span>
                </div>
              </div>

              {/* Close Button */}
              <button
                type="button"
                onClick={() => setIsFullscreen(false)}
                className="w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-rose-50 hover:text-rose-600 text-[#68716D] flex items-center justify-center cursor-pointer transition-colors"
                title="Close Fullscreen (Esc)"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Modal Tab Switcher */}
            {availableTabs.length > 1 && (
              <div className="px-5 py-2 border-b border-[#EAEFED] bg-white overflow-x-auto">
                <div className="flex items-center gap-2 min-w-max">
                  {availableTabs.map((tab) => {
                    const isActive = activeTabKey === tab.key;
                    return (
                      <button
                        key={tab.key}
                        type="button"
                        onClick={() => setActiveTabKey(tab.key)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
                          isActive
                            ? 'bg-[#126D65] text-white shadow-xs'
                            : 'bg-[#F7F7F4] hover:bg-[#EAEFED] text-[#68716D]'
                        }`}
                      >
                        {tab.icon}
                        <span>{tab.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Modal Interactive Content Area */}
            <div className="flex-1 overflow-auto bg-[#F7F7F4] p-4 md:p-6">
              <div className="max-w-6xl mx-auto space-y-4">
                {renderActiveTabContent()}
              </div>
            </div>

            {/* Modal Bottom Footer */}
            <div className="px-5 py-2.5 border-t border-[#DDE2DE] bg-[#FBFBFA] flex items-center justify-between text-xs text-[#8E9893]">
              <span>Tip: Use in-canvas controls to pan, zoom, fit to screen, and export diagrams &bull; Press Esc to close</span>
              <span>CALDIM IntelliSolve AI Solution Presentation Engine</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
