import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  X,
  Download,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Maximize2,
  ChevronLeft,
  ChevronRight,
  AlertCircle,
  RefreshCw,
  Image as ImageIcon,
  Eye,
  Move,
} from 'lucide-react';
import { api } from '../../services/api';
import { useAuthenticatedBlobUrl } from '../../utils/attachmentMedia';
import type { UploadedDocument } from '../../types';

interface AttachmentImageThumbProps {
  document: UploadedDocument;
  onOpen: () => void;
  onRemove?: () => void;
  compact?: boolean;
}

/**
 * Inline image thumbnail card preserving aspect ratio via authenticated binary retrieval.
 */
export const AttachmentImageThumb: React.FC<AttachmentImageThumbProps> = ({
  document,
  onOpen,
  onRemove,
  compact = false,
}) => {
  const { objectUrl, loading, error, retry } = useAuthenticatedBlobUrl(document.download_url, true);
  const [imgDecodeError, setImgDecodeError] = useState(false);

  const extLabel = (document.file_extension || document.file_type.split('/')[1] || 'IMG')
    .replace('.', '')
    .toUpperCase();

  return (
    <div
      className={`group relative rounded-xl border border-[#DDE2DE] bg-white overflow-hidden transition-all duration-150 ${
        compact ? 'w-44 shrink-0' : 'w-56 max-w-full'
      } hover:border-[#126D65] shadow-2xs`}
    >
      <button
        type="button"
        onClick={onOpen}
        className={`w-full relative bg-[#F7F7F4] flex items-center justify-center overflow-hidden cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#126D65] ${
          compact ? 'h-24' : 'h-32'
        }`}
        aria-label={`Open full preview of ${document.original_filename}`}
      >
        {loading && (
          <div className="w-full h-full animate-pulse bg-[#EAEFED] flex items-center justify-center">
            <ImageIcon className="w-5 h-5 text-[#8E9893]" />
          </div>
        )}

        {!loading && (error || imgDecodeError || !objectUrl) && (
          <div className="p-2 flex flex-col items-center justify-center text-center gap-1">
            <AlertCircle className="w-4 h-4 text-rose-600" />
            <span className="text-[10px] font-medium text-[#68716D] line-clamp-2 px-1">
              {error ? 'Preview unavailable' : 'Corrupt image'}
            </span>
          </div>
        )}

        {!loading && !error && !imgDecodeError && objectUrl && (
          <>
            <img
              src={objectUrl}
              alt={document.original_filename}
              loading="lazy"
              onError={() => setImgDecodeError(true)}
              className="w-full h-full object-contain bg-[#F4F6F4] transition-transform duration-150 group-hover:scale-[1.03]"
            />
            <span className="absolute inset-0 bg-[#083128]/0 group-hover:bg-[#083128]/20 transition-colors flex items-center justify-center">
              <span className="opacity-0 group-hover:opacity-100 transition-opacity px-2.5 py-1 rounded-lg bg-white/95 text-[#104E49] text-[11px] font-semibold shadow-sm flex items-center gap-1">
                <Eye className="w-3.5 h-3.5" />
                <span>View</span>
              </span>
            </span>
          </>
        )}

        <span className="absolute top-1.5 left-1.5 px-1.5 py-0.5 rounded bg-[#083128]/80 text-white text-[10px] font-semibold tracking-wide">
          {extLabel}
        </span>
      </button>

      <div className="px-2.5 py-2 flex items-center justify-between gap-2 bg-white border-t border-[#EAEFED]">
        <div className="min-w-0 flex-1">
          <div className="text-[11px] font-semibold text-[#191D1B] truncate" title={document.original_filename}>
            {document.original_filename}
          </div>
          <div className="text-[10px] text-[#68716D] truncate">
            {document.file_size_formatted || 'Image'}
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {(error || imgDecodeError) && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setImgDecodeError(false);
                retry();
              }}
              className="w-7 h-7 rounded-lg flex items-center justify-center text-[#126D65] hover:bg-[#E8F2F0] cursor-pointer"
              title="Retry image load"
              aria-label="Retry loading image"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          )}
          {onRemove && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onRemove();
              }}
              className="w-7 h-7 rounded-lg flex items-center justify-center text-[#68716D] hover:text-rose-600 hover:bg-rose-50 cursor-pointer"
              title="Remove attachment"
              aria-label={`Remove ${document.original_filename}`}
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

