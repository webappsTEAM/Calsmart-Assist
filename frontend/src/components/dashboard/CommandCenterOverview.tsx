import React, { useState } from 'react';
import {
  Users,
  UserPlus,
  RefreshCw,
  UserCheck,
  MessageSquare,
  Mail,
  Code2,
  TrendingUp,
  TrendingDown,
  Minus,
  CheckCircle2,
  AlertCircle,
  Clock,
  ArrowRight,
  FileText,
  Zap,
  Sparkles,
} from 'lucide-react';
import { CommandCenterMetrics } from '../../types';
import { AdminSectionCard, AdminStatusBadge } from './AdminUI';

interface CommandCenterOverviewProps {
  metrics: CommandCenterMetrics;
  onOpenManageLimit: () => void;
  onNavigateTab: (tab: string) => void;
  onOpenVisitorDetail?: (visitorId: string) => void;
}

const getNiceYAxisTicks = (maxValue: number): { max: number; ticks: number[] } => {
  const safeMax = Math.max(4, maxValue);
  const rawStep = Math.ceil(safeMax / 3);
  const magnitude = Math.pow(10, Math.floor(Math.log10(Math.max(1, rawStep))));
  const niceBase = Math.ceil(rawStep / magnitude) * magnitude;
  const step = Math.max(2, niceBase);
  const top = step * 3;
  return {
    max: top,
    ticks: [0, step, step * 2, top],
  };
};

