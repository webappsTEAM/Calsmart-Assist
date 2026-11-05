import React, { useState } from 'react';
import { 
  Sparkles,
  Bell,
  ChevronDown,
  RotateCcw,
  User,
  LayoutGrid,
  MessageSquare,
  TrendingUp,
  BookOpen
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
    <header className="sticky top-0 z-40 bg-white border-b border-[#DDE2DE] px-4 lg:px-8 py-2.5 transition-colors">
      <div className="max-w-[1600px] mx-auto flex items-center justify-between gap-4">
        {/* Left: Brand Identity matching reference image */}
        <div 
          className="flex items-center gap-3 cursor-pointer select-none shrink-0" 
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

          <div className="h-5 w-[1px] bg-[#DDE2DE]"></div>

          {/* Spark Icon & IntelliSolve AI with Advisor Subtitle */}
          <div className="flex items-center gap-2">
            <div className="w-6 h-6 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <Sparkles className="w-3.5 h-3.5 text-[#126D65]" />
            </div>
            <div>
              <div className="text-sm font-bold text-[#191D1B] leading-none">
                IntelliSolve AI
              </div>
              <div className="text-[10px] text-[#68716D] font-medium leading-tight mt-0.5 hidden sm:block">
                Your Industrial Technology & Operations Advisor
              </div>
            </div>
          </div>
        </div>

        {/* Center: Expo Badge & Live Consultation Pulse Indicator */}
        <div className="hidden md:flex items-center gap-3">
          <div className="px-3 py-1 rounded-full bg-[#F7F7F4] border border-[#DDE2DE] text-xs font-semibold text-[#191D1B]">
            PSG Alumni Expo 2026
          </div>

          <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#E8F8F0] border border-emerald-200 text-xs font-semibold text-emerald-800">
            <span className="w-2 h-2 rounded-full bg-[#16A34A] animate-pulse"></span>
            <span>Live Consultation</span>
          </div>
        </div>

        {/* Right: Industrial Skyline Illustration, Notification Bell & Visitor Profile */}
        <div className="flex items-center gap-3 shrink-0">
          {/* Industrial Silhouette artwork in header background */}
          <div className="hidden xl:block opacity-60">
            <svg className="w-28 h-7 text-[#126D65]" viewBox="0 0 120 28" fill="currentColor">
              <path d="M0 28V20L10 16V28H20V12L28 16V28H40V8L46 10V28H60V14L70 18V28H85V10L95 15V28H120V28H0Z" opacity="0.3" />
              <rect x="23" y="4" width="2" height="8" opacity="0.4" />
              <rect x="42" y="2" width="2" height="6" opacity="0.4" />
              <rect x="88" y="4" width="2" height="6" opacity="0.4" />
            </svg>
          </div>

          {/* Notification Bell */}
          <div className="relative">
            <button
              type="button"
              className="w-8 h-8 rounded-full border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] flex items-center justify-center text-[#68716D] transition-colors"
              title="Notifications"
            >
              <Bell className="w-4 h-4" />
            </button>
            <span className="absolute top-0 right-0 w-2 h-2 rounded-full bg-[#126D65] ring-2 ring-white"></span>
          </div>

          {/* Visitor Profile Pill with Dropdown */}
          <div className="relative">
            <button
              onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
              className="flex items-center gap-2 pl-1.5 pr-2.5 py-1 rounded-full border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] transition-all shadow-2xs"
            >
              <div className="w-7 h-7 rounded-full bg-[#126D65] text-white flex items-center justify-center font-bold text-xs">
                {activeVisitorName ? activeVisitorName.charAt(0).toUpperCase() : 'M'}
              </div>
              <span className="text-xs font-bold text-[#191D1B] max-w-[120px] sm:max-w-[160px] truncate">
                {activeVisitorName || 'MANIKANDAN R K'}
              </span>
              <ChevronDown className="w-3.5 h-3.5 text-[#68716D]" />
            </button>

            {isUserMenuOpen && (
              <div className="absolute right-0 mt-2 w-56 bg-white border border-[#DDE2DE] rounded-2xl shadow-xl p-2 z-50 animate-in fade-in zoom-in-95 duration-100">
                <div className="px-3 py-2 border-b border-[#DDE2DE] text-xs">
                  <div className="font-bold text-[#191D1B] truncate">{activeVisitorName || 'MANIKANDAN R K'}</div>
                  <div className="text-[11px] text-[#68716D] mt-0.5">Session Day {expoDayNumber} • PSG Alumni Expo</div>
                </div>

                <div className="py-1">
                  <button
                    onClick={() => {
                      setIsUserMenuOpen(false);
                      onSelectTab('showcase');
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-[#191D1B] hover:bg-[#F0F2EF] transition-colors"
                  >
                    <LayoutGrid className="w-3.5 h-3.5 text-[#126D65]" />
                    <span>Product Showcase</span>
                  </button>

                  <button
                    onClick={() => {
                      setIsUserMenuOpen(false);
                      onSelectTab('dashboard');
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-[#191D1B] hover:bg-[#F0F2EF] transition-colors"
                  >
                    <TrendingUp className="w-3.5 h-3.5 text-[#126D65]" />
                    <span>Command Center</span>
                  </button>
                </div>

                <div className="pt-1 border-t border-[#DDE2DE]">
                  <button
                    onClick={() => {
                      setIsUserMenuOpen(false);
                      onResetKiosk();
                    }}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-rose-600 hover:bg-rose-50 transition-colors"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    <span>Reset Kiosk Session</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
