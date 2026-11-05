import React from 'react';
import { 
  X, 
  Calendar, 
  CheckCircle2, 
  Clock, 
  Layers, 
  FileCheck, 
  AlertTriangle, 
  Download 
} from 'lucide-react';
import type { RoadmapPhase } from '../../types';

interface ImplementationPlanModalProps {
  isOpen: boolean;
  onClose: () => void;
  phases?: RoadmapPhase[];
  onDownloadProposal?: () => void;
}

export const ImplementationPlanModal: React.FC<ImplementationPlanModalProps> = ({
  isOpen,
  onClose,
  phases,
  onDownloadProposal
}) => {
  if (!isOpen) return null;

  const defaultPhases: RoadmapPhase[] = phases && phases.length > 0 ? phases : [
    {
      phase_number: 1,
      name: 'Phase 1 — Assessment & Process Mapping',
      duration: '1–2 weeks',
      description: 'Understand process, physical inventory flow, storage constraints and ERP handoff requirements.',
      status: 'completed',
      deliverables: [
        'Detailed layout & storage capacity audit report',
        'SKU velocity & picking pathway analysis',
        'ERP/SAP interface & data contract specification'
      ],
      dependencies: ['Floor layout drawings', 'Current inventory master file'],
      risks: ['Access to physical racks during operating hours']
    },
    {
      phase_number: 2,
      name: 'Phase 2 — Solution Design & System Config',
      duration: '2–3 weeks',
      description: 'Define digital WMS setup, 2D/3D bin location taxonomy, barcode/RFID tag encoding and workflow triggers.',
      status: 'in_progress',
      deliverables: [
        'Bin location coding schema & physical signage blueprint',
        'Configured staging and receiving rules',
        'Handheld RF scanner & mobile app profiles'
      ],
      dependencies: ['Sign-off on Phase 1 data contract'],
      risks: ['Wi-Fi dead zones in racking aisles']
    },
    {
      phase_number: 3,
      name: 'Phase 3 — Implementation & Pilot Rollout',
      duration: '4–6 weeks',
      description: 'System configuration, physical barcoding/labeling, ERP synchronization and single-line pilot run.',
      status: 'upcoming',
      deliverables: [
        'Full physical bin tagging & stock initial count',
        'Real-time automated sync with ERP inventory records',
        'Pilot validation for inbound receipt to dispatch flow'
      ],
      dependencies: ['Network infrastructure readiness'],
      risks: ['Initial operator resistance to scan routines']
    },
    {
      phase_number: 4,
      name: 'Phase 4 — Full Deployment & Scale',
      duration: '1–2 weeks',
      description: 'Go-live across all manufacturing cells, shift-based user training and continuous SLA tracking.',
      status: 'upcoming',
      deliverables: [
        'Enterprise go-live across 100% warehouse zones',
        'Standard Operating Procedure (SOP) playbooks & shift training',
        'Executive real-time digital twin visibility dashboard'
      ],
      dependencies: ['Pilot sign-off and management approval'],
      risks: ['None identified for standard go-live']
    }
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="p-5 border-b border-[#DDE2DE] flex items-center justify-between bg-white shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <Calendar className="w-5 h-5 text-[#126D65]" />
            </div>
            <div>
              <h3 className="text-base font-bold text-[#191D1B]">Complete Implementation Plan</h3>
              <p className="text-xs text-[#68716D]">Phase-by-phase industrial deployment roadmap & milestones</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Stream */}
        <div className="p-6 overflow-y-auto space-y-6">
          {/* Executive Summary Card */}
          <div className="bg-[#EBF7F4] border border-[#B4E3DA] rounded-xl p-4">
            <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wide mb-1">
              Rollout Summary
            </h4>
            <p className="text-xs text-[#191D1B] leading-relaxed">
              Total estimated duration: <strong>8 to 13 weeks</strong>. Designed with a staged, low-risk approach to preserve ongoing production continuity while progressively elevating inventory accuracy to &gt;99.2%.
            </p>
          </div>

          {/* Phase Cards */}
          <div className="space-y-4">
            {defaultPhases.map((phase, idx) => (
              <div 
                key={idx}
                className="border border-[#DDE2DE] rounded-xl p-4 bg-white hover:border-[#126D65] transition-colors"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <div className={`w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold ${
                      phase.status === 'completed'
                        ? 'bg-[#126D65] text-white'
                        : phase.status === 'in_progress'
                        ? 'bg-[#104E49] text-white'
                        : 'bg-[#F0F2EF] text-[#68716D]'
                    }`}>
                      {phase.status === 'completed' ? '✓' : phase.phase_number}
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-[#191D1B]">{phase.name}</h4>
                      <p className="text-xs text-[#68716D] mt-0.5">{phase.description}</p>
                    </div>
                  </div>
                  <span className="text-xs font-semibold px-2.5 py-1 rounded-md bg-[#F7F7F4] border border-[#DDE2DE] text-[#126D65] shrink-0">
                    {phase.duration}
                  </span>
                </div>

                {phase.deliverables && phase.deliverables.length > 0 && (
                  <div className="mt-3.5 pt-3 border-t border-[#F0F2EF]">
                    <span className="text-[11px] font-bold text-[#68716D] uppercase tracking-wider block mb-1.5">
                      Key Deliverables
                    </span>
                    <div className="space-y-1">
                      {phase.deliverables.map((del, dIdx) => (
                        <div key={dIdx} className="flex items-center gap-2 text-xs text-[#191D1B]">
                          <CheckCircle2 className="w-3.5 h-3.5 text-[#16A34A] shrink-0" />
                          <span>{del}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-[#DDE2DE] bg-[#F7F7F4] flex items-center justify-between shrink-0">
          <span className="text-xs text-[#68716D]">
            Export full proposal document for complete bill of materials.
          </span>
          <div className="flex items-center gap-2">
            <button
              onClick={onClose}
              className="px-4 py-2 text-xs font-medium text-[#68716D] hover:bg-white rounded-lg transition-colors border border-transparent hover:border-[#DDE2DE]"
            >
              Close
            </button>
            {onDownloadProposal && (
              <button
                onClick={onDownloadProposal}
                className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg shadow-xs transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download Executive Plan PDF</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

