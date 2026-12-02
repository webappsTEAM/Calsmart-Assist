import React, { useState, useEffect, useRef } from 'react';
import { 
  UploadCloud, 
  Camera, 
  CheckCircle2, 
  AlertCircle, 
  FileText, 
  FileSpreadsheet, 
  Image as ImageIcon, 
  Trash2, 
  ShieldCheck, 
  RefreshCw,
  ArrowLeft
} from 'lucide-react';
import { api, formatExactExpiry, formatRetentionCountdown } from '../../services/api';
import type { UploadedDocument } from '../../types';

export const MobileUploadPage: React.FC = () => {
  const [sessionId, setSessionId] = useState<string>('');
  const [token, setToken] = useState<string>('');
  const [sessionInfo, setSessionInfo] = useState<any>(null);
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploadErrors, setUploadErrors] = useState<string[]>([]);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [retentionNotice, setRetentionNotice] = useState<string>('');

  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.getUploadPolicy().then((p) => {
      if (p?.notice_text) setRetentionNotice(p.notice_text);
    }).catch(() => {});
    // Extract query params from URL
    const params = new URLSearchParams(window.location.search);
    const sId = params.get('session_id') || '';
    const tok = params.get('token') || '';

    setSessionId(sId);
    setToken(tok);

    if (sId && tok) {
      initMobileConnection(sId, tok);
    } else {
      setLoading(false);
    }
  }, []);

  const initMobileConnection = async (sId: string, tok: string) => {
    try {
      setLoading(true);
      setUploadErrors([]);
      // 1. Fetch existing session state and documents first
      const data = await api.getUploadSessionStatus(sId, tok);
      setSessionInfo(data);
      if (data.status === 'expired' || data.status === 'revoked') {
        setUploadErrors([`This QR upload session has ${data.status}. Please tap "Upload from mobile" in the consultation window on the kiosk display to generate a fresh QR code.`]);
        setLoading(false);
        return;
      }
      if (data.documents) {
        setDocuments(data.documents);
      }
      // 2. Notify desktop that phone has connected
      const connectRes = await api.connectMobileSession(sId, tok);
      if (connectRes && (connectRes as any).error) {
        setUploadErrors([(connectRes as any).error]);
      }
    } catch (err: any) {
      console.error('Connection failed:', err);
      setUploadErrors([err.message || 'Unable to connect to upload session. The QR code may have expired.']);
    } finally {
      setLoading(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const fileList = e.target.files;
    if (!fileList || fileList.length === 0 || !sessionId || !token) return;

    const filesArray = Array.from(fileList);
    setUploading(true);
    setUploadErrors([]);
    setSuccessMessage(null);
    setUploadProgress(20);

    try {
      setUploadProgress(50);
      const res = await api.uploadFiles(sessionId, token, filesArray);
      setUploadProgress(90);

      if (res.success) {
        setSuccessMessage(`Successfully uploaded ${res.uploaded_count} file(s) to your exhibition consultation!`);
        if (res.documents) {
          setDocuments(prev => [...prev, ...res.documents]);
        }
        if (res.errors && res.errors.length > 0) {
          setUploadErrors(res.errors);
        }
      } else {
        setUploadErrors(res.errors || ['File upload failed. Please verify format and size.']);
      }
    } catch (err: any) {
      console.error('Upload error:', err);
      setUploadErrors(['Network error during upload. Please try again.']);
    } finally {
      setUploadProgress(100);
      setTimeout(() => {
        setUploading(false);
        setUploadProgress(0);
      }, 500);
      if (e.target) {
        e.target.value = '';
      }
    }
  };

  const handleDelete = async (docId: string) => {
    if (!sessionId || !token) return;
    try {
      await api.deleteUploadedDocument(sessionId, token, docId);
      setDocuments(prev => prev.filter(d => d.id !== docId));
    } catch (err) {
      console.error('Delete error:', err);
    }
  };

  const getFileIcon = (ext: string) => {
    ext = (ext || '').toLowerCase();
    if (ext === '.xlsx' || ext === '.csv') return <FileSpreadsheet className="w-5 h-5 text-emerald-600" />;
    if (ext in ['.png', '.jpg', '.jpeg', '.webp']) return <ImageIcon className="w-5 h-5 text-blue-600" />;
    return <FileText className="w-5 h-5 text-[#126D65]" />;
  };

  if (!sessionId || !token) {
    return (
      <div className="min-h-screen bg-[#F7F7F4] flex flex-col items-center justify-center p-6 text-center">
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-6 max-w-sm w-full space-y-4 shadow-sm">
          <div className="w-12 h-12 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center mx-auto border border-amber-200">
            <AlertCircle className="w-6 h-6" />
          </div>
          <h2 className="text-base font-bold text-[#191D1B]">Invalid or Missing QR Link</h2>
          <p className="text-xs text-[#68716D] leading-relaxed">
            Please scan the QR code displayed on the CALDIM exhibition chatbot screen to begin.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F7F7F4] text-[#191D1B] flex flex-col font-sans">
      {/* Mobile Top Navigation */}
      <header className="sticky top-0 z-30 bg-white border-b border-[#DDE2DE] px-4 py-3 shadow-xs">
        <div className="max-w-md mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <svg width="20" height="18" viewBox="0 0 24 22" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M4 20L10 2H6L0 20H4Z" fill="#126D65" />
              <path d="M12 20L18 2H14L8 20H12Z" fill="#126D65" />
            </svg>
            <span className="font-extrabold text-base tracking-tight text-[#191D1B]">CALDIM</span>
            <span className="text-xs text-[#68716D]">| Mobile Uploader</span>
          </div>

          <div className="flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-semibold bg-[#E8F2F0] text-[#126D65]">
            <ShieldCheck className="w-3 h-3" />
            Secure
          </div>
        </div>
      </header>

      {/* Main Mobile Form */}
      <main className="flex-1 max-w-md w-full mx-auto p-4 space-y-4 pb-12">
        {/* Visitor Consultation Card */}
        {sessionInfo && (
          <div className="bg-white border border-[#DDE2DE] rounded-xl p-3.5 space-y-1 shadow-xs">
            <div className="text-[11px] font-semibold text-[#126D65] uppercase tracking-wider">
              Connected Consultation
            </div>
            <div className="font-bold text-sm text-[#191D1B]">{sessionInfo.visitor_name}</div>
            <div className="text-xs text-[#68716D]">{sessionInfo.company_name}</div>
          </div>
        )}

        <div className="p-3 rounded-xl bg-[#F4F8F5] border border-[#DCE8E1] text-[11px] text-[#355248] leading-relaxed">
          {retentionNotice || 'Your uploaded documents are temporarily stored for five days and will be automatically deleted after the retention period.'}
        </div>

        {/* Upload Feedback Banners */}
        {successMessage && (
          <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-start gap-2 shadow-xs">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            <span>{successMessage}</span>
          </div>
        )}

        {uploadErrors.length > 0 && (
          <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs space-y-1 shadow-xs">
            {uploadErrors.map((err, idx) => (
              <div key={idx} className="flex items-start gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" />
                <span>{err}</span>
              </div>
            ))}
          </div>
        )}

        {/* Action Upload Buttons */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-5 space-y-4 shadow-xs text-center">
          <div className="space-y-1">
            <h3 className="text-base font-bold text-[#191D1B]">Select Company Documents</h3>
            <p className="text-xs text-[#68716D]">
              Supported formats: PDF, Word (DOCX), Excel (XLSX), PPTX, CSV, TXT, and Images up to 25 MB.
            </p>
          </div>

          {/* Hidden File Inputs */}
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileChange}
            multiple
            accept=".pdf,.docx,.xlsx,.pptx,.csv,.txt,.png,.jpg,.jpeg,.webp"
            className="hidden"
          />

          <input
            type="file"
            ref={cameraInputRef}
            onChange={handleFileChange}
            accept="image/*"
            capture="environment"
            className="hidden"
          />

          {/* Primary Action Button: Select Files */}
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="w-full py-3 px-4 rounded-xl font-bold text-sm bg-[#126D65] hover:bg-[#104E49] text-white flex items-center justify-center gap-2 shadow-xs transition-colors active:scale-98"
          >
            <UploadCloud className="w-5 h-5" />
            <span>Choose Files from Device</span>
          </button>

          {/* Secondary Action: Camera / Scan Photo */}
          <button
            onClick={() => cameraInputRef.current?.click()}
            disabled={uploading}
            className="w-full py-2.5 px-4 rounded-xl font-semibold text-xs bg-[#F0F2EF] hover:bg-[#E5E9E6] text-[#191D1B] border border-[#DDE2DE] flex items-center justify-center gap-2 transition-colors active:scale-98"
          >
            <Camera className="w-4 h-4 text-[#126D65]" />
            <span>Scan Document / Take Photo</span>
          </button>

          {/* Progress Bar */}
          {uploading && (
            <div className="space-y-1.5 pt-2">
              <div className="flex items-center justify-between text-xs text-[#68716D]">
                <span>Uploading & validating...</span>
                <span>{uploadProgress}%</span>
              </div>
              <div className="w-full h-2 bg-[#F0F2EF] rounded-full overflow-hidden">
                <div 
                  className="h-full bg-[#126D65] transition-all duration-300"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}
        </div>

        {/* Uploaded Documents List */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 space-y-3 shadow-xs">
          <div className="flex items-center justify-between border-b border-[#DDE2DE] pb-2.5">
            <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider">
              Uploaded Documents ({documents.length})
            </h4>
            <span className="text-[11px] text-emerald-700 font-medium">Auto-Synced</span>
          </div>

          {documents.length === 0 ? (
            <div className="py-6 text-center text-xs text-[#8E9893]">
              No documents uploaded yet in this session.
            </div>
          ) : (
            <div className="space-y-2.5">
              {documents.map((doc) => {
                const expiry = formatRetentionCountdown(doc.expires_at, doc.remaining_seconds, doc.status);
                const exactExp = formatExactExpiry(doc.expires_at);
                return (
                <div 
                  key={doc.id}
                  className="flex items-center justify-between p-3 rounded-xl bg-[#F7F7F4] border border-[#DDE2DE]"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-9 h-9 rounded-lg bg-white border border-[#DDE2DE] flex items-center justify-center shrink-0">
                      {getFileIcon(doc.file_extension)}
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="font-semibold text-xs text-[#191D1B] truncate max-w-[160px]">
                          {doc.original_filename}
                        </span>
                        <span className="px-1.5 py-0.5 rounded bg-[#E8F2F0] text-[#0B3D2E] text-[9.5px] font-semibold">
                          Temporary Storage
                        </span>
                      </div>
                      <div className="text-[10px] text-[#68716D] flex items-center gap-1.5 mt-0.5 flex-wrap">
                        <span>{doc.file_size_formatted}</span>
                        <span>•</span>
                        <span className="text-emerald-700 font-medium">{doc.processing_status === 'ready' ? 'Ready for AI' : doc.processing_status}</span>
                        <span>•</span>
                        <span className={expiry.isExpired ? 'text-rose-700 font-semibold' : 'text-[#4E5954]'}>{expiry.label}</span>
                        {exactExp && (
                          <>
                            <span>•</span>
                            <span>Deletes {exactExp}</span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={() => handleDelete(doc.id)}
                    className="p-1.5 rounded-lg text-[#8E9893] hover:text-rose-600 transition-colors"
                    title="Delete document"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Bottom Banner Note */}
        <div className="text-center text-[11px] text-[#68716D] space-y-1">
          <p>Files uploaded here immediately appear on the exhibition chatbot display.</p>
          <p className="italic">Single-use encrypted session. You can safely close this page when done.</p>
        </div>
      </main>
    </div>
  );
};

