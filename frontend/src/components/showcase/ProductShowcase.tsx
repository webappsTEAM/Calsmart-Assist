import React, { useState, useEffect } from 'react';
import type { Product } from '../../types';
import { api } from '../../services/api';
import { IndustrialFacilityDiagram } from './IndustrialFacilityDiagram';
import { 
  MessageSquare, 
  LayoutGrid, 
  Boxes, 
  Users, 
  Eye, 
  Calendar, 
  CheckCircle2, 
  Search, 
  ArrowRight,
  ExternalLink,
  ChevronRight,
  Building2,
  Cpu,
  Clock
} from 'lucide-react';

interface ProductShowcaseProps {
  onStartConsultation: () => void;
  onContinuePreviousVisit: () => void;
}

export const ProductShowcase: React.FC<ProductShowcaseProps> = ({
  onStartConsultation,
  onContinuePreviousVisit
}) => {
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedIndustry, setSelectedIndustry] = useState<string>('All');
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchQuery, setSearchQuery] = useState<string>('');

  const industries = ['All', 'Manufacturing', 'Textiles', 'Automotive', 'Logistics & 3PL', 'Engineering Consulting'];

  useEffect(() => {
    fetchProducts();
  }, [selectedIndustry]);

  const fetchProducts = async () => {
    try {
      setLoading(true);
      const data = await api.getProducts(selectedIndustry === 'All' ? undefined : selectedIndustry);
      setProducts(data);
    } catch (err) {
      console.error('Failed to load products:', err);
    } finally {
      setLoading(false);
    }
  };

  const filteredProducts = products.filter(p => {
    if (!searchQuery) return true;
    const q = searchQuery.toLowerCase();
    return p.name.toLowerCase().includes(q) || 
           p.tagline.toLowerCase().includes(q) || 
           p.description.toLowerCase().includes(q);
  });

  return (
    <div className="space-y-16 pb-20">
      {/* Hero Section — Designed to mirror the reference image */}
      <section className="pt-4 pb-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
          {/* Left Column: Heading, Subtext, Actions */}
          <div className="lg:col-span-6 space-y-6">
            {/* Sub-label with teal dash */}
            <div className="flex items-center gap-2.5 text-xs font-bold tracking-widest uppercase text-[#126D65]">
              <span className="w-6 h-[2px] bg-[#126D65]"></span>
              <span>PSG ALUMNI EXPO 2026 SPECIAL EXHIBITION</span>
            </div>

            {/* Headline matching reference image */}
            <h1 className="text-4xl sm:text-5xl lg:text-[54px] font-black text-[#191D1B] tracking-tight leading-[1.08]">
              Industrial systems.<br />
              Clearer decisions.
            </h1>

            {/* Descriptive Body Text */}
            <p className="text-base text-[#68716D] leading-relaxed max-w-xl">
              Explore CALDIM's industrial platforms — from warehouse and workforce operations to AI-driven industrial solutions. Or start a business consultation to identify your challenges, evaluate the right solutions, and build a practical, cost-effective roadmap.
            </p>

            {/* Action Buttons matching reference image */}
            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <button
                onClick={onStartConsultation}
                className="flex items-center gap-2.5 px-6 py-3 rounded-lg font-semibold text-sm bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle hover:shadow-card transition-all cursor-pointer"
              >
                <MessageSquare className="w-4 h-4" />
                <span>Start a consultation</span>
                <span className="text-sm">→</span>
              </button>

              <button
                onClick={onContinuePreviousVisit}
                className="flex items-center gap-2 px-5 py-3 rounded-lg font-semibold text-sm bg-[#E8F2F0] hover:bg-[#D5E8E4] text-[#126D65] border border-[#BBDCD6] shadow-subtle transition-all cursor-pointer"
              >
                <Clock className="w-4 h-4 text-[#126D65]" />
                <span>Continue Previous Visit</span>
              </button>

              <button
                onClick={() => {
                  const el = document.getElementById('catalogue-section');
                  el?.scrollIntoView({ behavior: 'smooth' });
                }}
                className="flex items-center gap-2 px-5 py-3 rounded-lg font-semibold text-sm bg-white hover:bg-[#F0F2EF] text-[#191D1B] border border-[#DDE2DE] shadow-subtle transition-all cursor-pointer"
              >
                <LayoutGrid className="w-4 h-4 text-[#68716D]" />
                <span>Explore CALDIM solutions</span>
              </button>
            </div>
          </div>

          {/* Right Column: Architectural Isometric Facility Illustration */}
          <div className="lg:col-span-6 flex justify-center lg:justify-end">
            <IndustrialFacilityDiagram />
          </div>
        </div>

        {/* Bottom 4 Feature Pillars (Exact match with reference image) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 pt-12 mt-12 border-t border-[#DDE2DE]">
          {/* Pillar 1 */}
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0 border border-[#D0E2DE]">
              <Boxes className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-[#191D1B]">Warehouse Digital Twin</h4>
              <p className="text-xs text-[#68716D] mt-0.5 leading-snug">Real-time inventory, bin & yard visibility</p>
            </div>
          </div>

          {/* Pillar 2 */}
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0 border border-[#D0E2DE]">
              <Users className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-[#191D1B]">Workforce Operations</h4>
              <p className="text-xs text-[#68716D] mt-0.5 leading-snug">Geofenced field workforce & HR</p>
            </div>
          </div>

          {/* Pillar 3 */}
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0 border border-[#D0E2DE]">
              <Eye className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-[#191D1B]">Vision AI</h4>
              <p className="text-xs text-[#68716D] mt-0.5 leading-snug">Operational intelligence from visual data</p>
            </div>
          </div>

          {/* Pillar 4 */}
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center shrink-0 border border-[#D0E2DE]">
              <Calendar className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-[#191D1B]">Five-day Visitor Continuity</h4>
              <p className="text-xs text-[#68716D] mt-0.5 leading-snug">Seamless, personalized expo experience</p>
            </div>
          </div>
        </div>
      </section>

      {/* Catalogue Section */}
      <section id="catalogue-section" className="space-y-6 pt-4">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#DDE2DE] pb-4">
          <div>
            <h2 className="text-2xl font-bold text-[#191D1B] tracking-tight">Verified Product Catalogue</h2>
            <p className="text-xs text-[#68716D] mt-0.5">
              Production-ready platforms for manufacturing, logistics, and industrial enterprises.
            </p>
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="w-4 h-4 text-[#68716D] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search products or modules..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-white border border-[#DDE2DE] rounded-lg pl-9 pr-3 py-1.5 text-xs text-[#191D1B] placeholder-[#939D98] focus:outline-none focus:border-[#126D65] shadow-subtle"
            />
          </div>
        </div>

        {/* Industry Filter Pills */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none">
          {industries.map((ind) => (
            <button
              key={ind}
              onClick={() => setSelectedIndustry(ind)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-all ${
                selectedIndustry === ind
                  ? 'bg-[#126D65] text-white shadow-subtle'
                  : 'bg-white text-[#68716D] hover:text-[#191D1B] border border-[#DDE2DE] hover:bg-[#F0F2EF]'
              }`}
            >
              {ind}
            </button>
          ))}
        </div>

        {/* Products Grid */}
        {loading ? (
          <div className="py-20 text-center text-xs text-[#68716D] flex items-center justify-center gap-2">
            <span className="w-4 h-4 border-2 border-[#126D65] border-t-transparent rounded-full animate-spin"></span>
            Loading verified catalogue...
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredProducts.map((prod) => (
              <div
                key={prod.id}
                onClick={() => setSelectedProduct(prod)}
                className="bg-white rounded-xl border border-[#DDE2DE] hover:border-[#126D65] p-6 flex flex-col justify-between transition-all duration-200 hover:shadow-card cursor-pointer group"
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="px-2.5 py-0.5 rounded text-[11px] font-semibold bg-[#E8F2F0] text-[#126D65]">
                      {prod.category}
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-[#F0F2EF] text-[#68716D]">
                      Production Ready
                    </span>
                  </div>

                  <div>
                    <h3 className="text-lg font-bold text-[#191D1B] group-hover:text-[#126D65] transition-colors">
                      {prod.name}
                    </h3>
                    <p className="text-xs text-[#126D65] font-medium mt-1">
                      {prod.tagline}
                    </p>
                  </div>

                  <p className="text-xs text-[#68716D] leading-relaxed line-clamp-3">
                    {prod.description}
                  </p>

                  {/* Capabilities List */}
                  <div className="pt-3 border-t border-[#EAEFED] space-y-1.5">
                    <span className="text-[11px] font-bold text-[#191D1B]">Verified Capabilities:</span>
                    {prod.capabilities?.slice(0, 3).map((cap) => (
                      <div key={cap.id} className="flex items-center gap-2 text-[11px] text-[#68716D]">
                        <CheckCircle2 className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                        <span className="truncate">{cap.name}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="pt-5 mt-4 border-t border-[#EAEFED] flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#126D65] flex items-center gap-1 group-hover:translate-x-0.5 transition-transform">
                    View Specifications <ChevronRight className="w-3.5 h-3.5" />
                  </span>

                  <div className="flex items-center gap-1">
                    {prod.industries?.slice(0, 2).map((ind, i) => (
                      <span key={i} className="text-[10px] text-[#68716D] bg-[#F0F2EF] px-2 py-0.5 rounded">
                        {ind}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Product Detail Modal */}
      {selectedProduct && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 md:p-8 space-y-6 shadow-elevated">
            <div className="flex items-start justify-between">
              <div>
                <span className="px-2.5 py-1 rounded text-xs font-semibold bg-[#E8F2F0] text-[#126D65]">
                  {selectedProduct.category}
                </span>
                <h3 className="text-2xl font-bold text-[#191D1B] mt-2">{selectedProduct.name}</h3>
                <p className="text-xs text-[#126D65] font-medium mt-0.5">{selectedProduct.tagline}</p>
              </div>
              <button
                onClick={() => setSelectedProduct(null)}
                className="w-8 h-8 rounded-lg bg-[#F0F2EF] hover:bg-[#E2E7E4] text-[#68716D] hover:text-[#191D1B] flex items-center justify-center text-sm font-bold transition-colors"
              >
                ✕
              </button>
            </div>

            <p className="text-xs md:text-sm text-[#68716D] leading-relaxed">
              {selectedProduct.description}
            </p>

            {/* Verified Capabilities */}
            <div className="space-y-2.5">
              <h4 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">Verified System Modules</h4>
              <div className="space-y-2">
                {selectedProduct.capabilities?.map((cap) => (
                  <div key={cap.id} className="p-3 rounded-lg bg-[#F7F7F4] border border-[#DDE2DE] space-y-1">
                    <div className="flex items-center gap-2 text-xs font-bold text-[#191D1B]">
                      <CheckCircle2 className="w-4 h-4 text-[#126D65] shrink-0" />
                      {cap.name}
                    </div>
                    <p className="text-xs text-[#68716D] pl-6">{cap.description}</p>
                    {cap.limitations && (
                      <p className="text-[11px] text-[#A66A18] pl-6 font-medium">Boundary note: {cap.limitations}</p>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Client References */}
            {selectedProduct.client_references && selectedProduct.client_references.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[#191D1B]">Approved Industrial Deployments</h4>
                <div className="flex flex-wrap gap-2">
                  {selectedProduct.client_references.map((ref: string, idx: number) => (
                    <span key={idx} className="px-3 py-1 rounded-md bg-[#F0F2EF] text-xs text-[#191D1B] border border-[#DDE2DE]">
                      {ref}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="pt-4 flex items-center justify-between border-t border-[#DDE2DE]">
              <button
                onClick={() => {
                  setSelectedProduct(null);
                  onStartConsultation();
                }}
                className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-xs font-semibold bg-[#126D65] hover:bg-[#104E49] text-white shadow-subtle transition-all"
              >
                <MessageSquare className="w-4 h-4" />
                Analyze Fit for My Company
              </button>

              <button
                onClick={() => setSelectedProduct(null)}
                className="px-4 py-2 rounded-lg text-xs font-semibold text-[#68716D] hover:text-[#191D1B]"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
