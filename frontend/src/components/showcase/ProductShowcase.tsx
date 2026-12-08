import React, { useState, useEffect, useRef, useMemo } from 'react';
import type { Product } from '../../types';
import { api } from '../../services/api';
import caldimLogoWhite from '../../assets/caldim_logo_white.png';
import heroSmartFactory from '../../assets/hero_smart_factory.jpg';
import catManufacturing from '../../assets/cat_manufacturing.jpg';
import catLogistics from '../../assets/cat_logistics.jpg';
import catWorkforce from '../../assets/cat_workforce.jpg';
import catIndustrialAi from '../../assets/cat_industrial_ai.jpg';

import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  Calendar,
  Check,
  CheckCircle2,
  Cpu,
  ExternalLink,
  Factory,
  Layers,
  LayoutGrid,
  MessageSquare,
  Package,
  QrCode,
  RotateCcw,
  Sparkles,
  TrendingUp,
  UserCheck,
  Users,
  Wrench,
  X,
} from 'lucide-react';
import { resolveProductWebsiteUrl } from '../../utils/productCatalog';

interface ProductShowcaseProps {
  onStartConsultation: () => void;
  onContinuePreviousVisit: () => void;
  onOpenQrEntry?: () => void;
  onSelectTab?: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
  onResetKiosk?: () => void;
  activeVisitorName?: string;
  expoDayNumber?: number;
  expoName?: string;
  brandName?: string;
  /** Opens the product-specific AI chat for an approved product (backend product id). */
  onOpenProductChat?: (product: Product) => void;
}

interface SolutionCategoryConfig {
  id: string;
  title: string;
  description: string;
  filter: string;
  icon: React.ComponentType<{ className?: string }>;
  image: string;
  bgTint: string;
  borderTint: string;
}

const SOLUTION_CATEGORIES: SolutionCategoryConfig[] = [
  {
    id: 'manufacturing',
    title: 'Manufacturing',
    description: 'Production intelligence, quality management & shopfloor optimization',
    filter: 'Manufacturing',
    icon: Factory,
    image: catManufacturing,
    bgTint: '#EDF5F1',
    borderTint: '#D8E6DF',
  },
  {
    id: 'logistics',
    title: 'Logistics & Warehouse',
    description: 'Inventory management, warehouse & transportation optimization',
    filter: 'Logistics & Warehouse',
    icon: Package,
    image: catLogistics,
    bgTint: '#F4F1EB',
    borderTint: '#E3DFD6',
  },
  {
    id: 'workforce',
    title: 'Workforce Operations',
    description: 'Attendance, payroll & workforce management',
    filter: 'Workforce Operations',
    icon: Users,
    image: catWorkforce,
    bgTint: '#EEF2F1',
    borderTint: '#DCE3E0',
  },
  {
    id: 'ai',
    title: 'Industrial AI',
    description: 'Computer vision, diagnostics & process automation',
    filter: 'Industrial AI',
    icon: Sparkles,
    image: catIndustrialAi,
    bgTint: '#EBF4EF',
    borderTint: '#D6E6DD',
  },
];

const FILTER_PILLS = [
  'All Solutions',
  ...SOLUTION_CATEGORIES.map((c) => c.filter),
];

