import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Bell,
  Calendar,
  ChevronDown,
  LayoutGrid,
  MessageSquare,
  TrendingUp,
  BookOpen,
  LogOut,
  CheckCheck,
  AlertCircle,
  Mail,
  ShieldCheck,
  Menu,
  X,
} from 'lucide-react';
import caldimLogoWhite from '../assets/caldim_logo_white.png';
import { api } from '../services/api';

interface AdminNotificationItem {
  id: string;
  category: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

interface NavbarProps {
  currentTab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge';
  onSelectTab: (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => void;
  onResetKiosk: () => void;
  activeVisitorName?: string;
  expoDayNumber?: number;
  expoName?: string;
  isSidebarOpen?: boolean;
  onToggleSidebar?: () => void;
}

/**
 * Single Global Application Header for CALDIM IntelliSolve AI.
 * Houses primary branding, expo identity, consultation status, real admin notifications,
 * and account/route navigation so page-level headers never duplicate global chrome.
 */
export const Navbar: React.FC<NavbarProps> = ({
  currentTab,
  onSelectTab,
  onResetKiosk,
  activeVisitorName,
  expoDayNumber = 1,
  expoName = 'PSG Alumni Expo 2026',
  isSidebarOpen = false,
  onToggleSidebar,
}) => {
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const [isNotifOpen, setIsNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<AdminNotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifError, setNotifError] = useState<string | null>(null);

  const dropdownRef = useRef<HTMLDivElement>(null);
  const notifRef = useRef<HTMLDivElement>(null);

  const loadNotifications = useCallback(async () => {
    try {
      const res = await api.getDashboardNotifications();
      if (res) {
        setNotifications(res.notifications || []);
        setUnreadCount(res.unread_count || 0);
        setNotifError(null);
      }
    } catch {
      setNotifError('Unable to load live alerts');
    }
  }, []);

  useEffect(() => {
    if (currentTab === 'dashboard' || currentTab === 'knowledge') {
      loadNotifications();
      const timer = window.setInterval(loadNotifications, 45000);
      return () => window.clearInterval(timer);
    }
  }, [currentTab, loadNotifications]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setIsDropdownOpen(false);
      }
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) {
        setIsNotifOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleMarkRead = async (id: string) => {
    try {
      await api.markNotificationRead(id);
      loadNotifications();
    } catch (err) {
      console.error('Failed to mark notification read:', err);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await api.markAllNotificationsRead();
      loadNotifications();
    } catch (err) {
      console.error('Failed to mark all notifications read:', err);
    }
  };

  const isAdminView = currentTab === 'dashboard' || currentTab === 'knowledge';
  const profileLabel = isAdminView
    ? activeVisitorName || 'Admin (CALDIM)'
    : activeVisitorName || 'Expo Delegate';
  const avatarInitial = profileLabel.trim().charAt(0).toUpperCase() || 'A';

  return (
    <header className="sticky top-0 h-16 w-full bg-gradient-to-r from-[#05291E] via-[#0A4131] to-[#0D513E] border-b border-white/10 px-3 sm:px-5 lg:px-6 flex items-center justify-between shrink-0 z-40 select-none overflow-visible">
      {/* Subtle Flowing Emerald Wave Texture matching enterprise header system */}
      <svg
        aria-hidden="true"
        viewBox="0 0 1200 80"
        preserveAspectRatio="none"
        className="absolute inset-0 w-full h-full pointer-events-none opacity-35"
      >
        <path
          d="M360 74 C 600 18, 840 84, 1200 16"
          fill="none"
          stroke="#34A37E"
          strokeWidth="1.5"
        />
        <path
          d="M490 78 C 710 34, 930 66, 1200 40"
          fill="none"
          stroke="#5CD0A8"
          strokeWidth="1"
          opacity="0.6"
        />
      </svg>

      {/* Left: Mobile Sidebar Trigger (Admin), Official CALDIM Logo, Product & Descriptor */}
      <div className="flex items-center gap-2.5 sm:gap-3.5 relative z-10 min-w-0">
        {currentTab === 'dashboard' && onToggleSidebar && (
          <button
            type="button"
            onClick={onToggleSidebar}
            aria-label={isSidebarOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="lg:hidden w-11 h-11 rounded-lg bg-white/10 hover:bg-white/20 text-white flex items-center justify-center transition-colors cursor-pointer shrink-0"
          >
            {isSidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        )}

        <button
          type="button"
          onClick={() => onSelectTab('showcase')}
          className="flex items-center gap-2 shrink-0 cursor-pointer focus:outline-none group"
          title="Return to CALDIM Solutions Showcase"
        >
          <img
            src={caldimLogoWhite}
            alt="CALDIM"
            className="h-6 sm:h-7 w-auto object-contain"
          />
          <span className="font-extrabold text-base sm:text-lg text-white tracking-tight">
            CALDIM
          </span>
        </button>

        <div className="h-6 w-px bg-white/25 mx-0.5 hidden sm:block shrink-0" />

        <div className="hidden sm:flex flex-col min-w-0">
          <span className="text-xs sm:text-sm font-bold text-white leading-tight truncate">
            IntelliSolve AI
          </span>
          <span className="text-[10.5px] sm:text-[11px] text-white/75 leading-tight truncate">
            Industrial Technology &amp; Operations Advisor
          </span>
        </div>
      </div>

      {/* Right: Expo Identity, Live Consultation Pill, Notifications, Profile Dropdown */}
      <div className="flex items-center gap-1.5 sm:gap-2.5 relative z-10 shrink-0">
        {/* Expo Event Identity */}
        <div
          className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/10 border border-white/15 text-white text-xs font-medium"
          title={`Active Exhibition Day ${expoDayNumber}`}
        >
          <Calendar className="w-3.5 h-3.5 text-[#7AE0BC] shrink-0" />
          <span className="whitespace-nowrap">{expoName}</span>
        </div>

        {/* Live Consultation Status Action */}
        <button
          type="button"
          onClick={() => onSelectTab('consultation')}
          className="hidden sm:flex items-center gap-2 px-3 py-1.5 min-h-[36px] rounded-lg bg-[#14654C] hover:bg-[#19785B] border border-[#34A37E]/50 text-[#E6F9EE] text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap"
          title="Open Live Consultation Workspace"
        >
          <span className="w-2 h-2 rounded-full bg-[#52DFAA] animate-pulse shrink-0" />
          <span>Live Consultation</span>
        </button>

        {/* Global Notifications Popover */}
        <div className="relative" ref={notifRef}>
          <button
            type="button"
            onClick={() => {
              const next = !isNotifOpen;
              setIsNotifOpen(next);
              if (next && isAdminView) loadNotifications();
            }}
            aria-label="System notifications"
            className="w-11 h-11 rounded-full text-white/90 hover:text-white hover:bg-white/12 flex items-center justify-center transition-colors relative cursor-pointer"
          >
            <Bell className="w-4 h-4" />
            {unreadCount > 0 && (
              <span className="min-w-[18px] h-[18px] px-1 rounded-full bg-[#4CD6A2] text-[#04241A] text-[10px] font-bold flex items-center justify-center absolute top-1.5 right-1.5 border border-[#05291E]">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          {isNotifOpen && (
            <div className="absolute right-0 top-13 w-80 sm:w-96 bg-white border border-[#DDE2DE] rounded-xl shadow-xl z-50 overflow-hidden text-[#191D1B]">
              <div className="px-4 py-3 border-b border-[#E8ECE9] flex items-center justify-between bg-[#F7F9F7]">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-[#191D1B]">Notifications &amp; Alerts</span>
                  {unreadCount > 0 && (
                    <span className="px-2 py-0.5 rounded-md bg-[#E8F5EE] text-[#0B5A42] text-[10px] font-bold">
                      {unreadCount} unread
                    </span>
                  )}
                </div>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={handleMarkAllRead}
                    className="text-[11px] font-semibold text-[#0E644C] hover:underline flex items-center gap-1 cursor-pointer"
                  >
                    <CheckCheck className="w-3.5 h-3.5" />
                    <span>Mark all read</span>
                  </button>
                )}
              </div>

              <div className="max-h-80 overflow-y-auto divide-y divide-[#EEF2EE]">
                {notifError ? (
                  <div className="p-4 text-xs text-[#9B2C2C] flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 shrink-0" />
                    <span>{notifError}</span>
                  </div>
                ) : notifications.length === 0 ? (
                  <div className="p-6 text-center text-xs text-[#5E6763]">
                    {isAdminView
                      ? 'No operational alerts at this time.'
                      : `PSG Alumni Expo 2026 — Day ${expoDayNumber} active.`}
                  </div>
                ) : (
                  notifications.map((n) => (
                    <div
                      key={n.id}
                      className={`p-3.5 transition-colors flex items-start justify-between gap-2.5 ${
                        n.is_read ? 'bg-white' : 'bg-[#F3FAF6]'
                      }`}
                    >
                      <div className="flex items-start gap-2.5 min-w-0">
                        <div className="w-7 h-7 rounded-lg bg-[#E8F4ED] text-[#0B5A42] flex items-center justify-center shrink-0 mt-0.5">
                          {n.category === 'email' ? (
                            <Mail className="w-3.5 h-3.5" />
                          ) : n.category === 'api_quota' ? (
                            <AlertCircle className="w-3.5 h-3.5 text-[#94560E]" />
                          ) : (
                            <ShieldCheck className="w-3.5 h-3.5" />
                          )}
                        </div>
                        <div className="min-w-0">
                          <div className="text-xs font-semibold text-[#191D1B] leading-snug">
                            {n.title}
                          </div>
                          <p className="text-[11px] text-[#5E6763] mt-0.5 leading-relaxed">
                            {n.message}
                          </p>
                          <div className="text-[10px] text-[#7A847F] mt-1">{n.created_at}</div>
                        </div>
                      </div>
                      {!n.is_read && (
                        <button
                          type="button"
                          onClick={() => handleMarkRead(n.id)}
                          className="text-[10px] font-semibold text-[#0E644C] hover:underline shrink-0 cursor-pointer py-1"
                        >
                          Mark read
                        </button>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* Profile & Account Navigation Dropdown */}
        <div className="relative" ref={dropdownRef}>
          <button
            type="button"
            onClick={() => setIsDropdownOpen((o) => !o)}
            className="min-h-[44px] flex items-center gap-2 pl-1.5 pr-2.5 py-1 rounded-full bg-white/10 hover:bg-white/18 border border-white/15 transition-colors cursor-pointer"
          >
            <div className="w-8 h-8 rounded-full bg-white text-[#0B3D2E] flex items-center justify-center font-bold text-xs shrink-0">
              {avatarInitial}
            </div>
            <span className="text-xs font-semibold text-white max-w-[130px] md:max-w-[180px] truncate hidden sm:inline">
              {profileLabel}
            </span>
            <ChevronDown className="w-3.5 h-3.5 text-white/80 shrink-0" />
          </button>

          {isDropdownOpen && (
            <div className="absolute right-0 top-13 w-64 bg-white border border-[#DDE2DE] rounded-xl shadow-xl p-2 z-50 text-[#191D1B]">
              <div className="p-3 border-b border-[#EEF1EE] bg-[#F6F8F6] rounded-lg mb-1.5">
                <div className="font-bold text-xs text-[#191D1B] truncate">{profileLabel}</div>
                <div className="text-[11px] text-[#5E6763] mt-0.5">
                  {isAdminView
                    ? `Expo Operations Admin • Day ${expoDayNumber}`
                    : `Session Day ${expoDayNumber}`}
                </div>
              </div>

              <div className="space-y-0.5">
                <button
                  type="button"
                  onClick={() => {
                    setIsDropdownOpen(false);
                    onSelectTab('showcase');
                  }}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold rounded-lg text-left transition-colors cursor-pointer ${
                    currentTab === 'showcase'
                      ? 'bg-[#E8F4ED] text-[#05291E]'
                      : 'text-[#3F4844] hover:bg-[#F3F6F3] hover:text-[#191D1B]'
                  }`}
                >
                  <LayoutGrid className="w-4 h-4 text-[#0E644C]" />
                  <span>Product Showcase</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setIsDropdownOpen(false);
                    onSelectTab('consultation');
                  }}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold rounded-lg text-left transition-colors cursor-pointer ${
                    currentTab === 'consultation'
                      ? 'bg-[#E8F4ED] text-[#05291E]'
                      : 'text-[#3F4844] hover:bg-[#F3F6F3] hover:text-[#191D1B]'
                  }`}
                >
                  <MessageSquare className="w-4 h-4 text-[#0E644C]" />
                  <span>Live Consultation</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setIsDropdownOpen(false);
                    onSelectTab('dashboard');
                  }}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold rounded-lg text-left transition-colors cursor-pointer ${
                    currentTab === 'dashboard'
                      ? 'bg-[#E8F4ED] text-[#05291E]'
                      : 'text-[#3F4844] hover:bg-[#F3F6F3] hover:text-[#191D1B]'
                  }`}
                >
                  <TrendingUp className="w-4 h-4 text-[#0E644C]" />
                  <span>Command Center</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setIsDropdownOpen(false);
                    onSelectTab('knowledge');
                  }}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold rounded-lg text-left transition-colors cursor-pointer ${
                    currentTab === 'knowledge'
                      ? 'bg-[#E8F4ED] text-[#05291E]'
                      : 'text-[#3F4844] hover:bg-[#F3F6F3] hover:text-[#191D1B]'
                  }`}
                >
                  <BookOpen className="w-4 h-4 text-[#0E644C]" />
                  <span>Knowledge Base Admin</span>
                </button>
              </div>

              {activeVisitorName && (
                <>
                  <div className="h-px bg-[#EEF1EE] my-1.5" />
                  <button
                    type="button"
                    onClick={() => {
                      setIsDropdownOpen(false);
                      onResetKiosk();
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-[#B43C3C] hover:bg-[#FDF0F0] rounded-lg text-left transition-colors cursor-pointer"
                  >
                    <LogOut className="w-4 h-4" />
                    <span>End Session &amp; Reset Kiosk</span>
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
