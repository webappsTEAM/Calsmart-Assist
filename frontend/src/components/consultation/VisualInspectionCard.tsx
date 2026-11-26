import React from 'react';
import { 
  CheckCircle2, 
  Lightbulb, 
  Layers, 
  Calendar, 
  BarChart3 
} from 'lucide-react';
import type { VisualInspection } from '../../types';
import { api } from '../../services/api';
import prodLogisticsWarehouse from '../../assets/prod_logistics_warehouse.jpg';

interface VisualInspectionCardProps {
  inspection?: VisualInspection;
  onOpenArchitecture: () => void;
  onOpenRoadmap: () => void;
  onOpenBenefits: () => void;
}

export const VisualInspectionCard: React.FC<VisualInspectionCardProps> = ({
  inspection,
  onOpenArchitecture,
  onOpenRoadmap,
  onOpenBenefits
}) => {
  const imageUrl = inspection?.image_url
    ? api.resolveBackendUrl(inspection.image_url)
    : prodLogisticsWarehouse;
  
  const observations = inspection?.observations || [
    'Racks are not location-coded.',
    'Aisles are partially congested.',
    'No visible real-time tracking system.',
    'Inventory seems to be managed manually.'
  ];

  const recommendedSolution = inspection?.recommended_solution || 
    'Implement a digital Warehouse Management System (WMS) with location management, barcode/RFID-based tracking, real-time inventory updates and bin optimization to improve accuracy, space utilization and operational visibility.';

  return (
    <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-xs max-w-2xl space-y-4">
      {/* Top split layout: Image with Overlaid Badges on Left, Observations on Right */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
        {/* Left: Image with Overlaid Badges */}
        <div className="relative rounded-xl overflow-hidden border border-[#DDE2DE] bg-[#191D1B] group aspect-video sm:aspect-4/3 flex items-center justify-center">
          <img
            src={imageUrl}
            alt="Warehouse and Operations Inspection"
            className="w-full h-full object-cover opacity-90 transition-transform duration-300 group-hover:scale-105"
            onError={(e) => {
              if (e.currentTarget.src !== prodLogisticsWarehouse) {
                e.currentTarget.src = prodLogisticsWarehouse;
              } else {
                e.currentTarget.style.display = 'none';
              }
            }}
          />

          {/* Badge Overlays matching reference image */}
          <div className="absolute inset-0 p-3 flex flex-col justify-between pointer-events-none">
            {/* Top Badge: Space underutilized */}
            <div className="flex justify-start">
              <span className="px-2.5 py-1 rounded-md text-[11px] font-bold bg-[#E05252]/90 text-white backdrop-blur-xs shadow-md">
                Space underutilized
              </span>
            </div>

            {/* Center-right Badge: No location labels */}
            <div className="flex justify-end">
              <span className="px-2.5 py-1 rounded-md text-[11px] font-bold bg-[#E69138]/90 text-white backdrop-blur-xs shadow-md">
                No location labels
              </span>
            </div>

            {/* Bottom-center Badge: Manual tracking likely */}
            <div className="flex justify-center">
              <span className="px-2.5 py-1 rounded-md text-[11px] font-bold bg-[#38761D]/90 text-white backdrop-blur-xs shadow-md">
                Manual tracking likely
              </span>
            </div>
          </div>
        </div>

        {/* Right: Key Observations Checklist */}
        <div className="flex flex-col justify-center space-y-2.5">
          <div className="flex items-center gap-2 text-xs font-bold text-[#191D1B] uppercase tracking-wider">
            <div className="w-5 h-5 rounded-md bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            </div>
            <span>Key Observations</span>
          </div>

          <div className="space-y-2">
            {observations.map((obs, idx) => (
              <div key={idx} className="flex items-start gap-2">
                <div className="w-4 h-4 rounded-full bg-[#E8F8F0] text-[#16A34A] flex items-center justify-center shrink-0 mt-0.5">
                  <CheckCircle2 className="w-3 h-3 text-[#16A34A]" />
                </div>
                <span className="text-xs font-medium text-[#191D1B] leading-tight">
                  {obs}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Mint-Green Recommended Solution Box */}
      <div className="bg-[#EBF7F4] border border-[#B4E3DA] rounded-xl p-3.5 flex items-start gap-3">
        <div className="w-7 h-7 rounded-lg bg-[#126D65] text-white flex items-center justify-center shrink-0 mt-0.5 shadow-xs">
          <Lightbulb className="w-4 h-4 text-white" />
        </div>
        <div>
          <h4 className="text-xs font-bold text-[#104E49] mb-1">
            Recommended Solution
          </h4>
          <p className="text-xs text-[#191D1B] leading-relaxed">
            {recommendedSolution}
          </p>
        </div>
      </div>

      {/* Action Buttons Row */}
      <div className="flex flex-wrap items-center gap-2 pt-1">
        <button
          onClick={onOpenArchitecture}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-white hover:border-[#126D65] text-xs font-semibold text-[#191D1B] transition-all shadow-xs"
        >
          <Layers className="w-3.5 h-3.5 text-[#126D65]" />
          <span>Solution Architecture</span>
        </button>

        <button
          onClick={onOpenRoadmap}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-white hover:border-[#126D65] text-xs font-semibold text-[#191D1B] transition-all shadow-xs"
        >
          <Calendar className="w-3.5 h-3.5 text-[#126D65]" />
          <span>Implementation Roadmap</span>
        </button>

        <button
          onClick={onOpenBenefits}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-[#F7F7F4] hover:bg-white hover:border-[#126D65] text-xs font-semibold text-[#191D1B] transition-all shadow-xs"
        >
          <BarChart3 className="w-3.5 h-3.5 text-[#126D65]" />
          <span>Estimated Benefits</span>
        </button>
      </div>
    </div>
  );
};

