import React, { useState, useEffect } from 'react';
import { 
  LayoutDashboard, 
  Users, 
  MessageSquare, 
  Briefcase, 
  Code, 
  Mail, 
  BarChart2, 
  Settings, 
  Calendar, 
  RefreshCw, 
  Bell, 
  ChevronDown, 
  RotateCcw,
  Sparkles,
  Building,
  CheckCircle
} from 'lucide-react';
import { api } from '../../services/api';
import type { CommandCenterMetrics } from '../../types';

import { CommandCenterOverview } from './CommandCenterOverview';
import { CommandCenterVisitors } from './CommandCenterVisitors';
import { CommandCenterConversations } from './CommandCenterConversations';
import { CommandCenterLeads } from './CommandCenterLeads';
import { CommandCenterApiUsage } from './CommandCenterApiUsage';
import { CommandCenterEmails } from './CommandCenterEmails';
import { CommandCenterReports } from './CommandCenterReports';
import { CommandCenterExpoConfig } from './CommandCenterExpoConfig';
import { ManageLimitModal } from './ManageLimitModal';
import { VisitorDetailModal } from './VisitorDetailModal';

export const StaffDashboard: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'overview' | 'visitors' | 'conversations' | 'leads' | 'api' | 'email' | 'reports' | 'config'>('overview');
  const [metrics, setMetrics] = useState<CommandCenterMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedDay, setSelectedDay] = useState<number | string>(1);
  const [refreshing, setRefreshing] = useState(false);

  // Modals & Popovers
  const [isManageLimitOpen, setIsManageLimitOpen] = useState(false);
  const [selectedVisitorId, setSelectedVisitorId] = useState<string | null>(null);
  const [isEventMenuOpen, setIsEventMenuOpen] = useState(false);
  const [isDayMenuOpen, setIsDayMenuOpen] = useState(false);
  const [isAdminMenuOpen, setIsAdminMenuOpen] = useState(false);
  const [isNotificationMenuOpen, setIsNotificationMenuOpen] = useState(false);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    loadMetrics();
    loadNotifications();
  }, [selectedDay]);

  const loadNotifications = async () => {
    try {
      const res = await api.getDashboardNotifications();
      if (res) {
        setNotifications(res.notifications || []);
        setUnreadCount(res.unread_count || 0);
      }
    } catch (e) {
      console.error('Failed to load notifications:', e);
    }
  };

  const handleMarkNotificationRead = async (id: string) => {
    try {
      await api.markNotificationRead(id);
      loadNotifications();
    } catch (e) {
      console.error('Failed to mark notification read:', e);
    }
  };

  const handleMarkAllNotificationsRead = async () => {
    try {
      await api.markAllNotificationsRead();
      loadNotifications();
    } catch (e) {
      console.error('Failed to mark all notifications read:', e);
    }
  };

  const loadMetrics = async () => {
    try {
      setRefreshing(true);
      const res = await api.getCommandCenterMetrics(selectedDay);
      if (res) setMetrics(res);
    } catch (e) {
      console.error('Failed to load command center metrics:', e);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  const navItems = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'visitors', label: 'Visitors & Users', icon: Users },
    { id: 'conversations', label: 'Conversations', icon: MessageSquare },
    { id: 'leads', label: 'Leads & Opportunities', icon: Briefcase },
    { id: 'api', label: 'API & Usage', icon: Code },
    { id: 'email', label: 'Email & Notifications', icon: Mail },
    { id: 'reports', label: 'Reports & Exports', icon: BarChart2 },
    { id: 'config', label: 'Expo Configuration', icon: Settings },
  ];

  return (
    <div className="flex flex-col lg:flex-row gap-4 min-h-[calc(100vh-140px)] w-full max-w-[1680px] mx-auto select-none">
      {/* ========================================================================= */}
      {/* 1. LEFT SIDEBAR: Dark Forest Green Nav Panel (Matching Screenshot)         */}
      {/* ========================================================================= */}
      <aside className="w-full lg:w-64 bg-[#0B4A43] text-white rounded-3xl p-5 flex flex-col justify-between shrink-0 shadow-md">
        <div className="space-y-6">
          {/* Sidebar Top: CALDIM Wordmark */}
          <div className="flex items-center gap-2 px-2 py-1">
            <svg width="22" height="20" viewBox="0 0 24 22" fill="none">
              <path d="M4 20L10 2H6L0 20H4Z" fill="#66C1B6" />
              <path d="M12 20L18 2H14L8 20H12Z" fill="#66C1B6" />
            </svg>
            <span className="font-extrabold text-lg tracking-tight text-white">CALDIM</span>
          </div>

          {/* 8 Nav Items */}
          <nav className="space-y-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;

              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id as any)}
                  className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition-all ${
                    isActive
                      ? 'bg-white text-[#104E49] shadow-xs font-bold'
                      : 'text-white/80 hover:text-white hover:bg-white/10'
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? 'text-[#126D65]' : 'text-white/80'}`} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        {/* Sidebar Bottom: Industrial Factory Illustration Artwork */}
        <div className="pt-6 border-t border-white/10">
          <div className="flex items-end justify-center px-2 py-2">
            <svg className="w-full h-16 text-[#66C1B6]/60" viewBox="0 0 160 60" fill="currentColor">
              {/* Smokestacks & Industrial Buildings */}
              <path d="M10 60V35L25 40V25L45 32V15L60 20V60H10Z" opacity="0.6" />
              <rect x="70" y="30" width="40" height="30" opacity="0.8" />
              <polygon points="70,30 90,15 110,30" opacity="0.8" />
              <rect x="120" y="20" width="30" height="40" opacity="0.5" />
              {/* Chimney pipes */}
              <rect x="35" y="5" width="4" height="15" opacity="0.7" />
              <rect x="42" y="8" width="3" height="12" opacity="0.7" />
              <circle cx="37" cy="3" r="1.5" opacity="0.8" />
              <circle cx="43" cy="5" r="1.2" opacity="0.8" />
            </svg>
          </div>

          <div className="mt-2 text-center">
            <div className="text-xs font-extrabold text-white tracking-wide">
              CALDIM
            </div>
            <div className="text-[10px] text-white/70 font-medium">
              IntelliSolve AI
            </div>
            <div className="w-8 h-0.5 bg-[#66C1B6] rounded-full mx-auto mt-1.5"></div>
          </div>
        </div>
      </aside>

      {/* ========================================================================= */}
      {/* 2. MAIN WORKSPACE: Header Controls & Subview Router                        */}
      {/* ========================================================================= */}
      <div className="flex-1 flex flex-col space-y-4 min-w-0">
        {/* Top Control Header Bar */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 shadow-2xs shrink-0">
          {/* Left: Command Center Title & Subtitle */}
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <Users className="w-5 h-5 text-[#126D65]" />
            </div>
            <div>
              <h1 className="text-sm md:text-base font-bold text-[#191D1B] tracking-tight">
                Command Center
              </h1>
              <p className="text-[11px] text-[#68716D]">
                Expo Operations, Users, API & Communication Control
              </p>
            </div>
          </div>

          {/* Right Controls: Event Selector, Day Selector, Live Data, Bell, Profile */}
          <div className="flex items-center gap-2.5">
            {/* Event Selector Dropdown */}
            <div className="relative">
              <button
                onClick={() => setIsEventMenuOpen(!isEventMenuOpen)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors"
              >
                <span>PSG Alumni Expo 2026</span>
                <ChevronDown className="w-3.5 h-3.5 text-[#68716D]" />
              </button>
            </div>

            {/* Day Selector Dropdown */}
            <div className="relative">
              <button
                onClick={() => setIsDayMenuOpen(!isDayMenuOpen)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-xs font-semibold text-[#191D1B] transition-colors"
              >
                <Calendar className="w-3.5 h-3.5 text-[#126D65]" />
                <span>
                  {selectedDay === 'all' ? 'All Expo Days' : `Day ${selectedDay} – Jan ${23 + Number(selectedDay)}, 2026`}
                </span>
                <ChevronDown className="w-3.5 h-3.5 text-[#68716D]" />
              </button>

              {isDayMenuOpen && (
                <div className="absolute right-0 mt-1.5 w-52 bg-white border border-[#DDE2DE] rounded-xl shadow-lg p-1.5 z-50 animate-in fade-in duration-100">
                  <div className="text-[10px] font-bold text-[#68716D] px-2 py-1 uppercase tracking-wider">
                    Select Scope
                  </div>
                  {[1, 2, 3, 4, 5].map((d) => (
                    <button
                      key={d}
                      onClick={() => {
                        setSelectedDay(d);
                        setIsDayMenuOpen(false);
                      }}
                      className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                        selectedDay === d ? 'bg-[#E8F2F0] text-[#126D65] font-bold' : 'hover:bg-[#F7F7F4] text-[#191D1B]'
                      }`}
                    >
                      Day {d} – Jan {23 + d}, 2026
                    </button>
                  ))}
                  <div className="pt-1 border-t border-[#DDE2DE] mt-1">
                    <button
                      onClick={() => {
                        setSelectedDay('all');
                        setIsDayMenuOpen(false);
                      }}
                      className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                        selectedDay === 'all' ? 'bg-[#E8F2F0] text-[#126D65] font-bold' : 'hover:bg-[#F7F7F4] text-[#191D1B]'
                      }`}
                    >
                      All Expo Days (5-Day Cumulative)
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Live Data Pulse Button */}
            <button
              onClick={loadMetrics}
              disabled={refreshing}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-emerald-200 bg-[#E8F8F0] text-emerald-800 text-xs font-semibold hover:bg-emerald-100 transition-colors"
            >
              <RefreshCw className={`w-3 h-3 text-emerald-700 ${refreshing ? 'animate-spin' : ''}`} />
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-600 animate-pulse"></span>
              <span>Live Data</span>
            </button>

            {/* Notification Bell & Dropdown */}
            <div className="relative">
              <button
                onClick={() => setIsNotificationMenuOpen(!isNotificationMenuOpen)}
                className="w-8 h-8 rounded-xl border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] flex items-center justify-center text-[#68716D] transition-colors relative"
                title="System Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-orange-500 text-white text-[9px] font-bold flex items-center justify-center ring-2 ring-white">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>

              {isNotificationMenuOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-white border border-[#DDE2DE] rounded-2xl shadow-elevated p-3 z-50 animate-in fade-in duration-100 space-y-2">
                  <div className="flex items-center justify-between pb-2 border-b border-[#EAEFED]">
                    <div className="flex items-center gap-1.5">
                      <span className="font-bold text-xs text-[#191D1B]">Administrative Alerts</span>
                      {unreadCount > 0 && (
                        <span className="px-1.5 py-0.2 rounded-full bg-orange-100 text-orange-700 text-[10px] font-bold">
                          {unreadCount} new
                        </span>
                      )}
                    </div>
                    {unreadCount > 0 && (
                      <button
                        onClick={handleMarkAllNotificationsRead}
                        className="text-[10px] text-[#126D65] hover:underline font-semibold"
                      >
                        Mark all read
                      </button>
                    )}
                  </div>

                  <div className="max-h-72 overflow-y-auto space-y-1.5 divide-y divide-[#F7F7F4]">
                    {notifications.length === 0 ? (
                      <div className="py-6 text-center text-xs text-[#8E9893]">
                        No notifications at this time.
                      </div>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          className={`pt-1.5 pb-1 flex items-start justify-between gap-2 text-xs ${
                            !n.is_read ? 'bg-[#F9FAF8] px-1.5 rounded-lg' : 'opacity-70'
                          }`}
                        >
                          <div className="space-y-0.5">
                            <div className="flex items-center gap-1.5">
                              <span className={`w-1.5 h-1.5 rounded-full ${
                                n.severity === 'critical' ? 'bg-rose-500' :
                                n.severity === 'warning' ? 'bg-amber-500' : 'bg-emerald-500'
                              }`}></span>
                              <span className="font-bold text-[#191D1B] text-[11px]">{n.title}</span>
                            </div>
                            <p className="text-[11px] text-[#68716D] leading-tight">{n.message}</p>
                            <span className="text-[10px] text-[#8E9893] block font-mono">{n.created_at}</span>
                          </div>

                          {!n.is_read && (
                            <button
                              onClick={() => handleMarkNotificationRead(n.id)}
                              className="p-1 rounded hover:bg-[#EAEFED] text-[#126D65] shrink-0"
                              title="Mark read"
                            >
                              <CheckCircle className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Admin Profile Pill */}
            <div className="relative">
              <button
                onClick={() => setIsAdminMenuOpen(!isAdminMenuOpen)}
                className="flex items-center gap-1.5 pl-2 pr-2.5 py-1 rounded-xl border border-[#DDE2DE] bg-white hover:bg-[#F7F7F4] text-xs font-bold text-[#191D1B] transition-colors"
              >
                <div className="w-6 h-6 rounded-lg bg-[#126D65] text-white flex items-center justify-center text-xs">
                  A
                </div>
                <span>Admin</span>
                <ChevronDown className="w-3 h-3 text-[#68716D]" />
              </button>

              {isAdminMenuOpen && (
                <div className="absolute right-0 mt-1.5 w-48 bg-white border border-[#DDE2DE] rounded-xl shadow-lg p-2 z-50 text-xs">
                  <div className="px-2 py-1.5 border-b border-[#DDE2DE] text-[#68716D]">
                    <div className="font-bold text-[#191D1B]">Administrator</div>
                    <div className="text-[10px]">Operations & Platform Role</div>
                  </div>
                  <button
                    onClick={() => {
                      setIsAdminMenuOpen(false);
                      setActiveTab('config');
                    }}
                    className="w-full text-left px-2 py-1.5 hover:bg-[#F7F7F4] rounded-lg mt-1"
                  >
                    Expo Configuration
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Dynamic Tab Body */}
        <div className="flex-1">
          {activeTab === 'overview' && metrics && (
            <CommandCenterOverview
              metrics={metrics}
              onOpenManageLimit={() => setIsManageLimitOpen(true)}
              onNavigateTab={(tab) => setActiveTab(tab as any)}
              onOpenVisitorDetail={(id) => setSelectedVisitorId(id)}
            />
          )}

          {activeTab === 'visitors' && (
            <CommandCenterVisitors
              onSelectVisitor={(id) => setSelectedVisitorId(id)}
            />
          )}

          {activeTab === 'conversations' && (
            <CommandCenterConversations />
          )}

          {activeTab === 'leads' && (
            <CommandCenterLeads />
          )}

          {activeTab === 'api' && (
            <CommandCenterApiUsage
              onOpenManageLimit={() => setIsManageLimitOpen(true)}
            />
          )}

          {activeTab === 'email' && (
            <CommandCenterEmails />
          )}

          {activeTab === 'reports' && (
            <CommandCenterReports />
          )}

          {activeTab === 'config' && (
            <CommandCenterExpoConfig />
          )}
        </div>
      </div>

      {/* ========================================================================= */}
      {/* 3. GLOBAL MODALS                                                          */}
      {/* ========================================================================= */}
      <ManageLimitModal
        isOpen={isManageLimitOpen}
        onClose={() => setIsManageLimitOpen(false)}
        currentQuota={metrics?.api_limits.total_quota || 100000}
        currentWarningPct={75}
        onUpdated={(newQuota, newWarning) => {
          loadMetrics();
        }}
      />

      <VisitorDetailModal
        isOpen={!!selectedVisitorId}
        onClose={() => setSelectedVisitorId(null)}
        visitorId={selectedVisitorId}
      />
    </div>
  );
};