interface ImageLightboxProps {
  isOpen: boolean;
  onClose: () => void;
  images: UploadedDocument[];
  initialIndex?: number;
}

/**
 * Accessible full-size image lightbox supporting zoom, drag panning, multi-image navigation,
 * authenticated download, and explicit error states.
 */
export const ImageLightbox: React.FC<ImageLightboxProps> = ({
  isOpen,
  onClose,
  images,
  initialIndex = 0,
}) => {
  const [activeIndex, setActiveIndex] = useState(initialIndex);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [decodeError, setDecodeError] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const dragStartRef = useRef<{ x: number; y: number; originX: number; originY: number } | null>(null);

  useEffect(() => {
    if (isOpen) {
      const clamped = Math.max(0, Math.min(initialIndex, Math.max(0, images.length - 1)));
      setActiveIndex(clamped);
      setZoom(1);
      setPan({ x: 0, y: 0 });
      setDecodeError(false);
    }
  }, [isOpen, initialIndex, images.length]);

  const currentImage = images[activeIndex] || null;
  const { objectUrl, loading, error, retry } = useAuthenticatedBlobUrl(
    currentImage?.download_url,
    isOpen && Boolean(currentImage)
  );

  const resetView = useCallback(() => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }, []);

  const handleSelectIndex = useCallback((idx: number) => {
    if (idx < 0 || idx >= images.length) return;
    setActiveIndex(idx);
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setDecodeError(false);
  }, [images.length]);

  const zoomIn = useCallback(() => {
    setZoom((z) => Math.min(4, Number((z + 0.35).toFixed(2))));
  }, []);

  const zoomOut = useCallback(() => {
    setZoom((z) => {
      const next = Math.max(0.5, Number((z - 0.35).toFixed(2)));
      if (next <= 1) setPan({ x: 0, y: 0 });
      return next;
    });
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      else if (e.key === 'ArrowRight' && activeIndex < images.length - 1) handleSelectIndex(activeIndex + 1);
      else if (e.key === 'ArrowLeft' && activeIndex > 0) handleSelectIndex(activeIndex - 1);
      else if (e.key === '+' || e.key === '=') zoomIn();
      else if (e.key === '-') zoomOut();
      else if (e.key === '0') resetView();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, activeIndex, images.length, onClose, handleSelectIndex, zoomIn, zoomOut, resetView]);

  if (!isOpen || !currentImage) return null;

  const handleDownload = async () => {
    try {
      setDownloading(true);
      await api.downloadAuthenticatedDocument(currentImage.download_url, currentImage.original_filename);
    } catch (err) {
      console.error('Image download failed:', err);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex flex-col bg-[#081A14]/95 text-white select-none"
      role="dialog"
      aria-modal="true"
      aria-label={`Image preview: ${currentImage.original_filename}`}
    >
      {/* Top Bar */}
      <div className="px-4 sm:px-6 py-3 bg-[#083128] border-b border-white/10 flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-9 h-9 rounded-lg bg-white/10 text-[#A7E3C9] flex items-center justify-center shrink-0">
            <ImageIcon className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-white truncate">{currentImage.original_filename}</h3>
            <p className="text-xs text-[#CBE5D8] truncate">
              {currentImage.file_size_formatted || 'Image'} &bull; {currentImage.file_type}
              {images.length > 1 && ` • Image ${activeIndex + 1} of ${images.length}`}
            </p>
          </div>
        </div>

        {/* Zoom & Action Controls */}
        <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
          <div className="hidden sm:flex items-center bg-white/10 rounded-lg p-0.5 border border-white/10">
            <button
              type="button"
              onClick={zoomOut}
              className="p-2 rounded-md hover:bg-white/15 text-white cursor-pointer"
              title="Zoom out (-)"
              aria-label="Zoom out"
            >
              <ZoomOut className="w-4 h-4" />
            </button>
            <span className="px-2 text-xs font-semibold tabular-nums min-w-[48px] text-center">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={zoomIn}
              className="p-2 rounded-md hover:bg-white/15 text-white cursor-pointer"
              title="Zoom in (+)"
              aria-label="Zoom in"
            >
              <ZoomIn className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={resetView}
              className="px-2.5 py-1.5 rounded-md hover:bg-white/15 text-xs font-medium text-[#D6F0E4] cursor-pointer flex items-center gap-1"
              title="Fit to screen / Reset zoom (0)"
              aria-label="Fit to screen"
            >
              <Maximize2 className="w-3.5 h-3.5" />
              <span>Fit</span>
            </button>
          </div>

          <button
            type="button"
            onClick={handleDownload}
            disabled={downloading}
            className="min-h-[40px] px-3 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#157F75] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors disabled:opacity-60"
            title="Download original image"
          >
            <Download className="w-4 h-4" />
            <span className="hidden sm:inline">{downloading ? 'Downloading...' : 'Download'}</span>
          </button>

          <button
            type="button"
            onClick={onClose}
            className="w-10 h-10 rounded-lg bg-white/10 hover:bg-white/20 text-white flex items-center justify-center cursor-pointer transition-colors"
            title="Close viewer (Esc)"
            aria-label="Close image preview"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
      </div>

      {/* Main Viewport */}
      <div
        className="flex-1 relative overflow-hidden flex items-center justify-center p-4 sm:p-6"
        onPointerDown={(e) => {
          if (zoom <= 1) return;
          setIsDragging(true);
          dragStartRef.current = {
            x: e.clientX,
            y: e.clientY,
            originX: pan.x,
            originY: pan.y,
          };
        }}
        onPointerMove={(e) => {
          if (!isDragging || !dragStartRef.current || zoom <= 1) return;
          setPan({
            x: dragStartRef.current.originX + (e.clientX - dragStartRef.current.x),
            y: dragStartRef.current.originY + (e.clientY - dragStartRef.current.y),
          });
        }}
        onPointerUp={() => {
          setIsDragging(false);
          dragStartRef.current = null;
        }}
        onPointerLeave={() => {
          setIsDragging(false);
          dragStartRef.current = null;
        }}
      >
        {loading && (
          <div className="flex flex-col items-center gap-3 text-[#CBE5D8]">
            <div className="w-10 h-10 rounded-full border-2 border-[#A7E3C9] border-t-transparent animate-spin" />
            <span className="text-sm font-medium">Loading high-resolution image...</span>
          </div>
        )}

        {!loading && (error || decodeError || !objectUrl) && (
          <div className="max-w-md w-full bg-[#0F2A21] border border-white/15 rounded-xl p-6 text-center space-y-4">
            <div className="w-12 h-12 rounded-xl bg-rose-500/20 text-rose-300 flex items-center justify-center mx-auto">
              <AlertCircle className="w-6 h-6" />
            </div>
            <div className="space-y-1">
              <h4 className="text-sm font-bold text-white">Unable to Display Image</h4>
              <p className="text-xs text-[#CBE5D8] leading-relaxed">
                {error || 'The uploaded image format could not be decoded cleanly by your browser.'}
              </p>
            </div>
            <div className="flex items-center justify-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setDecodeError(false);
                  retry();
                }}
                className="px-3.5 py-2 rounded-lg bg-white/10 hover:bg-white/20 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Retry</span>
              </button>
              <button
                type="button"
                onClick={handleDownload}
                className="px-3.5 py-2 rounded-lg bg-[#126D65] hover:bg-[#157F75] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download File</span>
              </button>
            </div>
          </div>
        )}

        {!loading && !error && !decodeError && objectUrl && (
          <img
            src={objectUrl}
            alt={currentImage.original_filename}
            onError={() => setDecodeError(true)}
            onDoubleClick={() => {
              if (zoom > 1) resetView();
              else setZoom(2);
            }}
            draggable={false}
            style={{
              transform: `translate3d(${pan.x}px, ${pan.y}px, 0) scale(${zoom})`,
              cursor: zoom > 1 ? (isDragging ? 'grabbing' : 'grab') : 'zoom-in',
            }}
            className="max-h-full max-w-full object-contain rounded-lg shadow-2xl transition-transform duration-150"
          />
        )}

        {/* Multi-image Prev / Next arrows */}
        {images.length > 1 && (
          <>
            <button
              type="button"
              onClick={() => handleSelectIndex(activeIndex - 1)}
              disabled={activeIndex === 0}
              className="absolute left-3 sm:left-5 top-1/2 -translate-y-1/2 w-11 h-11 rounded-full bg-[#083128]/90 border border-white/15 text-white hover:bg-[#126D65] disabled:opacity-30 flex items-center justify-center cursor-pointer transition-colors"
              aria-label="Previous image"
            >
              <ChevronLeft className="w-5 h-5" />
            </button>
            <button
              type="button"
              onClick={() => handleSelectIndex(activeIndex + 1)}
              disabled={activeIndex >= images.length - 1}
              className="absolute right-3 sm:right-5 top-1/2 -translate-y-1/2 w-11 h-11 rounded-full bg-[#083128]/90 border border-white/15 text-white hover:bg-[#126D65] disabled:opacity-30 flex items-center justify-center cursor-pointer transition-colors"
              aria-label="Next image"
            >
              <ChevronRight className="w-5 h-5" />
            </button>
          </>
        )}

        {zoom > 1 && (
          <div className="absolute bottom-4 left-1/2 -translate-x-1/2 px-3 py-1 rounded-full bg-[#083128]/90 border border-white/15 text-[11px] text-[#D6F0E4] flex items-center gap-1.5 pointer-events-none">
            <Move className="w-3.5 h-3.5" />
            <span>Drag to pan &bull; Double-click to reset</span>
          </div>
        )}
      </div>

      {/* Mobile Zoom + Thumbnail Strip Footer */}
      <div className="px-4 py-2.5 bg-[#083128] border-t border-white/10 flex items-center justify-between gap-3 shrink-0 overflow-x-auto">
        <div className="flex sm:hidden items-center gap-1">
          <button
            type="button"
            onClick={zoomOut}
            className="p-2 rounded-lg bg-white/10 text-white"
            aria-label="Zoom out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="px-2 text-xs font-semibold">{Math.round(zoom * 100)}%</span>
          <button
            type="button"
            onClick={zoomIn}
            className="p-2 rounded-lg bg-white/10 text-white"
            aria-label="Zoom in"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={resetView}
            className="p-2 rounded-lg bg-white/10 text-white"
            aria-label="Reset zoom"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>

        {images.length > 1 ? (
          <div className="flex items-center gap-2 mx-auto overflow-x-auto scrollbar-none py-0.5">
            {images.map((img, i) => (
              <button
                key={img.id}
                type="button"
                onClick={() => handleSelectIndex(i)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-colors cursor-pointer ${
                  i === activeIndex
                    ? 'bg-[#126D65] text-white border border-[#A7E3C9]/50'
                    : 'bg-white/10 text-[#CBE5D8] hover:bg-white/15'
                }`}
              >
                {i + 1}. {img.original_filename}
              </button>
            ))}
          </div>
        ) : (
          <span className="text-xs text-[#A7D3BF] hidden sm:inline">
            Original quality image preview &bull; Esc to close
          </span>
        )}
      </div>
    </div>
  );
};

