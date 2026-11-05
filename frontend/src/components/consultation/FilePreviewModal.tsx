import React from 'react';
import { X, Download, FileText, FileSpreadsheet, Image as ImageIcon } from 'lucide-react';
import type { UploadedDocument } from '../../types';

interface FilePreviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  document: UploadedDocument | null;
}

export const FilePreviewModal: React.FC<FilePreviewModalProps> = ({
  isOpen,
  onClose,
  document
}) => {
  if (!isOpen || !document) return null;

  const isImage = document.is_image || 
    ['.jpg', '.jpeg', '.png', '.webp'].includes(document.file_extension?.toLowerCase()) ||
    document.file_type?.startsWith('image/');

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="p-4 border-b border-[#DDE2DE] flex items-center justify-between bg-white shrink-0">
          <div className="flex items-center gap-2.5 min-w-0 pr-4">
            <div className="w-8 h-8 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0">
              {isImage ? <ImageIcon className="w-4 h-4" /> : <FileText className="w-4 h-4" />}
            </div>
            <div className="min-w-0">
              <h3 className="text-xs font-bold text-[#191D1B] truncate">{document.original_filename}</h3>
              <p className="text-[11px] text-[#68716D]">
                {document.file_size_formatted || `${(document.file_size / 1024).toFixed(1)} KB`} • {document.file_type}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <a
              href={document.download_url}
              download={document.original_filename}
              className="p-1.5 rounded-lg text-[#68716D] hover:text-[#126D65] hover:bg-[#F0F2EF] transition-colors"
              title="Download file"
            >
              <Download className="w-4 h-4" />
            </a>
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF] transition-colors"
              title="Close"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content Viewer */}
        <div className="p-6 overflow-y-auto flex items-center justify-center bg-[#F7F7F4] min-h-[300px]">
          {isImage ? (
            <img
              src={document.download_url || "https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=800&q=80"}
              alt={document.original_filename}
              className="max-h-[60vh] max-w-full rounded-lg object-contain shadow-sm border border-[#DDE2DE]"
              onError={(e) => {
                // If download URL cannot be loaded directly, show fallback
                e.currentTarget.src = "https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=800&q=80";
              }}
            />
          ) : (
            <div className="w-full bg-white border border-[#DDE2DE] rounded-xl p-5 shadow-xs space-y-3">
              <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wider">
                Extracted Content & Summary
              </h4>
              <p className="text-xs text-[#191D1B] leading-relaxed whitespace-pre-line">
                {document.text_summary || "Document parsed and available for AI multimodal analysis."}
              </p>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-3 border-t border-[#DDE2DE] bg-white flex items-center justify-between text-xs text-[#68716D] shrink-0">
          <span>Processed by CALDIM Multimodal Ingestion Pipeline</span>
          <button
            onClick={onClose}
            className="px-3 py-1.5 rounded-lg font-medium hover:bg-[#F0F2EF] text-[#191D1B]"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};

