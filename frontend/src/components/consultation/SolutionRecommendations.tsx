import React, { useEffect, useState } from 'react';
import { X, MessageSquare, Layers } from 'lucide-react';
import type { Product, SolutionRecommendation, SolutionSuitability } from '../../types';

interface Props {
  recommendations: SolutionRecommendation[];
  catalogProducts: Product[];
  /** Opens the product's own chat; the current general consultation is left unchanged. */
  onExploreProductChat: (productId: string) => void;
}

const BADGE: Record<SolutionSuitability, string> = {
  confirmed_fit: 'bg-[#E8F2F0] text-[#104E49] border-[#BFE0CF]',
  partial_fit: 'bg-[#FDF6E2] text-[#9A6213] border-[#F2DEB0]',
  candidate: 'bg-[#F0F7F9] text-[#0E6478] border-[#C5E3EB]',
  no_supported_fit: 'bg-[#F4F5F4] text-[#4A5550] border-[#DDE2DE]',
};

const buttonClass =
  'min-h-[36px] inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-semibold cursor-pointer';

/** Evidence-based product cards shown under a general-consultation answer. */
export const SolutionRecommendations: React.FC<Props> = ({ recommendations, catalogProducts, onExploreProductChat }) => {
  const [viewing, setViewing] = useState<SolutionRecommendation | null>(null);
  const product = viewing ? catalogProducts.find((p) => p.id === viewing.product_id) : undefined;
  const modules = product?.capabilities ?? [];

  useEffect(() => {
    if (!viewing) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setViewing(null); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [viewing]);

  if (!recommendations.length) return null;

  return (
    <section aria-label="Recommended CALDIM products" className="mt-3 grid gap-3 sm:grid-cols-2">
      {recommendations.map((r) => (
        <article key={r.product_id} aria-label={r.product_name}
          className="min-w-0 rounded-xl border border-[#DDE5E0] bg-white p-3 flex flex-col gap-2">
          <header className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <h4 className="text-sm font-bold text-[#12312B] break-words">{r.product_name}</h4>
              {r.category && <p className="text-[11px] uppercase tracking-wide text-[#5E6B65]">{r.category.replace(/_/g, ' ')}</p>}
            </div>
            <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${BADGE[r.suitability]}`}>
              {r.suitability_label}
            </span>
          </header>
          {r.overview && <p className="text-xs text-[#3D4A44] leading-relaxed">{r.overview}</p>}
          {r.requirements.length > 0 && (
            <div className="text-xs">
              <p className="font-semibold text-[#12312B]">Requirements addressed</p>
              <ul className="list-disc pl-4 text-[#3D4A44]">
                {r.requirements.map((q) => <li key={q.id}>{q.label} <span className="text-[#5E6B65]">({q.level_label})</span></li>)}
              </ul>
            </div>
          )}
          {r.features.length > 0 && (
            <div className="text-xs">
              <p className="font-semibold text-[#12312B]">Supported features</p>
              <ul className="list-disc pl-4 text-[#3D4A44]">{r.features.map((f) => <li key={f.title}>{f.title}</li>)}</ul>
            </div>
          )}
          {r.missing.length > 0 && (
            <div className="text-xs">
              <p className="font-semibold text-[#9A6213]">Missing or to confirm</p>
              <ul className="list-disc pl-4 text-[#3D4A44]">{r.missing.map((m) => <li key={m}>{m}</li>)}</ul>
            </div>
          )}
          <div className="mt-auto flex flex-wrap gap-2 pt-1">
            <button type="button" onClick={() => setViewing(r)}
              className={`${buttonClass} border-[#DDE5E0] bg-white text-[#12312B]`}>
              <Layers className="w-3.5 h-3.5" aria-hidden="true" /> View Architecture &amp; Modules
            </button>
            <button type="button" onClick={() => onExploreProductChat(r.product_id)}
              className={`${buttonClass} border-[#0F5C4E]/40 bg-[#EDF5F1] text-[#0B5546]`}>
              <MessageSquare className="w-3.5 h-3.5" aria-hidden="true" /> Explore Product Chat
            </button>
          </div>
        </article>
      ))}

      {viewing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => setViewing(null)}>
          <div role="dialog" aria-modal="true" aria-label={`${viewing.product_name} modules`}
            className="w-full max-w-lg max-h-[85vh] overflow-y-auto rounded-xl bg-white p-4 shadow-xl"
            onClick={(event) => event.stopPropagation()}>
            <div className="flex items-start justify-between gap-3">
              <h3 className="text-base font-bold text-[#12312B]">{viewing.product_name} — modules</h3>
              <button type="button" aria-label="Close" onClick={() => setViewing(null)} className="p-1 cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
            {product?.description && <p className="mt-2 text-xs text-[#3D4A44] leading-relaxed">{product.description}</p>}
            {modules.length > 0 && (
              <p className="mt-3 text-xs text-[#5E6B65]">
                Modules listed in the product catalog. The card shows what is backed by approved evidence.
              </p>
            )}
            {modules.length > 0 ? (
              <ul className="mt-3 space-y-2">
                {modules.map((c) => (
                  <li key={c.id} className="rounded-lg border border-[#DDE5E0] p-2 text-xs">
                    <p className="font-semibold text-[#12312B]">{c.name}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-xs text-[#5E6B65]">No modules are catalogued for this product yet.</p>
            )}
            <p className="mt-3 text-xs text-[#3D4A44]">For the documented architecture and workflows, continue in the product chat.</p>
            <button type="button" onClick={() => { const id = viewing.product_id; setViewing(null); onExploreProductChat(id); }}
              className={`${buttonClass} mt-2 border-[#0F5C4E]/40 bg-[#EDF5F1] text-[#0B5546]`}>
              Explore Product Chat
            </button>
          </div>
        </div>
      )}
    </section>
  );
};
