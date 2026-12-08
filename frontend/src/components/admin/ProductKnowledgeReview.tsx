import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, ClipboardCheck, FileText, Link2, Save, XCircle } from 'lucide-react';
import { api } from '../../services/api';

export interface ProductReadiness {
  product_id: string;
  /** The readiness API returns `product_name`; `name` is accepted for older payloads. */
  product_name?: string;
  name?: string;
  status?: string;
  documents_total: number;
  documents_published: number;
  documents_pending: number;
  capabilities_total: number;
  capabilities_reviewed: number;
  capabilities_awaiting_review: number;
  capabilities_eligible: number;
  capabilities_missing_evidence: number;
  chat_readiness: string;
  chat_readiness_label: string;
  documented_sections?: Record<string, number>;
  documented_section_count?: number;
  documented_modules?: number;
  missing_information?: string[];
  excluded_sections?: { document: string; section: string; reason: string }[];
}

const productName = (p: ProductReadiness) => p.product_name || p.name || '';

interface EvidenceRecord {
  id: string;
  status: string;
  document_id: string;
  document_title: string;
  document_status: string;
  section: string;
  excerpt: string;
  limitations: string;
  prepared_by: string;
  reviewed_by: string;
  review_notes: string;
  valid: boolean;
  problem: string;
  eligible: boolean;
}

interface CapabilityRecord {
  id: string;
  name: string;
  description: string;
  evidence: EvidenceRecord[];
  eligible: boolean;
  missing_information: string;
  related_source: string;
}

interface ProductDetail {
  product: {
    id: string;
    name: string;
    category: string;
    tagline: string;
    description: string;
    industries: string[];
    supported_problems: string[];
  };
  readiness: ProductReadiness;
  documents: { id: string; title: string; status: string; version: number; chunks_count: number; association: string }[];
  capabilities: CapabilityRecord[];
}

const READINESS_BADGE: Record<string, string> = {
  ready: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  partial: 'bg-sky-50 text-sky-800 border-sky-200',
  documented: 'bg-teal-50 text-teal-800 border-teal-200',
  overview_only: 'bg-amber-50 text-amber-800 border-amber-200',
  no_published_documents: 'bg-rose-50 text-rose-700 border-rose-200',
  unavailable: 'bg-stone-100 text-stone-600 border-stone-200',
};

const EVIDENCE_BADGE: Record<string, string> = {
  proposed: 'bg-amber-50 text-amber-800 border-amber-200',
  approved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected: 'bg-rose-50 text-rose-700 border-rose-200',
};

const splitLines = (value: string) => value.split('\n').map((s) => s.trim()).filter(Boolean);

interface Props {
  onDocumentsChanged?: () => void;
  onTransitionDocument?: (docId: string, action: string) => Promise<void>;
}

