import React, { useState, useEffect, useRef, useCallback } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import type { PDFDocumentProxy } from 'pdfjs-dist';
import {
  X,
  Download,
  FileText,
  FileSpreadsheet,
  ZoomIn,
  ZoomOut,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Maximize2,
  Minimize2,
  PanelLeft,
  AlertCircle,
  RefreshCw,
  Lock,
  CheckCircle2,
  Clock,
  FileWarning,
  Maximize,
} from 'lucide-react';
import { api } from '../../services/api';
import {
  isImageAttachment,
  isPdfAttachment,
  loadAuthenticatedBlobCached,
} from '../../utils/attachmentMedia';
import { ImageLightbox } from './ImageLightbox';
import type { UploadedDocument } from '../../types';

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

type ZoomMode = 'custom' | 'fit-width' | 'fit-page';

interface PDFPageCanvasProps {
  pdfDoc: PDFDocumentProxy;
  pageNumber: number;
  zoom: number;
  zoomMode: ZoomMode;
  containerWidth: number;
  containerHeight: number;
  onBecomeVisible?: (pageNum: number) => void;
  registerPageRef?: (pageNum: number, el: HTMLDivElement | null) => void;
}

const PDFPageCanvas: React.FC<PDFPageCanvasProps> = ({
  pdfDoc,
  pageNumber,
  zoom,
  zoomMode,
  containerWidth,
  containerHeight,
  onBecomeVisible,
  registerPageRef,
}) => {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [pageDims, setPageDims] = useState<{ width: number; height: number } | null>(null);
  const [isVisible, setIsVisible] = useState<boolean>(pageNumber <= 2);
  const [renderError, setRenderError] = useState<string | null>(null);

  const setRefs = useCallback(
    (el: HTMLDivElement | null) => {
      wrapperRef.current = el;
      registerPageRef?.(pageNumber, el);
    },
    [pageNumber, registerPageRef]
  );

  // Track visibility inside scrollable viewer to lazily render large multi-page PDFs cleanly
  useEffect(() => {
    const el = wrapperRef.current;
    if (!el) return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            setIsVisible(true);
            if (entry.intersectionRatio >= 0.45) {
              onBecomeVisible?.(pageNumber);
            }
          }
        }
      },
      { threshold: [0.05, 0.45, 0.8] }
    );

    observer.observe(el);
    return () => observer.disconnect();
  }, [pageNumber, onBecomeVisible]);

  // Compute CSS dimensions cleanly even before canvas finishes painting
  const computeTargetScale = useCallback(
    (baseWidth: number, baseHeight: number): number => {
      const availW = Math.max(260, containerWidth - 48);
      const availH = Math.max(300, containerHeight - 40);
      if (zoomMode === 'fit-width') {
        return Math.min(2.6, Math.max(0.4, availW / baseWidth));
      }
      if (zoomMode === 'fit-page') {
        return Math.min(2.6, Math.max(0.4, Math.min(availW / baseWidth, availH / baseHeight)));
      }
      return zoom;
    },
    [containerWidth, containerHeight, zoom, zoomMode]
  );

  useEffect(() => {
    let active = true;
    let renderTask: ReturnType<Awaited<ReturnType<PDFDocumentProxy['getPage']>>['render']> | null = null;

    const renderPage = async () => {
      if (!isVisible) return;
      try {
        setRenderError(null);
        const page = await pdfDoc.getPage(pageNumber);
        if (!active) return;

        const baseViewport = page.getViewport({ scale: 1 });
        const targetScale = computeTargetScale(baseViewport.width, baseViewport.height);
        const cssViewport = page.getViewport({ scale: targetScale });
        setPageDims({ width: cssViewport.width, height: cssViewport.height });

        const canvas = canvasRef.current;
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        if (!ctx) return;

        const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
        canvas.width = Math.floor(cssViewport.width * dpr);
        canvas.height = Math.floor(cssViewport.height * dpr);
        canvas.style.width = `${cssViewport.width}px`;
        canvas.style.height = `${cssViewport.height}px`;

        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, cssViewport.width, cssViewport.height);

        renderTask = page.render({
          canvas,
          canvasContext: ctx,
          viewport: cssViewport,
        });
        await renderTask.promise;
      } catch (err: any) {
        if (!active || err?.name === 'RenderingCancelledException') return;
        console.error(`Failed rendering PDF page ${pageNumber}:`, err);
        setRenderError('Failed to render this PDF page.');
      }
    };

    renderPage();

    return () => {
      active = false;
      if (renderTask) {
        try {
          renderTask.cancel();
        } catch {}
      }
    };
  }, [pdfDoc, pageNumber, isVisible, computeTargetScale]);

  return (
    <div
      ref={setRefs}
      data-pdf-page={pageNumber}
      className="mx-auto bg-white border border-[#DDE2DE] shadow-sm rounded-lg overflow-hidden relative flex flex-col items-center justify-center shrink-0"
      style={{
        width: pageDims ? `${pageDims.width}px` : undefined,
        minHeight: pageDims ? `${pageDims.height}px` : '480px',
      }}
    >
      {renderError ? (
        <div className="p-8 text-center space-y-2 text-xs text-rose-700">
          <AlertCircle className="w-5 h-5 mx-auto text-rose-600" />
          <p className="font-semibold">Page {pageNumber}: {renderError}</p>
        </div>
      ) : (
        <canvas ref={canvasRef} className="block max-w-full" />
      )}
      <div className="w-full px-3 py-1 bg-[#F7F7F4] border-t border-[#EAEFED] text-[10px] font-medium text-[#68716D] flex items-center justify-between">
        <span>Page {pageNumber}</span>
        {pageDims && <span>{Math.round(pageDims.width)} x {Math.round(pageDims.height)} px</span>}
      </div>
    </div>
  );
};

