import React, { useState, useEffect } from 'react';
import { 
  QrCode, 
  Smartphone, 
  Clock, 
  CheckCircle2, 
  AlertCircle, 
  Copy, 
  Check, 
  Trash2, 
  X, 
  FileText, 
  FileSpreadsheet, 
  Image as ImageIcon, 
  Layers,
  ShieldCheck,
  RefreshCw
} from 'lucide-react';
import { api, formatExactExpiry, formatRetentionCountdown } from '../../services/api';
import type { UploadedDocument } from '../../types';

interface MobileUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  conversationId: string;
  onDocumentsUpdated: (documents: UploadedDocument[]) => void;
}

export const MobileUploadModal: React.FC<MobileUploadModalProps> = ({
  isOpen,
  onClose,
  conversationId,
  onDocumentsUpdated
}) => {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [rawToken, setRawToken] = useState<string>('');
  const [uploadUrl, setUploadUrl] = useState<string>('');
  const [qrCodeDataUrl, setQrCodeDataUrl] = useState<string>('');
  const [status, setStatus] = useState<string>('created');
  const [remainingSeconds, setRemainingSeconds] = useState<number>(600);
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [copied, setCopied] = useState<boolean>(false);
  const [revoking, setRevoking] = useState<boolean>(false);
  const [retentionNotice, setRetentionNotice] = useState<string>('');

  useEffect(() => {
    if (isOpen) {
      initSession();
      api.getUploadPolicy().then((p) => {
        if (p?.notice_text) setRetentionNotice(p.notice_text);
      }).catch(() => {});
    } else {
      // Clear state when closed
      setSessionId(null);
      setStatus('created');
    }
  }, [isOpen, conversationId]);

  // Polling loop for desktop real-time synchronization
  useEffect(() => {
    if (!isOpen || !sessionId) return;

    const interval = setInterval(async () => {
      try {
        const data = await api.getUploadSessionStatus(sessionId);
        if (data) {
          setStatus(data.status);
          if (data.remaining_seconds !== undefined) {
            setRemainingSeconds(data.remaining_seconds);
          }
          if (data.documents) {
            setDocuments(data.documents);
            onDocumentsUpdated(data.documents);
          }
        }
      } catch (err) {
        console.error('Session poll failed:', err);
      }
    }, 1500);

    return () => clearInterval(interval);
  }, [isOpen, sessionId]);

  const initSession = async () => {
    try {
      setLoading(true);
      const res = await api.createUploadSession(conversationId);
      if (res.success) {
        setSessionId(res.session_id);
        setRawToken(res.raw_token);
        setUploadUrl(res.upload_url);
        setQrCodeDataUrl(res.qr_code_data_url);
        setRemainingSeconds(res.expires_in_seconds || 600);
        setStatus('created');
      }
    } catch (err) {
      console.error('Failed to create upload session:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleCopyLink = () => {
    if (!uploadUrl) return;
    navigator.clipboard.writeText(uploadUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleRevoke = async () => {
    if (!sessionId) return;
    try {
      setRevoking(true);
      await api.revokeUploadSession(sessionId);
      setStatus('revoked');
    } catch (err) {
      console.error('Failed to revoke session:', err);
    } finally {
      setRevoking(false);
    }
  };

  const handleDeleteDoc = async (docId: string) => {
    if (!sessionId || !rawToken) return;
    try {
      await api.deleteUploadedDocument(sessionId, rawToken, docId);
      setDocuments(prev => prev.filter(d => d.id !== docId));
      onDocumentsUpdated(documents.filter(d => d.id !== docId));
    } catch (err) {
      console.error('Failed to delete doc:', err);
    }
  };

  const formatTimer = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const getFileIcon = (ext: string) => {
    ext = ext.toLowerCase();
    if (ext === '.xlsx' || ext === '.csv') return <FileSpreadsheet className="w-4 h-4 text-emerald-600" />;
    if (ext in ['.png', '.jpg', '.jpeg', '.webp']) return <ImageIcon className="w-4 h-4 text-blue-600" />;
    return <FileText className="w-4 h-4 text-[#126D65]" />;
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-[#191D1B]/50 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-2xl w-full p-6 space-y-6 shadow-xl animate-in fade-in duration-150 max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-[#DDE2DE] pb-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded text-[11px] font-semibold bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20">
              <QrCode className="w-3.5 h-3.5" />
              Mobile Document Synchronization
            </div>
            <h3 className="text-lg font-bold text-[#191D1B]">Upload Files via Mobile Phone</h3>
            <p className="text-xs text-[#68716D]">
              Scan with your mobile camera to transfer company files, spreadsheets, or specs directly into this AI consultation.
            </p>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF] transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {loading ? (
          <div className="py-16 text-center space-y-3">
            <RefreshCw className="w-6 h-6 animate-spin text-[#126D65] mx-auto" />
            <p className="text-xs text-[#68716D]">Generating secure, single-use upload authorization...</p>
          </div>
        ) : status === 'revoked' ? (
          <div className="py-12 text-center space-y-3">
            <div className="w-12 h-12 rounded-full bg-rose-50 text-rose-600 flex items-center justify-center mx-auto border border-rose-200">
              <AlertCircle className="w-6 h-6" />
            </div>
            <h4 className="text-sm font-bold text-[#191D1B]">Session Revoked</h4>
            <p className="text-xs text-[#68716D]">This QR code and upload link have been permanently invalidated.</p>
            <button
              onClick={initSession}
              className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#126D65] text-white hover:bg-[#104E49] transition-colors"
            >
              Generate New QR Code
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-center">
            {/* Left: QR Code & Status */}
            <div className="flex flex-col items-center text-center space-y-3 bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl p-5">
              {/* QR Image */}
              <div className="bg-white p-3 rounded-xl border border-[#DDE2DE] shadow-xs">
                {qrCodeDataUrl ? (
                  <img 
                    src={qrCodeDataUrl} 
                    alt="Scan QR code with phone" 
                    className="w-48 h-48 object-contain"
                  />
                ) : (
                  <div className="w-48 h-48 bg-[#F0F2EF] flex items-center justify-center text-xs text-[#68716D]">
                    Loading QR...
                  </div>
                )}
              </div>

              {/* Status Badge */}
              <div className="flex items-center gap-2 pt-1">
                {status === 'connected' ? (
                  <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20 animate-pulse">
                    <Smartphone className="w-3.5 h-3.5" />
                    Mobile Connected
                  </div>
                ) : status === 'uploading' ? (
                  <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    Receiving Files...
                  </div>
                ) : status === 'completed' ? (
                  <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Files Transferred
                  </div>
                ) : (
                  <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#F0F2EF] text-[#68716D] border border-[#DDE2DE]">
                    <span className="w-2 h-2 rounded-full bg-amber-500 animate-ping"></span>
                    Waiting for mobile scan...
                  </div>
                )}
              </div>

              {/* Countdown & Security */}
              <div className="flex items-center justify-between w-full text-[11px] text-[#68716D] pt-2 border-t border-[#DDE2DE]">
                <span className="flex items-center gap-1">
                  <Clock className="w-3 h-3 text-[#126D65]" />
                  Expires in <strong className="text-[#191D1B] font-mono">{formatTimer(remainingSeconds)}</strong>
                </span>
                <span className="flex items-center gap-1 text-emerald-700">
                  <ShieldCheck className="w-3 h-3" />
                  Encrypted Session
                </span>
              </div>
            </div>

            {/* Right: Instructions & Synchronized Document List */}
            <div className="space-y-4">
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">Instructions</h4>
                <ol className="text-xs text-[#68716D] space-y-1.5 list-decimal list-inside leading-relaxed">
                  <li>Scan the QR code with your mobile camera.</li>
                  <li>No mobile app required; opens directly in your browser.</li>
                  <li>Select files (PDF, DOCX, XLSX, images up to 25 MB).</li>
                  <li>Uploaded files instantly link to this consultation.</li>
                </ol>
                <div className="p-2.5 rounded-lg bg-[#F4F8F5] border border-[#DCE8E1] text-[11px] text-[#355248] leading-snug">
                  {retentionNotice || 'Your uploaded documents are temporarily stored for five days and will be automatically deleted after the retention period.'}
                </div>
              </div>

              {/* Synchronized Document Feed */}
              <div className="space-y-2 pt-2 border-t border-[#DDE2DE]">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-[#191D1B]">
                    Synchronized Documents ({documents.length})
                  </h4>
                  {documents.length > 0 && (
                    <span className="text-[10px] text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded font-medium border border-emerald-200">
                      Live Synced
                    </span>
                  )}
                </div>

                {documents.length === 0 ? (
                  <div className="p-4 rounded-xl border border-dashed border-[#DDE2DE] text-center text-xs text-[#8E9893] bg-[#F7F7F4]">
                    No files received yet. Scan the code to begin uploading.
                  </div>
                ) : (
                  <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                    {documents.map((doc) => {
                      const expiry = formatRetentionCountdown(doc.expires_at, doc.remaining_seconds, doc.status);
                      const exactExp = formatExactExpiry(doc.expires_at);
                      return (
                      <div 
                        key={doc.id}
                        className="flex items-center justify-between p-2.5 rounded-lg bg-[#F7F7F4] border border-[#DDE2DE] text-xs"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          {getFileIcon(doc.file_extension)}
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span className="font-semibold text-[#191D1B] truncate max-w-[140px]">
                                {doc.original_filename}
                              </span>
                              <span className="px-1.5 py-0.5 rounded bg-[#E8F2F0] text-[#0B3D2E] text-[9.5px] font-semibold shrink-0">
                                Temporary Storage
                              </span>
                            </div>
                            <div className="text-[10px] text-[#68716D] mt-0.5">
                              {doc.file_size_formatted} • {doc.processing_status === 'ready' ? 'Ready for AI' : doc.processing_status} • <span className={expiry.isExpired ? 'text-rose-700 font-semibold' : ''}>{expiry.label}</span>
                              {exactExp ? ` • Deletes ${exactExp}` : ''}
                            </div>
                          </div>
                        </div>

                        <button
                          onClick={() => handleDeleteDoc(doc.id)}
                          className="text-[#8E9893] hover:text-rose-600 transition-colors p-1"
                          title="Remove file"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Direct Link Action */}
              <div className="pt-2">
                <button
                  onClick={handleCopyLink}
                  className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-lg text-xs font-medium bg-[#F0F2EF] hover:bg-[#E5E9E6] text-[#191D1B] border border-[#DDE2DE] transition-colors"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5 text-[#126D65]" />}
                  <span>{copied ? 'Link Copied to Clipboard!' : 'Copy Mobile Upload Link'}</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Footer Actions */}
        <div className="flex items-center justify-between pt-4 border-t border-[#DDE2DE]">
          <button
            onClick={handleRevoke}
            disabled={revoking || status === 'revoked'}
            className="text-xs text-rose-700 hover:text-rose-900 font-medium transition-colors disabled:opacity-40"
          >
            {revoking ? 'Revoking...' : 'Revoke Session'}
          </button>

          <button
            onClick={onClose}
            className="py-2 px-4 rounded-lg text-xs font-semibold bg-[#126D65] hover:bg-[#104E49] text-white shadow-xs transition-colors"
          >
            Continue with AI Consultation
          </button>
        </div>
      </div>
    </div>
  );
};