/** Administrator review of product capability evidence, inside the existing Knowledge tab. */
export const ProductKnowledgeReview: React.FC<Props> = ({ onTransitionDocument }) => {
  const [readiness, setReadiness] = useState<ProductReadiness[]>([]);
  const [selectedId, setSelectedId] = useState('');
  const [detail, setDetail] = useState<ProductDetail | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const [form, setForm] = useState({ tagline: '', category: '', description: '', industries: '', supported_problems: '' });
  const [shareDocId, setShareDocId] = useState('');
  const [shareNotes, setShareNotes] = useState('');

  const loadReadiness = useCallback(async () => {
    try {
      const data = await api.getProductKnowledgeReadiness();
      setReadiness(data.products || []);
    } catch (e: any) {
      setMessage({ kind: 'error', text: e?.message || 'Unable to load product readiness.' });
    }
  }, []);

  const loadDetail = useCallback(async (productId: string) => {
    if (!productId) {
      setDetail(null);
      return;
    }
    try {
      const data: ProductDetail = await api.getProductKnowledgeDetail(productId);
      setDetail(data);
      setForm({
        tagline: data.product.tagline || '',
        category: data.product.category || '',
        description: data.product.description || '',
        industries: (data.product.industries || []).join('\n'),
        supported_problems: (data.product.supported_problems || []).join('\n'),
      });
    } catch (e: any) {
      setMessage({ kind: 'error', text: e?.message || 'Unable to load product knowledge.' });
    }
  }, []);

  useEffect(() => {
    api
      .getProductKnowledgeReadiness()
      .then((data) => setReadiness(data.products || []))
      .catch((e: any) => setMessage({ kind: 'error', text: e?.message || 'Unable to load product readiness.' }));
  }, []);

  const selectProduct = (productId: string) => {
    setSelectedId(productId);
    loadDetail(productId);
  };

  const refresh = async () => {
    await Promise.all([loadReadiness(), loadDetail(selectedId)]);
  };

  const review = async (evidenceId: string, decision: 'approve' | 'reject') => {
    const note = (notes[evidenceId] || '').trim();
    if (decision === 'reject' && !note) {
      setMessage({ kind: 'error', text: 'A rejection needs a note explaining what is wrong or missing.' });
      return;
    }
    try {
      setBusy(evidenceId);
      setMessage(null);
      await api.reviewCapabilityEvidence(evidenceId, decision, note);
      setMessage({ kind: 'ok', text: decision === 'approve' ? 'Evidence approved.' : 'Evidence rejected.' });
      await refresh();
    } catch (e: any) {
      setMessage({ kind: 'error', text: e?.message || 'Review was not saved.' });
    } finally {
      setBusy(null);
    }
  };

  const transition = async (docId: string, action: string) => {
    if (!onTransitionDocument) return;
    setBusy(docId);
    try {
      await onTransitionDocument(docId, action);
      await refresh();
    } finally {
      setBusy(null);
    }
  };

  const saveProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    try {
      setBusy('product');
      setMessage(null);
      await api.updateProductKnowledge(detail.product.id, {
        tagline: form.tagline,
        category: form.category,
        description: form.description,
        industries: splitLines(form.industries),
        supported_problems: splitLines(form.supported_problems),
      });
      setMessage({ kind: 'ok', text: 'Product information saved.' });
      await refresh();
    } catch (e: any) {
      setMessage({ kind: 'error', text: e?.message || 'Product information was not saved.' });
    } finally {
      setBusy(null);
    }
  };

  const shareDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !shareDocId.trim() || !shareNotes.trim()) return;
    try {
      setBusy('share');
      setMessage(null);
      await api.addSharedDocument(detail.product.id, shareDocId.trim(), shareNotes.trim());
      setMessage({ kind: 'ok', text: 'Shared document approved for this product.' });
      setShareDocId('');
      setShareNotes('');
      await refresh();
    } catch (e: any) {
      setMessage({ kind: 'error', text: e?.message || 'Shared document was not approved.' });
    } finally {
      setBusy(null);
    }
  };

  const inputClass =
    'w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-lg px-3 py-2 text-xs text-[#191D1B] focus:outline-none focus:border-[#126D65]';

  return (
    <section aria-label="Product Knowledge Review" className="p-5 rounded-xl bg-white border border-[#DDE2DE] shadow-xs space-y-4">
      <div className="flex items-center gap-2 border-b border-[#DDE2DE] pb-3">
        <ClipboardCheck className="w-4 h-4 text-[#126D65]" />
        <h3 className="text-sm font-bold text-[#191D1B]">Product Knowledge Review</h3>
        <span className="text-[11px] text-[#68716D]">
          Product chat only uses capability evidence an administrator has approved. Nothing is approved automatically.
        </span>
      </div>

      {message && (
        <div
          role={message.kind === 'error' ? 'alert' : 'status'}
          className={`p-2.5 rounded-lg text-xs border ${message.kind === 'error' ? 'bg-rose-50 border-rose-200 text-rose-800' : 'bg-emerald-50 border-emerald-200 text-emerald-800'}`}
        >
          {message.text}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-[11px] text-[#68716D] border-b border-[#DDE2DE]">
              <th className="py-2 pr-3">Product</th>
              <th className="py-2 pr-3">Documents (published / total)</th>
              <th className="py-2 pr-3">Capabilities</th>
              <th className="py-2 pr-3">Reviewed</th>
              <th className="py-2 pr-3">Approved evidence</th>
              <th className="py-2 pr-3">Missing evidence</th>
              <th className="py-2 pr-3">Documented sections</th>
              <th className="py-2 pr-3">Documented modules</th>
              <th className="py-2 pr-3">Chat readiness</th>
            </tr>
          </thead>
          <tbody>
            {readiness.map((p) => (
              <tr
                key={p.product_id}
                className={`border-b border-[#EEF1EE] cursor-pointer hover:bg-[#F7FAF8] ${selectedId === p.product_id ? 'bg-[#EDF5F0]' : ''}`}
                onClick={() => selectProduct(p.product_id)}
              >
                <td className="py-2 pr-3 font-semibold text-[#191D1B]">{productName(p)}</td>
                <td className="py-2 pr-3">{p.documents_published} / {p.documents_total}</td>
                <td className="py-2 pr-3">{p.capabilities_total}</td>
                <td className="py-2 pr-3">{p.capabilities_reviewed}</td>
                <td className="py-2 pr-3">{p.capabilities_eligible}</td>
                <td className="py-2 pr-3">{p.capabilities_missing_evidence}</td>
                <td className="py-2 pr-3">{p.documented_section_count ?? 0}</td>
                <td className="py-2 pr-3">{p.documented_modules ?? 0}</td>
                <td className="py-2 pr-3">
                  <span className={`px-1.5 py-0.5 rounded border text-[10px] font-semibold ${READINESS_BADGE[p.chat_readiness] || ''}`}>
                    {p.chat_readiness_label}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div>
        <label htmlFor="pkr-product" className="block text-[11px] font-semibold text-[#191D1B] mb-1">Select product to review</label>
        <select id="pkr-product" value={selectedId} onChange={(e) => selectProduct(e.target.value)} className={inputClass}>
          <option value="">Choose a product…</option>
          {readiness.map((p) => (
            <option key={p.product_id} value={p.product_id}>{productName(p)}</option>
          ))}
        </select>
      </div>

      {detail && (
        <div className="space-y-5">
          <div className="space-y-1 text-[11px]" data-testid="pkr-coverage">
            <h4 className="text-xs font-bold text-[#191D1B]">Documented product information</h4>
            <p className="text-[#414A47]">
              {detail.readiness.documented_section_count ?? 0} documented sections, {detail.readiness.documented_modules ?? 0} documented modules.
              {' '}These explain the product in chat; they are not capability approvals.
            </p>
            {(detail.readiness.missing_information || []).length > 0 && (
              <p className="text-[#68716D]">Not described in published documents: {(detail.readiness.missing_information || []).join(', ')}.</p>
            )}
            {(detail.readiness.excluded_sections || []).length > 0 && (
              <div className="p-2 rounded-lg bg-rose-50 border border-rose-200 text-rose-800">
                <p className="font-semibold">Sections withheld from chat (credentials or setup):</p>
                <ul className="list-disc pl-4">
                  {(detail.readiness.excluded_sections || []).map((x, i) => (
                    <li key={`${x.document}-${x.section}-${i}`}>{x.document} — {x.section} ({x.reason})</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          <div className="space-y-2">
            <h4 className="text-xs font-bold text-[#191D1B] flex items-center gap-1.5"><FileText className="w-3.5 h-3.5" /> Associated documents</h4>
            {detail.documents.length === 0 ? (
              <p className="text-[11px] text-[#68716D]">No documents are associated with {detail.product.name}.</p>
            ) : (
              detail.documents.map((d) => (
                <div key={d.id} className="flex items-center gap-2 flex-wrap text-[11px] p-2 rounded-lg bg-[#F7F7F4] border border-[#DDE2DE]">
                  <span className="font-semibold text-[#191D1B]">{d.title}</span>
                  <span className="uppercase text-[10px] text-[#68716D]">{d.status.replace('_', ' ')} · v{d.version} · {d.chunks_count} chunks · {d.association === 'shared' ? 'shared (approved)' : 'product document'}</span>
                  {onTransitionDocument && d.status === 'pending_approval' && (
                    <button type="button" disabled={busy === d.id} onClick={() => transition(d.id, 'approve')} className="ml-auto px-2 py-0.5 rounded bg-sky-700 text-white font-semibold">Approve document</button>
                  )}
                  {onTransitionDocument && d.status === 'approved' && (
                    <button type="button" disabled={busy === d.id} onClick={() => transition(d.id, 'publish')} className="ml-auto px-2 py-0.5 rounded bg-[#126D65] text-white font-semibold">Publish</button>
                  )}
                </div>
              ))
            )}
            <form onSubmit={shareDocument} className="flex flex-wrap gap-2 items-end">
              <div className="flex-1 min-w-[180px]">
                <label htmlFor="pkr-share-doc" className="block text-[10px] text-[#68716D]">Approve a shared document (document ID)</label>
                <input id="pkr-share-doc" value={shareDocId} onChange={(e) => setShareDocId(e.target.value)} className={inputClass} />
              </div>
              <div className="flex-[2] min-w-[220px]">
                <label htmlFor="pkr-share-notes" className="block text-[10px] text-[#68716D]">Why it applies to {detail.product.name}</label>
                <input id="pkr-share-notes" value={shareNotes} onChange={(e) => setShareNotes(e.target.value)} className={inputClass} />
              </div>
              <button type="submit" disabled={busy === 'share' || !shareDocId.trim() || !shareNotes.trim()} className="px-3 py-2 rounded-lg border border-[#DDE2DE] text-[11px] font-semibold inline-flex items-center gap-1 disabled:opacity-50">
                <Link2 className="w-3 h-3" /> Approve applicability
              </button>
            </form>
          </div>

          <div className="space-y-3">
            <h4 className="text-xs font-bold text-[#191D1B]">Capabilities ({detail.capabilities.length})</h4>
            {detail.capabilities.map((cap) => (
              <div key={cap.id} className="p-3 rounded-lg border border-[#DDE2DE] space-y-2" data-testid="capability-record">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-[#191D1B]">{cap.name}</span>
                  {cap.eligible ? (
                    <span className="text-[10px] text-emerald-700 inline-flex items-center gap-1"><CheckCircle2 className="w-3 h-3" /> Used in product chat</span>
                  ) : (
                    <span className="text-[10px] text-amber-800">Not used in product chat</span>
                  )}
                </div>
                {cap.evidence.length === 0 && (
                  <p className="text-[11px] text-rose-700 flex items-start gap-1">
                    <AlertTriangle className="w-3 h-3 mt-0.5 shrink-0" />
                    <span>Missing evidence: {cap.missing_information}{cap.related_source ? ` (related source: ${cap.related_source})` : ''}</span>
                  </p>
                )}
                {cap.evidence.map((ev) => (
                  <div key={ev.id} className="p-2.5 rounded bg-[#F7F7F4] border border-[#E5EAE6] space-y-1.5">
                    <div className="flex items-center gap-2 flex-wrap text-[10px] text-[#68716D]">
                      <span className={`px-1.5 py-0.5 rounded border font-semibold uppercase ${EVIDENCE_BADGE[ev.status] || ''}`}>{ev.status}</span>
                      <span>{ev.document_title} ({ev.document_status.replace('_', ' ')})</span>
                      {ev.section && <span>· {ev.section}</span>}
                      <span>· prepared by {ev.prepared_by}</span>
                      {ev.reviewed_by && <span>· reviewed by {ev.reviewed_by}</span>}
                    </div>
                    <blockquote className="text-[11px] text-[#191D1B] whitespace-pre-wrap border-l-2 border-[#126D65]/40 pl-2">{ev.excerpt}</blockquote>
                    {ev.limitations && <p className="text-[11px] text-[#4E5954]"><strong>Limitations:</strong> {ev.limitations}</p>}
                    {ev.review_notes && <p className="text-[11px] text-[#4E5954]"><strong>Notes:</strong> {ev.review_notes}</p>}
                    {!ev.valid && <p className="text-[11px] text-rose-700"><strong>Cannot be used:</strong> {ev.problem}</p>}
                    {ev.status !== 'approved' && (
                      <div className="flex flex-wrap gap-2 items-center">
                        <input
                          aria-label={`Review notes for ${cap.name}`}
                          placeholder="Review notes (required to reject)"
                          value={notes[ev.id] || ''}
                          onChange={(e) => setNotes({ ...notes, [ev.id]: e.target.value })}
                          className={`${inputClass} flex-1 min-w-[200px]`}
                        />
                        <button type="button" disabled={busy === ev.id || !ev.valid} onClick={() => review(ev.id, 'approve')} className="px-2.5 py-1 rounded-md bg-[#126D65] text-white text-[11px] font-semibold inline-flex items-center gap-1 disabled:opacity-50">
                          <CheckCircle2 className="w-3 h-3" /> Approve evidence
                        </button>
                        {ev.status !== 'rejected' && (
                          <button type="button" disabled={busy === ev.id} onClick={() => review(ev.id, 'reject')} className="px-2.5 py-1 rounded-md border border-[#DDE2DE] bg-white text-[11px] font-semibold inline-flex items-center gap-1">
                            <XCircle className="w-3 h-3" /> Reject
                          </button>
                        )}
                      </div>
                    )}
                    {ev.status === 'approved' && (
                      <div className="flex flex-wrap gap-2 items-center">
                        <input
                          aria-label={`Withdrawal notes for ${cap.name}`}
                          placeholder="Notes to withdraw approval"
                          value={notes[ev.id] || ''}
                          onChange={(e) => setNotes({ ...notes, [ev.id]: e.target.value })}
                          className={`${inputClass} flex-1 min-w-[200px]`}
                        />
                        <button type="button" disabled={busy === ev.id} onClick={() => review(ev.id, 'reject')} className="px-2.5 py-1 rounded-md border border-[#DDE2DE] bg-white text-[11px] font-semibold">
                          Withdraw approval
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ))}
          </div>

          <form onSubmit={saveProduct} className="space-y-2 border-t border-[#DDE2DE] pt-3">
            <h4 className="text-xs font-bold text-[#191D1B]">Product information</h4>
            <label className="block text-[10px] text-[#68716D]">Tagline
              <input value={form.tagline} onChange={(e) => setForm({ ...form, tagline: e.target.value })} className={inputClass} />
            </label>
            <label className="block text-[10px] text-[#68716D]">Category
              <input value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className={inputClass} />
            </label>
            <label className="block text-[10px] text-[#68716D]">Description
              <textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className={inputClass} />
            </label>
            <label className="block text-[10px] text-[#68716D]">Industries (one per line)
              <textarea rows={3} value={form.industries} onChange={(e) => setForm({ ...form, industries: e.target.value })} className={inputClass} />
            </label>
            <label className="block text-[10px] text-[#68716D]">Business problems addressed (one per line)
              <textarea rows={3} value={form.supported_problems} onChange={(e) => setForm({ ...form, supported_problems: e.target.value })} className={inputClass} />
            </label>
            <button type="submit" disabled={busy === 'product'} className="px-3 py-2 rounded-lg bg-[#126D65] text-white text-[11px] font-semibold inline-flex items-center gap-1 disabled:opacity-50">
              <Save className="w-3 h-3" /> Save product information
            </button>
          </form>
        </div>
      )}
    </section>
  );
};
