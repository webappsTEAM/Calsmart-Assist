import React, { useState } from 'react';
import { Layers, Network, Server, HardDrive, Smartphone, Cpu, ArrowRight, Info, CheckCircle2 } from 'lucide-react';
import type { SolutionPresentationTabSpec, ArchitectureLayer } from '../../../types';
import { DiagramViewport } from '../DiagramViewport';

interface ArchitectureTabProps {
  spec: SolutionPresentationTabSpec;
  svgContent: string;
  renderError: string | null;
  onSelectPrompt?: (promptText: string) => void;
}

export const ArchitectureTab: React.FC<ArchitectureTabProps> = ({
  spec,
  svgContent,
  renderError,
  onSelectPrompt
}) => {
  const [viewMode, setViewMode] = useState<'layers' | 'mermaid'>('layers');
  const [selectedComponent, setSelectedComponent] = useState<{ name: string; layerName: string; layerIdx: number } | null>(null);

  const layers: ArchitectureLayer[] = spec.layers || [
    { name: "1. Touchpoints & Edge Devices", badge: "Operator Layer", items: ["Rugged Handheld Scanners", "Supervisor Web Portal", "Operator Mobile App", "Industrial Terminals"] },
    { name: "2. Application Gateway & Security", badge: "Security & Buffer", items: ["REST / WebSocket Gateway", "RBAC Auth Service", "Offline SQLite Buffer", "SSL Encryption"] },
    { name: "3. Business Execution Engines", badge: "Core Engine", items: ["Inbound Verification Matrix", "3D Dynamic Slotting", "Wave Pick Optimizer", "Fleet Telematics"] },
    { name: "4. Data & State Storage", badge: "Persistence", items: ["PostgreSQL Transactional DB", "Redis In-Memory State Cache", "Encrypted Document Store", "Audit Journal"] },
    { name: "5. External Enterprise Systems", badge: "Integration", items: ["SAP / Tally ERP Connectors", "Fleet GPS Telematics", "Thermal Label Printers", "Automated Conveyors"] }
  ];

  const getLayerIcon = (index: number) => {
    switch (index) {
      case 0:
        return <Smartphone className="w-4 h-4 text-[#126D65]" />;
      case 1:
        return <Server className="w-4 h-4 text-[#126D65]" />;
      case 2:
        return <Cpu className="w-4 h-4 text-[#126D65]" />;
      case 3:
        return <HardDrive className="w-4 h-4 text-[#126D65]" />;
      case 4:
      default:
        return <Network className="w-4 h-4 text-[#126D65]" />;
    }
  };

  return (
    <div className="space-y-4">
      {/* View Switcher Top Bar */}
      <div className="flex items-center justify-between bg-[#FBFBFA] border border-[#EAEFED] rounded-xl px-3.5 py-2">
        <div className="flex items-center gap-2">
          <Layers className="w-4 h-4 text-[#126D65]" />
          <span className="text-xs font-bold text-[#191D1B]">Multi-Tier Enterprise Architecture</span>
        </div>
        <div className="flex items-center gap-1 bg-[#F0F2EF] p-0.5 rounded-lg border border-[#DDE2DE]">
          <button
            type="button"
            onClick={() => setViewMode('layers')}
            className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-all cursor-pointer ${
              viewMode === 'layers'
                ? 'bg-white text-[#104E49] shadow-2xs'
                : 'text-[#68716D] hover:text-[#191D1B]'
            }`}
          >
            Layered Topology
          </button>
          <button
            type="button"
            onClick={() => setViewMode('mermaid')}
            className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-all cursor-pointer ${
              viewMode === 'mermaid'
                ? 'bg-white text-[#104E49] shadow-2xs'
                : 'text-[#68716D] hover:text-[#191D1B]'
            }`}
          >
            Mermaid Diagram
          </button>
        </div>
      </div>

      {/* Layered Topology Visual Card View */}
      {viewMode === 'layers' ? (
        <DiagramViewport
          title={spec.title || "Multi-Tier System Architecture Topology"}
          badge="LAYERED TOPOLOGY"
          isVerified={true}
          heightClass="min-h-[460px] h-[520px]"
          naturalWidth={1040}
          naturalHeight={520}
          defaultScaleMode="fit-width"
        >
          <div className="w-[1040px] p-4 bg-white border border-[#DDE2DE] rounded-2xl space-y-3 shadow-xs">
            {layers.map((layer, idx) => (
              <div key={idx} className="bg-[#FAFBF9] border border-[#DDE2DE] rounded-xl p-3 hover:border-[#126D65] transition-all shadow-2xs space-y-2">
                <div className="flex items-center justify-between pb-1.5 border-b border-[#F0F2EF]">
                  <div className="flex items-center gap-2">
                    <span className="p-1 rounded-md bg-[#E8F2F0]">
                      {getLayerIcon(idx)}
                    </span>
                    <span className="text-xs font-bold text-[#191D1B]">{layer.name}</span>
                  </div>
                  {layer.badge && (
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-[#E8F2F0] text-[#104E49] border border-[#C2DCD7]">
                      {layer.badge}
                    </span>
                  )}
                </div>

                {layer.description && (
                  <p className="text-[11px] text-[#68716D]">{layer.description}</p>
                )}

                <div className="grid grid-cols-4 gap-2 pt-1">
                  {layer.items.map((item, itemIdx) => {
                    const isSelected = selectedComponent?.name === item;
                    return (
                      <button
                        key={itemIdx}
                        type="button"
                        onClick={() => setSelectedComponent(isSelected ? null : { name: item, layerName: layer.name, layerIdx: idx })}
                        className={`p-2 rounded-lg text-left transition-all border cursor-pointer ${
                          isSelected
                            ? 'bg-[#E8F2F0] border-[#126D65] text-[#104E49] shadow-xs'
                            : 'bg-white hover:bg-[#F0F2EF] border-[#EAEFED] text-[#191D1B]'
                        }`}
                      >
                        <span className="text-[11px] font-bold block truncate">{item}</span>
                        <span className="text-[9.5px] text-[#8E9893] block truncate">
                          {idx === 0 ? 'User Touchpoint' : idx === 1 ? 'Gateway/Buffer' : idx === 2 ? 'Core Engine' : idx === 3 ? 'Persistence' : 'Integration'}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </DiagramViewport>
      ) : (
        /* Mermaid Architecture Diagram View */
        <DiagramViewport
          title={spec.title || "Enterprise Architecture Diagram"}
          badge="MERMAID ARCHITECTURE"
          isVerified={true}
          svgContent={svgContent}
          mermaidCode={spec.mermaid_code}
          heightClass="min-h-[420px] h-[520px]"
          defaultScaleMode="fit-screen"
        />
      )}

      {/* Interactive Component Inspector Drawer */}
      {selectedComponent && (
        <div className="p-3.5 rounded-xl bg-[#E8F2F0]/60 border border-[#C2DCD7] space-y-2 text-xs animate-in fade-in duration-150">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="font-bold text-[#104E49] text-xs flex items-center gap-1.5">
              <Info className="w-3.5 h-3.5 text-[#126D65]" />
              Architectural Component: {selectedComponent.name}
            </span>
            {onSelectPrompt && (
              <button
                type="button"
                onClick={() => onSelectPrompt(`Explain architecture, integration boundaries, and latency for: ${selectedComponent.name}`)}
                className="text-[11px] font-semibold text-[#126D65] hover:underline flex items-center gap-1 cursor-pointer bg-white px-2 py-0.5 rounded border border-[#C2DCD7]"
              >
                <span>Ask AI about this component</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            )}
          </div>
          <p className="text-[11px] text-[#323B36]">
            <strong className="text-[#191D1B]">Layer:</strong> {selectedComponent.layerName} &bull; Handles business transactions and provides high-availability execution within the enterprise topology.
          </p>
        </div>
      )}

      {/* Key Architectural Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3.5 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Architecture Highlights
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
