import React, { useState, useEffect } from 'react';
import {
  Archive,
  BookOpen,
  CheckCircle2,
  Database,
  FileUp,
  Plus,
  Send,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { api } from '../../services/api';
import { ProductKnowledgeReview } from './ProductKnowledgeReview';

interface KnowledgeDoc {
  id: string;
  title: string;
  source_type: string;
  status: string;
  version?: number;
  chunks_count: number;
  uploaded_by: string;
  submitted_by?: string;
  reviewed_by?: string;
  approved_by: string;
  review_notes?: string;
  product_id?: string | null;
  product_name?: string | null;
  created_at: string;
}

const STATUS_BADGE: Record<string, string> = {
  draft: 'bg-slate-100 text-slate-700 border-slate-200',
  pending_approval: 'bg-amber-50 text-amber-800 border-amber-200',
  approved: 'bg-sky-50 text-sky-800 border-sky-200',
  published: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  archived: 'bg-stone-100 text-stone-600 border-stone-200',
};

export const KnowledgeAdmin: React.FC = () => {
  const [documents, setDocuments] = useState<KnowledgeDoc[]>([]);
  const [title, setTitle] = useState('');
  const [textContent, setTextContent] = useState('');
  const [sourceType, setSourceType] = useState('txt');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [actionBusyId, setActionBusyId] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [products, setProducts] = useState<{ product_id: string; name: string }[]>([]);
  const [productId, setProductId] = useState('');
  const [reviewKey, setReviewKey] = useState(0);

  useEffect(() => {
    fetchDocs();
    api
      .getProductKnowledgeReadiness()
      .then((data) => setProducts(data.products || []))
      .catch(() => setProducts([]));
  }, []);

  const fetchDocs = async () => {
    try {
      const data = await api.getKnowledgeDocuments();
      if (Array.isArray(data)) setDocuments(data);
    } catch (e: any) {
      setErrorMsg(e?.message || 'Unable to load governed knowledge documents.');
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title && !selectedFile) return;
    if (!selectedFile && !textContent.trim()) return;

    try {
      setLoading(true);
      setUploadSuccess(null);
      setErrorMsg(null);
      const data = await api.uploadKnowledgeDocument({
        title: title.trim() || selectedFile?.name || 'Technical Document',
        text: selectedFile ? undefined : textContent,
        source_type: sourceType,
        file: selectedFile || undefined,
        product_id: productId || undefined,
      });
      if (data && data.success) {
        setUploadSuccess(
          `Ingested "${data.title}" (${data.chunks_created} chunks) as Draft v${data.version || 1}. Submit and approve before publishing.`
        );
        setTitle('');
        setTextContent('');
        setSelectedFile(null);
        await fetchDocs();
        setReviewKey((k) => k + 1);
      }
    } catch (e: any) {
      setErrorMsg(e?.message || 'Failed to upload knowledge document.');
    } finally {
      setLoading(false);
    }
  };

  const handleTransition = async (docId: string, action: string) => {
    try {
      setActionBusyId(docId);
      setErrorMsg(null);
      setUploadSuccess(null);
      const res = await api.updateKnowledgeDocument(docId, { action });
      if (res?.success) {
        setUploadSuccess(`Updated "${res.title}" to state "${res.status}" (v${res.version}).`);
        await fetchDocs();
      }
    } catch (e: any) {
      setErrorMsg(e?.message || 'Workflow transition denied.');
    } finally {
      setActionBusyId(null);
    }
  };

  const publishedCount = documents.filter((d) => d.status === 'published').length;

  return (
    <div className="space-y-6 pb-16">
      <div className="border-b border-[#DDE2DE] pb-5">
        <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded text-[11px] font-semibold bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20 mb-2">
          <BookOpen className="w-3 h-3 text-[#126D65]" />
          RAG Knowledge Governance &amp; Four-Eyes Approval
        </div>
        <h2 className="text-2xl font-bold text-[#191D1B] tracking-tight">Verified Knowledge Base</h2>
        <p className="text-xs text-[#68716D] mt-0.5">
          Govern official CALDIM specifications used to ground AI consultations. Documents follow Draft &rarr; Pending Approval &rarr; Approved &rarr; Published; only published documents are retrieved.
        </p>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium">
          {errorMsg}
        </div>
      )}

      {uploadSuccess && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-start gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
          <span>{uploadSuccess}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
          <div className="flex items-center gap-2 border-b border-[#DDE2DE] pb-3">
            <Plus className="w-4 h-4 text-[#126D65]" />
            <h3 className="text-sm font-bold text-[#191D1B]">Ingest Technical Spec (Draft)</h3>
          </div>

          <form onSubmit={handleUpload} className="space-y-3.5">
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Document Title</label>
              <input
                type="text"
                required={!selectedFile}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. CAL Logistics Gateway Specification"
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] placeholder-[#9CA3AF] focus:outline-none focus:border-[#126D65]"
              />
            </div>

            <div>
              <label htmlFor="knowledge-product" className="block text-[11px] font-semibold text-[#191D1B] mb-1">Product</label>
              <select
                id="knowledge-product"
                value={productId}
                onChange={(e) => setProductId(e.target.value)}
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
              >
                <option value="">Not product-specific (general)</option>
                {products.map((p) => (
                  <option key={p.product_id} value={p.product_id}>{p.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Source Format</label>
              <select
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value)}
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
              >
                <option value="txt">Technical Notes / TXT / MD</option>
                <option value="pdf">Product Brochure PDF</option>
                <option value="docx">Word Specification DOCX</option>
                <option value="xlsx">Pricing &amp; Capability Matrix XLSX</option>
                <option value="pptx">Capability Deck PPTX</option>
                <option value="website">Official Documentation Reference</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Upload File (Optional)</label>
              <label className="flex items-center justify-center gap-2 p-2.5 rounded-lg border border-dashed border-[#B7CBC2] bg-[#F7FAF8] hover:bg-[#EDF5F0] text-xs text-[#0B3D2E] font-semibold cursor-pointer">
                <FileUp className="w-4 h-4 text-[#126D65]" />
                <span className="truncate">
                  {selectedFile ? selectedFile.name : 'Choose PDF, DOCX, XLSX, PPTX, TXT'}
                </span>
                <input
                  type="file"
                  accept=".txt,.md,.pdf,.docx,.xlsx,.pptx,.csv"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  className="hidden"
                />
              </label>
            </div>

            {!selectedFile && (
              <div>
                <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Raw Content / Text Body</label>
                <textarea
                  rows={6}
                  required
                  value={textContent}
                  onChange={(e) => setTextContent(e.target.value)}
                  placeholder="Paste verified module specifications, features, limitations..."
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg p-3 text-xs text-[#191D1B] placeholder-[#9CA3AF] focus:outline-none focus:border-[#126D65] resize-none font-mono"
                />
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-xs transition-colors cursor-pointer disabled:opacity-50"
            >
              {loading ? 'Chunking & Ingesting...' : 'Create Draft Document'}
            </button>
          </form>
        </div>

        <div className="lg:col-span-2 p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#DDE2DE] pb-3">
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-[#126D65]" />
              <h3 className="text-sm font-bold text-[#191D1B]">Knowledge Governance Queue</h3>
            </div>
            <span className="text-xs text-[#68716D] font-mono bg-[#F0F2EF] px-2 py-0.5 rounded border border-[#DDE2DE]">
              {publishedCount} Published / {documents.length} Total
            </span>
          </div>

          <div className="space-y-3">
            {documents.length === 0 ? (
              <div className="py-12 text-center text-xs text-[#68716D]">
                No governed knowledge documents found yet.
              </div>
            ) : (
              documents.map((doc) => (
                <div key={doc.id} className="p-3.5 rounded-lg bg-[#F7F7F4] border border-[#DDE2DE] space-y-2.5">
                  <div className="flex items-start justify-between gap-4">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-semibold text-xs text-[#191D1B]">{doc.title}</span>
                        <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase border ${STATUS_BADGE[doc.status] || 'bg-slate-100 text-slate-700'}`}>
                          {doc.status.replace('_', ' ')}
                        </span>
                        <span className="text-[10px] font-mono text-[#68716D]">v{doc.version || 1}</span>
                        <span className="text-[10px] text-[#68716D]">{doc.product_name ? `Product: ${doc.product_name}` : 'General'}</span>
                      </div>
                      <p className="text-[11px] text-[#68716D]">
                        Format: <strong className="text-[#191D1B]">{doc.source_type.toUpperCase()}</strong> • Author: {doc.uploaded_by || 'Staff'}
                        {doc.approved_by ? ` • Approved by: ${doc.approved_by}` : ''} • {doc.created_at}
                      </p>
                    </div>

                    <span className="px-2.5 py-1 rounded text-xs font-mono font-semibold bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20 shrink-0">
                      {doc.chunks_count} Chunks
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-[#E5EAE6]">
                    {doc.status === 'draft' && (
                      <button
                        type="button"
                        disabled={actionBusyId === doc.id}
                        onClick={() => handleTransition(doc.id, 'submit')}
                        className="px-2.5 py-1 rounded-md bg-amber-600 hover:bg-amber-700 text-white text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                      >
                        <Send className="w-3 h-3" />
                        <span>Submit for Approval</span>
                      </button>
                    )}
                    {doc.status === 'pending_approval' && (
                      <>
                        <button
                          type="button"
                          disabled={actionBusyId === doc.id}
                          onClick={() => handleTransition(doc.id, 'approve')}
                          className="px-2.5 py-1 rounded-md bg-sky-700 hover:bg-sky-800 text-white text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                        >
                          <ShieldCheck className="w-3 h-3" />
                          <span>Approve</span>
                        </button>
                        <button
                          type="button"
                          disabled={actionBusyId === doc.id}
                          onClick={() => handleTransition(doc.id, 'reject')}
                          className="px-2.5 py-1 rounded-md border border-[#DDE2DE] bg-white hover:bg-[#F0F2EF] text-[#191D1B] text-[11px] font-semibold cursor-pointer"
                        >
                          Return to Draft
                        </button>
                      </>
                    )}
                    {doc.status === 'approved' && (
                      <button
                        type="button"
                        disabled={actionBusyId === doc.id}
                        onClick={() => handleTransition(doc.id, 'publish')}
                        className="px-2.5 py-1 rounded-md bg-[#126D65] hover:bg-[#104E49] text-white text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                      >
                        <CheckCircle2 className="w-3 h-3" />
                        <span>Publish to AI</span>
                      </button>
                    )}
                    {doc.status !== 'archived' && (
                      <button
                        type="button"
                        disabled={actionBusyId === doc.id}
                        onClick={() => handleTransition(doc.id, 'archive')}
                        className="px-2.5 py-1 rounded-md border border-[#DDE2DE] bg-white hover:bg-[#F0F2EF] text-[#4E5954] text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                      >
                        <Archive className="w-3 h-3" />
                        <span>Archive</span>
                      </button>
                    )}
                    {doc.status === 'archived' && (
                      <button
                        type="button"
                        disabled={actionBusyId === doc.id}
                        onClick={() => handleTransition(doc.id, 'reopen')}
                        className="px-2.5 py-1 rounded-md border border-[#DDE2DE] bg-white hover:bg-[#F0F2EF] text-[#191D1B] text-[11px] font-semibold cursor-pointer"
                      >
                        Re-open Draft
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={actionBusyId === doc.id}
                      onClick={async () => {
                        await api.deleteKnowledgeDocument(doc.id);
                        await fetchDocs();
                      }}
                      className="ml-auto px-2 py-1 rounded-md text-rose-700 hover:bg-rose-50 text-[11px] font-semibold inline-flex items-center gap-1 cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" />
                      <span>Delete</span>
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      <ProductKnowledgeReview
        key={reviewKey}
        onTransitionDocument={async (docId, action) => {
          await handleTransition(docId, action);
        }}
      />
    </div>
  );
};
