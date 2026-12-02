import React, { useState, useEffect, useCallback } from 'react';
import {
  LayoutGrid,
  Users,
  MessageSquare,
  Briefcase,
  Code2,
  Mail,
  BarChart2,
  Settings,
  RefreshCw,
  Calendar,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ArrowRight,
  ShieldCheck,
  X,
} from 'lucide-react';
import { CommandCenterMetrics } from '../../types';
import { api } from '../../services/api';
import prodPrecisionPlant from '../../assets/prod_precision_plant.jpg';
import { CommandCenterOverview } from './CommandCenterOverview';
import { CommandCenterVisitors } from './CommandCenterVisitors';
import { CommandCenterConversations } from './CommandCenterConversations';
import { CommandCenterLeads } from './CommandCenterLeads';
import { CommandCenterApiUsage } from './CommandCenterApiUsage';
import { CommandCenterEmails } from './CommandCenterEmails';
import { CommandCenterReports } from './CommandCenterReports';
import { CommandCenterExpoConfig } from './CommandCenterExpoConfig';
import { CommandCenterReportAndDocs } from './CommandCenterReportAndDocs';
import { ManageLimitModal } from './ManageLimitModal';
import { VisitorDetailModal } from './VisitorDetailModal';
import { AdminErrorBanner, AdminLoadingState } from './AdminUI';

type AdminRouteId =
  | 'overview'
  | 'visitors'
  | 'conversations'
  | 'leads'
  | 'api'
  | 'email'
  | 'reports'
  | 'report-docs'
  | 'config';

interface StaffDashboardProps {
  isMobileSidebarOpen?: boolean;
  onCloseMobileSidebar?: () => void;
  onNavigateShowcase?: () => void;
}

const NAV_ITEMS: { id: AdminRouteId; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutGrid },
  { id: 'visitors', label: 'Visitors & Users', icon: Users },
  { id: 'conversations', label: 'Conversations', icon: MessageSquare },
  { id: 'leads', label: 'Leads & Opportunities', icon: Briefcase },
  { id: 'api', label: 'API & Usage', icon: Code2 },
  { id: 'email', label: 'Email & Notifications', icon: Mail },
  { id: 'reports', label: 'Reports & Exports', icon: BarChart2 },
  { id: 'report-docs', label: 'Report & Doc Settings', icon: ShieldCheck },
  { id: 'config', label: 'Expo Configuration', icon: Settings },
];

const formatDayLabel = (dayNumber: number, dateStr?: string): string => {
  if (!dateStr) return `Day ${dayNumber}`;
  const parsed = new Date(`${dateStr}T00:00:00`);
  if (isNaN(parsed.getTime())) return `Day ${dayNumber} – ${dateStr}`;
  const formatted = new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  }).format(parsed);
  return `Day ${dayNumber} – ${formatted}`;
};

