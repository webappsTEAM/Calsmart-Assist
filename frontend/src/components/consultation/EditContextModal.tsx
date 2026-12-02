import React, { useState } from 'react';
import { X, Target, Save, Check } from 'lucide-react';
import type { ConsultationState } from '../../types';
import { api } from '../../services/api';

interface EditContextModalProps {
  isOpen: boolean;
  onClose: () => void;
  conversationId: string;
  currentState: ConsultationState | null;
  onStateUpdated: (newState: ConsultationState) => void;
}

export const EditContextModal: React.FC<EditContextModalProps> = (props) => (
  props.isOpen ? <EditContextForm {...props} /> : null
);

const EditContextForm: React.FC<EditContextModalProps> = ({
  onClose,
  conversationId,
  currentState,
  onStateUpdated
}) => {
  const [industry, setIndustry] = useState(currentState?.discovered_industry || 'Manufacturing');
  const [currentFocus, setCurrentFocus] = useState(currentState?.current_focus || 'Inventory Tracking');
  const [knownSoFar, setKnownSoFar] = useState(currentState?.known_so_far || 'Warehouse image shared, tracking issues');
  const [stillToClarify, setStillToClarify] = useState(currentState?.still_to_clarify || 'Stock control, traceability or dispatch');
  const [saving, setSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSaving(true);
      const res = await api.updateConsultationState(conversationId, {
        discovered_industry: industry,
        current_focus: currentFocus,
        known_so_far: knownSoFar,
        still_to_clarify: stillToClarify
      });
      if (res && res.state) {
        onStateUpdated(res.state);
      }
      setSavedSuccess(true);
      setTimeout(() => {
        setSavedSuccess(false);
        onClose();
      }, 700);
    } catch (err) {
      console.error('Failed to update consultation context:', err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-xl max-w-md w-full p-6 animate-in fade-in zoom-in-95 duration-150">
        <div className="flex items-center justify-between pb-4 border-b border-[#DDE2DE]">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <Target className="w-4 h-4 text-[#126D65]" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#191D1B]">Edit Consultation Context</h3>
              <p className="text-xs text-[#68716D]">Update operational focus & verified parameters</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-7 h-7 rounded-lg text-[#68716D] hover:bg-[#F0F2EF] hover:text-[#191D1B] flex items-center justify-center"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Industry Sector
            </label>
            <input
              type="text"
              value={industry}
              onChange={(e) => setIndustry(e.target.value)}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-medium"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Current Focus
            </label>
            <input
              type="text"
              value={currentFocus}
              onChange={(e) => setCurrentFocus(e.target.value)}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-medium"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Known Details
            </label>
            <textarea
              rows={2}
              value={knownSoFar}
              onChange={(e) => setKnownSoFar(e.target.value)}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-medium resize-none"
              required
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#191D1B] mb-1">
              Still to Clarify
            </label>
            <textarea
              rows={2}
              value={stillToClarify}
              onChange={(e) => setStillToClarify(e.target.value)}
              className="w-full text-xs px-3 py-2 bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65] font-medium resize-none"
            />
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-3 border-t border-[#DDE2DE]">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-medium text-[#68716D] hover:bg-[#F0F2EF] rounded-lg transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-[#126D65] hover:bg-[#104E49] rounded-lg shadow-xs transition-colors"
            >
              {savedSuccess ? (
                <>
                  <Check className="w-3.5 h-3.5" />
                  <span>Saved!</span>
                </>
              ) : (
                <>
                  <Save className="w-3.5 h-3.5" />
                  <span>{saving ? 'Saving...' : 'Save Context'}</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

