import React, { useState } from 'react';
import { ArrowRight, Info, CheckCircle2, AlertCircle, HelpCircle } from 'lucide-react';
import type { SolutionPresentationTabSpec, VisualNode } from '../../../types';

interface WorkflowTabProps {
  spec: SolutionPresentationTabSpec;
  svgContent: string;
  renderError: string | null;
  onSelectPrompt?: (promptText: string) => void;
}

export const WorkflowTab: React.FC<WorkflowTabProps> = ({
  spec,
  svgContent,
  renderError,
  onSelectPrompt
}) => {
  const [selectedNode, setSelectedNode] = useState<VisualNode | null>(null);

  const nodes = spec.nodes || [];

  return (
    <div className="space-y-4">
      {/* Workflow Legend Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl text-[11px] text-[#68716D]">
        <span className="font-semibold text-[#191D1B]">Process Stages:</span>
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#126D65]" />
            <span>Process Gate</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#16A34A]" />
            <span>Pass / Proceed</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#DC2626]" />
            <span>Quarantine / Exception</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#0284C7]" />
            <span>ERP Reconciliation</span>
          </span>
        </div>
      </div>

      {/* Mermaid SVG Canvas */}
      <div className="rounded-xl border border-[#DDE2DE] bg-[#FBFBFA] p-3 sm:p-5 flex items-center justify-center min-h-[220px] max-h-[500px] overflow-auto relative">
        {svgContent ? (
          <div 
            className="w-full flex items-center justify-center [&_svg]:max-w-full [&_svg]:h-auto"
            dangerouslySetInnerHTML={{ __html: svgContent }} 
          />
        ) : renderError ? (
          <div className="text-center p-4 space-y-2">
            <span className="text-xs text-[#8E9893]">Workflow syntax parsing notice</span>
            <div className="text-[11px] font-mono text-[#126D65] bg-[#E8F2F0] p-2 rounded-lg max-w-md mx-auto">
              {spec.title}
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-2 text-xs text-[#68716D]">
            <div className="w-4 h-4 border-2 border-[#126D65] border-t-transparent rounded-full animate-spin" />
            <span>Rendering interactive process workflow...</span>
          </div>
        )}
      </div>

      {/* Interactive Node Inspector (When node metadata is available) */}
      {nodes.length > 0 && (
        <div className="border border-[#DDE2DE] rounded-xl p-3.5 bg-white space-y-2.5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs font-bold text-[#191D1B]">
              <Info className="w-3.5 h-3.5 text-[#126D65]" />
              <span>Interactive Stage Operations Inspector</span>
            </div>
            <span className="text-[10px] text-[#8E9893]">Click any stage to drill down</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
            {nodes.map((node) => {
              const isSelected = selectedNode?.id === node.id;
              return (
                <button
                  key={node.id}
                  type="button"
                  onClick={() => setSelectedNode(isSelected ? null : node)}
                  className={`p-2 rounded-lg text-left text-xs transition-all border cursor-pointer ${
                    isSelected
                      ? 'bg-[#E8F2F0] border-[#126D65] text-[#104E49] shadow-xs'
                      : 'bg-[#F7F7F4] hover:bg-[#F0F2EF] border-[#EAEFED] text-[#191D1B]'
                  }`}
                >
                  <span className="font-bold text-[11px] block truncate">{node.label}</span>
                  {node.condition && (
                    <span className="text-[9px] font-medium text-[#DC2626] block truncate">
                      Cond: {node.condition}
                    </span>
                  )}
                  {node.operation && (
                    <span className="text-[10px] text-[#68716D] block truncate mt-0.5">
                      {node.operation}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {/* Selected Node Details Drawer */}
          {selectedNode && (
            <div className="mt-2 p-3 rounded-lg bg-[#E8F2F0]/60 border border-[#C2DCD7] space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold text-[#104E49] text-xs flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
                  Stage Specification: {selectedNode.label}
                </span>
                {onSelectPrompt && (
                  <button
                    type="button"
                    onClick={() => onSelectPrompt(`Explain details and exceptions for stage: ${selectedNode.label}`)}
                    className="text-[11px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer"
                  >
                    <span>Ask AI about this stage</span>
                    <ArrowRight className="w-3 h-3" />
                  </button>
                )}
              </div>

              {selectedNode.operation && (
                <p className="text-[#323B36] text-[11px] leading-relaxed">
                  <span className="font-semibold text-[#191D1B]">Core Operation:</span> {selectedNode.operation}
                </p>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                {selectedNode.inputs && selectedNode.inputs.length > 0 && (
                  <div className="space-y-1">
                    <span className="text-[10px] font-bold text-[#68716D] uppercase">Inputs:</span>
                    <div className="flex flex-wrap gap-1">
                      {selectedNode.inputs.map((inp, idx) => (
                        <span key={idx} className="px-1.5 py-0.5 rounded bg-white text-[10px] text-[#4A5550] border border-[#DDE2DE]">
                          {inp}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {selectedNode.outputs && selectedNode.outputs.length > 0 && (
                  <div className="space-y-1">
                    <span className="text-[10px] font-bold text-[#68716D] uppercase">Outputs:</span>
                    <div className="flex flex-wrap gap-1">
                      {selectedNode.outputs.map((out, idx) => (
                        <span key={idx} className="px-1.5 py-0.5 rounded bg-white text-[10px] text-[#16A34A] border border-[#C2DCD7] font-medium">
                          {out}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Key Architectural Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Workflow Highlights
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

