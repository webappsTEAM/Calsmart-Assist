import React from 'react';
import { X, Layers, ArrowRight, Server, Database, Smartphone, ShieldCheck } from 'lucide-react';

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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-3xl w-full max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="p-5 border-b border-[#DDE2DE] flex items-center justify-between bg-white shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <Layers className="w-5 h-5 text-[#126D65]" />
            </div>
            <div>
              <h3 className="text-base font-bold text-[#191D1B]">CALDIM WMS Solution Architecture</h3>
              <p className="text-xs text-[#68716D]">End-to-end edge-to-cloud operational topology</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto space-y-6">
          {/* Architecture Diagram Visualization */}
          <div className="border border-[#DDE2DE] rounded-xl p-5 bg-[#F7F7F4] space-y-4">
            <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wider">
              System Topology & Integration Layers
            </h4>

            {/* 3 Tier Layout */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {/* Tier 1: Floor Devices */}
              <div className="bg-white border border-[#DDE2DE] rounded-xl p-3.5 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-[#191D1B]">
                  <Smartphone className="w-4 h-4 text-[#126D65]" />
                  <span>1. Physical & IoT Layer</span>
                </div>
                <ul className="text-xs text-[#68716D] space-y-1 list-disc pl-4">
                  <li>2D / QR Bin Location Badges</li>
                  <li>Handheld RF Scanners</li>
                  <li>Forklift Mounted Tablets</li>
                  <li>BLE Beacon / RFID Portals</li>
                </ul>
              </div>

              {/* Tier 2: CALDIM WMS Engine */}
              <div className="bg-white border-2 border-[#126D65] rounded-xl p-3.5 space-y-2 shadow-xs">
                <div className="flex items-center gap-2 text-xs font-bold text-[#104E49]">
                  <Server className="w-4 h-4 text-[#126D65]" />
                  <span>2. CALDIM Core WMS</span>
                </div>
                <ul className="text-xs text-[#191D1B] font-medium space-y-1 list-disc pl-4">
                  <li>3D Digital Twin Layout</li>
                  <li>Real-Time Bin Allocation</li>
                  <li>Picking Path Optimizer</li>
                  <li>Automated Cycle Counting</li>
                </ul>
              </div>

              {/* Tier 3: Enterprise Integration */}
              <div className="bg-white border border-[#DDE2DE] rounded-xl p-3.5 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-[#191D1B]">
                  <Database className="w-4 h-4 text-[#126D65]" />
                  <span>3. Enterprise ERP Sync</span>
                </div>
                <ul className="text-xs text-[#68716D] space-y-1 list-disc pl-4">
                  <li>Bi-directional SAP / Oracle Connector</li>
                  <li>Automated Goods Receipt (GRN)</li>
                  <li>Dispatch Note Reconciliation</li>
                  <li>Audit Trail & Traceability</li>
                </ul>
              </div>
            </div>

            {/* Security & Reliability Banner */}
            <div className="bg-white border border-[#DDE2DE] rounded-lg p-3 flex items-center gap-3">
              <ShieldCheck className="w-5 h-5 text-emerald-600 shrink-0" />
              <div className="text-xs">
                <span className="font-bold text-[#191D1B]">Offline-First Resilience: </span>
                <span className="text-[#68716D]">
                  Edge collectors queue scan operations locally in the event of floor network drops, eliminating picking delays.
                </span>
              </div>
            </div>
          </div>

          {/* Key Architectural Highlights */}
          <div className="space-y-2">
            <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider">
              Key Technical Capabilities
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="border border-[#DDE2DE] rounded-lg p-3 bg-white">
                <h5 className="text-xs font-bold text-[#104E49] mb-1">Sub-second Latency</h5>
                <p className="text-xs text-[#68716D]">
                  Stock movements are reflected in the digital twin in under 200ms, preventing ghost inventory and duplicate reservations.
                </p>
              </div>
              <div className="border border-[#DDE2DE] rounded-lg p-3 bg-white">
                <h5 className="text-xs font-bold text-[#104E49] mb-1">Seamless ERP Adapter</h5>
                <p className="text-xs text-[#68716D]">
                  Standard REST & webhook interfaces connect directly to SAP, Microsoft Dynamics, Tally, or custom internal manufacturing systems.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-[#DDE2DE] bg-[#F7F7F4] flex items-center justify-end shrink-0">
          <button
            onClick={onClose}
            className="px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg shadow-xs transition-colors"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};