export const CommandCenterOverview: React.FC<CommandCenterOverviewProps> = ({
  metrics,
  onOpenManageLimit,
  onNavigateTab,
}) => {
  const [trendFilter, setTrendFilter] = useState<'users' | 'returning' | 'unique'>('users');
  const [hoveredTrendIdx, setHoveredTrendIdx] = useState<number | null>(null);
  const [hoveredApiIdx, setHoveredApiIdx] = useState<number | null>(null);

  const {
    kpis,
    user_trend,
    user_composition,
    industry_distribution,
    api_usage_trend,
    api_limits,
    email_communication,
    recent_emails,
    live_activity,
    registration_analytics,
    registration_mode,
  } = metrics;

  // Compute dynamic Y-axis scale for User Trend
  const trendPeak = Math.max(
    1,
    ...(user_trend || []).map((d) =>
      trendFilter === 'returning'
        ? d.returning_users
        : trendFilter === 'unique'
        ? d.unique_users
        : Math.max(d.new_users + d.returning_users, d.unique_users)
    )
  );
  const trendScale = getNiceYAxisTicks(trendPeak);

  // Donut Chart geometry (58px radius -> 364.42px circumference)
  const radius = 58;
  const circumference = 2 * Math.PI * radius;
  const newPct = user_composition?.new_users_pct ?? 0;
  const retPct = user_composition?.returning_users_pct ?? 0;
  const othPct = user_composition?.others_pct ?? 0;
  const hasCompositionData = (user_composition?.unique_users || 0) > 0;

  const newDash = hasCompositionData ? (newPct / 100) * circumference : 0;
  const retDash = hasCompositionData ? (retPct / 100) * circumference : 0;
  const othDash = hasCompositionData ? (othPct / 100) * circumference : 0;

  const newCount =
    user_composition?.new_users ??
    Math.round(((user_composition?.unique_users || 0) * newPct) / 100);
  const retCount =
    user_composition?.returning_users ??
    Math.round(((user_composition?.unique_users || 0) * retPct) / 100);

  // API Usage Trend dynamic Y-axis scale
  const apiPeak = Math.max(1, ...(api_usage_trend || []).map((d) => d.requests));
  const apiScale = getNiceYAxisTicks(apiPeak);

  const renderTrendBadge = (trend: 'up' | 'down' | 'neutral', label: string) => {
    const cleanLabel = label || '—';
    if (trend === 'up') {
      return (
        <span
          title={cleanLabel}
          className="inline-flex items-center gap-0.5 text-[11px] font-semibold text-[#117A54] truncate"
        >
          <TrendingUp className="w-3 h-3 shrink-0" />
          <span className="truncate">{cleanLabel}</span>
        </span>
      );
    }
    if (trend === 'down') {
      return (
        <span
          title={cleanLabel}
          className="inline-flex items-center gap-0.5 text-[11px] font-semibold text-[#B43C3C] truncate"
        >
          <TrendingDown className="w-3 h-3 shrink-0" />
          <span className="truncate">{cleanLabel}</span>
        </span>
      );
    }
    return (
      <span
        title={cleanLabel}
        className="inline-flex items-center gap-0.5 text-[11px] font-medium text-[#5E6763] truncate"
      >
        <Minus className="w-3 h-3 shrink-0 text-[#8B9690]" />
        <span className="truncate">{cleanLabel}</span>
      </span>
    );
  };

  const kpiCards = [
    {
      key: 'total_users',
      label: 'Total Users',
      value: kpis.total_users.value,
      trend: kpis.total_users.trend,
      changeLabel: kpis.total_users.change_label,
      icon: Users,
      targetTab: 'visitors',
    },
    {
      key: 'new_users',
      label: 'New Users',
      value: kpis.new_users.value,
      trend: kpis.new_users.trend,
      changeLabel: kpis.new_users.change_label,
      icon: UserPlus,
      targetTab: 'visitors',
    },
    {
      key: 'returning_users',
      label: 'Returning Users',
      value: kpis.returning_users.value,
      trend: kpis.returning_users.trend,
      changeLabel: kpis.returning_users.change_label,
      icon: RefreshCw,
      targetTab: 'visitors',
    },
    {
      key: 'unique_users',
      label: 'Unique Users',
      value: kpis.unique_users.value,
      trend: kpis.unique_users.trend,
      changeLabel: kpis.unique_users.change_label,
      icon: UserCheck,
      targetTab: 'visitors',
    },
    {
      key: 'total_sessions',
      label: 'Total Sessions',
      value: kpis.total_sessions.value,
      trend: kpis.total_sessions.trend,
      changeLabel: kpis.total_sessions.change_label,
      icon: MessageSquare,
      targetTab: 'conversations',
    },
    {
      key: 'emails_sent',
      label: 'Emails Sent',
      value: kpis.emails_sent.value,
      trend: kpis.emails_sent.trend,
      changeLabel: kpis.emails_sent.change_label,
      icon: Mail,
      targetTab: 'email',
    },
  ];

  // Build SVG coordinate helpers for User Trend (width 450, height 180)
  const trendItems = user_trend || [];
  const chartW = 450;
  const chartPadLeft = 36;
  const chartPadRight = 18;
  const chartPlotW = chartW - chartPadLeft - chartPadRight;
  const chartBottomY = 148;
  const chartTopY = 16;
  const chartPlotH = chartBottomY - chartTopY;

  const getTrendX = (idx: number) => {
    if (trendItems.length <= 1) return chartPadLeft + chartPlotW / 2;
    return chartPadLeft + (idx / (trendItems.length - 1)) * chartPlotW;
  };
  const getTrendY = (val: number) =>
    chartBottomY - (Math.min(val, trendScale.max) / trendScale.max) * chartPlotH;

  const activeTrendPoint =
    hoveredTrendIdx !== null && trendItems[hoveredTrendIdx] ? trendItems[hoveredTrendIdx] : null;

  // API Trend SVG helpers
  const apiItems = api_usage_trend || [];
  const apiBottomY = 136;
  const apiTopY = 16;
  const apiPlotH = apiBottomY - apiTopY;
  const apiPadLeft = 38;
  const apiPadRight = 18;
  const apiPlotW = 450 - apiPadLeft - apiPadRight;

  const getApiX = (idx: number) => {
    if (apiItems.length <= 1) return apiPadLeft + apiPlotW / 2;
    return apiPadLeft + (idx / (apiItems.length - 1)) * apiPlotW;
  };
  const getApiY = (val: number) =>
    apiBottomY - (Math.min(val, apiScale.max) / apiScale.max) * apiPlotH;

  const activeApiPoint =
    hoveredApiIdx !== null && apiItems[hoveredApiIdx] ? apiItems[hoveredApiIdx] : null;

  return (
    <div className="space-y-4">
      {/* ================================================================= */}
      {/* ROW 1: 7 KPI CARDS                                                */}
      {/* ================================================================= */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7 gap-3">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.key}
              type="button"
              onClick={() => onNavigateTab(card.targetTab)}
              className="text-left bg-white border border-[#DDE2DE] hover:border-[#9DC9B6] rounded-xl p-3.5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] hover:shadow-sm transition-all flex flex-col justify-between gap-2.5 cursor-pointer group"
            >
              <div className="w-8 h-8 rounded-lg bg-[#E9F5EE] text-[#0B5A42] flex items-center justify-center group-hover:bg-[#DCF0E4] transition-colors">
                <Icon className="w-4 h-4" />
              </div>

              <div>
                <div className="text-[11px] font-medium text-[#55605B] truncate">
                  {card.label}
                </div>
                <div className="mt-1.5 flex items-baseline justify-between gap-1.5">
                  <span className="text-2xl font-extrabold text-[#141A17] tabular-nums tracking-tight leading-none">
                    {card.value.toLocaleString()}
                  </span>
                  <div className="min-w-0 max-w-[92px] text-right">
                    {renderTrendBadge(card.trend, card.changeLabel)}
                  </div>
                </div>
              </div>
            </button>
          );
        })}

        {/* KPI 7: API Usage Card with Quota Percentage & Slim Progress Bar */}
        <button
          type="button"
          onClick={() => onNavigateTab('api')}
          className="col-span-2 sm:col-span-1 text-left bg-white border border-[#DDE2DE] hover:border-[#9DC9B6] rounded-xl p-3.5 shadow-[0_1px_2px_rgba(5,41,30,0.04)] hover:shadow-sm transition-all flex flex-col justify-between gap-2 cursor-pointer group"
        >
          <div className="w-8 h-8 rounded-lg bg-[#E9F5EE] text-[#0B5A42] flex items-center justify-center group-hover:bg-[#DCF0E4] transition-colors">
            <Code2 className="w-4 h-4" />
          </div>

          <div className="w-full">
            <div className="text-[11px] font-medium text-[#55605B] truncate">API Usage</div>
            <div className="mt-1.5 flex items-baseline justify-between gap-1.5">
              <span className="text-2xl font-extrabold text-[#141A17] tabular-nums tracking-tight leading-none">
                {kpis.api_usage.used.toLocaleString()}
              </span>
              <span className="text-xs font-bold text-[#0E6B4E] tabular-nums">
                {kpis.api_usage.usage_pct}%
              </span>
            </div>
            <div className="w-full h-1.5 bg-[#E6ECE7] rounded-full overflow-hidden mt-2">
              <div
                className="h-full bg-[#11805B] rounded-full transition-all duration-300"
                style={{
                  width: `${
                    kpis.api_usage.used > 0 ? Math.max(4, Math.min(100, kpis.api_usage.usage_pct)) : 0
                  }%`,
                }}
              />
            </div>
          </div>
        </button>
      </div>

      {/* ================================================================= */}
      {/* ROW 2: USER TREND + USER COMPOSITION + API USAGE & LIMITS         */}
      {/* ================================================================= */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* A. User Trend */}
        <AdminSectionCard className="lg:col-span-5 p-4 sm:p-5 flex flex-col justify-between">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-[#0B5A42]" />
              <h3 className="text-sm font-bold text-[#141A17]">User Trend</h3>
            </div>

            <div className="inline-flex items-center bg-[#F0F4F1] p-0.5 rounded-lg border border-[#E2E7E3] text-[11px] font-semibold">
              {(['users', 'returning', 'unique'] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setTrendFilter(tab)}
                  className={`px-2.5 py-1 rounded-md capitalize transition-colors cursor-pointer ${
                    trendFilter === tab
                      ? 'bg-[#084C3B] text-white shadow-2xs'
                      : 'text-[#55605B] hover:text-[#141A17]'
                  }`}
                >
                  {tab === 'users' ? 'Users' : tab}
                </button>
              ))}
            </div>
          </div>

          <div className="relative flex-1 flex flex-col justify-center">
            {activeTrendPoint && (
              <div className="mb-2 px-2.5 py-1 rounded-lg bg-[#F4F8F5] border border-[#DDE7E0] text-[11px] text-[#191D1B] flex items-center justify-between">
                <span className="font-semibold">
                  {activeTrendPoint.day} ({activeTrendPoint.date})
                </span>
                <span className="text-[#0B5A42] font-semibold tabular-nums">
                  New {activeTrendPoint.new_users} • Returning {activeTrendPoint.returning_users} • Unique{' '}
                  {activeTrendPoint.unique_users}
                </span>
              </div>
            )}

            <svg
              viewBox="0 0 450 176"
              className="w-full h-44 select-none overflow-visible"
              role="img"
              aria-label="User trend across exhibition days"
            >
              {/* Horizontal grid lines */}
              {trendScale.ticks.map((tick) => {
                const y = getTrendY(tick);
                return (
                  <g key={tick}>
                    <line
                      x1={chartPadLeft}
                      y1={y}
                      x2={chartW - chartPadRight}
                      y2={y}
                      stroke="#E3EAE5"
                      strokeDasharray="3 3"
                    />
                    <text
                      x={chartPadLeft - 8}
                      y={y + 3.5}
                      textAnchor="end"
                      fontSize="10"
                      fill="#6D7873"
                      className="tabular-nums"
                    >
                      {tick}
                    </text>
                  </g>
                );
              })}

              {/* Stacked vertical bars */}
              {trendItems.map((d, idx) => {
                const cx = getTrendX(idx);
                const barW = 24;
                const x = cx - barW / 2;

                const newH =
                  trendFilter === 'users'
                    ? (Math.min(d.new_users, trendScale.max) / trendScale.max) * chartPlotH
                    : 0;
                const retH =
                  trendFilter === 'users' || trendFilter === 'returning'
                    ? (Math.min(d.returning_users, trendScale.max) / trendScale.max) * chartPlotH
                    : 0;

                const newY = chartBottomY - newH;
                const retY = chartBottomY - newH - retH;

                return (
                  <g
                    key={d.day_number}
                    onMouseEnter={() => setHoveredTrendIdx(idx)}
                    onMouseLeave={() => setHoveredTrendIdx(null)}
                    onClick={() => setHoveredTrendIdx((cur) => (cur === idx ? null : idx))}
                    className="cursor-pointer"
                  >
                    <rect
                      x={x - 10}
                      y={chartTopY}
                      width={barW + 20}
                      height={chartPlotH + 20}
                      fill="transparent"
                    />
                    {newH > 0 && (
                      <rect
                        x={x}
                        y={newY}
                        width={barW}
                        height={newH}
                        rx="4"
                        fill="#084C3B"
                      />
                    )}
                    {retH > 0 && (
                      <rect
                        x={x}
                        y={retY}
                        width={barW}
                        height={retH}
                        rx="3"
                        fill="#39B996"
                      />
                    )}
                    <text
                      x={cx}
                      y={166}
                      textAnchor="middle"
                      fontSize="10.5"
                      fontWeight={hoveredTrendIdx === idx ? '700' : '500'}
                      fill={hoveredTrendIdx === idx ? '#084C3B' : '#55605B'}
                    >
                      {d.day}
                    </text>
                  </g>
                );
              })}

              {/* Unique users line overlay */}
              {(trendFilter === 'users' || trendFilter === 'unique') && trendItems.length > 0 && (
                <>
                  {trendFilter === 'unique' && (
                    <polygon
                      points={`${getTrendX(0)},${chartBottomY} ${trendItems
                        .map((d, idx) => `${getTrendX(idx)},${getTrendY(d.unique_users)}`)
                        .join(' ')} ${getTrendX(trendItems.length - 1)},${chartBottomY}`}
                      fill="#23B26D"
                      opacity="0.14"
                    />
                  )}
                  <polyline
                    fill="none"
                    stroke="#23B26D"
                    strokeWidth="2.4"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    points={trendItems
                      .map((d, idx) => `${getTrendX(idx)},${getTrendY(d.unique_users)}`)
                      .join(' ')}
                  />
                  {trendItems.map((d, idx) => (
                    <circle
                      key={`pt-${d.day_number}`}
                      cx={getTrendX(idx)}
                      cy={getTrendY(d.unique_users)}
                      r={hoveredTrendIdx === idx ? '5' : '3.8'}
                      fill="#FFFFFF"
                      stroke="#23B26D"
                      strokeWidth="2.4"
                    />
                  ))}
                </>
              )}
            </svg>

            <div className="flex flex-wrap items-center justify-center gap-4 pt-2 border-t border-[#F0F3F0] mt-2 text-[11px] font-medium text-[#55605B]">
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-xs bg-[#084C3B]" />
                <span>New Users</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-xs bg-[#39B996]" />
                <span>Returning Users</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3.5 h-0.5 rounded-full bg-[#23B26D]" />
                <span>Unique Users</span>
              </div>
            </div>
          </div>
        </AdminSectionCard>

        {/* B. User Composition Donut */}
        <AdminSectionCard className="lg:col-span-4 p-4 sm:p-5 flex flex-col justify-between">
          <div className="flex items-center gap-2 mb-3">
            <TrendingUp className="w-4 h-4 text-[#0B5A42]" />
            <h3 className="text-sm font-bold text-[#141A17]">User Composition</h3>
          </div>

          <div className="flex-1 flex flex-col sm:flex-row items-center justify-center gap-5 py-2">
            <div className="relative w-36 h-36 flex items-center justify-center shrink-0">
              <svg viewBox="0 0 150 150" className="w-full h-full -rotate-90">
                <circle
                  cx="75"
                  cy="75"
                  r={radius}
                  fill="none"
                  stroke="#EDF1EE"
                  strokeWidth="18"
                />
                {newDash > 0 && (
                  <circle
                    cx="75"
                    cy="75"
                    r={radius}
                    fill="none"
                    stroke="#084C3B"
                    strokeWidth="18"
                    strokeDasharray={`${newDash} ${circumference}`}
                    strokeDashoffset={0}
                  />
                )}
                {retDash > 0 && (
                  <circle
                    cx="75"
                    cy="75"
                    r={radius}
                    fill="none"
                    stroke="#39B996"
                    strokeWidth="18"
                    strokeDasharray={`${retDash} ${circumference}`}
                    strokeDashoffset={-newDash}
                  />
                )}
                {othDash > 0 && (
                  <circle
                    cx="75"
                    cy="75"
                    r={radius}
                    fill="none"
                    stroke="#DCE2DF"
                    strokeWidth="18"
                    strokeDasharray={`${othDash} ${circumference}`}
                    strokeDashoffset={-(newDash + retDash)}
                  />
                )}
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
                <span className="text-2xl font-extrabold text-[#141A17] tabular-nums leading-none">
                  {user_composition.unique_users}
                </span>
                <span className="text-[11px] font-medium text-[#5E6763] mt-1">Unique Users</span>
              </div>
            </div>

            <div className="w-full max-w-[200px] space-y-2.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-xs bg-[#084C3B] shrink-0" />
                  <span className="text-[#4F5A54] font-medium">New Users</span>
                </div>
                <span className="font-bold text-[#141A17] tabular-nums">
                  {newPct}% ({newCount})
                </span>
              </div>

              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-xs bg-[#39B996] shrink-0" />
                  <span className="text-[#4F5A54] font-medium">Returning Users</span>
                </div>
                <span className="font-bold text-[#141A17] tabular-nums">
                  {retPct}% ({retCount})
                </span>
              </div>

              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-xs bg-[#DCE2DF] shrink-0" />
                  <span className="text-[#4F5A54] font-medium">Others</span>
                </div>
                <span className="font-bold text-[#141A17] tabular-nums">{othPct}%</span>
              </div>
            </div>
          </div>
        </AdminSectionCard>

        {/* C. API Usage & Limits */}
        <AdminSectionCard className="lg:col-span-3 p-4 sm:p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2 min-w-0">
              <Code2 className="w-4 h-4 text-[#0B5A42] shrink-0" />
              <h3 className="text-sm font-bold text-[#141A17] truncate">API Usage &amp; Limits</h3>
            </div>

            <button
              type="button"
              onClick={onOpenManageLimit}
              className="px-2.5 py-1.5 rounded-lg bg-[#EFF4F1] hover:bg-[#E2EBE5] border border-[#D7E0DA] text-[11px] font-semibold text-[#191D1B] transition-colors shrink-0 cursor-pointer"
            >
              Manage Limit
            </button>
          </div>

          <div className="space-y-3 text-xs my-auto">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#5E6763]">Total Quota</span>
              <span className="font-bold text-[#141A17] tabular-nums">
                {api_limits.total_quota.toLocaleString()} requests
              </span>
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="text-[#5E6763]">Used</span>
              <span className="font-bold text-[#0E6B4E] tabular-nums">
                {api_limits.used.toLocaleString()} requests
              </span>
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="text-[#5E6763]">Remaining</span>
              <span className="font-bold text-[#141A17] tabular-nums">
                {api_limits.remaining.toLocaleString()} requests
              </span>
            </div>

            <div className="flex items-center justify-between gap-2 pt-1">
              <span className="text-[#5E6763]">Usage</span>
              <span className="font-bold text-[#0E6B4E] tabular-nums">
                {api_limits.usage_pct}%
              </span>
            </div>

            <div className="w-full h-2 bg-[#E6ECE7] rounded-full overflow-hidden">
              <div
                className="h-full bg-[#11805B] rounded-full transition-all duration-300"
                style={{
                  width: `${
                    api_limits.used > 0 ? Math.max(3, Math.min(100, api_limits.usage_pct)) : 0
                  }%`,
                }}
              />
            </div>
          </div>
        </AdminSectionCard>
      </div>

      {/* ================================================================= */}
      {/* ROW 3: INDUSTRY + API USAGE (LAST 5 DAYS) + EMAIL COMMUNICATION   */}
      {/* ================================================================= */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* D. Unique Users by Industry */}
        <AdminSectionCard className="lg:col-span-4 p-4 sm:p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between gap-2 mb-3.5">
            <div className="flex items-center gap-2 min-w-0">
              <Users className="w-4 h-4 text-[#0B5A42] shrink-0" />
              <h3 className="text-sm font-bold text-[#141A17] truncate">
                Unique Users by Industry
              </h3>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('visitors')}
              className="text-xs font-semibold text-[#0B5A42] hover:text-[#05291E] flex items-center gap-1 shrink-0 cursor-pointer"
            >
              <span>View All</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="space-y-3 flex-1 flex flex-col justify-center">
            {(!industry_distribution || industry_distribution.length === 0) ? (
              <div className="text-center py-6 text-xs text-[#6D7873]">
                No industry registrations recorded for this scope yet.
              </div>
            ) : (
              industry_distribution.slice(0, 5).map((item, idx) => (
                <div key={idx} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs gap-2">
                    <span className="font-medium text-[#191D1B] truncate">{item.industry}</span>
                    <span className="font-bold text-[#141A17] tabular-nums shrink-0">
                      {item.pct}% ({item.count})
                    </span>
                  </div>
                  <div className="w-full h-2 bg-[#EDF1EE] rounded-full overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-[#074535] to-[#1D7F5F] rounded-full transition-all duration-300"
                      style={{ width: `${Math.max(4, Math.min(100, item.pct))}%` }}
                    />
                  </div>
                </div>
              ))
            )}
          </div>
        </AdminSectionCard>

        {/* E. API Usage (Last 5 Days) */}
        <AdminSectionCard className="lg:col-span-4 p-4 sm:p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2 min-w-0">
              <Code2 className="w-4 h-4 text-[#0B5A42] shrink-0" />
              <h3 className="text-sm font-bold text-[#141A17] truncate">
                API Usage (Last 5 Days)
              </h3>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('api')}
              className="text-xs font-semibold text-[#0B5A42] hover:text-[#05291E] flex items-center gap-1 shrink-0 cursor-pointer"
            >
              <span>Details</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="flex-1 flex flex-col justify-center">
            {activeApiPoint && (
              <div className="mb-1.5 px-2.5 py-1 rounded-lg bg-[#F4F8F5] border border-[#DDE7E0] text-[11px] flex items-center justify-between">
                <span className="font-semibold text-[#191D1B]">{activeApiPoint.day}</span>
                <span className="font-bold text-[#0B5A42] tabular-nums">
                  {activeApiPoint.requests.toLocaleString()} requests
                </span>
              </div>
            )}

            <svg
              viewBox="0 0 450 156"
              className="w-full h-40 select-none overflow-visible"
              role="img"
              aria-label="API requests over last 5 days"
            >
              <defs>
                <linearGradient id="cmdApiAreaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#34C77B" stopOpacity="0.28" />
                  <stop offset="100%" stopColor="#34C77B" stopOpacity="0.02" />
                </linearGradient>
              </defs>

              {apiScale.ticks.map((tick) => {
                const y = getApiY(tick);
                return (
                  <g key={tick}>
                    <line
                      x1={apiPadLeft}
                      y1={y}
                      x2={450 - apiPadRight}
                      y2={y}
                      stroke="#E3EAE5"
                      strokeDasharray="3 3"
                    />
                    <text
                      x={apiPadLeft - 8}
                      y={y + 3.5}
                      textAnchor="end"
                      fontSize="10"
                      fill="#6D7873"
                      className="tabular-nums"
                    >
                      {tick}
                    </text>
                  </g>
                );
              })}

              {apiItems.length > 0 && (
                <>
                  <polygon
                    points={`${getApiX(0)},${apiBottomY} ${apiItems
                      .map((d, idx) => `${getApiX(idx)},${getApiY(d.requests)}`)
                      .join(' ')} ${getApiX(apiItems.length - 1)},${apiBottomY}`}
                    fill="url(#cmdApiAreaGrad)"
                  />
                  <polyline
                    fill="none"
                    stroke="#21A666"
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    points={apiItems
                      .map((d, idx) => `${getApiX(idx)},${getApiY(d.requests)}`)
                      .join(' ')}
                  />
                  {apiItems.map((d, idx) => {
                    const cx = getApiX(idx);
                    const cy = getApiY(d.requests);
                    return (
                      <g
                        key={d.day}
                        onMouseEnter={() => setHoveredApiIdx(idx)}
                        onMouseLeave={() => setHoveredApiIdx(null)}
                        onClick={() => setHoveredApiIdx((cur) => (cur === idx ? null : idx))}
                        className="cursor-pointer"
                      >
                        <rect
                          x={cx - 24}
                          y={apiTopY}
                          width="48"
                          height={apiPlotH + 22}
                          fill="transparent"
                        />
                        <circle
                          cx={cx}
                          cy={cy}
                          r={hoveredApiIdx === idx ? '5.2' : '4'}
                          fill="#FFFFFF"
                          stroke="#21A666"
                          strokeWidth="2.5"
                        />
                        <text
                          x={cx}
                          y={152}
                          textAnchor="middle"
                          fontSize="10.5"
                          fontWeight={hoveredApiIdx === idx ? '700' : '500'}
                          fill={hoveredApiIdx === idx ? '#084C3B' : '#55605B'}
                        >
                          {d.day}
                        </text>
                      </g>
                    );
                  })}
                </>
              )}
            </svg>
          </div>
        </AdminSectionCard>

        {/* F. Email Communication */}
        <AdminSectionCard className="lg:col-span-4 p-4 sm:p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between gap-2 mb-3.5">
            <div className="flex items-center gap-2 min-w-0">
              <Mail className="w-4 h-4 text-[#0B5A42] shrink-0" />
              <h3 className="text-sm font-bold text-[#141A17] truncate">Email Communication</h3>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('email')}
              className="text-xs font-semibold text-[#0B5A42] hover:text-[#05291E] flex items-center gap-1 shrink-0 cursor-pointer"
            >
              <span>View Details</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="space-y-3 my-auto">
            <div className="bg-[#E9F6EE] border border-[#C6E5D3] rounded-xl px-4 py-3 flex items-center justify-between">
              <div className="flex items-center gap-2.5 text-xs font-bold text-[#084C3B]">
                <Mail className="w-4 h-4 text-[#0B5A42]" />
                <span>Emails Sent</span>
              </div>
              <span className="text-2xl font-extrabold text-[#141A17] tabular-nums">
                {email_communication.total_sent.toLocaleString()}
              </span>
            </div>

            <div className="space-y-2.5 pt-1 text-xs">
              <div className="flex items-center justify-between py-1">
                <div className="flex items-center gap-2 text-[#4F5A54] font-medium">
                  <CheckCircle2 className="w-4 h-4 text-[#169C62]" />
                  <span>Delivered</span>
                </div>
                <span className="font-bold text-[#141A17] tabular-nums">
                  {email_communication.delivered} ({email_communication.delivered_pct}%)
                </span>
              </div>

              <div className="flex items-center justify-between py-1">
                <div className="flex items-center gap-2 text-[#4F5A54] font-medium">
                  <AlertCircle className="w-4 h-4 text-[#D97706]" />
                  <span>Failed</span>
                </div>
                <span className="font-bold text-[#B43C3C] tabular-nums">
                  {email_communication.failed} ({email_communication.failed_pct}%)
                </span>
              </div>

              <div className="flex items-center justify-between py-1">
                <div className="flex items-center gap-2 text-[#4F5A54] font-medium">
                  <Clock className="w-4 h-4 text-[#6D7873]" />
                  <span>Pending</span>
                </div>
                <span className="font-bold text-[#141A17] tabular-nums">
                  {email_communication.pending}
                </span>
              </div>
            </div>
          </div>
        </AdminSectionCard>
      </div>

      {/* ================================================================= */}
      {/* ROW 3.5: VISITOR ACCESS & REGISTRATION TELEMETRY                  */}
      {/* ================================================================= */}
      {registration_analytics && (
        <AdminSectionCard className="p-4 sm:p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#ECF0ED]">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-[#0B5A42]" />
              <h3 className="text-sm font-bold text-[#141A17]">
                Visitor Access &amp; Registration Telemetry
              </h3>
              <AdminStatusBadge tone={registration_mode === 'registered' ? 'brand' : 'success'}>
                {registration_mode === 'registered' ? 'Registered Access (Email OTP)' : 'Open / Walk-in Mode'}
              </AdminStatusBadge>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('config')}
              className="text-xs font-semibold text-[#0B5A42] hover:text-[#05291E] flex items-center gap-1 cursor-pointer"
            >
              <span>Configure Access Mode</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {registration_mode === 'registered' ? (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="p-3 rounded-xl bg-[#EDF5F1] border border-[#C6E5D3]">
                <div className="text-[11px] font-medium text-[#0B5A42]">Registered Visitors</div>
                <div className="text-xl font-extrabold text-[#141A17] mt-1 tabular-nums">
                  {registration_analytics.total_registered_visitors}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#F7F9F7] border border-[#DDE2DE]">
                <div className="text-[11px] font-medium text-[#5E6763]">Active Registrations</div>
                <div className="text-xl font-extrabold text-[#141A17] mt-1 tabular-nums">
                  {registration_analytics.total_active_registrations}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#F7F9F7] border border-[#DDE2DE]">
                <div className="text-[11px] font-medium text-[#5E6763]">Cancelled</div>
                <div className="text-xl font-extrabold text-[#94560E] mt-1 tabular-nums">
                  {registration_analytics.cancelled_registrations}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#F7F9F7] border border-[#DDE2DE]">
                <div className="text-[11px] font-medium text-[#5E6763]">Consultation Conv.</div>
                <div className="text-xl font-extrabold text-[#141A17] mt-1 tabular-nums">
                  {registration_analytics.registration_conversion_pct}%
                </div>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="p-3 rounded-xl bg-[#EDF5F1] border border-[#C6E5D3]">
                <div className="text-[11px] font-medium text-[#0B5A42]">Walk-in Visitors</div>
                <div className="text-xl font-extrabold text-[#141A17] mt-1 tabular-nums">
                  {registration_analytics.walk_in_visitor_count}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#F7F9F7] border border-[#DDE2DE]">
                <div className="text-[11px] font-medium text-[#5E6763]">Walk-in Sessions</div>
                <div className="text-xl font-extrabold text-[#141A17] mt-1 tabular-nums">
                  {registration_analytics.walk_in_session_count}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-[#F7F9F7] border border-[#DDE2DE]">
                <div className="text-[11px] font-medium text-[#5E6763]">Direct Access Policy</div>
                <div className="text-xs font-semibold text-[#141A17] mt-1.5">
                  No registration gate active
                </div>
              </div>
            </div>
          )}
        </AdminSectionCard>
      )}

      {/* ================================================================= */}
      {/* ROW 4: LIVE ACTIVITY STREAM & RECENT EMAIL DISPATCH LOG           */}
      {/* ================================================================= */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <AdminSectionCard className="lg:col-span-6 p-4 sm:p-5 space-y-3">
          <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-[#ECF0ED]">
            <div className="flex items-center gap-2">
              <Zap className="w-4 h-4 text-[#0B5A42]" />
              <h3 className="text-sm font-bold text-[#141A17]">Live Activity</h3>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('conversations')}
              className="text-xs font-semibold text-[#0B5A42] hover:text-[#05291E] flex items-center gap-1 cursor-pointer"
            >
              <span>Inspect Sessions</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="divide-y divide-[#EFF3F0] max-h-60 overflow-y-auto pr-1">
            {(!live_activity || live_activity.length === 0) ? (
              <div className="py-8 text-center text-xs text-[#6D7873]">
                No real-time operational events logged yet.
              </div>
            ) : (
              live_activity.map((act) => (
                <div key={act.id} className="py-2.5 flex items-start gap-3">
                  <div className="w-7 h-7 rounded-lg bg-[#E9F5EE] text-[#0B5A42] flex items-center justify-center shrink-0 mt-0.5">
                    {act.icon === 'mail' ? (
                      <Mail className="w-3.5 h-3.5" />
                    ) : act.icon === 'user_refresh' ? (
                      <RefreshCw className="w-3.5 h-3.5" />
                    ) : act.icon === 'message' ? (
                      <MessageSquare className="w-3.5 h-3.5" />
                    ) : act.icon === 'file' ? (
                      <FileText className="w-3.5 h-3.5" />
                    ) : act.icon === 'diagram' ? (
                      <Sparkles className="w-3.5 h-3.5" />
                    ) : (
                      <Users className="w-3.5 h-3.5" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-medium text-[#191D1B] leading-snug">{act.title}</p>
                    <span className="text-[11px] text-[#6D7873]">{act.time}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </AdminSectionCard>

        <AdminSectionCard className="lg:col-span-6 p-4 sm:p-5 space-y-3">
          <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-[#ECF0ED]">
            <div className="flex items-center gap-2">
              <Mail className="w-4 h-4 text-[#0B5A42]" />
              <h3 className="text-sm font-bold text-[#141A17]">Recent Email Activity</h3>
            </div>
            <button
              type="button"
              onClick={() => onNavigateTab('email')}
              className="text-xs font-semibold text-[#0B5A42] hover:text-[#05291E] flex items-center gap-1 cursor-pointer"
            >
              <span>View Audit Log</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="divide-y divide-[#EFF3F0] max-h-60 overflow-y-auto pr-1">
            {(!recent_emails || recent_emails.length === 0) ? (
              <div className="py-8 text-center text-xs text-[#6D7873]">
                No transactional emails dispatched for this scope yet.
              </div>
            ) : (
              recent_emails.map((em) => (
                <div key={em.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-[#191D1B] truncate">{em.subject}</div>
                    <div className="text-[11px] text-[#5E6763] mt-0.5 truncate">
                      {em.recipient ? `${em.recipient} • ` : ''}
                      {em.time}
                    </div>
                  </div>
                  <AdminStatusBadge
                    tone={
                      em.status === 'sent'
                        ? 'success'
                        : em.status === 'failed'
                        ? 'danger'
                        : 'neutral'
                    }
                  >
                    {em.status}
                  </AdminStatusBadge>
                </div>
              ))
            )}
          </div>
        </AdminSectionCard>
      </div>
    </div>
  );
};
