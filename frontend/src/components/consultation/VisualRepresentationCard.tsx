import React, { useState, useEffect, useRef } from 'react';
import mermaid from 'mermaid';
import { 
  Network, 
  Layers, 
  Calendar, 
  Boxes, 
  Users, 
  Database, 
  GitCompare, 
  Maximize2, 
  Download, 
  Code, 
  ZoomIn, 
  ZoomOut, 
  RotateCcw, 
  X, 
  CheckCircle2, 
  TrendingUp, 
  Sparkles,
  ArrowRight,
  Share2,
  Copy,
  Check
} from 'lucide-react';
import type { VisualRepresentationSpec } from '../../types';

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
  const [svgContent, setSvgContent] = useState<string>('');
  const [renderError, setRenderError] = useState<string | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [zoomScale, setZoomScale] = useState(1);
  const [showCode, setShowCode] = useState(false);
  const [copied, setCopied] = useState(false);
  const [isPanning, setIsPanning] = useState(false);
  const [panOffset, setPanOffset] = useState({ x: 0, y: 0 });
  const panStartRef = useRef({ x: 0, y: 0 });

  const containerRef = useRef<HTMLDivElement>(null);
  const uniqueIdRef = useRef(`mermaid-${Math.random().toString(36).substring(2, 9)}`);

  // Render Mermaid code safely
  useEffect(() => {
    if (!visual.mermaid_code) return;

    let isMounted = true;
    const renderDiagram = async () => {
      try {
        setRenderError(null);
        // Clean up mermaid code
        const code = visual.mermaid_code!.trim();
        const { svg } = await mermaid.render(uniqueIdRef.current, code);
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
  }, [visual.mermaid_code]);

  // Visual type styling helpers
  const getTypeBadge = () => {
    switch (visual.type) {
      case 'workflow':
        return {
          icon: <Network className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'Process Workflow',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
      case 'architecture':
        return {
          icon: <Layers className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'System Architecture',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
      case 'roadmap':
        return {
          icon: <Calendar className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'Implementation Roadmap',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
      case 'feature_breakdown':
        return {
          icon: <Boxes className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'Feature Hierarchy',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
      case 'use_case':
        return {
          icon: <Users className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'Actor & Use-Case',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
      case 'er_diagram':
        return {
          icon: <Database className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'Database Schema (ERD)',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
      case 'comparison':
        return {
          icon: <GitCompare className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'Process Comparison',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
      default:
        return {
          icon: <Sparkles className="w-3.5 h-3.5 text-[#126D65]" />,
          label: 'Visual Solution',
          bg: 'bg-[#E8F2F0]',
          border: 'border-[#C2DCD7]',
          text: 'text-[#104E49]'
        };
    }
  };

  const badge = getTypeBadge();

  // Export as SVG
  const handleDownloadSvg = () => {
    if (!svgContent) return;
    const blob = new Blob([svgContent], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${visual.title.toLowerCase().replace(/[^a-z0-9]/g, '_')}.svg`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleCopyCode = () => {
    if (visual.mermaid_code) {
      navigator.clipboard.writeText(visual.mermaid_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  // Zoom controls for fullscreen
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
    <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 md:p-5 shadow-xs max-w-3xl w-full space-y-4 my-3 text-left">
      {/* Header bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#EAEFED] pb-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-bold border ${badge.bg} ${badge.border} ${badge.text}`}>
              {badge.icon}
              {badge.label}
            </span>
            <span className="text-[10px] text-[#8E9893] font-mono">Verified Specification</span>
          </div>
          <h3 className="text-base font-bold text-[#191D1B] leading-tight">{visual.title}</h3>
          {visual.subtitle && (
            <p className="text-xs text-[#68716D]">{visual.subtitle}</p>
          )}
        </div>

        {/* Action icons */}
        <div className="flex items-center gap-1.5 shrink-0 self-end sm:self-center">
          {visual.mermaid_code && (
            <button
              onClick={() => setShowCode(!showCode)}
              title="Toggle Raw Mermaid Syntax"
              className={`p-1.5 rounded-lg border text-xs flex items-center gap-1 transition-colors ${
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
              onClick={handleDownloadSvg}
              title="Download SVG vector graphic"
              className="p-1.5 rounded-lg border border-[#DDE2DE] bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] transition-colors"
            >
              <Download className="w-3.5 h-3.5" />
            </button>
          )}

          <button
            onClick={() => {
              setIsFullscreen(true);
              setZoomScale(1);
              setPanOffset({ x: 0, y: 0 });
            }}
            title="Expand Fullscreen View"
            className="p-1.5 rounded-lg border border-[#DDE2DE] bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] transition-colors"
          >
            <Maximize2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Description text */}
      {visual.description && (
        <p className="text-xs text-[#4A5550] leading-relaxed">
          {visual.description}
        </p>
      )}

      {/* Raw Mermaid Code toggle */}
      {showCode && visual.mermaid_code && (
        <div className="rounded-xl bg-[#191D1B] p-3 text-white font-mono text-[11px] relative overflow-x-auto">
          <button
            onClick={handleCopyCode}
            className="absolute top-2.5 right-2.5 px-2 py-1 rounded bg-[#2D3330] hover:bg-[#3D4440] text-[10px] text-[#A6B0AB] hover:text-white flex items-center gap-1"
          >
            {copied ? <Check className="w-3 h-3 text-[#237A52]" /> : <Copy className="w-3 h-3" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <pre className="text-[#A7D8D0]">{visual.mermaid_code}</pre>
        </div>
      )}

      {/* Comparison Matrix Table (For comparison type or when comparison_data is provided) */}
      {visual.comparison_data && visual.comparison_data.length > 0 && (
        <div className="border border-[#DDE2DE] rounded-xl overflow-hidden shadow-subtle">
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

      {/* Mermaid SVG Diagram Area */}
      {visual.mermaid_code && (
        <div 
          ref={containerRef}
          className="rounded-xl border border-[#DDE2DE] bg-[#FBFBFA] p-3 sm:p-5 flex items-center justify-center min-h-[180px] max-h-[460px] overflow-auto relative"
        >
          {svgContent ? (
            <div 
              className="w-full flex items-center justify-center [&_svg]:max-w-full [&_svg]:h-auto"
              dangerouslySetInnerHTML={{ __html: svgContent }} 
            />
          ) : renderError ? (
            <div className="text-center p-4 space-y-2">
              <span className="text-xs text-[#8E9893]">Rendering interactive diagram schema...</span>
              <div className="text-[11px] font-mono text-[#126D65] bg-[#E8F2F0] p-2 rounded-lg max-w-md mx-auto">
                {visual.title} &bull; {badge.label}
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-xs text-[#68716D]">
              <div className="w-4 h-4 border-2 border-[#126D65] border-t-transparent rounded-full animate-spin" />
              <span>Rendering visual architecture...</span>
            </div>
          )}
        </div>
      )}

      {/* Operational Metrics Strip */}
      {visual.metrics && visual.metrics.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
          {visual.metrics.map((m, idx) => (
            <div key={idx} className="p-2.5 rounded-xl bg-[#F7F7F4] border border-[#EAEFED] space-y-0.5">
              <span className="text-[10px] font-medium text-[#68716D] block truncate">{m.label}</span>
              <div className="flex items-baseline justify-between gap-1">
                <span className="text-base font-bold text-[#191D1B]">{m.value}</span>
                {m.change && (
                  <span className="text-[10px] font-bold text-[#16A34A] bg-[#E8F8F0] px-1.5 py-0.5 rounded">
                    {m.change}
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Key Architectural / Workflow Takeaways */}
      {visual.key_takeaways && visual.key_takeaways.length > 0 && (
        <div className="space-y-1.5 pt-1">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Key Engineering Observations
          </div>
          <div className="space-y-1">
            {visual.key_takeaways.map((point, idx) => (
              <div key={idx} className="flex items-start gap-2 text-xs text-[#4A5550]">
                <span className="w-1.5 h-1.5 rounded-full bg-[#126D65] shrink-0 mt-1.5" />
                <span className="leading-snug">{point}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Contextual Follow-Up Prompt Chips */}
      {visual.follow_up_questions && visual.follow_up_questions.length > 0 && (
        <div className="pt-2 border-t border-[#EAEFED] space-y-1.5">
          <span className="text-[11px] font-semibold text-[#8E9893]">Explore Specific Areas:</span>
          <div className="flex flex-wrap gap-2">
            {visual.follow_up_questions.map((q, idx) => (
              <button
                key={idx}
                onClick={() => onSelectPrompt && onSelectPrompt(q)}
                className="px-2.5 py-1.5 rounded-lg bg-[#F0F2EF] hover:bg-[#E8F2F0] border border-[#DDE2DE] hover:border-[#C2DCD7] text-[#191D1B] hover:text-[#104E49] text-xs font-medium transition-all flex items-center gap-1.5 group"
              >
                <span>{q}</span>
                <ArrowRight className="w-3 h-3 text-[#68716D] group-hover:text-[#126D65] group-hover:translate-x-0.5 transition-transform" />
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Fullscreen Interactive Modal */}
      {isFullscreen && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/80 backdrop-blur-sm flex flex-col p-4 md:p-6 animate-in fade-in duration-200">
          <div className="bg-white rounded-2xl flex-1 flex flex-col border border-[#DDE2DE] shadow-elevated overflow-hidden">
            {/* Modal Top Bar */}
            <div className="px-5 py-3 border-b border-[#DDE2DE] flex items-center justify-between bg-[#FBFBFA]">
              <div className="flex items-center gap-3">
                <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[11px] font-bold border ${badge.bg} ${badge.border} ${badge.text}`}>
                  {badge.icon}
                  {badge.label}
                </span>
                <div>
                  <h4 className="text-sm font-bold text-[#191D1B] leading-tight">{visual.title}</h4>
                  <span className="text-[11px] text-[#68716D]">{visual.subtitle || 'High-Resolution Visual Inspection'}</span>
                </div>
              </div>

              {/* Controls */}
              <div className="flex items-center gap-2">
                <div className="flex items-center gap-1 bg-[#F0F2EF] border border-[#DDE2DE] rounded-lg p-0.5">
                  <button 
                    onClick={handleZoomOut} 
                    title="Zoom Out"
                    className="p-1.5 hover:bg-white rounded text-[#68716D] hover:text-[#191D1B]"
                  >
                    <ZoomOut className="w-4 h-4" />
                  </button>
                  <span className="text-xs font-mono font-medium text-[#191D1B] px-1.5">
                    {Math.round(zoomScale * 100)}%
                  </span>
                  <button 
                    onClick={handleZoomIn} 
                    title="Zoom In"
                    className="p-1.5 hover:bg-white rounded text-[#68716D] hover:text-[#191D1B]"
                  >
                    <ZoomIn className="w-4 h-4" />
                  </button>
                  <button 
                    onClick={handleResetZoom} 
                    title="Reset Zoom & Pan"
                    className="p-1.5 hover:bg-white rounded text-[#68716D] hover:text-[#191D1B]"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                  </button>
                </div>

                {svgContent && (
                  <button
                    onClick={handleDownloadSvg}
                    className="px-3 py-1.5 rounded-lg bg-[#E8F2F0] hover:bg-[#DDF0ED] text-[#126D65] border border-[#C2DCD7] text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Export SVG</span>
                  </button>
                )}

                <button
                  onClick={() => setIsFullscreen(false)}
                  className="w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Modal Interactive Canvas */}
            <div 
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
              className={`flex-1 overflow-auto bg-[#F7F7F4] p-8 flex items-center justify-center select-none ${isPanning ? 'cursor-grabbing' : 'cursor-grab'}`}
            >
              {visual.comparison_data && !svgContent ? (
                <div className="max-w-4xl w-full bg-white rounded-xl border border-[#DDE2DE] p-6 shadow-sm overflow-x-auto">
                  <h3 className="text-base font-bold text-[#191D1B] mb-4">{visual.title}</h3>
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-[#F7F7F4] border-b border-[#DDE2DE] text-[#191D1B] font-bold">
                        <th className="py-3 px-4">Evaluation Parameter</th>
                        <th className="py-3 px-4 text-[#8E9893]">Current Manual Process</th>
                        <th className="py-3 px-4 text-[#126D65] bg-[#E8F2F0]/60 font-bold">CALDIM Proposed Solution</th>
                        <th className="py-3 px-4 text-[#237A52]">Operational Impact</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EAEFED]">
                      {visual.comparison_data.map((row, idx) => (
                        <tr key={idx} className="hover:bg-[#F9FBFA]">
                          <td className="py-3 px-4 font-semibold text-[#191D1B]">{row.parameter}</td>
                          <td className="py-3 px-4 text-[#68716D]">{row.current_manual}</td>
                          <td className="py-3 px-4 text-[#104E49] font-medium bg-[#E8F2F0]/40">{row.caldim_proposed}</td>
                          <td className="py-3 px-4 text-[#237A52] font-semibold">{row.impact}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div 
                  style={{
                    transform: `translate(${panOffset.x}px, ${panOffset.y}px) scale(${zoomScale})`,
                    transformOrigin: 'center center',
                    transition: isPanning ? 'none' : 'transform 0.15s ease-out'
                  }}
                  className="w-full max-w-5xl flex items-center justify-center [&_svg]:max-w-full [&_svg]:h-auto"
                  dangerouslySetInnerHTML={{ __html: svgContent }} 
                />
              )}
            </div>

            {/* Modal Bottom Footer */}
            <div className="px-5 py-2.5 border-t border-[#DDE2DE] bg-[#FBFBFA] flex items-center justify-between text-xs text-[#8E9893]">
              <span>Tip: Click and drag canvas to pan &bull; Use zoom buttons to inspect stages</span>
              <span>CALDIM IntelliSolve AI Architecture Engine</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

