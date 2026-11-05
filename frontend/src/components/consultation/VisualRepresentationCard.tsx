import React, { useState, useEffect, useRef } from 'react';
import mermaid from 'mermaid';
import { 
  Network, 
  Layers, 
  Calendar, 
  Boxes, 
  Users, 
  FolderTree, 
  GitCompare, 
  Maximize2, 
  Download, 
  Code, 
  ZoomIn, 
  ZoomOut, 
  RotateCcw, 
  X, 
  Sparkles,
  Copy,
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

// Initialize Mermaid once with calm CALDIM industrial styling
try {
  mermaid.initialize({
    startOnLoad: false,
    theme: 'base',
    securityLevel: 'loose',
    themeVariables: {
      primaryColor: '#E8F2F0',
      primaryTextColor: '#104E49',
      primaryBorderColor: '#126D65',
      lineColor: '#126D65',
      secondaryColor: '#F7F7F4',
      tertiaryColor: '#FFFFFF',
      fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
      fontSize: '12px'
    }
  });
} catch (e) {
  console.warn('Mermaid initialization warning:', e);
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
  const [zoomScale, setZoomScale] = useState(1);
  const [showCode, setShowCode] = useState(false);
  const [copied, setCopied] = useState(false);
  const [isPanning, setIsPanning] = useState(false);
  const [panOffset, setPanOffset] = useState({ x: 0, y: 0 });
  const panStartRef = useRef({ x: 0, y: 0 });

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
        comparison_data: visual.comparison_data
      };

  // Re-render Mermaid whenever active tab's mermaid code changes
  useEffect(() => {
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
        const renderId = `${uniqueIdRef.current}-${activeTabKey}`;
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
    : allTabs.filter(t => t.key === activeTabKey);

  // SVG Export
  const handleDownloadSvg = () => {
    if (!svgContent) return;
    const blob = new Blob([svgContent], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${(currentTabSpec.title || visual.title).toLowerCase().replace(/[^a-z0-9]/g, '_')}.svg`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleCopyCode = () => {
    const code = currentTabSpec.mermaid_code || visual.mermaid_code;
    if (code) {
      navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  // Zoom controls
  const handleZoomIn = () => setZoomScale(prev => Math.min(prev + 0.25, 3.0));
  const handleZoomOut = () => setZoomScale(prev => Math.max(prev - 0.25, 0.5));
  const handleResetZoom = () => {
    setZoomScale(1);
    setPanOffset({ x: 0, y: 0 });
  };

  // Pan controls
  const handleMouseDown = (e: React.MouseEvent) => {
    if (!isFullscreen) return;
    setIsPanning(true);
    panStartRef.current = { x: e.clientX - panOffset.x, y: e.clientY - panOffset.y };
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isPanning || !isFullscreen) return;
    setPanOffset({
      x: e.clientX - panStartRef.current.x,
      y: e.clientY - panStartRef.current.y
    });
  };

  const handleMouseUp = () => setIsPanning(false);

  return (
    <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 sm:p-5 shadow-xs max-w-3xl w-full space-y-4 my-3 text-left">
      {/* 1. AI Response Introduction (Contextual consultative text) */}
      {visual.ai_introduction && (
        <div className="p-3 rounded-xl bg-[#F7F7F4] border border-[#EAEFED] text-xs text-[#323B36] leading-relaxed flex items-start gap-2.5">
          <Sparkles className="w-4 h-4 text-[#126D65] shrink-0 mt-0.5" />
          <p>{visual.ai_introduction}</p>
        </div>
      )}

      {/* 2. Horizontal Visualization Navigation Tabs */}
      {availableTabs.length > 1 && (
        <div className="border-b border-[#EAEFED] pb-2 overflow-x-auto">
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
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-bold border bg-[#E8F2F0] border-[#C2DCD7] text-[#104E49]">
              <Sparkles className="w-3.5 h-3.5 text-[#126D65]" />
              {currentTabSpec.type ? currentTabSpec.type.toUpperCase() : 'VISUAL SPECIFICATION'}
            </span>
            <span className="text-[10px] text-[#8E9893] font-mono">Verified Solution Blueprint</span>
          </div>
          <h3 className="text-base font-bold text-[#191D1B] leading-tight">
            {currentTabSpec.title || visual.title}
          </h3>
          {(currentTabSpec.subtitle || visual.subtitle) && (
            <p className="text-xs text-[#68716D]">
              {currentTabSpec.subtitle || visual.subtitle}
            </p>
          )}
        </div>

        {/* Action icons */}
        <div className="flex items-center gap-1.5 shrink-0 self-end sm:self-center">
          {(currentTabSpec.mermaid_code || visual.mermaid_code) && (
            <button
              type="button"
              onClick={() => setShowCode(!showCode)}
              title="Toggle Raw Mermaid Syntax"
              className={`p-1.5 rounded-lg border text-xs flex items-center gap-1 transition-colors cursor-pointer ${
                showCode 
                  ? 'bg-[#126D65] border-[#126D65] text-white' 
                  : 'bg-[#F0F2EF] border-[#DDE2DE] text-[#68716D] hover:bg-[#E2E7E4] hover:text-[#191D1B]'
              }`}
            >
              <Code className="w-3.5 h-3.5" />
              <span className="text-[10px] font-medium hidden sm:inline">Code</span>
            </button>
          )}

          {svgContent && (
            <button
              type="button"
              onClick={handleDownloadSvg}
              title="Download SVG vector graphic"
              className="p-1.5 rounded-lg border border-[#DDE2DE] bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] transition-colors cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
            </button>
          )}

          <button
            type="button"
            onClick={() => {
              setIsFullscreen(true);
              setZoomScale(1);
              setPanOffset({ x: 0, y: 0 });
            }}
            title="Expand Fullscreen View"
            className="p-1.5 rounded-lg border border-[#DDE2DE] bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] transition-colors cursor-pointer"
          >
            <Maximize2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Description text */}
      {(currentTabSpec.description || visual.description) && (
        <p className="text-xs text-[#4A5550] leading-relaxed">
          {currentTabSpec.description || visual.description}
        </p>
      )}

      {/* Raw Mermaid Code toggle */}
      {showCode && (currentTabSpec.mermaid_code || visual.mermaid_code) && (
        <div className="rounded-xl bg-[#191D1B] p-3 text-white font-mono text-[11px] relative overflow-x-auto">
          <button
            type="button"
            onClick={handleCopyCode}
            className="absolute top-2.5 right-2.5 px-2 py-1 rounded bg-[#2D3330] hover:bg-[#3D4440] text-[10px] text-[#A6B0AB] hover:text-white flex items-center gap-1 cursor-pointer"
          >
            {copied ? <Check className="w-3 h-3 text-[#237A52]" /> : <Copy className="w-3 h-3" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <pre className="text-[#A7D8D0]">{currentTabSpec.mermaid_code || visual.mermaid_code}</pre>
        </div>
      )}

      {/* 4. Active Tab Content Renderer */}
      <div className="min-h-[220px]">
        {activeTabKey === 'workflow' && (
          <WorkflowTab
            spec={currentTabSpec}
            svgContent={svgContent}
            renderError={renderError}
            onSelectPrompt={onSelectPrompt}
          />
        )}

        {activeTabKey === 'architecture' && (
          <ArchitectureTab
            spec={currentTabSpec}
            svgContent={svgContent}
            renderError={renderError}
            onSelectPrompt={onSelectPrompt}
          />
        )}

        {activeTabKey === 'modules' && (
          <ModulesTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        )}

        {activeTabKey === 'features' && (
          <FeaturesTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        )}

        {activeTabKey === 'use_cases' && (
          <UseCasesTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        )}

        {activeTabKey === 'roadmap' && (
          <RoadmapTab
            spec={currentTabSpec}
            onSelectPrompt={onSelectPrompt}
          />
        )}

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
      <KeyOutcomesPanel metrics={visual.metrics} />

      {/* 6. Contextual Follow-Up Actions (FIFO queue integration) */}
      <ContextualFollowUps
        followUps={visual.follow_up_questions}
        onSelectPrompt={onSelectPrompt}
      />

      {/* 7. Fullscreen Interactive Modal */}
      {isFullscreen && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/80 backdrop-blur-sm flex flex-col p-3 md:p-6 animate-in fade-in duration-200">
          <div className="bg-white rounded-2xl flex-1 flex flex-col border border-[#DDE2DE] shadow-elevated overflow-hidden">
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

              {/* Controls */}
              <div className="flex items-center gap-2">
                <div className="flex items-center gap-1 bg-[#F0F2EF] border border-[#DDE2DE] rounded-lg p-0.5">
                  <button 
                    type="button"
                    onClick={handleZoomOut} 
                    title="Zoom Out"
                    className="p-1.5 hover:bg-white rounded text-[#68716D] hover:text-[#191D1B] cursor-pointer"
                  >
                    <ZoomOut className="w-4 h-4" />
                  </button>
                  <span className="text-xs font-mono font-medium text-[#191D1B] px-1.5">
                    {Math.round(zoomScale * 100)}%
                  </span>
                  <button 
                    type="button"
                    onClick={handleZoomIn} 
                    title="Zoom In"
                    className="p-1.5 hover:bg-white rounded text-[#68716D] hover:text-[#191D1B] cursor-pointer"
                  >
                    <ZoomIn className="w-4 h-4" />
                  </button>
                  <button 
                    type="button"
                    onClick={handleResetZoom} 
                    title="Reset Zoom & Pan"
                    className="p-1.5 hover:bg-white rounded text-[#68716D] hover:text-[#191D1B] cursor-pointer"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                  </button>
                </div>

                {svgContent && (
                  <button
                    type="button"
                    onClick={handleDownloadSvg}
                    className="px-3 py-1.5 rounded-lg bg-[#E8F2F0] hover:bg-[#DDF0ED] text-[#126D65] border border-[#C2DCD7] text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Export SVG</span>
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => setIsFullscreen(false)}
                  className="w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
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
                        className={`px-3 py-1 rounded-md text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
                          isActive
                            ? 'bg-[#126D65] text-white'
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

            {/* Modal Interactive Canvas */}
            <div 
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
              className={`flex-1 overflow-auto bg-[#F7F7F4] p-6 select-none ${isPanning ? 'cursor-grabbing' : 'cursor-grab'}`}
            >
              <div 
                style={{
                  transform: `translate(${panOffset.x}px, ${panOffset.y}px) scale(${zoomScale})`,
                  transformOrigin: 'top center',
                  transition: isPanning ? 'none' : 'transform 0.15s ease-out'
                }}
                className="max-w-5xl mx-auto space-y-4"
              >
                {activeTabKey === 'workflow' && (
                  <WorkflowTab
                    spec={currentTabSpec}
                    svgContent={svgContent}
                    renderError={renderError}
                    onSelectPrompt={(p) => { setIsFullscreen(false); onSelectPrompt && onSelectPrompt(p); }}
                  />
                )}
                {activeTabKey === 'architecture' && (
                  <ArchitectureTab
                    spec={currentTabSpec}
                    svgContent={svgContent}
                    renderError={renderError}
                    onSelectPrompt={(p) => { setIsFullscreen(false); onSelectPrompt && onSelectPrompt(p); }}
                  />
                )}
                {activeTabKey === 'modules' && (
                  <ModulesTab
                    spec={currentTabSpec}
                    onSelectPrompt={(p) => { setIsFullscreen(false); onSelectPrompt && onSelectPrompt(p); }}
                  />
                )}
                {activeTabKey === 'features' && (
                  <FeaturesTab
                    spec={currentTabSpec}
                    onSelectPrompt={(p) => { setIsFullscreen(false); onSelectPrompt && onSelectPrompt(p); }}
                  />
                )}
                {activeTabKey === 'use_cases' && (
                  <UseCasesTab
                    spec={currentTabSpec}
                    onSelectPrompt={(p) => { setIsFullscreen(false); onSelectPrompt && onSelectPrompt(p); }}
                  />
                )}
                {activeTabKey === 'roadmap' && (
                  <RoadmapTab
                    spec={currentTabSpec}
                    onSelectPrompt={(p) => { setIsFullscreen(false); onSelectPrompt && onSelectPrompt(p); }}
                  />
                )}
              </div>
            </div>

            {/* Modal Bottom Footer */}
            <div className="px-5 py-2.5 border-t border-[#DDE2DE] bg-[#FBFBFA] flex items-center justify-between text-xs text-[#8E9893]">
              <span>Tip: Drag canvas to pan &bull; Use zoom buttons to inspect specifications</span>
              <span>CALDIM IntelliSolve AI Solution Presentation Engine</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
