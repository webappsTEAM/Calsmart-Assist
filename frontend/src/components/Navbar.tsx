import React, { useState } from 'react';
import { 
  LayoutGrid, 
  MessageSquare, 
  TrendingUp, 
  BookOpen, 
  Calendar, 
  RotateCcw,
  User,
  ChevronDown
} from 'lucide-react';

interface NavbarProps {
  currentTab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge';
  onSelectTab: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
  onResetKiosk: () => void;
  activeVisitorName?: string;
  expoDayNumber?: number;
}

export const Navbar: React.FC<NavbarProps> = ({
  currentTab,
  onSelectTab,
  onResetKiosk,
  activeVisitorName,
  expoDayNumber = 1
}) => {
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 bg-white border-b border-[#DDE2DE] px-4 lg:px-8 py-3 transition-colors">
      <div className="max-w-7xl mx-auto flex items-center justify-between">
        {/* Left: Brand Identity matching reference image */}
        <div 
          className="flex items-center gap-3 cursor-pointer select-none" 
          onClick={() => onSelectTab('showcase')}
        >
          {/* CALDIM Angled Bars Mark & Wordmark */}
          <div className="flex items-center gap-2">
            <svg width="22" height="20" viewBox="0 0 24 22" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M4 20L10 2H6L0 20H4Z" fill="#126D65" />
              <path d="M12 20L18 2H14L8 20H12Z" fill="#126D65" />
            </svg>
            <span className="font-extrabold text-xl tracking-tight text-[#191D1B]">CALDIM</span>
          </div>

          <div className="h-4 w-[1px] bg-[#DDE2DE]"></div>

          <div className="px-2.5 py-0.5 rounded-md border border-[#DDE2DE] bg-white text-[11px] font-semibold text-[#191D1B] tracking-wide">
            IntelliSolve AI
          </div>
        </div>

        {/* Center: Global Navigation with clean text + stroke icons */}
        <nav className="hidden md:flex items-center gap-1.5 text-xs font-semibold">
          <button
            onClick={() => onSelectTab('showcase')}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg transition-all ${
              currentTab === 'showcase'
                ? 'text-[#126D65] bg-[#E8F2F0] border border-[#126D65]/20 font-bold'
                : 'text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
            }`}
          >
            <LayoutGrid className="w-3.5 h-3.5" />
            Showcase
          </button>

          <button
            onClick={() => onSelectTab('consultation')}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg transition-all ${
              currentTab === 'consultation'
                ? 'text-[#126D65] bg-[#E8F2F0] border border-[#126D65]/20 font-bold'
                : 'text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
            }`}
          >
            <MessageSquare className="w-3.5 h-3.5" />
            <span>AI Consultation</span>
            <span className="w-1.5 h-1.5 rounded-full bg-[#126D65]"></span>
          </button>

          <button
            onClick={() => onSelectTab('dashboard')}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg transition-all ${
              currentTab === 'dashboard'
                ? 'text-[#126D65] bg-[#E8F2F0] border border-[#126D65]/20 font-bold'
                : 'text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
            }`}
          >
            <TrendingUp className="w-3.5 h-3.5" />
            Command Center
          </button>

          <button
            onClick={() => onSelectTab('knowledge')}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg transition-all ${
              currentTab === 'knowledge'
                ? 'text-[#126D65] bg-[#E8F2F0] border border-[#126D65]/20 font-bold'
                : 'text-[#68716D] hover:text-[#191D1B] hover:bg-[#F0F2EF]'
            }`}
          >
            <BookOpen className="w-3.5 h-3.5" />
            Knowledge Base
          </button>
        </nav>

        {/* Right: Expo Day Badge & Visitor Identity Dropdown */}
        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#DDE2DE] bg-white text-xs font-medium text-[#191D1B]">
            <Calendar className="w-3.5 h-3.5 text-[#126D65]" />
            <span>Expo Day {expoDayNumber}</span>
          </div>

          <div className="relative">
            <button
              onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg hover:bg-[#F0F2EF] text-xs font-semibold text-[#191D1B] transition-colors"
            >
              <User className="w-3.5 h-3.5 text-[#126D65]" />
              <span className="max-w-[150px] truncate">{activeVisitorName || 'MANIKANDAN R K'}</span>
              <ChevronDown className="w-3 h-3 text-[#68716D]" />
            </button>

            {isUserMenuOpen && (
              <div className="absolute right-0 mt-1.5 w-48 bg-white border border-[#DDE2DE] rounded-xl shadow-lg p-1.5 z-50 animate-in fade-in duration-100">
                <div className="px-3 py-2 border-b border-[#DDE2DE] text-[11px] text-[#68716D]">
                  <div className="font-bold text-[#191D1B] truncate">{activeVisitorName || 'MANIKANDAN R K'}</div>
                  <div>PSG Alumni Expo 2026</div>
                </div>
                <button
                  onClick={() => {
                    setIsUserMenuOpen(false);
                    onResetKiosk();
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-rose-700 hover:bg-rose-50 transition-colors mt-1"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Reset Kiosk Session
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
