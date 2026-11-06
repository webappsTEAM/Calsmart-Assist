import React, { useState, useEffect, useRef } from 'react';
import mermaid from 'mermaid';
import { DiagramViewport } from './DiagramViewport';
import { AlertCircle, Code, RefreshCw } from 'lucide-react';

// Initialize Mermaid with CALDIM industrial styling tokens once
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
      sequence: {
        useMaxWidth: false,
        actorFontSize: 13,
        noteFontSize: 12,
        messageFontSize: 12
      },
      er: {
        useMaxWidth: false,
        fontSize: 12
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
        tertiaryTextColor: '#191D1B',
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

export interface MermaidDiagramProps {
  code: string;
  title?: string;
  subtitle?: string;
  badge?: string;
  isVerified?: boolean;
  heightClass?: string;
  showToolbar?: boolean;
}

export const MermaidDiagram: React.FC<MermaidDiagramProps> = ({
  code,
  title = 'Mermaid Architecture Diagram',
  subtitle,
  badge = 'ARCHITECTURE',
  isVerified = true,
  heightClass = 'min-h-[380px] h-[480px]',
  showToolbar = true
}) => {
  const [svgContent, setSvgContent] = useState<string>('');
  const [renderError, setRenderError] = useState<string | null>(null);
  const [isRendering, setIsRendering] = useState<boolean>(true);
  const uniqueIdRef = useRef(`mermaid-${Math.random().toString(36).substring(2, 9)}`);

  useEffect(() => {
    ensureMermaidInitialized();

    const cleanCode = (code || '').trim();
    if (!cleanCode) {
      setSvgContent('');
      setIsRendering(false);
      return;
    }

    let isMounted = true;
    const render = async () => {
      try {
        setIsRendering(true);
        setRenderError(null);
        const renderId = `${uniqueIdRef.current}-${Date.now().toString(36)}`;
        const { svg } = await mermaid.render(renderId, cleanCode);
        if (isMounted) {
          setSvgContent(svg);
          setIsRendering(false);
        }
      } catch (err: any) {
        console.warn('Mermaid rendering notice:', err);
        if (isMounted) {
          setRenderError(err?.message || 'Diagram syntax could not be rendered as SVG');
          setIsRendering(false);
        }
      }
    };

    render();
    return () => {
      isMounted = false;
    };
  }, [code]);

  if (isRendering && !svgContent) {
    return (
      <div className={`w-full bg-[#FBFBFA] border border-[#DDE2DE] rounded-xl flex items-center justify-center ${heightClass}`}>
        <div className="flex items-center gap-2.5 text-xs text-[#68716D] font-medium">
          <RefreshCw className="w-4 h-4 text-[#126D65] animate-spin" />
          <span>Rendering high-resolution diagram...</span>
        </div>
      </div>
    );
  }

  if (renderError && !svgContent) {
    return (
      <div className="w-full bg-white border border-amber-200 rounded-xl p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-bold text-amber-800">
          <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
          <span>Diagram Parsing Notice</span>
        </div>
        <p className="text-xs text-[#4A5550]">
          The generated diagram could not be rendered visually: {renderError}
        </p>
        <div className="p-3 bg-[#0F172A] text-teal-300 font-mono text-[11px] rounded-lg overflow-x-auto">
          <pre>{code}</pre>
        </div>
      </div>
    );
  }

  return (
    <DiagramViewport
      title={title}
      subtitle={subtitle}
      badge={badge}
      isVerified={isVerified}
      svgContent={svgContent}
      mermaidCode={code}
      heightClass={heightClass}
      showToolbar={showToolbar}
    />
  );
};

