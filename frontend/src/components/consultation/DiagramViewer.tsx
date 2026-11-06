import React from 'react';
import type { DiagramSpec } from '../../types';
import { ArrowRight, Cpu, Database, CheckCircle2 } from 'lucide-react';
import { DiagramViewport } from './DiagramViewport';

interface DiagramViewerProps {
  spec: DiagramSpec;
}

export const DiagramViewer: React.FC<DiagramViewerProps> = ({ spec }) => {
  if (!spec || !spec.nodes || spec.nodes.length === 0) return null;

  const nodeCount = spec.nodes.length;
  const naturalWidth = Math.max(nodeCount * 220 + 80, 800);
  const naturalHeight = 220;

  return (
    <DiagramViewport
      title={spec.title || 'Solution Process Workflow'}
      subtitle={spec.summary}
      badge={(spec.diagram_type || 'WORKFLOW').toUpperCase()}
      isVerified={true}
      heightClass="min-h-[260px] h-[300px]"
      naturalWidth={naturalWidth}
      naturalHeight={naturalHeight}
      defaultScaleMode="fit-width"
    >
      <div 
        style={{ width: `${naturalWidth}px`, height: `${naturalHeight}px` }}
        className="p-4 bg-white border border-[#DDE2DE] rounded-2xl flex items-center justify-between gap-3 shadow-xs"
      >
        {spec.nodes.map((node, index) => (
          <React.Fragment key={node.id}>
            <div className="flex-1 min-w-[170px] max-w-[240px] p-4 rounded-xl bg-[#FAFBF9] border border-[#DDE2DE] hover:border-[#126D65] text-center transition-all shadow-2xs group">
              <div className="w-8 h-8 mx-auto rounded-lg bg-white border border-[#DDE2DE] text-[#126D65] flex items-center justify-center mb-2 shadow-2xs">
                {index === 0 ? (
                  <Database className="w-4 h-4 text-[#0284C7]" />
                ) : index === spec.nodes.length - 1 ? (
                  <CheckCircle2 className="w-4 h-4 text-[#16A34A]" />
                ) : (
                  <Cpu className="w-4 h-4 text-[#126D65]" />
                )}
              </div>
              <div className="text-xs font-bold text-[#191D1B] leading-tight">{node.label}</div>
              {node.sublabel && (
                <div className="text-[10px] text-[#68716D] mt-1 leading-snug">{node.sublabel}</div>
              )}
            </div>

            {index < spec.nodes.length - 1 && (
              <div className="text-[#126D65] shrink-0 flex items-center justify-center px-1">
                <ArrowRight className="w-5 h-5 text-[#126D65]" />
              </div>
            )}
          </React.Fragment>
        ))}
      </div>
    </DiagramViewport>
  );
};
