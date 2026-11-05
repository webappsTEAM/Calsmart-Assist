import React, { useState } from 'react';
import { Layers, Network, Server, ArrowDownUp, CheckCircle2, Shield, HardDrive, Smartphone, Cpu } from 'lucide-react';
import type { SolutionPresentationTabSpec } from '../../../types';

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

  const layers = spec.layers || [
    { name: "1. User Applications", badge: "Touchpoints", items: ["Rugged Scanners", "Supervisor Portal", "Driver Mobile App"] },
    { name: "2. Application Platform", badge: "Core Engine", items: ["FastAPI Service Mesh", "PostgreSQL Ledger", "Redis Event Bus"] },
    { name: "3. Business Modules", badge: "Execution Suite", items: ["Inbound Engine", "3D Putaway Matrix", "Wave Pick Optimizer", "Fleet Dispatch"] },
    { name: "4. Integration Layer", badge: "Bridges", items: ["REST/WebSocket Gateway", "Offline SQLite Buffer", "e-Way Bill Connector"] },
    { name: "5. External Systems", badge: "Connected Infrastructure", items: ["SAP / Tally ERP", "GPS Telematics", "Zebra Label Printers"] }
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
        return <Network className="w-4 h-4 text-[#126D65]" />;
      case 4:
      default:
        return <HardDrive className="w-4 h-4 text-[#126D65]" />;
    }
  };

  return (
    <div className="space-y-4">
      {/* View Switcher Top Bar */}
      <div className="flex items-center justify-between bg-[#FBFBFA] border border-[#EAEFED] rounded-xl px-3 py-2">
        <div className="flex items-center gap-2">
          <Layers className="w-4 h-4 text-[#126D65]" />
          <span className="text-xs font-bold text-[#191D1B]">System Topology & Multi-Tier Architecture</span>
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
        <div className="space-y-2.5">
          {layers.map((layer, idx) => (
            <React.Fragment key={idx}>
              <div className="bg-white border border-[#DDE2DE] rounded-xl p-3 sm:p-4 hover:border-[#C2DCD7] transition-all shadow-2xs">
                <div className="flex items-center justify-between mb-2 pb-1.5 border-b border-[#F0F2EF]">
                  <div className="flex items-center gap-2">
                    <span className="p-1 rounded-md bg-[#E8F2F0]">
                      {getLayerIcon(idx)}
                    </span>
                    <span className="text-xs font-bold text-[#191D1B]">{layer.name}</span>
                  </div>
                  {layer.badge && (
                    <span className="text-[10px] font-medium px-2 py-0.5 rounded bg-[#E8F2F0] text-[#104E49] border border-[#C2DCD7]">
                      {layer.badge}
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {layer.items.map((item, itemIdx) => (
                    <div
                      key={itemIdx}
                      className="p-2 rounded-lg bg-[#F7F7F4] border border-[#EAEFED] text-[11px] font-medium text-[#191D1B] flex items-center justify-between group hover:bg-[#E8F2F0]/40 transition-colors"
                    >
                      <span className="truncate" title={item}>{item}</span>
                    </div>
                  ))}
                </div>
              </div>

              {idx < layers.length - 1 && (
                <div className="flex items-center justify-center my-0.5">
                  <div className="flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-[#EAEFED] text-[#68716D] text-[10px] font-mono">
                    <ArrowDownUp className="w-3 h-3 text-[#126D65]" />
                    <span>REST / WebSocket / Modbus Bus</span>
                  </div>
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      ) : (
        /* Mermaid Diagram View */
        <div className="rounded-xl border border-[#DDE2DE] bg-[#FBFBFA] p-3 sm:p-5 flex items-center justify-center min-h-[240px] max-h-[500px] overflow-auto">
          {svgContent ? (
            <div 
              className="w-full flex items-center justify-center [&_svg]:max-w-full [&_svg]:h-auto"
              dangerouslySetInnerHTML={{ __html: svgContent }} 
            />
          ) : renderError ? (
            <div className="text-center p-4 space-y-2">
              <span className="text-xs text-[#8E9893]">Architecture schematic note</span>
              <div className="text-[11px] font-mono text-[#126D65] bg-[#E8F2F0] p-2 rounded-lg max-w-md mx-auto">
                {spec.title}
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-xs text-[#68716D]">
              <div className="w-4 h-4 border-2 border-[#126D65] border-t-transparent rounded-full animate-spin" />
              <span>Rendering system architecture topology...</span>
            </div>
          )}
        </div>
      )}

      {/* Security & Reliability Annotation */}
      <div className="bg-[#E8F2F0]/50 border border-[#C2DCD7] rounded-xl p-3 flex items-start gap-2.5 text-xs text-[#104E49]">
        <Shield className="w-4 h-4 text-[#126D65] shrink-0 mt-0.5" />
        <div className="space-y-0.5 leading-relaxed">
          <span className="font-bold block text-[11px] uppercase tracking-wider">Enterprise Boundary Isolation & Resilience</span>
          <p className="text-[11px] text-[#323B36]">
            Edge terminals synchronize via an offline SQLite buffer guaranteeing store-and-forward survivability during full factory network drops. Central platform maintains token-authenticated REST and WebSocket bridges to corporate ERPs.
          </p>
        </div>
      </div>

      {/* Key Takeaways */}
      {spec.key_takeaways && spec.key_takeaways.length > 0 && (
        <div className="space-y-1.5 bg-[#FBFBFA] border border-[#EAEFED] rounded-xl p-3">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#191D1B] flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            Key Architecture Properties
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