interface PDFThumbnailItemProps {
  pdfDoc: PDFDocumentProxy;
  pageNumber: number;
  isActive: boolean;
  onSelect: (pageNumber: number) => void;
}

const PDFThumbnailItem: React.FC<PDFThumbnailItemProps> = ({
  pdfDoc,
  pageNumber,
  isActive,
  onSelect,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    let active = true;
    let task: any = null;

    const drawThumb = async () => {
      try {
        const page = await pdfDoc.getPage(pageNumber);
        if (!active || !canvasRef.current) return;
        const base = page.getViewport({ scale: 1 });
        const thumbScale = Math.min(112 / base.width, 150 / base.height);
        const vp = page.getViewport({ scale: thumbScale });
        const canvas = canvasRef.current;
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        canvas.width = Math.ceil(vp.width);
        canvas.height = Math.ceil(vp.height);
        task = page.render({ canvas, canvasContext: ctx, viewport: vp });
        await task.promise;
      } catch {}
    };
    drawThumb();

    return () => {
      active = false;
      try {
        task?.cancel();
      } catch {}
    };
  }, [pdfDoc, pageNumber]);

  return (
    <button
      type="button"
      onClick={() => onSelect(pageNumber)}
      className={`w-full p-2 rounded-lg border transition-all flex flex-col items-center gap-1.5 cursor-pointer ${
        isActive
          ? 'bg-[#E8F2F0] border-[#126D65] ring-1 ring-[#126D65]/40'
          : 'bg-white border-[#DDE2DE] hover:border-[#126D65]/50'
      }`}
    >
      <canvas ref={canvasRef} className="block bg-white border border-[#EAEFED] rounded-xs max-w-full" />
      <span
        className={`text-[11px] font-semibold ${
          isActive ? 'text-[#104E49]' : 'text-[#68716D]'
        }`}
      >
        Page {pageNumber}
      </span>
    </button>
  );
};

interface FilePreviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  document: UploadedDocument | null;
}