export const StaffDashboard: React.FC<StaffDashboardProps> = ({
  isMobileSidebarOpen = false,
  onCloseMobileSidebar,
  onNavigateShowcase,
}) => {
  const [activeTab, setActiveTab] = useState<AdminRouteId>('overview');
  const [selectedDay, setSelectedDay] = useState<string>('1');
  const [metrics, setMetrics] = useState<CommandCenterMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [metricsError, setMetricsError] = useState<string | null>(null);

  // Sidebar collapse & responsive drawer state
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isDayMenuOpen, setIsDayMenuOpen] = useState(false);

  // Operational modals
  const [isManageLimitOpen, setIsManageLimitOpen] = useState(false);
  const [selectedVisitorId, setSelectedVisitorId] = useState<string | null>(null);

  const loadMetrics = useCallback(async (dayScope = selectedDay, showSpinner = false) => {
    try {
      if (showSpinner) setIsRefreshing(true);
      const data = await api.getCommandCenterMetrics(dayScope);
      if (data) {
        setMetrics(data);
        setMetricsError(null);
      }
    } catch (err: any) {
      console.error('Failed to load Command Center metrics:', err);
      setMetricsError(err?.message || 'Unable to load live Command Center telemetry.');
    } finally {
      setLoading(false);
      setIsRefreshing(false);
    }
  }, [selectedDay]);

  useEffect(() => {
    setLoading(true);
    loadMetrics(selectedDay, false);
  }, [selectedDay, loadMetrics]);

  // Subtle background live-data refresh (every 45s) while mounted
  useEffect(() => {
    const interval = window.setInterval(() => {
      loadMetrics(selectedDay, false);
    }, 45000);
    return () => window.clearInterval(interval);
  }, [selectedDay, loadMetrics]);

  const handleSelectRoute = (id: AdminRouteId) => {
    setActiveTab(id);
    onCloseMobileSidebar?.();
  };

  const dayOptions = (
    metrics?.days && metrics.days.length > 0
      ? metrics.days.map((d) => ({
          value: String(d.day_number),
          label: formatDayLabel(d.day_number, d.date),
        }))
      : [{ value: '1', label: 'Day 1' }]
  ).concat([{ value: 'all', label: 'All Expo Days (Combined)' }]);

  const selectedDayLabel =
    dayOptions.find((d) => d.value === selectedDay)?.label || `Day ${selectedDay}`;

  const renderSidebarContent = (collapsed: boolean, mobileMode: boolean) => (
    <div className="flex flex-col h-full relative overflow-hidden bg-gradient-to-b from-[#04241A] via-[#063225] to-[#041F17] text-white select-none">
      {/* Subtle monochrome industrial silhouette top fade matching reference */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-0 inset-x-0 h-24 opacity-20 overflow-hidden"
      >
        <img
          src={prodPrecisionPlant}
          alt=""
          className="w-full h-full object-cover grayscale contrast-125"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-transparent via-[#04241A]/75 to-[#05291E]" />
      </div>

      {/* Top Mobile Close / Desktop Collapse Control */}
      <div className="relative z-10 flex items-center justify-between px-3 pt-3 pb-1">
        {!collapsed && (
          <span className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#8AC4AD] px-1">
            Admin Navigation
          </span>
        )}
        {mobileMode ? (
          <button
            type="button"
            onClick={onCloseMobileSidebar}
            aria-label="Close navigation drawer"
            className="ml-auto w-9 h-9 rounded-lg bg-white/10 hover:bg-white/20 text-white flex items-center justify-center cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setIsSidebarCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="ml-auto w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 text-white/85 hover:text-white flex items-center justify-center transition-colors cursor-pointer"
          >
            {collapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <ChevronLeft className="w-4 h-4" />
            )}
          </button>
        )}
      </div>

      {/* Scrollable Navigation Links */}
      <nav
        aria-label="Command Center sections"
        className="relative z-10 flex-1 overflow-y-auto px-3 py-2 space-y-1 scrollbar-none"
      >
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleSelectRoute(item.id)}
              title={collapsed ? item.label : undefined}
              className={`w-full min-h-[44px] flex items-center ${
                collapsed ? 'justify-center px-2' : 'gap-3 px-3.5'
              } py-2.5 rounded-lg text-[13px] transition-all cursor-pointer ${
                isActive
                  ? 'bg-gradient-to-r from-[#E4F4EB] to-[#CBE8D8] text-[#05291E] font-semibold shadow-2xs'
                  : 'text-white/82 hover:text-white hover:bg-white/10 font-medium'
              }`}
            >
              <Icon
                className={`w-[18px] h-[18px] shrink-0 ${
                  isActive ? 'text-[#05291E]' : 'text-white/80'
                }`}
              />
              {!collapsed && <span className="truncate text-left">{item.label}</span>}
            </button>
          );
        })}
      </nav>

      {/* Bottom Atmospheric Industrial Motif Card */}
      {!collapsed && (
        <div className="relative z-10 mt-auto pt-6">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 opacity-25 overflow-hidden"
          >
            <img
              src={prodPrecisionPlant}
              alt=""
              className="w-full h-full object-cover grayscale contrast-125"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-[#031B13] via-[#04241A]/75 to-[#063225]" />
          </div>

          <div className="relative px-4 py-4 flex items-end justify-between gap-2 border-t border-white/10">
            <div className="text-[11.5px] font-medium text-white/85 leading-snug">
              Industrial Intelligence
              <br />
              for Modern Enterprises
            </div>
            {onNavigateShowcase && (
              <button
                type="button"
                onClick={onNavigateShowcase}
                aria-label="Open CALDIM Solution Showcase"
                title="Open CALDIM Solution Showcase"
                className="w-8 h-8 rounded-full bg-white hover:bg-[#E4F4EB] text-[#05291E] flex items-center justify-center shadow-xs transition-colors shrink-0 cursor-pointer"
              >
                <ArrowRight className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex-1 flex w-full min-h-0 relative bg-[#F5F7F5]">
      {/* Desktop / Landscape Tablet Persistent Sidebar */}
      <aside
        className={`hidden lg:flex flex-col shrink-0 transition-all duration-150 ${
          isSidebarCollapsed ? 'w-[74px]' : 'w-60 xl:w-64'
        }`}
      >
        {renderSidebarContent(isSidebarCollapsed, false)}
      </aside>

      {/* Mobile / Portrait Drawer Sidebar */}
      {isMobileSidebarOpen && (
        <div className="lg:hidden fixed inset-0 top-16 z-40 flex">
          <div
            className="fixed inset-0 top-16 bg-black/40 backdrop-blur-[1px]"
            onClick={onCloseMobileSidebar}
          />
          <aside className="relative w-64 max-w-[82vw] h-full shadow-2xl z-10">
            {renderSidebarContent(false, true)}
          </aside>
        </div>
      )}

      {/* Main Command Center Workspace */}
      <div className="flex-1 min-w-0 min-h-0 overflow-y-auto px-3 sm:px-5 lg:px-6 py-4 space-y-4">
        {/* Compact Command Center Page-Level Header (NO duplicated global chrome) */}
        <section className="bg-white border border-[#DDE2DE] rounded-xl px-4 sm:px-5 py-3.5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-11 h-11 rounded-xl bg-[#E8F4ED] text-[#0B5A42] flex items-center justify-center shrink-0">
              <LayoutGrid className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <h1 className="text-lg sm:text-xl font-bold text-[#141A17] tracking-tight leading-tight truncate">
                Command Center
              </h1>
              <p className="text-xs text-[#5E6763] mt-0.5 truncate">
                Expo Operations, Users, API &amp; Communication Control
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {/* Page-Specific Date Range / Day Scope Selector */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setIsDayMenuOpen((o) => !o)}
                aria-expanded={isDayMenuOpen}
                className="h-10 flex items-center gap-2 px-3 rounded-lg bg-[#F7F9F7] hover:bg-[#EFF4F1] border border-[#DDE2DE] text-xs font-semibold text-[#191D1B] transition-colors cursor-pointer"
              >
                <Calendar className="w-3.5 h-3.5 text-[#0B5A42] shrink-0" />
                <span className="whitespace-nowrap">{selectedDayLabel}</span>
                <ChevronDown className="w-3.5 h-3.5 text-[#6D7873] shrink-0" />
              </button>

              {isDayMenuOpen && (
                <div className="absolute right-0 top-11 w-60 bg-white border border-[#DDE2DE] rounded-xl shadow-lg p-1.5 z-30">
                  {dayOptions.map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => {
                        setSelectedDay(opt.value);
                        setIsDayMenuOpen(false);
                      }}
                      className={`w-full text-left px-3 py-2 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                        selectedDay === opt.value
                          ? 'bg-[#E8F4ED] text-[#05291E] font-bold'
                          : 'text-[#3F4844] hover:bg-[#F3F6F3]'
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Dashboard Refresh Action */}
            <button
              type="button"
              onClick={() => loadMetrics(selectedDay, true)}
              disabled={isRefreshing}
              aria-label="Refresh Command Center telemetry"
              title="Refresh Command Center telemetry"
              className="w-10 h-10 rounded-lg border border-[#DDE2DE] bg-white hover:bg-[#F4F7F5] text-[#191D1B] flex items-center justify-center transition-colors disabled:opacity-50 cursor-pointer"
            >
              <RefreshCw
                className={`w-4 h-4 text-[#0B5A42] ${isRefreshing ? 'animate-spin' : ''}`}
              />
            </button>

            {/* Page-Specific Live Data Status */}
            <div
              className="h-10 px-3 rounded-lg bg-[#EAF6EF] border border-[#BEE1CD] text-[#0B5A42] text-xs font-semibold flex items-center gap-2 whitespace-nowrap"
              title={
                metrics?.refreshed_at
                  ? `Last synced ${new Date(metrics.refreshed_at).toLocaleTimeString()}`
                  : 'Real-time backend telemetry active'
              }
            >
              <RefreshCw className="w-3.5 h-3.5 text-[#0E6B4E]" />
              <span className="w-2 h-2 rounded-full bg-[#24A16B]" />
              <span>Live Data</span>
            </div>
          </div>
        </section>

        {/* Explicit Error Feedback Banner (Never fails silently) */}
        {metricsError && (
          <AdminErrorBanner
            message={metricsError}
            onRetry={() => loadMetrics(selectedDay, true)}
          />
        )}

        {/* Active Route Content */}
        {activeTab === 'overview' && (
          loading && !metrics ? (
            <div className="bg-white border border-[#DDE2DE] rounded-xl p-6">
              <AdminLoadingState label="Aggregating live expo metrics..." />
            </div>
          ) : metrics ? (
            <CommandCenterOverview
              metrics={metrics}
              onOpenManageLimit={() => setIsManageLimitOpen(true)}
              onNavigateTab={(tab) => handleSelectRoute(tab as AdminRouteId)}
              onOpenVisitorDetail={(vid) => setSelectedVisitorId(vid)}
            />
          ) : null
        )}

        {activeTab === 'visitors' && (
          <CommandCenterVisitors onSelectVisitor={(id) => setSelectedVisitorId(id)} />
        )}

        {activeTab === 'conversations' && <CommandCenterConversations />}

        {activeTab === 'leads' && <CommandCenterLeads />}

        {activeTab === 'api' && (
          <CommandCenterApiUsage onOpenManageLimit={() => setIsManageLimitOpen(true)} />
        )}

        {activeTab === 'email' && <CommandCenterEmails />}

        {activeTab === 'reports' && <CommandCenterReports />}

        {activeTab === 'report-docs' && <CommandCenterReportAndDocs />}

        {activeTab === 'config' && <CommandCenterExpoConfig />}
      </div>

      {/* Manage API Limit Modal */}
      <ManageLimitModal
        isOpen={isManageLimitOpen}
        onClose={() => setIsManageLimitOpen(false)}
        currentQuota={metrics?.api_limits?.total_quota || 100000}
        currentWarningPct={75}
        onUpdated={() => {
          loadMetrics(selectedDay, true);
        }}
      />

      {/* Visitor Detail Drilldown Modal */}
      <VisitorDetailModal
        isOpen={!!selectedVisitorId}
        onClose={() => setSelectedVisitorId(null)}
        visitorId={selectedVisitorId}
        onVisitorUpdated={() => {
          loadMetrics(selectedDay, false);
        }}
      />
    </div>
  );
};
