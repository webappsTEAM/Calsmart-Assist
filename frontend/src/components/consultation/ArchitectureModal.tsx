import React from 'react';
import { X, Layers, Server, Database, Smartphone, ShieldCheck, CheckCircle2 } from 'lucide-react';
import { DiagramViewport } from './DiagramViewport';

interface ArchitectureModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ArchitectureModal: React.FC<ArchitectureModalProps> = ({
  isOpen,
  onClose
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/80 backdrop-blur-xs p-3 sm:p-5">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-4xl w-full max-h-[92vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="p-4 sm:p-5 border-b border-[#DDE2DE] flex items-center justify-between bg-[#FBFBFA] shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center border border-[#C2DCD7]">
              <Layers className="w-5 h-5 text-[#126D65]" />
            </div>
            <div>
              <h3 className="text-sm sm:text-base font-bold text-[#191D1B]">CALDIM Enterprise Solution Architecture</h3>
              <p className="text-xs text-[#68716D]">End-to-end edge-to-cloud operational topology & integrations</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center cursor-pointer transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content with Diagram Viewport */}
        <div className="p-4 sm:p-6 overflow-y-auto space-y-4 flex-1">
          <DiagramViewport
            title="System Topology & Integration Layers"
            badge="ENTERPRISE TOPOLOGY"
            isVerified={true}
            heightClass="min-h-[320px] h-[360px]"
            naturalWidth={920}
            naturalHeight={340}
            defaultScaleMode="fit-width"
            allowFullscreen={false}
          >
            <div className="w-[920px] p-4 bg-white border border-[#DDE2DE] rounded-2xl space-y-3.5 shadow-xs">
              {/* 3 Tier Layout */}
              <div className="grid grid-cols-3 gap-3">
                {/* Tier 1: Floor Devices */}
                <div className="bg-[#FAFBF9] border border-[#DDE2DE] rounded-xl p-3.5 space-y-2 shadow-2xs">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#191D1B] pb-1 border-b border-[#EAEFED]">
                    <Smartphone className="w-4 h-4 text-[#126D65]" />
                    <span>1. Physical & IoT Layer</span>
                  </div>
                  <ul className="text-xs text-[#4A5550] space-y-1 font-medium list-disc pl-4 pt-1">
                    <li>2D / QR Bin Location Badges</li>
                    <li>Handheld Industrial Scanners</li>
                    <li>Forklift Mounted Tablets</li>
                    <li>BLE Beacon / RFID Portals</li>
                  </ul>
                </div>

                {/* Tier 2: CALDIM Engine */}
                <div className="bg-[#F0FDFA] border-2 border-[#126D65] rounded-xl p-3.5 space-y-2 shadow-xs">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#104E49] pb-1 border-b border-[#99F6E4]">
                    <Server className="w-4 h-4 text-[#126D65]" />
                    <span>2. CALDIM Core Platform</span>
                  </div>
                  <ul className="text-xs text-[#104E49] font-bold space-y-1 list-disc pl-4 pt-1">
                    <li>3D Digital Twin Layout</li>
                    <li>Real-Time Bin Allocation</li>
                    <li>Shortest Path Picking Optimizer</li>
                    <li>Automated Perpetual Cycle Count</li>
                  </ul>
                </div>

                {/* Tier 3: Enterprise Integration */}
                <div className="bg-[#FAFBF9] border border-[#DDE2DE] rounded-xl p-3.5 space-y-2 shadow-2xs">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#191D1B] pb-1 border-b border-[#EAEFED]">
                    <Database className="w-4 h-4 text-[#126D65]" />
                    <span>3. Enterprise ERP Sync</span>
                  </div>
                  <ul className="text-xs text-[#4A5550] space-y-1 font-medium list-disc pl-4 pt-1">
                    <li>Bi-directional SAP / Oracle Connector</li>
                    <li>Automated Goods Receipt (GRN)</li>
                    <li>Dispatch Manifest Reconciliation</li>
                    <li>Immutable Cryptographic Audit Trail</li>
                  </ul>
                </div>
              </div>

              {/* Security & Reliability Banner */}
              <div className="bg-emerald-50/60 border border-emerald-200 rounded-xl p-3 flex items-center gap-3">
                <ShieldCheck className="w-5 h-5 text-emerald-600 shrink-0" />
                <div className="text-xs">
                  <span className="font-bold text-[#191D1B]">Offline-First Edge Resilience: </span>
                  <span className="text-[#4A5550]">
                    Edge handheld terminals buffer scan operations locally during network disruptions, eliminating picking stalls.
                  </span>
                </div>
              </div>
            </div>
          </DiagramViewport>

          {/* Key Architectural Highlights */}
          <div className="space-y-2 pt-1">
            <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-[#126D65]" />
              Key Technical Capabilities
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="border border-[#DDE2DE] rounded-xl p-3.5 bg-[#FAFBF9]">
                <h5 className="text-xs font-bold text-[#104E49] mb-1">Sub-Second State Synchronization</h5>
                <p className="text-xs text-[#68716D] leading-relaxed">
                  Stock movements are reflected in the digital twin in under 200ms, eliminating ghost inventory and duplicate reservations.
                </p>
              </div>
              <div className="border border-[#DDE2DE] rounded-xl p-3.5 bg-[#FAFBF9]">
                <h5 className="text-xs font-bold text-[#104E49] mb-1">Seamless Enterprise Connectors</h5>
                <p className="text-xs text-[#68716D] leading-relaxed">
                  Standard REST & WebSocket interfaces connect directly to SAP, Microsoft Dynamics, Tally, or custom internal manufacturing systems.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="p-3.5 sm:p-4 border-t border-[#DDE2DE] bg-[#FBFBFA] flex items-center justify-between shrink-0">
          <span className="text-xs text-[#8E9893]">Tip: Drag canvas to pan or use zoom controls</span>
          <button
            onClick={onClose}
            className="px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg shadow-xs transition-colors cursor-pointer"
          >
            Close Architecture
          </button>
        </div>
      </div>
    </div>
  );
};
