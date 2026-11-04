import React from 'react';
import { Clock } from 'lucide-react';

interface InactivityModalProps {
  isOpen: boolean;
  remainingSeconds: number;
  onStayActive: () => void;
  onResetNow: () => void;
}

export const InactivityModal: React.FC<InactivityModalProps> = ({
  isOpen,
  remainingSeconds,
  onStayActive,
  onResetNow
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-[#191D1B]/50 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-sm w-full p-6 text-center space-y-4 shadow-xl animate-in fade-in duration-150">
        <div className="w-12 h-12 rounded-xl bg-[#E8F2F0] text-[#126D65] mx-auto flex items-center justify-center border border-[#126D65]/20">
          <Clock className="w-6 h-6 animate-pulse" />
        </div>

        <div className="space-y-1">
          <h3 className="text-base font-bold text-[#191D1B]">Still with us?</h3>
          <p className="text-xs text-[#68716D] leading-relaxed">
            For visitor privacy, this exhibition kiosk will securely clear consultation data and return to the showcase in:
          </p>
        </div>

        <div className="text-4xl font-bold text-[#126D65] font-mono">
          {remainingSeconds}s
        </div>

        <div className="flex items-center gap-2 pt-2">
          <button
            onClick={onStayActive}
            className="flex-1 py-2 px-3 rounded-lg font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-xs transition-colors"
          >
            Continue Consultation
          </button>

          <button
            onClick={onResetNow}
            className="py-2 px-3 rounded-lg font-medium text-xs bg-[#F0F2EF] hover:bg-[#E5E9E6] text-[#68716D] hover:text-[#191D1B] border border-[#DDE2DE] transition-colors"
          >
            Reset Now
          </button>
        </div>
      </div>
    </div>
  );
};
