import React, { useState } from 'react';
import { 
  ArrowRight, 
  Info, 
  CheckCircle2, 
  GitFork, 
  ArrowLeftRight,
  Package,
  Layers,
  Box,
  ShoppingCart,
  Truck,
  RotateCcw
} from 'lucide-react';
import type { SolutionPresentationTabSpec, VisualNode } from '../../../types';
import { DiagramViewport } from '../DiagramViewport';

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
  const [viewMode, setViewMode] = useState<'pipeline' | 'flowchart'>(() => {
    return (spec.stages && spec.stages.length > 0) ? 'pipeline' : 'flowchart';
  });

  const nodes = spec.nodes || [];
  const stages = spec.stages || [];

  // Upstream and downstream nodes for selected node
  const selectedIndex = selectedNode ? nodes.findIndex(n => n.id === selectedNode.id) : -1;
  const upstreamNode = selectedIndex > 0 ? nodes[selectedIndex - 1] : null;
  const downstreamNode = selectedIndex >= 0 && selectedIndex < nodes.length - 1 ? nodes[selectedIndex + 1] : null;

  const getStageIcon = (id: string, idx: number) => {
    if (id.includes('receiving') || idx === 0) return <Package className="w-4 h-4 text-blue-600" />;
    if (id.includes('putaway') || idx === 1) return <Layers className="w-4 h-4 text-emerald-600" />;
    if (id.includes('inventory') || idx === 2) return <Box className="w-4 h-4 text-amber-600" />;
    if (id.includes('fulfillment') || idx === 3) return <ShoppingCart className="w-4 h-4 text-purple-600" />;
    return <Truck className="w-4 h-4 text-teal-600" />;
  };

  const getStageColors = (color?: string) => {
    switch (color) {
      case 'blue':
        return {
          bg: 'bg-[#EFF6FF]',
          border: 'border-[#BFDBFE]',
          headerText: 'text-[#1E3A8A]',
          iconBg: 'bg-blue-100',
          bulletText: 'text-[#1E293B]'
        };
      case 'green':
        return {
          bg: 'bg-[#F0FDF4]',
          border: 'border-[#BBF7D0]',
          headerText: 'text-[#14532D]',
          iconBg: 'bg-emerald-100',
          bulletText: 'text-[#1E293B]'
        };
      case 'yellow':
        return {
          bg: 'bg-[#FEFCE8]',
          border: 'border-[#FEF08A]',
          headerText: 'text-[#713F12]',
          iconBg: 'bg-amber-100',
          bulletText: 'text-[#1E293B]'
        };
      case 'purple':
        return {
          bg: 'bg-[#FAF5FF]',
          border: 'border-[#E9D5FF]',
          headerText: 'text-[#581C87]',
          iconBg: 'bg-purple-100',
          bulletText: 'text-[#1E293B]'
        };
      case 'teal':
      default:
        return {
          bg: 'bg-[#F0FDFA]',
          border: 'border-[#99F6E4]',
          headerText: 'text-[#134E4A]',
          iconBg: 'bg-teal-100',
          bulletText: 'text-[#1E293B]'
        };
    }
  };

  return (
    <div className="space-y-4">
      {/* Workflow Legend & Mode Toggle Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl text-[11px] text-[#68716D]">
        <div className="flex items-center gap-1.5">
          <GitFork className="w-3.5 h-3.5 text-[#126D65]" />
          <span className="font-semibold text-[#191D1B]">Process View:</span>
          {stages.length > 0 && (
            <span className="text-[#8E9893]">({stages.length} Connected Operational Stages)</span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {stages.length > 0 && (
            <div className="flex items-center bg-[#F0F2EF] p-0.5 rounded-lg border border-[#DDE2DE]">
              <button
                type="button"
                onClick={() => setViewMode('pipeline')}
                className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-all cursor-pointer ${
                  viewMode === 'pipeline'
                    ? 'bg-white text-[#126D65] shadow-xs'
                    : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Pipeline View
              </button>
              <button
                type="button"
                onClick={() => setViewMode('flowchart')}
                className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-all cursor-pointer ${
                  viewMode === 'flowchart'
                    ? 'bg-white text-[#126D65] shadow-xs'
                    : 'text-[#68716D] hover:text-[#191D1B]'
                }`}
              >
                Detailed Flowchart
              </button>
            </div>
          )}
        </div>
      </div>

      {/* 1. PIPELINE STAGE VIEW IN DIAGRAM VIEWPORT */}
      {viewMode === 'pipeline' && stages.length > 0 ? (
        <DiagramViewport
          title={spec.title || "End-to-End Operational Workflow"}
          badge="PROCESS PIPELINE"
          isVerified={Boolean(spec.is_verified)}
          heightClass="min-h-[290px] h-[330px]"
          naturalWidth={1060}
          naturalHeight={260}
          defaultScaleMode="fit-width"
        >
          <div className="w-[1060px] h-[260px] p-4 bg-white border border-[#DDE2DE] rounded-2xl flex flex-col justify-between shadow-xs">
            {/* 5 Horizontal Stages with Directional Connectors */}
            <div className="flex items-stretch gap-2.5">
              {stages.map((stage, idx) => {
                const styles = getStageColors(stage.color);
                const isLast = idx === stages.length - 1;

                return (
                  <React.Fragment key={stage.id || idx}>
                    <div className={`flex-1 rounded-xl border ${styles.border} ${styles.bg} p-3 flex flex-col justify-between shadow-2xs`}>
                      <div className="space-y-1.5">
                        <div className="flex items-center gap-2">
                          <div className={`w-6 h-6 rounded-lg ${styles.iconBg} flex items-center justify-center shrink-0`}>
                            {getStageIcon(stage.id, idx)}
                          </div>
                          <h4 className={`text-xs font-bold leading-tight ${styles.headerText}`}>
                            {stage.title}
                          </h4>
                        </div>

                        <ul className="space-y-0.5 text-[10.5px] pt-1">
                          {stage.items.map((item, itemIdx) => (
                            <li key={itemIdx} className={`flex items-start gap-1 leading-snug ${styles.bulletText}`}>
                              <span className="text-[#8E9893] text-xs leading-none mt-0.5">•</span>
                              <span className="font-semibold">{item}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    {!isLast && (
                      <div className="flex items-center justify-center px-0.5 shrink-0">
                        <ArrowRight className="w-4 h-4 text-[#126D65]" />
                      </div>
                    )}
                  </React.Fragment>
                );
              })}
            </div>

            {/* Closed-Loop Real-Time Visibility Feedback Bar */}
            {spec.closed_loop_label && (
            <div className="relative pt-3 pb-1">
              <div className="w-full flex items-center gap-2">
                <div className="h-[2px] flex-1 bg-emerald-500 rounded-full relative">
                  <div className="absolute left-0 -top-[3px] w-0 h-0 border-t-[4px] border-t-transparent border-b-[4px] border-b-transparent border-r-[6px] border-r-emerald-500" />
                </div>

                <div className="px-4 py-1.5 rounded-full border border-emerald-400 bg-emerald-50 text-emerald-800 text-[11px] font-bold flex items-center gap-2 shadow-2xs shrink-0">
                  <RotateCcw className="w-3.5 h-3.5 text-emerald-600 animate-spin-slow" />
                  <span>{spec.closed_loop_label}</span>
                </div>

                <div className="h-[2px] flex-1 bg-emerald-500 rounded-full relative">
                  <div className="absolute right-0 -top-[3px] w-0 h-0 border-t-[4px] border-t-transparent border-b-[4px] border-b-transparent border-l-[6px] border-l-emerald-500" />
                </div>
              </div>
            </div>
            )}
          </div>
        </DiagramViewport>
      ) : (
        /* 2. DETAILED MERMAID FLOWCHART IN DIAGRAM VIEWPORT */
        <DiagramViewport
          title={spec.title || "Detailed Process Flowchart"}
          badge="MERMAID WORKFLOW"
          isVerified={Boolean(spec.is_verified)}
          svgContent={svgContent}
          mermaidCode={spec.mermaid_code}
          heightClass="min-h-[380px] h-[480px]"
          defaultScaleMode="fit-screen"
        />
      )}

      {/* Interactive Node Operations Inspector */}
      {nodes.length > 0 && (
        <div className="border border-[#DDE2DE] rounded-xl p-3.5 bg-white space-y-2.5 shadow-2xs">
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
                  className={`p-2.5 rounded-lg text-left text-xs transition-all border cursor-pointer ${
                    isSelected
                      ? 'bg-[#E8F2F0] border-[#126D65] text-[#104E49] shadow-xs'
                      : 'bg-[#F7F7F4] hover:bg-[#F0F2EF] border-[#EAEFED] text-[#191D1B]'
                  }`}
                >
                  <span className="font-bold text-[11px] block truncate">{node.label}</span>
                  {node.condition && (
                    <span className="text-[9px] font-semibold text-[#DC2626] block truncate mt-0.5">
                      Gate: {node.condition}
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
            <div className="mt-3 p-3.5 rounded-xl bg-[#E8F2F0]/60 border border-[#C2DCD7] space-y-2.5 text-xs animate-in fade-in duration-150">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <span className="font-bold text-[#104E49] text-xs flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-[#126D65]" />
                  Stage Specification: {selectedNode.label}
                </span>
                {onSelectPrompt && (
                  <button
                    type="button"
                    onClick={() => onSelectPrompt(`Explain details, failure modes, and operational rules for stage: ${selectedNode.label}`)}
                    className="text-[11px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer bg-white px-2 py-0.5 rounded border border-[#C2DCD7]"
                  >
                    <span>Ask AI about this stage</span>
                    <ArrowRight className="w-3 h-3" />
                  </button>
                )}
              </div>

              {selectedNode.operation && (
                <p className="text-[#323B36] text-[11px] leading-relaxed">
                  <span className="font-semibold text-[#191D1B]">Core Responsibility:</span> {selectedNode.operation}
                </p>
              )}

              {/* Upstream and Downstream Highlights */}
              {(upstreamNode || downstreamNode) && (
                <div className="flex items-center gap-2 text-[10px] bg-white/80 p-2 rounded-lg border border-[#DDE2DE] flex-wrap">
                  <ArrowLeftRight className="w-3 h-3 text-[#126D65]" />
                  {upstreamNode && (
                    <span>
                      <strong className="text-[#68716D]">Upstream:</strong> {upstreamNode.label}
                    </span>
                  )}
                  {upstreamNode && downstreamNode && <span className="text-[#C2DCD7]">&bull;</span>}
                  {downstreamNode && (
                    <span>
                      <strong className="text-[#68716D]">Downstream:</strong> {downstreamNode.label}
                    </span>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                {selectedNode.inputs && selectedNode.inputs.length > 0 && (
                  <div className="space-y-1">
                    <span className="text-[10px] font-bold text-[#68716D] uppercase">Inputs:</span>
                    <div className="flex flex-wrap gap-1">
                      {selectedNode.inputs.map((inp, idx) => (
                        <span key={idx} className="px-2 py-0.5 rounded bg-white text-[10px] text-[#4A5550] border border-[#DDE2DE]">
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
                        <span key={idx} className="px-2 py-0.5 rounded bg-white text-[10px] text-[#16A34A] border border-[#C2DCD7] font-medium">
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
    </div>
  );
};
