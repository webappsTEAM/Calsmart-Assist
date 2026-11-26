import React, { useState } from 'react';
import {
  Box,
  ArrowRight,
  CheckCircle2,
  X,
  ExternalLink,
  Calendar,
  Sparkles,
  AlertTriangle,
  Building2,
  Layers,
  MessageSquare,
} from 'lucide-react';
import { api } from '../../services/api';
import {
  matchRecommendationToCatalogProduct,
  resolveProductPhoto,
  extractSupportedKeyBenefits,
  resolveProductWebsiteUrl,
} from '../../utils/productCatalog';
import type { Product, ProductRecommendation } from '../../types';

interface RelevantProductsCardProps {
  recommendations: ProductRecommendation[];
  catalogProducts: Product[];
  conversationId: string;
  onViewAllSolutions?: () => void;
  onSelectPrompt?: (prompt: string) => void;
}

interface SelectedProductState {
  recommendation: ProductRecommendation;
  catalogProduct?: Product;
  photoUrl: string | null;
}

const FIT_BADGE_MAP: Record<
  string,
  { label: string; badgeClass: string }
> = {
  direct_fit: {
    label: 'Direct Fit',
    badgeClass: 'bg-[#E8F2F0] text-[#104E49] border-[#BFE0CF]',
  },
  fit_with_customization: {
    label: 'Configurable Fit',
    badgeClass: 'bg-[#F0F7F9] text-[#0E6478] border-[#C5E3EB]',
  },
  partial_fit: {
    label: 'Partial Fit',
    badgeClass: 'bg-[#FDF6E2] text-[#9A6213] border-[#F2DEB0]',
  },
  future_planned: {
    label: 'Roadmap',
    badgeClass: 'bg-[#F4F5F4] text-[#4A5550] border-[#DDE2DE]',
  },
};

