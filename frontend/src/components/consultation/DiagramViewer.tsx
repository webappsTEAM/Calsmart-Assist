import React from 'react';
import type { DiagramSpec } from '../../types';
import { Layers, ArrowRight, Cpu, Database, CheckCircle2 } from 'lucide-react';

interface DiagramViewerProps {
  spec: DiagramSpec;
}

export const DiagramViewer: React.FC<DiagramViewerProps> = ({ spec }) => {
  if (!spec || !spec.nodes || spec.nodes.length === 0) return null;

  return (
    <div className="my-3 rounded-xl bg-white border border-[#DDE2DE] p-4 md:p-5 shadow-subtle space-y-4">
      <div className="flex items-center justify-between border-b border-[#EAEFED] pb-3">
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-md bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
            <Layers className="w-3.5 h-3.5" />
          </div>
          <span className="text-xs font-bold text-[#191D1B] uppercase tracking-wider">{spec.title || 'Solution Workflow'}</span>
        </div>
        <span className="text-[10px] px-2 py-0.5 rounded bg-[#F0F2EF] text-[#68716D] font-mono font-medium">
          {spec.diagram_type.toUpperCase()}
        </span>
      </div>

      {spec.summary && (
        <p className="text-xs text-[#68716D] italic">
          "{spec.summary}"
        </p>
      )}

      {/* Visual Pipeline */}
      <div className="flex flex-col md:flex-row items-center justify-center gap-3 py-2 overflow-x-auto">
        {spec.nodes.map((node, index) => (
          <React.Fragment key={node.id}>
            <div className="flex-1 min-w-[140px] max-w-[200px] w-full p-3.5 rounded-lg bg-[#F7F7F4] border border-[#DDE2DE] hover:border-[#126D65] text-center transition-all group">
              <div className="w-7 h-7 mx-auto rounded-md bg-white border border-[#DDE2DE] text-[#126D65] flex items-center justify-center mb-2 shadow-subtle">
                {index === 0 ? (
                  <Database className="w-3.5 h-3.5" />
                ) : index === spec.nodes.length - 1 ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-[#237A52]" />
                ) : (
                  <Cpu className="w-3.5 h-3.5" />
                )}
              </div>
              <div className="text-xs font-bold text-[#191D1B] leading-tight">{node.label}</div>
              {node.sublabel && (
                <div className="text-[10px] text-[#68716D] mt-1 leading-snug">{node.sublabel}</div>
              )}
            </div>

            {index < spec.nodes.length - 1 && (
              <div className="text-[#126D65] shrink-0 flex items-center justify-center">
                <ArrowRight className="w-4 h-4 hidden md:block" />
                <span className="md:hidden text-xs">↓</span>
              </div>
            )}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
};
