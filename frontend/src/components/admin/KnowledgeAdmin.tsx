import React, { useState, useEffect } from 'react';
import { BookOpen, CheckCircle2, Database, Plus, ShieldCheck } from 'lucide-react';

interface KnowledgeDoc {
  id: string;
  title: string;
  source_type: string;
  status: string;
  chunks_count: number;
  uploaded_by: string;
  approved_by: string;
  created_at: string;
}

export const KnowledgeAdmin: React.FC = () => {
  const [documents, setDocuments] = useState<KnowledgeDoc[]>([]);
  const [title, setTitle] = useState('');
  const [textContent, setTextContent] = useState('');
  const [sourceType, setSourceType] = useState('txt');
  const [loading, setLoading] = useState(false);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);

  useEffect(() => {
    fetchDocs();
  }, []);

  const fetchDocs = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/v1/admin/knowledge/');
      const data = await res.json();
      setDocuments(data);
    } catch (e) {
      console.error(e);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title || !textContent) return;

    try {
      setLoading(true);
      setUploadSuccess(null);
      const res = await fetch('http://localhost:8000/api/v1/admin/knowledge/upload/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title,
          text: textContent,
          source_type: sourceType
        })
      });
      const data = await res.json();
      if (data.success) {
        setUploadSuccess(`Successfully ingested "${data.title}" into ${data.chunks_created} RAG knowledge chunks.`);
        setTitle('');
        setTextContent('');
        fetchDocs();
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 pb-16">
      {/* Header */}
      <div className="border-b border-[#DDE2DE] pb-5">
        <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded text-[11px] font-semibold bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20 mb-2">
          <BookOpen className="w-3 h-3 text-[#126D65]" />
          RAG Knowledge Ingestion & Approval
        </div>
        <h2 className="text-2xl font-bold text-[#191D1B] tracking-tight">Verified Knowledge Base</h2>
        <p className="text-xs text-[#68716D] mt-0.5">
          Manage product blueprints and technical specs used by Gemini 3.8 Flash to ground customer-facing recommendations. Only published documents are retrieved.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Document Ingestion Form */}
        <div className="lg:col-span-1 p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
          <div className="flex items-center gap-2 border-b border-[#DDE2DE] pb-3">
            <Plus className="w-4 h-4 text-[#126D65]" />
            <h3 className="text-sm font-bold text-[#191D1B]">Ingest Technical Spec / Notes</h3>
          </div>

          {uploadSuccess && (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
              <span>{uploadSuccess}</span>
            </div>
          )}

          <form onSubmit={handleUpload} className="space-y-3.5">
            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Document Title</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. CALTRACK IoT Sensor Gateway Spec"
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] placeholder-[#9CA3AF] focus:outline-none focus:border-[#126D65]"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-[#191D1B] mb-1">Source Format</label>
              <select
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value)}
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]"
              >
                <option value="txt">Technical Notes / Functional Spec</option>
                <option value="pdf">Product Brochure PDF</option>
                <option value="docx">Architecture Whitepaper</option>
                <option value="website">CALDIM Official Documentation</option>
              </select>
            </div>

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

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg font-semibold text-xs bg-[#126D65] hover:bg-[#104E49] text-white shadow-xs transition-colors"
            >
              {loading ? 'Chunking & Ingesting...' : 'Ingest & Publish to RAG'}
            </button>
          </form>
        </div>

        {/* Existing Indexed Documents */}
        <div className="lg:col-span-2 p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#DDE2DE] pb-3">
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-[#126D65]" />
              <h3 className="text-sm font-bold text-[#191D1B]">Active RAG Grounding Documents</h3>
            </div>
            <span className="text-xs text-[#68716D] font-mono bg-[#F0F2EF] px-2 py-0.5 rounded border border-[#DDE2DE]">
              {documents.length} Published
            </span>
          </div>

          <div className="space-y-3">
            {documents.length === 0 ? (
              <div className="py-12 text-center text-xs text-[#68716D]">
                Loading verified documents...
              </div>
            ) : (
              documents.map((doc) => (
                <div key={doc.id} className="p-3.5 rounded-lg bg-[#F7F7F4] border border-[#DDE2DE] flex items-start justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-xs text-[#191D1B]">{doc.title}</span>
                      <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase bg-emerald-50 text-emerald-700 border border-emerald-200">
                        {doc.status}
                      </span>
                    </div>
                    <p className="text-[11px] text-[#68716D]">
                      Format: <strong className="text-[#191D1B]">{doc.source_type.toUpperCase()}</strong> • Approved by: {doc.approved_by} • {doc.created_at}
                    </p>
                  </div>

                  <div className="text-right shrink-0">
                    <span className="px-2.5 py-1 rounded text-xs font-mono font-semibold bg-[#E8F2F0] text-[#126D65] border border-[#126D65]/20">
                      {doc.chunks_count} Chunks
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