export const RelevantProductsCard: React.FC<RelevantProductsCardProps> = ({
  recommendations,
  catalogProducts,
  conversationId,
  onViewAllSolutions,
  onSelectPrompt,
}) => {
  const [selectedItem, setSelectedItem] = useState<SelectedProductState | null>(null);
  const [failedImages, setFailedImages] = useState<Record<string, boolean>>({});
  const [demoLoading, setDemoLoading] = useState(false);
  const [demoSuccess, setDemoSuccess] = useState<Record<string, boolean>>({});

  const validRecommendations = (recommendations || []).filter((r) => {
    const nameNorm = (r.product_name || '').toLowerCase();
    return !nameNorm.includes('texora') && !nameNorm.includes('caltrack');
  });

  if (validRecommendations.length === 0) return null;

  const keyBenefits = extractSupportedKeyBenefits(validRecommendations, catalogProducts);

  const handleRequestDemo = async (productName: string) => {
    try {
      setDemoLoading(true);
      await api.requestDemo(conversationId, productName, 'During PSG Alumni Expo 2026');
      setDemoSuccess((prev) => ({ ...prev, [productName]: true }));
    } catch (err) {
      console.error('Demo request failed:', err);
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <section
      className="mt-4 rounded-xl border border-[#DDE2DE] bg-[#F9FAF8] p-3.5 sm:p-4 space-y-3"
      aria-label="Relevant CALDIM Products"
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] border border-[#C6DED8] text-[#126D65] flex items-center justify-center shrink-0">
            <Box className="w-4 h-4" />
          </div>
          <h4 className="text-sm font-bold text-[#191D1B] tracking-tight">Relevant Products</h4>
        </div>

        {onViewAllSolutions && (
          <button
            type="button"
            onClick={onViewAllSolutions}
            className="text-xs font-semibold text-[#126D65] hover:text-[#0B3D2E] flex items-center gap-1 px-2 py-1 rounded-lg hover:bg-[#E8F2F0] transition-colors cursor-pointer"
          >
            <span>View All Solutions</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        )}
      </div>

      {/* Horizontal Cards Grid — up to 3 per row on landscape tablets/desktop */}
      <div
        className={`grid gap-3 ${
          validRecommendations.length === 1
            ? 'grid-cols-1 max-w-md'
            : validRecommendations.length === 2
            ? 'grid-cols-1 sm:grid-cols-2'
            : 'grid-cols-1 sm:grid-cols-2 lg:grid-cols-3'
        }`}
      >
        {validRecommendations.map((rec, idx) => {
          const catalogProduct = matchRecommendationToCatalogProduct(rec, catalogProducts);
          const displayName = catalogProduct?.name || rec.product_name;
          const displayCategory = catalogProduct?.category || rec.fit_label || 'Industrial Platform';
          const shortDesc = catalogProduct?.tagline || catalogProduct?.description || rec.rationale;
          const cardKey = `${displayName}-${idx}`;
          const photoUrl = !failedImages[cardKey] ? resolveProductPhoto(catalogProduct, displayName) : null;
          const fitMeta = FIT_BADGE_MAP[rec.fit_classification] || FIT_BADGE_MAP.direct_fit;

          const capabilitiesPreview = (
            catalogProduct?.capabilities?.map((c) => c.name) ||
            rec.evidence_points ||
            []
          ).slice(0, 2);

          return (
            <div
              key={cardKey}
              onClick={() =>
                setSelectedItem({
                  recommendation: rec,
                  catalogProduct,
                  photoUrl,
                })
              }
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  setSelectedItem({ recommendation: rec, catalogProduct, photoUrl });
                }
              }}
              className="group bg-white border border-[#DDE2DE] hover:border-[#126D65] rounded-xl overflow-hidden flex flex-col h-full transition-all duration-150 shadow-2xs hover:shadow-sm cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#126D65]"
            >
              {/* Product Image Thumbnail */}
              <div className="relative aspect-[16/9] w-full bg-[#EEF3F0] overflow-hidden border-b border-[#EAEFED] shrink-0">
                {photoUrl ? (
                  <img
                    src={photoUrl}
                    alt={displayName}
                    loading="lazy"
                    onError={() => setFailedImages((prev) => ({ ...prev, [cardKey]: true }))}
                    className="w-full h-full object-cover transition-transform duration-200 group-hover:scale-[1.03]"
                  />
                ) : (
                  <div className="w-full h-full flex flex-col items-center justify-center gap-1.5 text-[#126D65] bg-gradient-to-br from-[#F1F8F5] to-[#E2EEE9]">
                    <Layers className="w-7 h-7 opacity-80" />
                    <span className="text-[11px] font-semibold text-[#104E49] px-3 text-center truncate max-w-full">
                      {displayCategory}
                    </span>
                  </div>
                )}

                <span
                  className={`absolute top-2 left-2 px-2 py-0.5 rounded-md text-[10px] font-semibold border shadow-2xs ${fitMeta.badgeClass}`}
                >
                  {fitMeta.label}
                </span>
              </div>

              {/* Card Details */}
              <div className="p-3.5 flex flex-col flex-1 justify-between gap-3">
                <div className="space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-[#126D65] truncate">
                    {displayCategory}
                  </div>
                  <h5 className="text-sm font-bold text-[#191D1B] leading-snug group-hover:text-[#104E49] transition-colors">
                    {displayName}
                  </h5>
                  {shortDesc && (
                    <p className="text-xs text-[#5A645F] leading-relaxed line-clamp-2">
                      {shortDesc}
                    </p>
                  )}

                  {capabilitiesPreview.length > 0 && (
                    <div className="flex flex-wrap gap-1 pt-1">
                      {capabilitiesPreview.map((cap, ci) => (
                        <span
                          key={ci}
                          className="px-2 py-0.5 rounded-md bg-[#F4F6F4] border border-[#E2E7E4] text-[10px] font-medium text-[#3E4844] truncate max-w-full"
                        >
                          {cap}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-2 border-t border-[#EAEFED] flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[#126D65] group-hover:text-[#0B3D2E]">
                    View Details
                  </span>
                  <span className="w-7 h-7 rounded-full bg-[#E8F2F0] group-hover:bg-[#126D65] text-[#126D65] group-hover:text-white flex items-center justify-center transition-colors">
                    <ArrowRight className="w-3.5 h-3.5" />
                  </span>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Supported Key Benefits Strip */}
      {keyBenefits.length > 0 && (
        <div className="rounded-lg bg-[#EFF6F3] border border-[#D4E6DD] px-3.5 py-2.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-[#104E49] shrink-0">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65]" />
            <span>Key Benefits:</span>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[#2E3A35]">
            {keyBenefits.map((benefit, bIdx) => (
              <span key={bIdx} className="inline-flex items-center gap-1.5">
                {bIdx > 0 && <span className="text-[#B6CBC0]" aria-hidden="true">|</span>}
                <span>{benefit}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Product Details Modal */}
      {selectedItem && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#081A14]/65 backdrop-blur-xs p-3 sm:p-5"
          role="dialog"
          aria-modal="true"
          aria-label={`Product details for ${selectedItem.catalogProduct?.name || selectedItem.recommendation.product_name}`}
          onClick={() => setSelectedItem(null)}
        >
          <div
            className="bg-white border border-[#DDE2DE] rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Modal Top Banner */}
            <div className="relative h-44 sm:h-52 bg-[#083128] shrink-0 overflow-hidden">
              {selectedItem.photoUrl ? (
                <img
                  src={selectedItem.photoUrl}
                  alt={selectedItem.catalogProduct?.name || selectedItem.recommendation.product_name}
                  className="w-full h-full object-cover opacity-85"
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-[#A7E3C9]/40">
                  <Layers className="w-16 h-16" />
                </div>
              )}
              <div className="absolute inset-0 bg-gradient-to-t from-[#081A14]/90 via-[#081A14]/45 to-transparent" />

              <button
                type="button"
                onClick={() => setSelectedItem(null)}
                className="absolute top-3.5 right-3.5 w-9 h-9 rounded-lg bg-[#081A14]/70 hover:bg-[#081A14] text-white flex items-center justify-center cursor-pointer"
                aria-label="Close product details"
              >
                <X className="w-4 h-4" />
              </button>

              <div className="absolute bottom-4 left-5 right-5 text-white">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-[#A7E3C9]">
                  {selectedItem.catalogProduct?.category || 'CALDIM Solution Platform'}
                </div>
                <h3 className="text-lg sm:text-xl font-bold mt-0.5">
                  {selectedItem.catalogProduct?.name || selectedItem.recommendation.product_name}
                </h3>
              </div>
            </div>

            {/* Modal Content */}
            <div className="flex-1 overflow-y-auto p-5 space-y-5 text-sm">
              {/* Overview & Match Rationale */}
              <div className="space-y-2">
                <p className="text-[#191D1B] leading-relaxed">
                  {selectedItem.catalogProduct?.description || selectedItem.recommendation.rationale}
                </p>
                {selectedItem.recommendation.rationale &&
                  selectedItem.catalogProduct?.description && (
                    <div className="p-3.5 rounded-xl bg-[#F1F8F5] border border-[#CFE5DA] text-xs text-[#104E49]">
                      <span className="font-bold block mb-1">Consultation Fit Rationale</span>
                      <p className="leading-relaxed text-[#2C3A34]">{selectedItem.recommendation.rationale}</p>
                    </div>
                  )}
              </div>

              {/* Verified Catalog Capabilities */}
              {selectedItem.catalogProduct?.capabilities &&
                selectedItem.catalogProduct.capabilities.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-[#126D65]" />
                      <span>Verified Platform Capabilities</span>
                    </h4>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {selectedItem.catalogProduct.capabilities.map((cap) => (
                        <div
                          key={cap.id}
                          className="p-3 rounded-xl border border-[#DDE2DE] bg-[#F9FAF8] space-y-1"
                        >
                          <div className="text-xs font-bold text-[#104E49]">{cap.name}</div>
                          <p className="text-xs text-[#5A645F] leading-relaxed">{cap.description}</p>
                          {cap.limitations && (
                            <p className="text-[11px] text-amber-700 pt-0.5">
                              Note: {cap.limitations}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

              {/* Recommendation Evidence & Known Gaps */}
              {selectedItem.recommendation.evidence_points &&
                selectedItem.recommendation.evidence_points.length > 0 && (
                  <div className="space-y-1.5">
                    <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider">
                      Matched Consultation Evidence
                    </h4>
                    <ul className="space-y-1.5">
                      {selectedItem.recommendation.evidence_points.map((pt, i) => (
                        <li key={i} className="flex items-start gap-2 text-xs text-[#3E4844]">
                          <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65] shrink-0 mt-0.5" />
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

              {selectedItem.recommendation.gaps && selectedItem.recommendation.gaps.length > 0 && (
                <div className="p-3 rounded-xl bg-amber-50/80 border border-amber-200 space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-amber-900">
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                    <span>Considerations &amp; Scope Boundaries</span>
                  </div>
                  <ul className="space-y-1 pl-5 list-disc text-xs text-amber-900/90">
                    {selectedItem.recommendation.gaps.map((gap, gi) => (
                      <li key={gi}>{gap}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Industries */}
              {selectedItem.catalogProduct?.industries &&
                selectedItem.catalogProduct.industries.length > 0 && (
                  <div className="space-y-1.5">
                    <h4 className="text-xs font-bold text-[#191D1B] uppercase tracking-wider flex items-center gap-1.5">
                      <Building2 className="w-3.5 h-3.5 text-[#126D65]" />
                      <span>Target Industries</span>
                    </h4>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedItem.catalogProduct.industries.map((ind, i) => (
                        <span
                          key={i}
                          className="px-2.5 py-1 rounded-lg bg-[#F0F2EF] border border-[#DDE2DE] text-xs font-medium text-[#3E4844]"
                        >
                          {ind}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
            </div>

            {/* Modal Footer Actions */}
            <div className="px-5 py-3.5 border-t border-[#DDE2DE] bg-[#F7F7F4] flex flex-wrap items-center justify-between gap-2 shrink-0">
              <div className="flex items-center gap-2">
                {(() => {
                  const targetWebsiteUrl = resolveProductWebsiteUrl(
                    selectedItem.catalogProduct,
                    selectedItem.catalogProduct?.name || selectedItem.recommendation.product_name
                  );
                  if (!targetWebsiteUrl) return null;
                  return (
                    <a
                      href={targetWebsiteUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="px-3 py-2 rounded-lg border border-[#DDE2DE] bg-white hover:bg-[#F0F2EF] text-xs font-semibold text-[#191D1B] inline-flex items-center gap-1.5"
                    >
                      <span>Product Page</span>
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  );
                })()}
                {onViewAllSolutions && (
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedItem(null);
                      onViewAllSolutions();
                    }}
                    className="px-3 py-2 rounded-lg border border-[#DDE2DE] bg-white hover:bg-[#F0F2EF] text-xs font-semibold text-[#126D65] cursor-pointer"
                  >
                    Explore All Solutions
                  </button>
                )}
              </div>

              <div className="flex items-center gap-2">
                {onSelectPrompt && (
                  <button
                    type="button"
                    onClick={() => {
                      const pName =
                        selectedItem.catalogProduct?.name || selectedItem.recommendation.product_name;
                      setSelectedItem(null);
                      onSelectPrompt(`Explain architecture and deployment roadmap for ${pName}`);
                    }}
                    className="px-3 py-2 rounded-lg border border-[#126D65]/40 bg-[#E8F2F0] hover:bg-[#D5E9E4] text-xs font-semibold text-[#104E49] flex items-center gap-1.5 cursor-pointer"
                  >
                    <MessageSquare className="w-3.5 h-3.5" />
                    <span>Ask in Chat</span>
                  </button>
                )}

                {(() => {
                  const pName =
                    selectedItem.catalogProduct?.name || selectedItem.recommendation.product_name;
                  const done = !!demoSuccess[pName];
                  return (
                    <button
                      type="button"
                      disabled={demoLoading || done}
                      onClick={() => handleRequestDemo(pName)}
                      className={`px-3.5 py-2 rounded-lg text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition-colors ${
                        done
                          ? 'bg-emerald-700 text-white'
                          : 'bg-[#126D65] hover:bg-[#0B3D2E] text-white'
                      }`}
                    >
                      {done ? <CheckCircle2 className="w-3.5 h-3.5" /> : <Calendar className="w-3.5 h-3.5" />}
                      <span>{done ? 'Demo Requested' : demoLoading ? 'Scheduling...' : 'Request Demo'}</span>
                    </button>
                  );
                })()}
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};

