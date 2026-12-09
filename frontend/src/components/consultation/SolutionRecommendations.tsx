import React, { useEffect, useState } from 'react';
import { X, MessageSquare, Layers, ChevronDown, ChevronUp, Check } from 'lucide-react';
import type { Product, SolutionRecommendation } from '../../types';

interface Props {
  recommendations: SolutionRecommendation[];
  catalogProducts: Product[];
  /** Opens the product's own chat; the current general consultation is left unchanged. */
  onExploreProductChat: (productId: string) => void;
  onDiscussCustomRequirements?: (rec: SolutionRecommendation) => void;
}

const buttonClass =
  'min-h-[38px] inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border text-xs sm:text-sm font-semibold transition-colors cursor-pointer';

/**
 * Layered, readable SaaS-style product recommendation cards shown under a
 * general-consultation answer after general guidance has been provided.
 */
export const SolutionRecommendations: React.FC<Props> = ({ recommendations, catalogProducts, onExploreProductChat, onDiscussCustomRequirements }) => {
  const [viewing, setViewing] = useState<SolutionRecommendation | null>(null);
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});
  const product = viewing ? catalogProducts.find((p) => p.id === viewing.product_id) : undefined;
  const modules = product?.capabilities ?? [];

  useEffect(() => {
    if (!viewing) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setViewing(null); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [viewing]);

  if (!recommendations.length) return null;

  const toggleDetails = (id: string) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  // Prefer a full-width stacked layout when cards carry detailed modules/descriptions.
  const hasDetailedContent = recommendations.some(
    (r) => (r.features && r.features.length > 0) || Boolean(r.designed_for)
  );
  const gridClass =
    recommendations.length > 1 && !hasDetailedContent ? 'sm:grid-cols-2' : 'grid-cols-1';

  // Compact requirement allocation summary when 2+ products address different requirements.
  const allocationRows = (() => {
    if (recommendations.length < 2) return [];
    const byReq = new Map<string, { label: string; products: string[]; allConfirmed: boolean }>();
    for (const rec of recommendations) {
      for (const req of rec.requirements || []) {
        const entry = byReq.get(req.id) || { label: req.label, products: [], allConfirmed: true };
        if (!entry.products.includes(rec.product_name)) entry.products.push(rec.product_name);
        if (req.level !== 'approved') entry.allConfirmed = false;
        byReq.set(req.id, entry);
      }
    }
    return Array.from(byReq.values());
  })();

  return (
    <div className="mt-4 space-y-4">
      {allocationRows.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-[#DDE5E0] bg-[#FAFBF9]">
          <table className="w-full text-left text-sm border-collapse">
            <thead className="bg-[#EDF5F1] text-[#12312B] border-b border-[#DDE5E0]">
              <tr>
                <th className="py-2.5 px-3.5 font-semibold">Customer requirement</th>
                <th className="py-2.5 px-3.5 font-semibold">Relevant solution</th>
                <th className="py-2.5 px-3.5 font-semibold">Remaining confirmation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE5E0]">
              {allocationRows.map((row) => (
                <tr key={row.label} className="bg-white">
                  <td className="py-2.5 px-3.5 font-medium text-[#191D1B]">{row.label}</td>
                  <td className="py-2.5 px-3.5 text-[#126D65] font-medium">{row.products.join(', ')}</td>
                  <td className="py-2.5 px-3.5 text-[#4A5550]">
                    {row.allConfirmed ? 'Confirmed in product documentation' : 'Confirm exact workflow details with our team'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <section aria-label="Suggested CALDIM products" className={`grid gap-4 ${gridClass}`}>
        {recommendations.map((r) => {
          const catalogMatch = catalogProducts.find((p) => p.id === r.product_id);
          const why = r.why ?? (r.requirements.length
            ? `Relevant to your needs for ${r.requirements.map((q) => q.label.toLowerCase()).join(', ')}.` : '');
          const limitation = r.limitation ?? (r.suitability === 'confirmed_fit'
            ? '' : 'Our team can confirm whether it supports your exact requirements.');
          const primaryFeatures = (r.features || []).slice(0, 5);
          const extraFeatures = r.additional_features || [];
          const isExpanded = Boolean(expandedIds[r.product_id]);
          const extraDescription = !r.designed_for && catalogMatch?.description &&
            catalogMatch.description.trim().toLowerCase() !== (r.overview || '').trim().toLowerCase()
            ? catalogMatch.description
            : '';

          return (
            <article key={r.product_id} aria-label={r.product_name}
              className="min-w-0 rounded-xl border border-[#DDE5E0] bg-white p-5 flex flex-col gap-3 text-[15px] leading-6 shadow-xs">
              <header className="min-w-0 flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <h4 className="text-lg font-bold text-[#12312B] break-words">{r.product_name}</h4>
                  {r.category && (
                    <span className="inline-block mt-1 text-xs font-medium text-[#126D65] bg-[#E8F2F0] px-2.5 py-0.5 rounded-full">
                      {r.category.replace(/_/g, ' ')}
                    </span>
                  )}
                </div>
              </header>

              {r.overview && <p className="text-[#191D1B] font-medium">{r.overview}</p>}
              {r.designed_for && <p className="text-[#3D4A44] text-sm leading-6">{r.designed_for}</p>}

              {primaryFeatures.length > 0 && (
                <div className="pt-1">
                  <p className="text-xs font-semibold uppercase tracking-wide text-[#4A5550] mb-1.5">
                    Relevant capabilities
                  </p>
                  <ul className="space-y-1.5 text-sm text-[#191D1B]">
                    {primaryFeatures.map((feat) => (
                      <li key={feat.title} className="flex items-start gap-2">
                        <Check className="w-4 h-4 text-[#126D65] shrink-0 mt-1" aria-hidden="true" />
                        <span>{feat.title}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {why && (
                <p className="text-[#191D1B] text-sm leading-6">
                  <span className="font-semibold text-[#12312B]">How it relates: </span>
                  {why}
                </p>
              )}

              {r.is_custom_development && (r.automation_opportunities?.length || r.potential_integrations?.length || r.expected_benefits?.length) ? (
                <div className="space-y-2 text-sm text-[#3D4A44]">
                  {r.automation_opportunities && r.automation_opportunities.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-[#4A5550] mb-1">Automation Opportunities</p>
                      <ul className="list-disc list-inside space-y-0.5">
                        {r.automation_opportunities.map((item) => <li key={item}>{item}</li>)}
                      </ul>
                    </div>
                  )}
                  {r.potential_integrations && r.potential_integrations.length > 0 && (
                    <p><span className="font-semibold text-[#12312B]">Potential Integrations: </span>{r.potential_integrations.join(', ')}</p>
                  )}
                  {r.expected_benefits && r.expected_benefits.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-[#4A5550] mb-1">Expected Benefits</p>
                      <ul className="list-disc list-inside space-y-0.5">
                        {r.expected_benefits.map((b) => <li key={b}>{b}</li>)}
                      </ul>
                    </div>
                  )}
                </div>
              ) : null}

              {limitation && (
                <p className="rounded-lg bg-[#FDF8EC] border border-[#F2E2B6] px-3 py-2 text-sm text-[#7A5210] leading-6">
                  <span className="font-semibold">{r.is_custom_development ? 'Engineering review: ' : 'Needs confirmation: '}</span>
                  {limitation}
                </p>
              )}

              {isExpanded && (extraFeatures.length > 0 || extraDescription) && (
                <div className="rounded-lg border border-[#DDE5E0] bg-[#FAFBF9] p-3 text-sm text-[#3D4A44] space-y-2">
                  {extraDescription && <p className="leading-6">{extraDescription}</p>}
                  {extraFeatures.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wide text-[#4A5550] mb-1">
                        Additional documented modules
                      </p>
                      <ul className="list-disc list-inside space-y-1">
                        {extraFeatures.map((ef) => (
                          <li key={ef.title}>{ef.title}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              <div className="mt-auto flex flex-wrap items-center gap-2 pt-2 border-t border-[#EEF2EF]">
                {r.is_custom_development || r.suitability === 'custom_development' ? (
                  <button type="button" onClick={() => onDiscussCustomRequirements?.(r)}
                    className={`${buttonClass} border-[#0F5C4E]/40 bg-[#EDF5F1] hover:bg-[#DFEDE6] text-[#0B5546]`}>
                    <MessageSquare className="w-4 h-4" aria-hidden="true" /> {r.action_label || 'Discuss Your Requirements'}
                  </button>
                ) : (
                  <>
                    <button type="button" onClick={() => setViewing(r)}
                      className={`${buttonClass} border-[#DDE5E0] bg-white hover:bg-[#F7F9F8] text-[#12312B]`}>
                      <Layers className="w-4 h-4" aria-hidden="true" /> View Architecture &amp; Modules
                    </button>
                    <button type="button" onClick={() => onExploreProductChat(r.product_id)}
                      className={`${buttonClass} border-[#0F5C4E]/40 bg-[#EDF5F1] hover:bg-[#DFEDE6] text-[#0B5546]`}>
                      <MessageSquare className="w-4 h-4" aria-hidden="true" /> Explore Product Chat
                    </button>
                  </>
                )}
                {(extraFeatures.length > 0 || extraDescription) && (
                  <button type="button" onClick={() => toggleDetails(r.product_id)}
                    className="ml-auto inline-flex items-center gap-1 text-xs font-semibold text-[#126D65] hover:text-[#0B3D2E] px-2 py-1.5 cursor-pointer">
                    <span>{isExpanded ? 'Hide details' : 'View more details'}</span>
                    {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </button>
                )}
              </div>
            </article>
          );
        })}
      </section>

      {viewing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => setViewing(null)}>
          <div role="dialog" aria-modal="true" aria-label={`${viewing.product_name} modules`}
            className="w-full max-w-lg max-h-[85vh] overflow-y-auto rounded-xl bg-white p-5 shadow-xl"
            onClick={(event) => event.stopPropagation()}>
            <div className="flex items-start justify-between gap-3">
              <h3 className="text-lg font-bold text-[#12312B]">{viewing.product_name} — modules</h3>
              <button type="button" aria-label="Close" onClick={() => setViewing(null)} className="p-1 cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
            {product?.description && <p className="mt-2 text-sm text-[#3D4A44] leading-relaxed">{product.description}</p>}
            {modules.length > 0 && (
              <p className="mt-3 text-xs text-[#5E6B65]">
                Modules listed in the product catalog. Our team can confirm which ones suit your needs.
              </p>
            )}
            {modules.length > 0 ? (
              <ul className="mt-3 space-y-2">
                {modules.map((c) => (
                  <li key={c.id} className="rounded-lg border border-[#DDE5E0] p-2.5 text-sm">
                    <p className="font-semibold text-[#12312B]">{c.name}</p>
                    {c.description && <p className="text-xs text-[#4A5550] mt-0.5">{c.description}</p>}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-[#5E6B65]">No modules are catalogued for this product yet.</p>
            )}
            <p className="mt-4 text-xs text-[#3D4A44]">For the documented architecture and workflows, continue in the product chat.</p>
            <button type="button" onClick={() => { const id = viewing.product_id; setViewing(null); onExploreProductChat(id); }}
              className={`${buttonClass} mt-2 border-[#0F5C4E]/40 bg-[#EDF5F1] text-[#0B5546]`}>
              Explore Product Chat
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