export const FilePreviewModal: React.FC<FilePreviewModalProps> = ({
  isOpen,
  onClose,
  document,
}) => {
  const isImg = isImageAttachment(document);
  const isPdf = isPdfAttachment(document);

  // Hooks declared cleanly before early returns
  const [pdfDoc, setPdfDoc] = useState<PDFDocumentProxy | null>(null);
  const [numPages, setNumPages] = useState<number>(0);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [pageInput, setPageInput] = useState<string>('1');
  const [zoom, setZoom] = useState<number>(1.0);
  const [zoomMode, setZoomMode] = useState<ZoomMode>('fit-width');
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [showThumbnails, setShowThumbnails] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1024 : true
  );
  const [showExtractedDrawer, setShowExtractedDrawer] = useState<boolean>(false);

  const [pdfLoading, setPdfLoading] = useState<boolean>(false);
  const [pdfError, setPdfError] = useState<string | null>(null);
  const [needsPassword, setNeedsPassword] = useState<boolean>(false);
  const [passwordValue, setPasswordValue] = useState<string>('');
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState<boolean>(false);
  const [retryNonce, setRetryNonce] = useState<number>(0);

  const viewerContainerRef = useRef<HTMLDivElement | null>(null);
  const [viewportDims, setViewportDims] = useState<{ width: number; height: number }>({
    width: 780,
    height: 600,
  });
  const pageRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const pdfDocRef = useRef<PDFDocumentProxy | null>(null);

  const registerPageRef = useCallback((pageNum: number, el: HTMLDivElement | null) => {
    if (el) pageRefs.current.set(pageNum, el);
    else pageRefs.current.delete(pageNum);
  }, []);

  // Measure scrollable PDF viewport responsively for accurate Fit Width / Fit Page calculations
  useEffect(() => {
    const el = viewerContainerRef.current;
    if (!el || !isOpen || !isPdf) return;
    const updateDims = () => {
      setViewportDims({
        width: el.clientWidth || 780,
        height: el.clientHeight || 600,
      });
    };
    updateDims();
    const ro = new ResizeObserver(updateDims);
    ro.observe(el);
    return () => ro.disconnect();
  }, [isOpen, isPdf, showThumbnails, isFullscreen]);

  // Keyboard shortcuts
  useEffect(() => {
    if (!isOpen || isImg) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, isImg, onClose]);

  // Load real PDF binary via authenticated request & PDF.js worker
  const loadPdfDocument = useCallback(
    async (docToLoad: UploadedDocument, pdfPassword?: string, forceRefresh = false) => {
      const abortController = new AbortController();
      let activeLoadingTask: ReturnType<typeof pdfjsLib.getDocument> | null = null;

      setPdfLoading(true);
      setPdfError(null);
      setPasswordError(null);

      try {
        const { blob } = await loadAuthenticatedBlobCached(docToLoad.download_url, {
          signal: abortController.signal,
          forceRefresh,
          timeoutMs: 30000,
        });

        const arrayBuffer = await blob.arrayBuffer();
        const bytes = new Uint8Array(arrayBuffer);

        // Verify real %PDF signature before passing to worker so corrupted/HTML files explain clearly
        const headerStr = new TextDecoder('latin1').decode(bytes.slice(0, 8));
        if (!headerStr.includes('%PDF')) {
          throw Object.assign(
            new Error('Invalid or corrupted PDF file header. The file is not a readable PDF document.'),
            { code: 'INVALID_PDF' }
          );
        }

        const loadingTask = pdfjsLib.getDocument({
          data: bytes.slice(0),
          password: pdfPassword || undefined,
        });
        activeLoadingTask = loadingTask;

        const loadedPdf = await loadingTask.promise;

        // Clean up any previously mounted PDF instance
        if (pdfDocRef.current && pdfDocRef.current !== loadedPdf) {
          try {
            await pdfDocRef.current.loadingTask?.destroy();
            await pdfDocRef.current.cleanup();
          } catch {}
        }

        pdfDocRef.current = loadedPdf;
        setPdfDoc(loadedPdf);
        setNumPages(loadedPdf.numPages || 1);
        setCurrentPage(1);
        setPageInput('1');
        setNeedsPassword(false);
        setPasswordError(null);
      } catch (err: any) {
        if (err?.code === 'ABORTED') return;

        if (err?.name === 'PasswordException') {
          setNeedsPassword(true);
          if (err?.code === 2) {
            setPasswordError('Incorrect PDF password. Please try again.');
          }
          setPdfError(null);
        } else if (err?.name === 'InvalidPDFException' || err?.code === 'INVALID_PDF') {
          setPdfError(err?.message || 'Corrupted or malformed PDF structure.');
        } else {
          setPdfError(err?.message || 'Unable to load the PDF document.');
        }
      } finally {
        setPdfLoading(false);
      }

      return () => {
        abortController.abort();
        if (activeLoadingTask) {
          try {
            activeLoadingTask.destroy();
          } catch {}
        }
      };
    },
    []
  );

  useEffect(() => {
    if (!isOpen || !document || !isPdf) {
      if (pdfDocRef.current) {
        try {
          pdfDocRef.current.loadingTask?.destroy();
          pdfDocRef.current.cleanup();
        } catch {}
        pdfDocRef.current = null;
      }
      setPdfDoc(null);
      setNumPages(0);
      setPdfError(null);
      setNeedsPassword(false);
      setPasswordValue('');
      setPasswordError(null);
      return;
    }

    setCurrentPage(1);
    setPageInput('1');
    setZoomMode('fit-width');
    setZoom(1.0);
    setShowExtractedDrawer(false);
    pageRefs.current.clear();

    let cancelled = false;
    let cleanupInner: (() => void) | undefined;

    loadPdfDocument(document, undefined, retryNonce > 0).then((fn) => {
      if (cancelled) {
        fn?.();
      } else {
        cleanupInner = fn;
      }
    });

    return () => {
      cancelled = true;
      cleanupInner?.();
      if (pdfDocRef.current) {
        try {
          pdfDocRef.current.loadingTask?.destroy();
          pdfDocRef.current.cleanup();
        } catch {}
        pdfDocRef.current = null;
      }
    };
  }, [isOpen, document?.id, document?.download_url, isPdf, retryNonce, loadPdfDocument]);

  if (!isOpen || !document) return null;

  // Delegate image documents directly to full-featured ImageLightbox
  if (isImg) {
    return <ImageLightbox isOpen={isOpen} onClose={onClose} images={[document]} initialIndex={0} />;
  }

  const jumpToPage = (targetPage: number) => {
    const clamped = Math.max(1, Math.min(numPages || 1, targetPage));
    setCurrentPage(clamped);
    setPageInput(String(clamped));
    const el = pageRefs.current.get(clamped);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const handleDownload = async () => {
    try {
      setDownloading(true);
      await api.downloadAuthenticatedDocument(document.download_url, document.original_filename);
    } catch (err) {
      console.error('Document download failed:', err);
    } finally {
      setDownloading(false);
    }
  };

  const extLower = (document.file_extension || '').toLowerCase();
  const isCsv = extLower === '.csv';
  const csvRows =
    isCsv && document.extracted_text
      ? document.extracted_text
          .split('\n')
          .map((line) => line.split(' | '))
          .filter((cells) => cells.some((c) => c.trim()))
      : [];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#081A14]/75 backdrop-blur-xs p-0 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label={`Document preview: ${document.original_filename}`}
    >
      <div
        className={`bg-white border border-[#DDE2DE] flex flex-col overflow-hidden shadow-2xl transition-all duration-150 ${
          isFullscreen
            ? 'w-full h-full rounded-none'
            : 'w-full h-full sm:h-[92vh] sm:max-w-5xl sm:rounded-2xl'
        }`}
      >
        {/* Top Modal Header */}
        <header className="px-4 sm:px-5 py-3 border-b border-[#DDE2DE] bg-white flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-lg bg-[#E8F2F0] text-[#126D65] border border-[#C6DED8] flex items-center justify-center shrink-0">
              {isCsv || extLower === '.xlsx' ? (
                <FileSpreadsheet className="w-4 h-4" />
              ) : (
                <FileText className="w-4 h-4" />
              )}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 min-w-0">
                <h3 className="text-sm font-bold text-[#191D1B] truncate">{document.original_filename}</h3>
                <span className="px-1.5 py-0.5 rounded bg-[#F0F2EF] border border-[#DDE2DE] text-[10px] font-semibold text-[#3E4844] uppercase shrink-0">
                  {(extLower || 'FILE').replace('.', '')}
                </span>
              </div>
              <p className="text-xs text-[#68716D] truncate">
                {document.file_size_formatted || 'Document'} &bull; {document.file_type}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={handleDownload}
              disabled={downloading}
              className="min-h-[38px] px-3 py-1.5 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors disabled:opacity-60"
              title="Download original file"
            >
              <Download className="w-4 h-4" />
              <span className="hidden sm:inline">{downloading ? 'Downloading...' : 'Download'}</span>
            </button>

            <button
              type="button"
              onClick={() => setIsFullscreen((f) => !f)}
              className="w-9 h-9 rounded-lg border border-[#DDE2DE] text-[#4A5550] hover:text-[#104E49] hover:bg-[#F0F2EF] flex items-center justify-center cursor-pointer transition-colors"
              title={isFullscreen ? 'Exit Fullscreen' : 'Fullscreen View'}
              aria-label={isFullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}
            >
              {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
            </button>

            <button
              type="button"
              onClick={onClose}
              className="w-9 h-9 rounded-lg text-[#4A5550] hover:text-[#191D1B] hover:bg-[#F0F2EF] flex items-center justify-center cursor-pointer transition-colors"
              title="Close viewer (Esc)"
              aria-label="Close document preview"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </header>

        {/* PDF Controls Bar */}
        {isPdf && (
          <div className="px-3 sm:px-4 py-2 border-b border-[#DDE2DE] bg-[#F7F7F4] flex flex-wrap items-center justify-between gap-2 shrink-0">
            {/* Left: Thumbnail sidebar toggle & page controls */}
            <div className="flex items-center gap-1.5">
              {numPages > 1 && (
                <button
                  type="button"
                  onClick={() => setShowThumbnails((s) => !s)}
                  className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 border cursor-pointer transition-colors ${
                    showThumbnails
                      ? 'bg-[#E8F2F0] border-[#126D65]/40 text-[#104E49]'
                      : 'bg-white border-[#DDE2DE] text-[#4A5550] hover:bg-[#F0F2EF]'
                  }`}
                  title="Toggle page thumbnails"
                >
                  <PanelLeft className="w-3.5 h-3.5" />
                  <span className="hidden md:inline">Pages</span>
                </button>
              )}

              <div className="flex items-center bg-white border border-[#DDE2DE] rounded-lg p-0.5">
                <button
                  type="button"
                  onClick={() => jumpToPage(currentPage - 1)}
                  disabled={currentPage <= 1 || !pdfDoc}
                  className="p-1.5 rounded-md hover:bg-[#F0F2EF] text-[#191D1B] disabled:opacity-40 cursor-pointer"
                  aria-label="Previous page"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const parsed = parseInt(pageInput, 10);
                    if (!Number.isNaN(parsed)) jumpToPage(parsed);
                    else setPageInput(String(currentPage));
                  }}
                  className="flex items-center px-1.5 text-xs font-medium text-[#191D1B]"
                >
                  <input
                    type="text"
                    inputMode="numeric"
                    value={pageInput}
                    onChange={(e) => setPageInput(e.target.value)}
                    onBlur={() => {
                      const parsed = parseInt(pageInput, 10);
                      if (!Number.isNaN(parsed) && parsed !== currentPage) jumpToPage(parsed);
                      else setPageInput(String(currentPage));
                    }}
                    disabled={!pdfDoc}
                    aria-label="Current page number"
                    className="w-9 text-center font-semibold bg-[#F7F7F4] border border-[#DDE2DE] rounded px-1 py-0.5 outline-none focus:border-[#126D65]"
                  />
                  <span className="ml-1.5 text-[#68716D] tabular-nums">/ {numPages || '—'}</span>
                </form>

                <button
                  type="button"
                  onClick={() => jumpToPage(currentPage + 1)}
                  disabled={!pdfDoc || currentPage >= numPages}
                  className="p-1.5 rounded-md hover:bg-[#F0F2EF] text-[#191D1B] disabled:opacity-40 cursor-pointer"
                  aria-label="Next page"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Right: Zoom & Fit Controls */}
            <div className="flex items-center gap-1.5">
              <div className="flex items-center bg-white border border-[#DDE2DE] rounded-lg p-0.5">
                <button
                  type="button"
                  onClick={() => {
                    setZoomMode('custom');
                    setZoom((z) => Math.max(0.5, Number((z - 0.15).toFixed(2))));
                  }}
                  disabled={!pdfDoc}
                  className="p-1.5 rounded-md hover:bg-[#F0F2EF] text-[#191D1B] disabled:opacity-40 cursor-pointer"
                  title="Zoom out"
                  aria-label="Zoom out"
                >
                  <ZoomOut className="w-4 h-4" />
                </button>

                <span className="px-2 text-xs font-semibold text-[#191D1B] tabular-nums min-w-[56px] text-center">
                  {zoomMode === 'fit-width'
                    ? 'Fit W'
                    : zoomMode === 'fit-page'
                    ? 'Fit P'
                    : `${Math.round(zoom * 100)}%`}
                </span>

                <button
                  type="button"
                  onClick={() => {
                    setZoomMode('custom');
                    setZoom((z) => Math.min(2.6, Number((z + 0.15).toFixed(2))));
                  }}
                  disabled={!pdfDoc}
                  className="p-1.5 rounded-md hover:bg-[#F0F2EF] text-[#191D1B] disabled:opacity-40 cursor-pointer"
                  title="Zoom in"
                  aria-label="Zoom in"
                >
                  <ZoomIn className="w-4 h-4" />
                </button>
              </div>

              <button
                type="button"
                onClick={() => setZoomMode('fit-width')}
                disabled={!pdfDoc}
                className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer transition-colors ${
                  zoomMode === 'fit-width'
                    ? 'bg-[#126D65] text-white border-[#126D65]'
                    : 'bg-white border-[#DDE2DE] text-[#4A5550] hover:bg-[#F0F2EF]'
                }`}
              >
                Fit Width
              </button>

              <button
                type="button"
                onClick={() => setZoomMode('fit-page')}
                disabled={!pdfDoc}
                className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer transition-colors flex items-center gap-1 ${
                  zoomMode === 'fit-page'
                    ? 'bg-[#126D65] text-white border-[#126D65]'
                    : 'bg-white border-[#DDE2DE] text-[#4A5550] hover:bg-[#F0F2EF]'
                }`}
              >
                <Maximize className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Fit Page</span>
              </button>
            </div>
          </div>
        )}

        {/* Main Content Viewport */}
        <div className="flex-1 flex min-h-0 overflow-hidden bg-[#ECEFEA]">
          {/* Optional PDF Thumbnails Sidebar */}
          {isPdf && showThumbnails && pdfDoc && numPages > 1 && (
            <aside
              className="w-36 sm:w-40 border-r border-[#DDE2DE] bg-[#F7F7F4] overflow-y-auto p-2.5 space-y-2.5 shrink-0"
              aria-label="PDF Page Thumbnails"
            >
              {Array.from({ length: numPages }, (_, i) => i + 1).map((pg) => (
                <PDFThumbnailItem
                  key={pg}
                  pdfDoc={pdfDoc}
                  pageNumber={pg}
                  isActive={pg === currentPage}
                  onSelect={jumpToPage}
                />
              ))}
            </aside>
          )}

          {/* Main Scrollable Document Stage */}
          <div ref={viewerContainerRef} className="flex-1 overflow-auto p-4 sm:p-6">
            {isPdf ? (
              <>
                {pdfLoading && (
                  <div className="h-full min-h-[340px] flex flex-col items-center justify-center gap-3 text-[#4A5550]">
                    <div className="w-9 h-9 rounded-full border-2 border-[#126D65] border-t-transparent animate-spin" />
                    <span className="text-xs font-semibold">Rendering PDF document pages...</span>
                  </div>
                )}

                {!pdfLoading && needsPassword && (
                  <div className="max-w-md mx-auto my-12 bg-white border border-[#DDE2DE] rounded-xl p-6 shadow-xs space-y-4">
                    <div className="w-11 h-11 rounded-xl bg-amber-50 border border-amber-200 text-amber-700 flex items-center justify-center mx-auto">
                      <Lock className="w-5 h-5" />
                    </div>
                    <div className="text-center space-y-1">
                      <h4 className="text-sm font-bold text-[#191D1B]">Password-Protected PDF</h4>
                      <p className="text-xs text-[#68716D]">
                        Enter the document password to render and inspect this encrypted PDF inside the workspace.
                      </p>
                    </div>
                    {passwordError && (
                      <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
                        {passwordError}
                      </div>
                    )}
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (passwordValue) {
                          loadPdfDocument(document, passwordValue, false);
                        }
                      }}
                      className="space-y-3"
                    >
                      <input
                        type="password"
                        value={passwordValue}
                        onChange={(e) => setPasswordValue(e.target.value)}
                        placeholder="Enter PDF password..."
                        className="w-full px-3 py-2 text-xs border border-[#DDE2DE] rounded-lg focus:outline-none focus:border-[#126D65]"
                        autoFocus
                      />
                      <button
                        type="submit"
                        disabled={!passwordValue}
                        className="w-full py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
                      >
                        Unlock & Render PDF
                      </button>
                    </form>
                  </div>
                )}

                {!pdfLoading && !needsPassword && pdfError && (
                  <div className="max-w-md mx-auto my-12 bg-white border border-[#DDE2DE] rounded-xl p-6 shadow-xs text-center space-y-4">
                    <div className="w-11 h-11 rounded-xl bg-rose-50 border border-rose-200 text-rose-600 flex items-center justify-center mx-auto">
                      <FileWarning className="w-5 h-5" />
                    </div>
                    <div className="space-y-1">
                      <h4 className="text-sm font-bold text-[#191D1B]">Unable to Render PDF Preview</h4>
                      <p className="text-xs text-[#68716D] leading-relaxed">{pdfError}</p>
                    </div>
                    <div className="flex items-center justify-center gap-2">
                      <button
                        type="button"
                        onClick={() => setRetryNonce((n) => n + 1)}
                        className="px-3.5 py-2 rounded-lg border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] flex items-center gap-1.5 cursor-pointer"
                      >
                        <RefreshCw className="w-3.5 h-3.5" />
                        <span>Retry</span>
                      </button>
                      <button
                        type="button"
                        onClick={handleDownload}
                        className="px-3.5 py-2 rounded-lg bg-[#126D65] hover:bg-[#104E49] text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download Original</span>
                      </button>
                    </div>
                  </div>
                )}

                {!pdfLoading && !needsPassword && !pdfError && pdfDoc && (
                  <div className="space-y-5 pb-4">
                    {Array.from({ length: numPages }, (_, i) => i + 1).map((pg) => (
                      <PDFPageCanvas
                        key={`${document.id}-${pg}`}
                        pdfDoc={pdfDoc}
                        pageNumber={pg}
                        zoom={zoom}
                        zoomMode={zoomMode}
                        containerWidth={viewportDims.width}
                        containerHeight={viewportDims.height}
                        onBecomeVisible={(visiblePage) => {
                          setCurrentPage(visiblePage);
                          setPageInput(String(visiblePage));
                        }}
                        registerPageRef={registerPageRef}
                      />
                    ))}
                  </div>
                )}
              </>
            ) : (
              /* Structured Text / Spreadsheet / Office Document Reader + Download */
              <div className="max-w-4xl mx-auto bg-white border border-[#DDE2DE] rounded-xl p-5 sm:p-6 shadow-xs space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#EAEFED]">
                  <div>
                    <h4 className="text-xs font-bold text-[#104E49] uppercase tracking-wider">
                      Document Content Preview
                    </h4>
                    <p className="text-xs text-[#68716D] mt-0.5">
                      {document.text_summary || 'Processed document ready for download or consultation review.'}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={handleDownload}
                    className="px-3 py-1.5 rounded-lg border border-[#DDE2DE] hover:border-[#126D65] text-xs font-semibold text-[#126D65] flex items-center gap-1.5 cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Download Original File</span>
                  </button>
                </div>

                {isCsv && csvRows.length > 0 ? (
                  <div className="overflow-x-auto border border-[#DDE2DE] rounded-lg">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead className="bg-[#F7F7F4] border-b border-[#DDE2DE]">
                        <tr>
                          {csvRows[0].map((cell, ci) => (
                            <th key={ci} className="px-3 py-2 font-bold text-[#191D1B] whitespace-nowrap">
                              {cell}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#EAEFED]">
                        {csvRows.slice(1, 100).map((row, ri) => (
                          <tr key={ri} className="hover:bg-[#F7F7F4]/60">
                            {row.map((cell, ci) => (
                              <td key={ci} className="px-3 py-1.5 text-[#3E4844] whitespace-nowrap">
                                {cell}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <pre className="text-xs text-[#191D1B] leading-relaxed whitespace-pre-wrap font-sans bg-[#F9FAF8] border border-[#EAEFED] rounded-lg p-4 max-h-[55vh] overflow-y-auto">
                    {document.extracted_text ||
                      document.text_summary ||
                      'No inline text extracted. Use Download above to open the original document.'}
                  </pre>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Separate Footer with Collapsible Extracted Content & Ingestion Info */}
        <footer className="border-t border-[#DDE2DE] bg-white shrink-0">
          {showExtractedDrawer && (
            <div className="px-4 sm:px-5 py-3.5 border-b border-[#DDE2DE] bg-[#F7F7F4] max-h-52 overflow-y-auto space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="font-bold text-[#104E49] uppercase tracking-wider">
                  Extracted Text &amp; Ingestion Summary
                </span>
                <span className="text-[11px] text-[#68716D]">
                  {document.text_summary || 'CALDIM Multimodal Pipeline'}
                </span>
              </div>
              <pre className="text-xs text-[#191D1B] whitespace-pre-wrap font-sans leading-relaxed bg-white border border-[#DDE2DE] rounded-lg p-3">
                {document.extracted_text ||
                  'No selectable text layer was found (this may be a scanned document or visual blueprint). The visual PDF pages above show the original document.'}
              </pre>
            </div>
          )}

          <div className="px-4 sm:px-5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-[#68716D]">
            <div className="flex items-center gap-3 min-w-0">
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-[#E8F2F0] text-[#104E49] font-semibold text-[11px] shrink-0">
                {document.processing_status === 'ready' ? (
                  <CheckCircle2 className="w-3 h-3 text-[#126D65]" />
                ) : (
                  <Clock className="w-3 h-3 text-amber-600" />
                )}
                <span>Status: {document.processing_status || 'ready'}</span>
              </span>
              <span className="truncate hidden sm:inline">
                Processed by CALDIM Multimodal Ingestion Pipeline
              </span>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {isPdf && (
                <button
                  type="button"
                  onClick={() => setShowExtractedDrawer((s) => !s)}
                  className="px-2.5 py-1.5 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] flex items-center gap-1.5 cursor-pointer"
                >
                  <span>Extracted Content</span>
                  {showExtractedDrawer ? (
                    <ChevronDown className="w-3.5 h-3.5" />
                  ) : (
                    <ChevronUp className="w-3.5 h-3.5" />
                  )}
                </button>
              )}
              <button
                type="button"
                onClick={onClose}
                className="px-3 py-1.5 rounded-lg font-semibold hover:bg-[#F0F2EF] text-[#191D1B] cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
};
