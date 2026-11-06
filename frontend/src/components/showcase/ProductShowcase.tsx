import React, { useState, useEffect } from 'react';
import type { Product } from '../../types';
import { api } from '../../services/api';
import caldimAiHeroImage from '../../assets/caldim_ai_industrial_hero.png';
import cardWms from '../../assets/card_wms.png';
import cardCms from '../../assets/card_cms.png';
import cardTims from '../../assets/card_tims.png';
import cardTrack from '../../assets/card_track.png';
import cardBuy from '../../assets/card_buy.png';
import cardTexora from '../../assets/card_texora.png';

import { 
  MessageSquare, 
  LayoutGrid, 
  Boxes, 
  Users, 
  Building2, 
  Cpu, 
  Wrench, 
  Sparkles, 
  Play, 
  BookOpen, 
  Check, 
  CheckCircle2, 
  ChevronRight, 
  X,
  Factory,
  Truck
} from 'lucide-react';

interface ProductShowcaseProps {
  onStartConsultation: () => void;
  onContinuePreviousVisit: () => void;
}

export const ProductShowcase: React.FC<ProductShowcaseProps> = ({
  onStartConsultation,
  onContinuePreviousVisit: _onContinuePreviousVisit
}) => {
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('All Solutions');
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [isOverviewOpen, setIsOverviewOpen] = useState<boolean>(false);

  // Filter pills matching Image 2 reference exactly
  const filterPills = [
    'All Solutions',
    'Manufacturing',
    'Logistics & Warehouse',
    'Workforce',
    'Asset & Maintenance',
    'Industrial AI'
  ];

  // Top 5 floating category bar items matching Image 2
  const topCategories = [
    {
      id: 'manufacturing',
      title: 'Manufacturing',
      subtitle: 'Production & shop floor solutions',
      filter: 'Manufacturing',
      icon: <Factory className="w-5 h-5 text-[#00A87E]" />
    },
    {
      id: 'logistics',
      title: 'Logistics & Warehouse',
      subtitle: 'Inventory, fulfillment & fleet',
      filter: 'Logistics & Warehouse',
      icon: <Truck className="w-5 h-5 text-[#00A87E]" />
    },
    {
      id: 'workforce',
      title: 'Workforce Operations',
      subtitle: 'Attendance, payroll & HR',
      filter: 'Workforce',
      icon: <Users className="w-5 h-5 text-[#00A87E]" />
    },
    {
      id: 'maintenance',
      title: 'Asset & Maintenance',
      subtitle: 'Uptime, reliability & lifecycle',
      filter: 'Asset & Maintenance',
      icon: <Wrench className="w-5 h-5 text-[#00A87E]" />
    },
    {
      id: 'ai',
      title: 'Industrial AI',
      subtitle: 'Vision AI, analytics & automation',
      filter: 'Industrial AI',
      icon: <Sparkles className="w-5 h-5 text-[#00A87E]" />
    }
  ];

  // Specific 3D illustrations for each verified product
  const productImages: Record<string, string> = {
    'cal-logistics': cardWms,
    'calems': cardCms,
    'caltims': cardTims,
    'caltrack': cardTrack,
    'calbuy': cardBuy,
    'texora-ai': cardTexora
  };

  // Specific category pill labels matching Image 2
  const productCategoryDisplay: Record<string, string> = {
    'cal-logistics': 'Logistics & Warehouse',
    'calems': 'Enterprise Suite',
    'caltims': 'Workforce Operations',
    'caltrack': 'Asset & Maintenance',
    'calbuy': 'Procurement',
    'texora-ai': 'Industrial Vision AI'
  };

  // Specific subtitles matching Image 2
  const productSubtitles: Record<string, string> = {
    'cal-logistics': 'Integrated warehouse & transportation management for end-to-end visibility.',
    'calems': 'Unified platform for workforce, finance, procurement and operations.',
    'caltims': 'Industrial time & attendance management with policy-driven automation.',
    'caltrack': 'Enterprise asset tracking and preventive maintenance for industrial operations.',
    'calbuy': 'Strategic sourcing and procurement platform for manufacturing enterprises.',
    'texora-ai': 'High-speed automated fabric and defect inspection using computer vision.'
  };

  // Specific 3 checklist items for each card matching Image 2
  const productHighlights: Record<string, string[]> = {
    'cal-logistics': [
      'Real-time inventory & tracking',
      'Inward, counting, picking & dispatch',
      'Fleet & transport management'
    ],
    'calems': [
      'HR, payroll & attendance',
      'Finance & accounts',
      'Procurement & vendor management'
    ],
    'caltims': [
      'Biometric & multi-location attendance',
      'Shift, overtime & leave management',
      'Policy & approval workflows'
    ],
    'caltrack': [
      'Asset registry & lifecycle tracking',
      'Preventive & predictive maintenance',
      'Work orders & service scheduling'
    ],
    'calbuy': [
      'RFQ, bidding & vendor evaluation',
      'Purchase order & contract management',
      'Spend analytics & cost control'
    ],
    'texora-ai': [
      'Real-time defect detection',
      'Surface & dimensional analysis',
      'AI-based quality classification'
    ]
  };

  useEffect(() => {
    fetchProducts();
  }, []);

  const fetchProducts = async () => {
    try {
      setLoading(true);
      const data = await api.getProducts();
      setProducts(data);
    } catch (err) {
      console.error('Failed to load products:', err);
    } finally {
      setLoading(false);
    }
  };

  // Category filter predicate matching Image 2 logic
  const filteredProducts = products.filter(p => {
    if (selectedCategory === 'All Solutions') return true;
    if (selectedCategory === 'Manufacturing') {
      return ['cal-logistics', 'calems', 'caltrack', 'texora-ai'].includes(p.slug) ||
             p.industries?.some(ind => ind.toLowerCase().includes('manufacturing'));
    }
    if (selectedCategory === 'Logistics & Warehouse') {
      return p.slug === 'cal-logistics' || p.category.toLowerCase().includes('logistics') || p.category.toLowerCase().includes('supply');
    }
    if (selectedCategory === 'Workforce') {
      return ['calems', 'caltims'].includes(p.slug) || p.category.toLowerCase().includes('workforce');
    }
    if (selectedCategory === 'Asset & Maintenance') {
      return p.slug === 'caltrack' || p.category.toLowerCase().includes('asset');
    }
    if (selectedCategory === 'Industrial AI') {
      return p.slug === 'texora-ai' || p.category.toLowerCase().includes('ai') || p.category.toLowerCase().includes('vision');
    }
    return true;
  });

  return (
    <div className="w-full bg-[#F7F7F4] text-[#191D1B] overflow-x-hidden font-sans">
      {/* 1. HERO SECTION — Full Width Dark Industrial AI Banner (Image 2 Match) */}
      <section className="relative w-full bg-gradient-to-br from-[#011B18] via-[#022A26] to-[#01181A] text-white overflow-hidden border-b border-[#0A3D36]">
        {/* Ambient Industrial Glow and Grid lines */}
        <div 
          className="absolute inset-0 pointer-events-none opacity-40 mix-blend-screen"
          style={{
            backgroundImage: `radial-gradient(circle at 75% 45%, rgba(0, 168, 126, 0.35) 0%, rgba(2, 42, 38, 0.1) 60%, transparent 80%)`
          }}
        />
        <div 
          className="absolute inset-0 pointer-events-none opacity-10"
          style={{
            backgroundImage: `linear-gradient(to right, #00A87E 1px, transparent 1px), linear-gradient(to bottom, #00A87E 1px, transparent 1px)`,
            backgroundSize: '40px 40px'
          }}
        />

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-10 pb-20 lg:pt-14 lg:pb-24 relative z-10">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-8 items-center">
            
            {/* Left Column: Heading, Subtext, Actions */}
            <div className="lg:col-span-6 space-y-6">
              {/* Event Badge */}
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#064E43]/70 border border-emerald-500/30 text-emerald-300 text-xs font-semibold tracking-wider uppercase backdrop-blur-sm">
                <span>PSG ALUMNI EXPO 2026</span>
              </div>

              {/* Main Headline matching Image 2 */}
              <h1 className="text-3xl sm:text-4xl lg:text-[44px] font-black text-white tracking-tight leading-[1.12]">
                Turn Industrial Operations<br />
                into Intelligent, Scalable<br />
                <span className="text-white">&amp; Efficient Systems</span>
              </h1>

              {/* Subtitle Body matching Image 2 */}
              <p className="text-sm sm:text-base text-gray-300/90 leading-relaxed max-w-xl font-normal">
                Explore CALDIM's industrial platforms — from warehouse and workforce operations to AI-driven industrial solutions. Get expert guidance, evaluate the right solution, and build a practical, cost-effective roadmap.
              </p>

              {/* Action Buttons matching Image 2 */}
              <div className="flex flex-wrap items-center gap-3.5 pt-2">
                {/* 1. Primary CTA: Start a Consultation */}
                <button
                  onClick={onStartConsultation}
                  className="flex items-center gap-2 px-6 py-3 rounded-full font-bold text-sm bg-[#00A87E] hover:bg-[#00926C] text-white shadow-lg shadow-emerald-950/50 hover:shadow-emerald-900/60 transition-all cursor-pointer transform hover:-translate-y-0.5"
                >
                  <MessageSquare className="w-4 h-4" />
                  <span>Start a Consultation</span>
                  <span>→</span>
                </button>

                {/* 2. Secondary CTA: Explore Solutions */}
                <button
                  onClick={() => {
                    const el = document.getElementById('solutions-section');
                    el?.scrollIntoView({ behavior: 'smooth' });
                  }}
                  className="flex items-center gap-2 px-5 py-3 rounded-full font-semibold text-sm bg-white/10 hover:bg-white/15 text-white border border-white/20 hover:border-white/40 backdrop-blur-sm transition-all cursor-pointer"
                >
                  <LayoutGrid className="w-4 h-4 text-emerald-300" />
                  <span>Explore Solutions</span>
                </button>

                {/* 3. Tertiary CTA: Watch Overview */}
                <button
                  onClick={() => setIsOverviewOpen(true)}
                  className="flex items-center gap-2 px-3 py-3 rounded-full font-medium text-sm text-gray-200 hover:text-white transition-colors cursor-pointer group"
                >
                  <div className="w-7 h-7 rounded-full bg-white/15 group-hover:bg-emerald-500/30 flex items-center justify-center transition-colors">
                    <Play className="w-3.5 h-3.5 fill-current text-white translate-x-0.5" />
                  </div>
                  <span>Watch Overview (2 min)</span>
                </button>
              </div>
            </div>

            {/* Right Column: AI & Intelligent Systems Hero Visual */}
            <div className="lg:col-span-6 flex justify-center lg:justify-end">
              <div className="relative w-full max-w-[620px] flex items-center justify-center">
                <img
                  src={caldimAiHeroImage}
                  alt="CALDIM AI, Intelligent Systems & Industrial Automation"
                  className="w-full h-auto object-contain block relative z-10 transition-transform duration-500 hover:scale-[1.01]"
                  width={485}
                  height={289}
                />
              </div>
            </div>

          </div>
        </div>
      </section>

      {/* 2. FLOATING 5-PILL CATEGORY CONTAINER (Image 2 Match) */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 -mt-10 sm:-mt-12 relative z-20">
        <div className="bg-white rounded-2xl shadow-md border border-gray-200/80 p-2 sm:p-3 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 divide-y sm:divide-y-0 lg:divide-x divide-gray-100">
          {topCategories.map((cat) => (
            <button
              key={cat.id}
              onClick={() => {
                setSelectedCategory(cat.filter);
                const el = document.getElementById('solutions-section');
                el?.scrollIntoView({ behavior: 'smooth' });
              }}
              className="flex items-center gap-3 p-3 rounded-xl hover:bg-[#F2FAF7] transition-all text-left cursor-pointer group"
            >
              <div className="w-10 h-10 rounded-xl bg-[#E8F8F3] text-[#00A87E] flex items-center justify-center shrink-0 group-hover:scale-105 transition-transform border border-emerald-100/50">
                {cat.icon}
              </div>
              <div className="min-w-0">
                <div className="text-xs sm:text-sm font-bold text-gray-900 group-hover:text-[#126D65] transition-colors leading-tight truncate">
                  {cat.title}
                </div>
                <div className="text-[11px] text-gray-500 mt-0.5 leading-snug line-clamp-1">
                  {cat.subtitle}
                </div>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* 3. VERIFIED SOLUTIONS SECTION (Image 2 Match) */}
      <section id="solutions-section" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-16 pb-12 space-y-8">
        {/* Section Header & Category Filter Pills */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 pb-2">
          {/* Section Heading with Teal Dash */}
          <div className="flex items-center gap-3">
            <span className="w-7 h-[3px] bg-[#126D65] rounded-full"></span>
            <h2 className="text-2xl sm:text-3xl font-black text-gray-900 tracking-tight">
              Explore Our Verified Solutions
            </h2>
          </div>

          {/* Filter Pills matching Image 2 */}
          <div className="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none">
            {filterPills.map((pill) => (
              <button
                key={pill}
                onClick={() => setSelectedCategory(pill)}
                className={`px-4 py-2 rounded-full text-xs sm:text-sm font-semibold whitespace-nowrap transition-all cursor-pointer ${
                  selectedCategory === pill
                    ? 'bg-[#126D65] text-white shadow-sm'
                    : 'bg-white hover:bg-gray-50 text-gray-700 border border-gray-200'
                }`}
              >
                {pill}
              </button>
            ))}
          </div>
        </div>

        {/* 6 Solution Cards Grid */}
        {loading ? (
          <div className="py-24 text-center text-xs text-[#68716D] flex items-center justify-center gap-2">
            <span className="w-5 h-5 border-2 border-[#126D65] border-t-transparent rounded-full animate-spin"></span>
            Loading verified solutions...
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredProducts.map((prod) => (
              <div
                key={prod.id}
                onClick={() => setSelectedProduct(prod)}
                className="bg-white rounded-2xl border border-gray-200/90 hover:border-[#126D65]/40 p-6 flex flex-col justify-between shadow-sm hover:shadow-md transition-all duration-300 cursor-pointer group relative overflow-hidden"
              >
                <div>
                  {/* Category Pill and 3D Visual on Top Right */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <span className="inline-block px-3 py-1 rounded-full text-xs font-semibold bg-[#E8F8F3] text-[#126D65]">
                        {productCategoryDisplay[prod.slug] || prod.category}
                      </span>

                      <h3 className="text-lg font-extrabold text-gray-900 group-hover:text-[#126D65] transition-colors mt-3 leading-snug">
                        {prod.name}
                      </h3>

                      <p className="text-xs text-gray-500 mt-1 leading-relaxed">
                        {productSubtitles[prod.slug] || prod.tagline}
                      </p>
                    </div>

                    {/* 3D Illustration Thumbnail */}
                    {productImages[prod.slug] && (
                      <div className="w-24 h-24 shrink-0 -mt-1 -mr-1 flex items-center justify-center">
                        <img
                          src={productImages[prod.slug]}
                          alt={prod.name}
                          className="w-full h-full object-contain group-hover:scale-105 transition-transform duration-300"
                          loading="lazy"
                        />
                      </div>
                    )}
                  </div>

                  {/* 3 Checklist Items with Teal Checkmark in Circle */}
                  <div className="pt-5 mt-4 border-t border-gray-100 space-y-2.5">
                    {(productHighlights[prod.slug] || prod.capabilities?.slice(0, 3).map(c => c.name) || []).map((highlight, idx) => (
                      <div key={idx} className="flex items-center gap-2.5 text-xs text-gray-700 font-medium">
                        <div className="w-4 h-4 rounded-full bg-[#E8F8F3] text-[#126D65] flex items-center justify-center shrink-0">
                          <Check className="w-2.5 h-2.5 stroke-[3]" />
                        </div>
                        <span className="truncate">{highlight}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Card Footer: View Details Link with Arrow */}
                <div className="pt-5 mt-5 border-t border-gray-100 flex items-center justify-between">
                  <span className="text-xs font-bold text-[#126D65] flex items-center gap-1 group-hover:translate-x-1 transition-transform">
                    View Details <span className="text-sm">→</span>
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 4. BOTTOM CONSULTATION BANNER (Image 2 Match) */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-16">
        <div className="bg-white rounded-2xl border border-gray-200/90 p-6 sm:p-8 flex flex-col md:flex-row items-center justify-between gap-6 shadow-sm">
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-2xl bg-[#E8F8F3] text-[#126D65] flex items-center justify-center shrink-0 border border-emerald-100/60">
              <MessageSquare className="w-7 h-7 text-[#126D65]" />
            </div>
            <div>
              <h3 className="text-lg sm:text-xl font-bold text-gray-900">
                Not sure which solution fits your needs?
              </h3>
              <p className="text-xs sm:text-sm text-gray-500 mt-1">
                Talk to our industrial technology advisor and get a tailored recommendation.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 w-full md:w-auto justify-start md:justify-end">
            <button
              onClick={onStartConsultation}
              className="flex items-center gap-2 px-6 py-3 rounded-xl font-semibold text-sm bg-[#0D5952] hover:bg-[#0A4842] text-white shadow-sm hover:shadow transition-all cursor-pointer"
            >
              <span>Start Live Consultation</span>
              <span>→</span>
            </button>

            <button
              onClick={() => {
                setSelectedCategory('All Solutions');
                const el = document.getElementById('solutions-section');
                el?.scrollIntoView({ behavior: 'smooth' });
              }}
              className="flex items-center gap-2 px-5 py-3 rounded-xl font-medium text-sm bg-white hover:bg-gray-50 text-gray-700 border border-gray-300 transition-all cursor-pointer"
            >
              <BookOpen className="w-4 h-4 text-gray-500" />
              <span>View Solution Catalogue</span>
            </button>
          </div>
        </div>
      </div>

      {/* Product Detail Modal */}
      {selectedProduct && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-gray-200 rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 md:p-8 space-y-6 shadow-2xl">
            <div className="flex items-start justify-between">
              <div>
                <span className="px-3 py-1 rounded-full text-xs font-semibold bg-[#E8F8F3] text-[#126D65]">
                  {productCategoryDisplay[selectedProduct.slug] || selectedProduct.category}
                </span>
                <h3 className="text-2xl font-bold text-gray-900 mt-2">{selectedProduct.name}</h3>
                <p className="text-xs text-[#126D65] font-medium mt-0.5">
                  {productSubtitles[selectedProduct.slug] || selectedProduct.tagline}
                </p>
              </div>
              <button
                onClick={() => setSelectedProduct(null)}
                className="w-8 h-8 rounded-lg bg-gray-100 hover:bg-gray-200 text-gray-500 hover:text-gray-900 flex items-center justify-center text-sm font-bold transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-xs md:text-sm text-gray-600 leading-relaxed">
              {selectedProduct.description}
            </p>

            {/* Verified Capabilities */}
            <div className="space-y-2.5">
              <h4 className="text-xs font-bold uppercase tracking-wider text-gray-900">Verified System Modules</h4>
              <div className="space-y-2">
                {selectedProduct.capabilities?.map((cap) => (
                  <div key={cap.id} className="p-3 rounded-xl bg-gray-50 border border-gray-200 space-y-1">
                    <div className="flex items-center gap-2 text-xs font-bold text-gray-900">
                      <CheckCircle2 className="w-4 h-4 text-[#126D65] shrink-0" />
                      {cap.name}
                    </div>
                    <p className="text-xs text-gray-600 pl-6">{cap.description}</p>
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
                <h4 className="text-xs font-bold uppercase tracking-wider text-gray-900">Approved Industrial Deployments</h4>
                <div className="flex flex-wrap gap-2">
                  {selectedProduct.client_references.map((ref: string, idx: number) => (
                    <span key={idx} className="px-3 py-1 rounded-md bg-gray-100 text-xs text-gray-800 border border-gray-200 font-medium">
                      {ref}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="pt-4 flex items-center justify-between border-t border-gray-200">
              <button
                onClick={() => {
                  setSelectedProduct(null);
                  onStartConsultation();
                }}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-semibold bg-[#126D65] hover:bg-[#104E49] text-white shadow-sm transition-all cursor-pointer"
              >
                <MessageSquare className="w-4 h-4" />
                Analyze Fit for My Company
              </button>

              <button
                onClick={() => setSelectedProduct(null)}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-gray-500 hover:text-gray-900 cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Watch Overview Modal */}
      {isOverviewOpen && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-gray-200 rounded-2xl max-w-2xl w-full p-6 md:p-8 space-y-6 shadow-2xl">
            <div className="flex items-start justify-between">
              <div>
                <span className="px-3 py-1 rounded-full text-xs font-semibold bg-[#E8F8F3] text-[#126D65]">
                  Platform Overview (2 min)
                </span>
                <h3 className="text-2xl font-bold text-gray-900 mt-2">
                  CALDIM Industrial Intelligence
                </h3>
                <p className="text-xs text-gray-500 mt-0.5">
                  Autonomous Operations, Digital Twins &amp; Enterprise AI Advisory
                </p>
              </div>
              <button
                onClick={() => setIsOverviewOpen(false)}
                className="w-8 h-8 rounded-lg bg-gray-100 hover:bg-gray-200 text-gray-500 hover:text-gray-900 flex items-center justify-center text-sm font-bold transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="aspect-video w-full rounded-xl overflow-hidden bg-gradient-to-br from-[#011B18] via-[#022A26] to-[#01181A] flex flex-col items-center justify-center text-white p-6 relative border border-[#0A3D36]">
              <div className="w-16 h-16 rounded-full bg-[#00A87E]/20 border border-[#00A87E] flex items-center justify-center mb-4">
                <Play className="w-8 h-8 fill-current text-[#00A87E] translate-x-0.5" />
              </div>
              <h4 className="text-base font-bold">CALDIM Industrial Operations Architecture</h4>
              <p className="text-xs text-gray-300 text-center max-w-md mt-1">
                Explore how IntelliSolve AI connects shop-floor equipment, workforce schedules, and automated inventory flows in real time.
              </p>
            </div>

            <div className="pt-2 flex items-center justify-between border-t border-gray-200">
              <button
                onClick={() => {
                  setIsOverviewOpen(false);
                  onStartConsultation();
                }}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-semibold bg-[#00A87E] hover:bg-[#00926C] text-white shadow-sm transition-all cursor-pointer"
              >
                <MessageSquare className="w-4 h-4" />
                Start AI Consultation
              </button>
              <button
                onClick={() => setIsOverviewOpen(false)}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-gray-500 hover:text-gray-900 cursor-pointer"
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