export const ProductShowcase: React.FC<ProductShowcaseProps> = ({
  onStartConsultation,
  onContinuePreviousVisit,
  onOpenQrEntry,
  onSelectTab,
  onResetKiosk,
  activeVisitorName,
  expoDayNumber = 1,
  expoName = 'CALDIM Exhibition',
  brandName = 'CAL SmartAssist',
  onOpenProductChat,
}) => {
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('All Solutions');
  const [isSolutionsModalOpen, setIsSolutionsModalOpen] = useState<boolean>(false);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [isMenuOpen, setIsMenuOpen] = useState<boolean>(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setLoading(true);
        const data = await api.getProducts();
        if (active) {
          const raw = Array.isArray(data) ? data : [];
          setProducts(raw.filter((p) => p.slug !== 'texora-ai' && p.slug !== 'caltrack'));
        }
      } catch (err) {
        console.error('Failed to load products:', err);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  // Dismiss compact menu on outside click or Escape
  useEffect(() => {
    const handlePointerDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setIsMenuOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsMenuOpen(false);
        setSelectedProduct(null);
        setIsSolutionsModalOpen(false);
      }
    };
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  const totalCapabilities = useMemo(
    () => products.reduce((sum, p) => sum + (p.capabilities?.length || 0), 0),
    [products]
  );

  const uniqueIndustriesCount = useMemo(() => {
    const set = new Set<string>();
    products.forEach((p) => (p.industries || []).forEach((ind) => set.add(ind)));
    return set.size;
  }, [products]);

  const filteredProducts = useMemo(() => {
    if (selectedCategory === 'All Solutions') return products;

    return products.filter((p) => {
      const slug = (p.slug || '').toLowerCase();
      const cat = (p.category || '').toLowerCase();
      const tag = (p.tagline || '').toLowerCase();
      const industries = (p.industries || []).map((i) => i.toLowerCase());
      const capNames = (p.capabilities || []).map((c) => c.name.toLowerCase());

      if (selectedCategory === 'Manufacturing') {
        return (
          cat.includes('manufacturing') ||
          cat.includes('engineering') ||
          cat.includes('plant') ||
          cat.includes('asset') ||
          industries.some((i) =>
            ['manufacturing', 'textiles', 'machining', 'foundries', 'automotive', ' metals', 'plant engineering', 'engineering', 'asset'].some((k) => i.includes(k.trim()))
          )
        );
      }
      if (selectedCategory === 'Logistics & Warehouse') {
        return (
          slug === 'cal-logistics' ||
          slug === 'calbuy' ||
          cat.includes('logistics') ||
          cat.includes('supply') ||
          tag.includes('warehouse') ||
          tag.includes('fleet')
        );
      }
      if (selectedCategory === 'Workforce Operations') {
        return (
          slug === 'calems' ||
          slug === 'caltims' ||
          slug === 'calrims' ||
          cat.includes('workforce') ||
          cat.includes('human capital') ||
          cat.includes('talent') ||
          tag.includes('attendance') ||
          tag.includes('recruitment')
        );
      }
      if (selectedCategory === 'Industrial AI') {
        return (
          cat.includes('ai') ||
          cat.includes('vision') ||
          capNames.some((c) => c.includes('ai') || c.includes('diagnostics') || c.includes('mesh') || c.includes('digital twin'))
        );
      }
      return true;
    });
  }, [products, selectedCategory]);

  const openSolutionsModal = (category?: string) => {
    setSelectedCategory(category || 'All Solutions');
    setIsSolutionsModalOpen(true);
  };

  const capabilityStripItems = [
    {
      icon: Factory,
      primary: `${SOLUTION_CATEGORIES.length}`,
      label: 'Industry Domains',
      title: uniqueIndustriesCount > 0 ? `${uniqueIndustriesCount} specialized sectors covered` : 'Core industrial domains',
    },
    {
      icon: Layers,
      primary: products.length > 0 ? `${products.length}` : 'Enterprise',
      label: 'Solution Platforms',
      title: totalCapabilities > 0 ? `${totalCapabilities} catalogued product modules` : 'CALDIM product platforms',
    },
    {
      icon: Cpu,
      primary: 'Real-time',
      label: 'AI Recommendations',
      title: 'Live diagnostic product fit matching',
    },
    {
      icon: BarChart3,
      primary: 'End-to-end',
      label: 'Implementation Support',
      title: 'Consultation to phased deployment roadmap',
    },
  ];

  return (
    <div className="w-full min-h-screen bg-[#F7F7F4] text-[#141816] overflow-x-clip font-sans flex flex-col">

      {/* ═══════════════════════════════════════════════════════
          A. HEADER — Sticky Deep Forest Green fading cleanly to Off-White
          ═══════════════════════════════════════════════════════ */}
      <header
        className="sticky top-0 z-40 w-full border-b border-[#DCE3DF]/80 expo-header-gradient shrink-0"
      >
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 h-[60px] flex items-center justify-between gap-4">
          {/* Left: Official CALDIM Logo + Wordmark | CAL SmartAssist */}
          <button
            type="button"
            onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
            className="flex items-center gap-3 select-none min-h-[44px] cursor-pointer text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-white/60 rounded-lg pr-2"
            aria-label="CAL SmartAssist Home"
          >
            <img
              src={caldimLogoWhite}
              alt="CALDIM official geometric logo"
              className="h-7 w-auto object-contain shrink-0"
            />
            <span className="text-lg sm:text-xl font-extrabold tracking-tight text-white leading-none">
              CALDIM
            </span>
            <span className="h-5 w-px bg-white/30 shrink-0" aria-hidden="true" />
            <span className="text-sm sm:text-[15px] font-medium text-white/95 tracking-tight whitespace-nowrap">
              {brandName.replace(/^CALDIM\s+/i, '') || 'CAL SmartAssist'}
            </span>
          </button>

          {/* Right: Dynamic Expo Event Indicator & Compact Navigation Menu */}
          <div className="flex items-center gap-2.5 shrink-0" ref={menuRef}>
            <div className="hidden sm:inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-[#CBD5D0] bg-white/95 text-[#141816] text-xs sm:text-sm font-medium min-h-[44px] shadow-2xs">
              <Calendar className="w-4 h-4 text-[#0F5C4E] shrink-0" />
              <span>{expoName}</span>
            </div>

            {activeVisitorName && (
              <button
                type="button"
                onClick={() => onSelectTab?.('consultation')}
                className="hidden lg:inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-[#0F5C4E]/30 bg-[#EDF5F1] hover:bg-[#E1EFE8] text-[#0B4635] text-xs font-semibold min-h-[44px] transition-colors cursor-pointer"
                title="Resume Active Consultation"
              >
                <span className="w-2 h-2 rounded-full bg-[#0F5C4E]" />
                <span className="max-w-[140px] truncate">{activeVisitorName}</span>
              </button>
            )}

            {/* Compact Application Menu Trigger */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setIsMenuOpen((prev) => !prev)}
                aria-expanded={isMenuOpen}
                aria-haspopup="menu"
                aria-label="Open application menu"
                className="w-11 h-11 min-w-[44px] min-h-[44px] rounded-xl border border-[#CBD5D0] bg-white/95 hover:bg-white text-[#0B3D2E] flex items-center justify-center transition-colors shadow-2xs cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E]"
              >
                {isMenuOpen ? <X className="w-5 h-5" /> : <LayoutGrid className="w-5 h-5" />}
              </button>

              {isMenuOpen && (
                <div
                  role="menu"
                  className="absolute right-0 mt-2 w-72 bg-white border border-[#DDE2DE] rounded-2xl shadow-xl p-2 z-50"
                >
                  <div className="px-3 py-2.5 border-b border-[#ECEFEA]">
                    <div className="text-xs font-bold text-[#141816]">{brandName}</div>
                    <div className="text-[11px] text-[#525B58] mt-0.5 flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5 text-[#0F5C4E]" />
                      <span>{expoName} · Day {expoDayNumber}</span>
                    </div>
                  </div>

                  <div className="py-1.5 space-y-1">
                    {activeVisitorName ? (
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setIsMenuOpen(false);
                          onSelectTab?.('consultation');
                        }}
                        className="w-full flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl text-xs font-semibold text-[#0B5546] bg-[#EDF5F1] hover:bg-[#E1EFE8] transition-colors cursor-pointer text-left"
                      >
                        <MessageSquare className="w-4 h-4 shrink-0" />
                        <div className="min-w-0">
                          <div>Resume Active Consultation</div>
                          <div className="text-[11px] font-normal text-[#4E5954] truncate">{activeVisitorName}</div>
                        </div>
                      </button>
                    ) : (
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setIsMenuOpen(false);
                          onStartConsultation();
                        }}
                        className="w-full flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl text-xs font-semibold text-[#0B5546] bg-[#EDF5F1] hover:bg-[#E1EFE8] transition-colors cursor-pointer text-left"
                      >
                        <Sparkles className="w-4 h-4 shrink-0" />
                        <span>Start Live Consultation</span>
                      </button>
                    )}

                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setIsMenuOpen(false);
                        onContinuePreviousVisit();
                      }}
                      className="w-full flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl text-xs font-medium text-[#141816] hover:bg-[#F3F5F3] transition-colors cursor-pointer text-left"
                    >
                      <UserCheck className="w-4 h-4 text-[#0F5C4E] shrink-0" />
                      <span>Existing User — Session Recovery</span>
                    </button>

                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setIsMenuOpen(false);
                        openSolutionsModal('All Solutions');
                      }}
                      className="w-full flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl text-xs font-medium text-[#141816] hover:bg-[#F3F5F3] transition-colors cursor-pointer text-left"
                    >
                      <Layers className="w-4 h-4 text-[#0F5C4E] shrink-0" />
                      <span>Explore Verified Solutions</span>
                    </button>

                    {onSelectTab && (
                      <>
                        <button
                          type="button"
                          role="menuitem"
                          onClick={() => {
                            setIsMenuOpen(false);
                            onSelectTab('dashboard');
                          }}
                          className="w-full flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl text-xs font-medium text-[#141816] hover:bg-[#F3F5F3] transition-colors cursor-pointer text-left"
                        >
                          <TrendingUp className="w-4 h-4 text-[#0F5C4E] shrink-0" />
                          <span>Staff Command Center</span>
                        </button>

                        <button
                          type="button"
                          role="menuitem"
                          onClick={() => {
                            setIsMenuOpen(false);
                            onSelectTab('knowledge');
                          }}
                          className="w-full flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl text-xs font-medium text-[#141816] hover:bg-[#F3F5F3] transition-colors cursor-pointer text-left"
                        >
                          <BookOpen className="w-4 h-4 text-[#0F5C4E] shrink-0" />
                          <span>Knowledge Base Admin</span>
                        </button>
                      </>
                    )}
                  </div>

                  {activeVisitorName && onResetKiosk && (
                    <div className="pt-1.5 border-t border-[#ECEFEA]">
                      <button
                        type="button"
                        role="menuitem"
                        onClick={() => {
                          setIsMenuOpen(false);
                          onResetKiosk();
                        }}
                        className="w-full flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl text-xs font-semibold text-rose-700 hover:bg-rose-50 transition-colors cursor-pointer text-left"
                      >
                        <RotateCcw className="w-4 h-4 shrink-0" />
                        <span>Reset Kiosk Session</span>
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* ═══════════════════════════════════════════════════════
          B. HERO SECTION — Landscape Tablet-First Split
          ═══════════════════════════════════════════════════════ */}
      <section className="relative w-full bg-[#F9FAF8] border-b border-[#E2E7E4] overflow-hidden">
        <div className="max-w-[1440px] mx-auto grid grid-cols-1 lg:grid-cols-12 items-stretch">

          {/* Left Column: Eyebrow, Headline, Description, CTAs */}
          <div className="lg:col-span-5 xl:col-span-5 px-5 sm:px-8 lg:pl-10 lg:pr-6 py-7 sm:py-9 lg:py-8 flex flex-col justify-center relative z-10">
            <div className="space-y-4 sm:space-y-5 max-w-[500px]">
              {/* Eyebrow */}
              <div className="flex items-center gap-3">
                <span className="w-7 h-[1.5px] bg-[#0F5C4E]" aria-hidden="true" />
                <span className="text-[11px] font-bold tracking-[0.2em] uppercase text-[#0F5C4E]">
                  INDUSTRIAL AI SOLUTIONS
                </span>
              </div>

              {/* Headline */}
              <h1 className="text-[1.95rem] sm:text-[2.35rem] lg:text-[2.15rem] xl:text-[2.75rem] font-extrabold text-[#141816] leading-[1.08] tracking-tight">
                Turn Industrial
                <br />
                Challenges into
                <br />
                <span className="text-[#0F5C4E]">Real Solutions</span>
              </h1>

              {/* Supporting Description */}
              <p className="text-sm sm:text-[15px] text-[#525B58] leading-relaxed max-w-[440px]">
                AI-powered industrial platforms to optimize operations, people, assets and compliance across your business.
              </p>

              {/* CTA Buttons — 48px touch targets, NO Video/Watch Overview */}
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={onStartConsultation}
                  className="group inline-flex items-center justify-center gap-2.5 px-6 py-3 min-h-[48px] rounded-xl bg-[#0B5546] hover:bg-[#084236] text-white text-sm font-semibold shadow-xs transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E] focus-visible:ring-offset-2"
                >
                  <Sparkles className="w-4 h-4 text-[#A7F3D0] shrink-0" />
                  <span>{activeVisitorName ? 'Resume Consultation' : 'Start Live Consultation'}</span>
                  <ArrowRight className="w-4 h-4 text-white/80 group-hover:translate-x-0.5 transition-transform shrink-0" />
                </button>

                <button
                  type="button"
                  onClick={onContinuePreviousVisit}
                  className="inline-flex items-center justify-center gap-2.5 px-5 py-3 min-h-[48px] rounded-xl bg-white hover:bg-[#F1F5F3] text-[#141816] border border-[#C6CECA] hover:border-[#8BA097] text-sm font-semibold transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E] focus-visible:ring-offset-2"
                >
                  <UserCheck className="w-4 h-4 text-[#0F5C4E] shrink-0" />
                  <span>Existing User</span>
                </button>

                {!activeVisitorName && onOpenQrEntry && (
                  <button
                    type="button"
                    onClick={onOpenQrEntry}
                    className="inline-flex items-center justify-center gap-2 px-4 py-3 min-h-[48px] rounded-xl bg-white hover:bg-[#F1F5F3] text-[#0B5546] border border-[#C6CECA] hover:border-[#0F5C4E] text-sm font-semibold transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E] focus-visible:ring-offset-2"
                    title="Scan QR code from mobile phone"
                  >
                    <QrCode className="w-4 h-4 text-[#0F5C4E] shrink-0" />
                    <span>QR Check-In</span>
                  </button>
                )}
              </div>
            </div>
          </div>

          {/* Right Column: Industrial Factory Image + AI Operations Panel */}
          <div className="lg:col-span-7 xl:col-span-7 relative px-5 pb-6 sm:px-8 sm:pb-8 lg:p-0 flex items-stretch">
            <div className="relative w-full h-[250px] sm:h-[310px] lg:h-[325px] xl:h-[355px] rounded-2xl lg:rounded-none overflow-hidden bg-[#102620]">
              {/* Crisp Modern Manufacturing Photo (horizontally aligned so arm sits left-center) */}
              <img
                src={heroSmartFactory}
                alt="Modern manufacturing facility with industrial robotic arm and automated conveyor line"
                className="w-full h-full object-cover object-center scale-x-[-1]"
              />

              {/* Subtle natural vignette for legibility */}
              <div
                className="absolute inset-0 pointer-events-none"
                style={{
                  background:
                    'linear-gradient(90deg, rgba(6,32,25,0.12) 0%, rgba(6,32,25,0.08) 45%, rgba(6,32,25,0.28) 100%)',
                }}
              />

              {/* Curved Architectural Left Edge Transition on Landscape Tablet / Desktop */}
              <svg
                className="hidden lg:block absolute inset-y-0 left-0 h-full w-24 xl:w-28 text-[#F9FAF8] pointer-events-none z-10"
                preserveAspectRatio="none"
                viewBox="0 0 100 400"
                aria-hidden="true"
              >
                <path
                  d="M0 0 H98 C78 0 68 18 58 60 L12 342 C4 378 16 400 44 400 H0 Z"
                  fill="currentColor"
                />
              </svg>

              {/* Subtle Industrial Operations Analytics Overlay */}
              <div className="absolute right-3 bottom-3 sm:bottom-auto sm:top-1/2 sm:-translate-y-1/2 sm:right-6 lg:right-8 z-20 w-auto max-w-[235px] sm:w-[calc(100%-24px)] sm:max-w-[335px] rounded-2xl bg-[#09362A]/88 backdrop-blur-sm border border-white/25 px-3.5 py-3 sm:px-5 sm:py-4 text-white shadow-lg">
                {/* Panel Title */}
                <div className="flex items-center justify-between gap-2 pb-2 sm:pb-2.5 border-b border-white/15">
                  <div className="flex items-center gap-2">
                    <Activity className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-[#6EE7B7] shrink-0" />
                    <span className="text-xs sm:text-sm font-bold tracking-tight text-white">
                      AI Operations
                    </span>
                  </div>
                  <span className="hidden sm:inline-block text-[10px] font-semibold px-2 py-0.5 rounded-md bg-white/10 text-[#A7F3D0] border border-white/15">
                    {products.length > 0 ? `${products.length} Active Platforms` : 'Enterprise Suite'}
                  </span>
                </div>

                {/* Panel Body: Minimal Trend Graphic + Outcome Checklist */}
                <div className="pt-2.5 sm:pt-3 flex items-center gap-4">
                  {/* Minimal Structural Growth Graphic (Zero invented statistics) */}
                  <div className="hidden sm:block w-24 sm:w-28 shrink-0" aria-hidden="true">
                    <svg viewBox="0 0 112 68" className="w-full h-auto">
                      <rect x="6" y="48" width="12" height="16" rx="2" fill="#34D399" fillOpacity="0.45" />
                      <rect x="23" y="41" width="12" height="23" rx="2" fill="#34D399" fillOpacity="0.58" />
                      <rect x="40" y="32" width="12" height="32" rx="2" fill="#34D399" fillOpacity="0.72" />
                      <rect x="57" y="23" width="12" height="41" rx="2" fill="#34D399" fillOpacity="0.85" />
                      <rect x="74" y="13" width="12" height="51" rx="2" fill="#6EE7B7" fillOpacity="0.95" />
                      <path
                        d="M8 46 L29 37 L46 28 L63 18 L86 7"
                        fill="none"
                        stroke="#D1FAE5"
                        strokeWidth="2.2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                      <path
                        d="M81 6 L87 6 L86 12"
                        fill="none"
                        stroke="#D1FAE5"
                        strokeWidth="2.2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </svg>
                  </div>

                  {/* Operational Pillars */}
                  <div className="space-y-1.5 min-w-0 flex-1">
                    {[
                      'Higher Productivity',
                      'Lower Operating Cost',
                      'Better Resource Utilization',
                    ].map((point) => (
                      <div key={point} className="flex items-center gap-2 text-[11px] sm:text-xs font-medium text-white/95">
                        <span className="w-4 h-4 rounded-full bg-[#10B981]/25 border border-[#6EE7B7]/40 flex items-center justify-center shrink-0">
                          <Check className="w-2.5 h-2.5 text-[#A7F3D0] stroke-[2.5]" />
                        </span>
                        <span className="truncate">{point}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>

        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════
          C. CAPABILITY METRICS STRIP — Factual / Descriptive Only
          ═══════════════════════════════════════════════════════ */}
      <section className="w-full bg-white border-b border-[#E2E7E4]" aria-label="Platform capabilities">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10">
          <div className="grid grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 lg:divide-x divide-[#E6EBE8]">
            {capabilityStripItems.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.label}
                  title={item.title}
                  className="flex items-center gap-3.5 px-3 sm:px-5 py-3.5 lg:py-4 lg:first:pl-0 lg:last:pr-0"
                >
                  <div className="w-10 h-10 rounded-xl bg-[#EFF5F3] border border-[#DCE6E1] flex items-center justify-center shrink-0">
                    <Icon className="w-5 h-5 text-[#0F5C4E]" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-sm sm:text-base font-extrabold text-[#141816] leading-tight">
                      {item.primary}
                    </div>
                    <div className="text-xs text-[#525B58] font-medium mt-0.5 truncate">
                      {item.label}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════
          D. EXPLORE OUR SOLUTIONS — 5 Interactive Photo Categories
          ═══════════════════════════════════════════════════════ */}
      <section id="solutions-section" className="w-full bg-[#F7F7F4]">
        <div className="max-w-[1440px] mx-auto px-5 sm:px-8 lg:px-10 pt-6 sm:pt-7 pb-4 sm:pb-5">
          {/* Header Row */}
          <div className="flex items-center justify-between gap-4 mb-4">
            <h2 className="text-lg sm:text-xl lg:text-[22px] font-extrabold text-[#141816] tracking-tight">
              Explore Our Solutions
            </h2>

            <button
              type="button"
              onClick={() => openSolutionsModal('All Solutions')}
              className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-[#0F5C4E] hover:text-[#084236] min-h-[44px] px-2 cursor-pointer transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E] rounded-lg"
            >
              <span>View All Solutions</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>

          {/* 5 Category Cards Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-6 lg:grid-cols-5 gap-3 xl:gap-4">
            {SOLUTION_CATEGORIES.map((cat, idx) => {
              const Icon = cat.icon;
              const isSelected = isSolutionsModalOpen && selectedCategory === cat.filter;
              const spanClasses =
                idx === 4
                  ? 'sm:col-span-2 md:col-span-3 lg:col-span-1'
                  : idx < 3
                  ? 'md:col-span-2 lg:col-span-1'
                  : 'md:col-span-3 lg:col-span-1';
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => openSolutionsModal(cat.filter)}
                  style={{
                    backgroundColor: cat.bgTint,
                    borderColor: isSelected ? '#0F5C4E' : cat.borderTint,
                  }}
                  className={`group relative overflow-hidden rounded-xl border text-left p-4 min-h-[126px] sm:min-h-[134px] flex flex-col justify-between transition-all duration-200 hover:shadow-sm cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E] ${spanClasses} ${
                    isSelected ? 'ring-2 ring-[#0F5C4E]' : ''
                  }`}
                >
                  {/* Right-Side Cropped Industrial Photography */}
                  <img
                    src={cat.image}
                    alt={cat.title}
                    className="absolute inset-y-0 right-0 w-[56%] h-full object-cover pointer-events-none transition-transform duration-300 group-hover:scale-105"
                    loading="lazy"
                  />

                  {/* Smooth Horizontal Mask Blending Photo into Card Tone */}
                  <div
                    className="absolute inset-0 pointer-events-none"
                    style={{
                      background: `linear-gradient(90deg, ${cat.bgTint} 0%, ${cat.bgTint} 44%, rgba(255,255,255,0) 100%)`,
                    }}
                  />

                  {/* Card Content */}
                  <div className="relative z-10 flex flex-col items-start max-w-[70%]">
                    <div className="w-8 h-8 rounded-lg bg-white border border-[#DDE3E0] flex items-center justify-center shadow-2xs mb-2.5">
                      <Icon className="w-4 h-4 text-[#0F5C4E]" />
                    </div>
                    <h3 className="text-[13px] xl:text-sm font-bold text-[#141816] group-hover:text-[#0B5546] leading-snug transition-colors">
                      {cat.title}
                    </h3>
                    <p className="text-[11px] xl:text-[11.5px] text-[#4E5954] leading-snug mt-1 line-clamp-3">
                      {cat.description}
                    </p>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </section>

      {/* ═══════════════════════════════════════════════════════
          E. AI CONSULTATION CTA — Prominent Dark Forest Banner
          ═══════════════════════════════════════════════════════ */}
      <section className="w-full bg-[#F7F7F4]">
        <div className="max-w-[1440px] mx-auto px-5 sm:px-8 lg:px-10 pb-7 sm:pb-8">
          <div
            className="relative overflow-hidden rounded-2xl px-5 sm:px-7 lg:px-8 py-4 sm:py-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border border-[#0B4D3B]"
            style={{
              background: 'linear-gradient(95deg, #063327 0%, #0B4635 55%, #07382B 100%)',
            }}
          >
            {/* Subtle Architectural Curve Background */}
            <svg
              className="absolute right-0 inset-y-0 h-full w-1/2 pointer-events-none opacity-20"
              viewBox="0 0 600 120"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <path
                d="M0 110 C180 120 260 20 440 45 C520 55 565 25 600 10 L600 120 L0 120 Z"
                fill="#10B981"
              />
            </svg>

            {/* Left Text Block */}
            <div className="relative z-10 flex items-start sm:items-center gap-3.5">
              <div className="w-10 h-10 rounded-xl bg-white/10 border border-white/15 flex items-center justify-center shrink-0">
                <Sparkles className="w-5 h-5 text-[#6EE7B7]" />
              </div>
              <div>
                <h2 className="text-base sm:text-lg font-bold text-white leading-snug">
                  Have an industrial challenge?
                </h2>
                <p className="text-xs sm:text-sm text-white/80 mt-0.5 leading-relaxed max-w-2xl">
                  Describe your requirement and get an AI-powered solution, product recommendation and next steps.
                </p>
              </div>
            </div>

            {/* Right CTA Button */}
            <button
              type="button"
              onClick={onStartConsultation}
              className="relative z-10 inline-flex items-center justify-center gap-2 px-6 py-3 min-h-[48px] rounded-xl bg-white hover:bg-[#EFF5F3] text-[#073326] text-sm font-bold shadow-xs transition-colors whitespace-nowrap cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-white shrink-0 w-full sm:w-auto"
            >
              <span>Ask CALDIM AI</span>
              <ArrowRight className="w-4 h-4 text-[#0B5546]" />
            </button>
          </div>
        </div>
      </section>

      {/* Clean Sticky Enterprise Footer */}
      <footer className="sticky bottom-0 z-30 mt-auto shrink-0 border-t border-[#DDE2DE] bg-[#F7F7F4]/95 backdrop-blur-xs shadow-[0_-1px_8px_rgba(20,24,22,0.04)] px-5 sm:px-8 lg:px-10 py-3.5 text-xs text-[#5E6864]">
        <div className="max-w-[1440px] mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>{brandName}</span>
          <span className="text-[11px]">{expoName} — Autonomous Business Advisory System</span>
        </div>
      </footer>

      {/* ═══════════════════════════════════════════════════════
          SOLUTIONS EXPLORER MODAL — Triggered On-Demand Only
          ═══════════════════════════════════════════════════════ */}
      {isSolutionsModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-[#141816]/50 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setIsSolutionsModalOpen(false);
          }}
        >
          <div className="bg-white border border-[#DCE2DE] rounded-2xl max-w-5xl w-full max-h-[88vh] flex flex-col overflow-hidden shadow-2xl">
            <div className="px-6 py-4 border-b border-[#E2E7E4] flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <span className="w-5 h-[2.5px] bg-[#0F5C4E] rounded-full" aria-hidden="true" />
                  <h2 className="text-base sm:text-lg font-extrabold text-[#141816] tracking-tight">
                    {selectedCategory === 'All Solutions'
                      ? 'CALDIM Solution Platforms'
                      : `${selectedCategory} Platforms`}
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setIsSolutionsModalOpen(false)}
                  aria-label="Close solutions explorer"
                  className="lg:hidden w-10 h-10 rounded-xl bg-[#F2F4F3] hover:bg-[#E4E8E6] text-[#525B58] hover:text-[#141816] flex items-center justify-center transition-colors cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="flex items-center gap-2 overflow-x-auto pb-1 lg:pb-0 scrollbar-none">
                {FILTER_PILLS.map((pill) => {
                  const active = selectedCategory === pill;
                  return (
                    <button
                      key={pill}
                      type="button"
                      onClick={() => setSelectedCategory(pill)}
                      className={`px-3.5 py-2 min-h-[40px] rounded-xl text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
                        active
                          ? 'bg-[#0B5546] text-white shadow-2xs'
                          : 'bg-[#F7F7F4] hover:bg-[#EDF2EF] text-[#37413E] border border-[#DCE2DE]'
                      }`}
                    >
                      {pill}
                    </button>
                  );
                })}
                <button
                  type="button"
                  onClick={() => setIsSolutionsModalOpen(false)}
                  aria-label="Close solutions explorer"
                  className="hidden lg:flex w-10 h-10 shrink-0 rounded-xl bg-[#F2F4F3] hover:bg-[#E4E8E6] text-[#525B58] hover:text-[#141816] items-center justify-center transition-colors cursor-pointer ml-1"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-6">
              {loading ? (
                <div className="py-16 text-center text-sm text-[#525B58] flex items-center justify-center gap-2.5">
                  <span className="w-5 h-5 border-2 border-[#0F5C4E] border-t-transparent rounded-full animate-spin" />
                  <span>Loading platforms...</span>
                </div>
              ) : filteredProducts.length === 0 ? (
                <div className="py-14 px-6 rounded-2xl bg-[#F7F7F4] border border-[#E2E7E4] text-center space-y-3">
                  <p className="text-sm font-semibold text-[#141816]">
                    No platforms currently matched "{selectedCategory}".
                  </p>
                  <button
                    type="button"
                    onClick={() => setSelectedCategory('All Solutions')}
                    className="px-5 py-2.5 min-h-[44px] rounded-xl bg-[#0B5546] text-white text-xs font-semibold cursor-pointer"
                  >
                    Show All Platforms
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {filteredProducts.map((prod) => (
                    <div
                      key={prod.id}
                      onClick={() => {
                        setIsSolutionsModalOpen(false);
                        setSelectedProduct(prod);
                      }}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          setIsSolutionsModalOpen(false);
                          setSelectedProduct(prod);
                        }
                      }}
                      role="button"
                      tabIndex={0}
                      className="bg-[#FAFBFA] hover:bg-white rounded-xl border border-[#DFE5E2] hover:border-[#0F5C4E]/45 p-5 flex flex-col justify-between transition-all duration-200 cursor-pointer group hover:shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E]"
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <span className="inline-block px-3 py-1 rounded-md text-[11px] font-semibold bg-[#EDF5F1] text-[#0F5C4E]">
                            {prod.category}
                          </span>
                          <span className="text-[11px] font-semibold uppercase tracking-wide text-[#5E6864]">
                            {prod.maturity === 'ga' ? 'Production Ready' : prod.maturity}
                          </span>
                        </div>

                        <h3 className="text-base font-bold text-[#141816] group-hover:text-[#0B5546] transition-colors mt-3 leading-snug">
                          {prod.name}
                        </h3>

                        <p className="text-xs text-[#525B58] mt-1.5 leading-relaxed line-clamp-2">
                          {prod.tagline || prod.description}
                        </p>

                        {prod.capabilities && prod.capabilities.length > 0 && (
                          <div className="pt-3.5 mt-3.5 border-t border-[#E6EBE8] space-y-2">
                            {prod.capabilities.slice(0, 3).map((cap) => (
                              <div key={cap.id} className="flex items-center gap-2 text-xs text-[#2B3330] font-medium">
                                <span className="w-4 h-4 rounded-full bg-[#EDF5F1] text-[#0F5C4E] flex items-center justify-center shrink-0">
                                  <Check className="w-2.5 h-2.5 stroke-[2.5]" />
                                </span>
                                <span className="truncate">{cap.name}</span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>

                      <div className="pt-3.5 mt-3.5 border-t border-[#E6EBE8] flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-[#0F5C4E] inline-flex items-center gap-1.5 min-h-[36px] group-hover:translate-x-0.5 transition-transform">
                          <span>View Architecture &amp; Modules</span>
                          <ArrowRight className="w-3.5 h-3.5" />
                        </span>
                        {onOpenProductChat && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              setIsSolutionsModalOpen(false);
                              onOpenProductChat(prod);
                            }}
                            onKeyDown={(e) => e.stopPropagation()}
                            aria-label={`Chat about ${prod.name}`}
                            title={`Chat about ${prod.name}`}
                            className="shrink-0 inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-lg border border-[#0F5C4E]/35 bg-white text-xs font-semibold text-[#0B5546] hover:bg-[#EDF5F1] cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0F5C4E]"
                          >
                            <MessageSquare className="w-3.5 h-3.5" />
                            <span>Chat</span>
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ═══════════════════════════════════════════════════════
          PRODUCT DETAIL MODAL
          ═══════════════════════════════════════════════════════ */}
      {selectedProduct && (
        <div
          className="fixed inset-0 z-50 bg-[#141816]/50 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedProduct(null);
          }}
        >
          <div className="bg-white border border-[#DCE2DE] rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 md:p-8 space-y-6 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="px-3 py-1 rounded-md text-[11px] font-semibold bg-[#EDF5F1] text-[#0F5C4E]">
                  {selectedProduct.category}
                </span>
                <h3 className="text-xl font-bold text-[#141816] mt-2">{selectedProduct.name}</h3>
                {selectedProduct.tagline && (
                  <p className="text-xs text-[#0F5C4E] font-medium mt-0.5">{selectedProduct.tagline}</p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setSelectedProduct(null)}
                aria-label="Close modal"
                className="w-11 h-11 min-w-[44px] min-h-[44px] rounded-xl bg-[#F2F4F3] hover:bg-[#E4E8E6] text-[#525B58] hover:text-[#141816] flex items-center justify-center transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-sm text-[#414A47] leading-relaxed">
              {selectedProduct.description}
            </p>

            {selectedProduct.capabilities && selectedProduct.capabilities.length > 0 && (
              <div className="space-y-2.5">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[#141816]">
                  Catalogued System Modules
                </h4>
                <div className="space-y-2">
                  {selectedProduct.capabilities.map((cap) => (
                    <div key={cap.id} className="p-3.5 rounded-xl bg-[#FAFBFA] border border-[#E2E7E4] space-y-1">
                      <div className="flex items-center gap-2 text-xs font-bold text-[#141816]">
                        <CheckCircle2 className="w-4 h-4 text-[#0F5C4E] shrink-0" />
                        <span>{cap.name}</span>
                      </div>
                      <p className="text-xs text-[#525B58] pl-6">{cap.description}</p>
                      {cap.limitations && (
                        <p className="text-[11px] text-[#9A5D12] pl-6 font-medium">
                          Boundary note: {cap.limitations}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selectedProduct.client_references && selectedProduct.client_references.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-[#141816]">
                  Approved Industrial Deployments
                </h4>
                <div className="flex flex-wrap gap-2">
                  {selectedProduct.client_references.map((ref, idx) => (
                    <span
                      key={idx}
                      className="px-3 py-1.5 rounded-lg bg-[#F4F6F5] text-xs text-[#2B3330] border border-[#DCE2DE] font-medium"
                    >
                      {ref}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="pt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#E2E7E4]">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setSelectedProduct(null);
                    onStartConsultation();
                  }}
                  className="inline-flex items-center gap-2 px-5 py-3 min-h-[44px] rounded-xl text-sm font-semibold bg-[#0B5546] hover:bg-[#084236] text-white transition-colors cursor-pointer"
                >
                  <MessageSquare className="w-4 h-4" />
                  <span>Analyze Fit for My Company</span>
                </button>
                {(() => {
                  const websiteUrl = resolveProductWebsiteUrl(selectedProduct, selectedProduct.name);
                  if (!websiteUrl) return null;
                  return (
                    <a
                      href={websiteUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 px-4 py-2.5 min-h-[44px] rounded-xl text-sm font-semibold border border-[#DDE2DE] bg-white hover:bg-[#F0F2EF] text-[#191D1B] transition-colors"
                    >
                      <span>Product Page</span>
                      <ExternalLink className="w-4 h-4" />
                    </a>
                  );
                })()}
              </div>
              <button
                type="button"
                onClick={() => setSelectedProduct(null)}
                className="px-4 py-2.5 min-h-[44px] rounded-xl text-sm font-semibold text-[#525B58] hover:text-[#141816] transition-colors cursor-pointer"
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
