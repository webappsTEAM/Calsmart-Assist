import React, { useState } from 'react';
import { 
  Users, 
  UserPlus, 
  RotateCcw, 
  UserCheck, 
  MessageSquare, 
  Mail, 
  Code, 
  TrendingUp, 
  CheckCircle2, 
  AlertCircle, 
  Clock, 
  ArrowRight,
  FileText
} from 'lucide-react';
import type { CommandCenterMetrics } from '../../types';

interface CommandCenterOverviewProps {
  metrics: CommandCenterMetrics;
  onOpenManageLimit: () => void;
  onNavigateTab: (tab: string) => void;
  onOpenVisitorDetail?: (visitorId: string) => void;
}

export const CommandCenterOverview: React.FC<CommandCenterOverviewProps> = ({
  metrics,
  onOpenManageLimit,
  onNavigateTab,
  onOpenVisitorDetail
}) => {
  const [userTrendView, setUserTrendView] = useState<'users' | 'returning' | 'unique'>('users');

  const { kpis, user_trend, user_composition, industry_distribution, api_usage_trend, api_limits, email_communication, recent_emails, live_activity } = metrics;

  const renderTrendBadge = (trendObj?: { change_label?: string; trend?: string }) => {
    if (!trendObj || !trendObj.change_label) return null;
    const isUp = trendObj.trend === 'up';
    const isDown = trendObj.trend === 'down';
    const colorClass = isUp ? 'text-emerald-700 bg-emerald-50' : (isDown ? 'text-rose-700 bg-rose-50' : 'text-[#68716D] bg-[#F0F2EF]');
    return (
      <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${colorClass} flex items-center gap-0.5`}>
        {isUp && '▲ '}
        {isDown && '▼ '}
        {trendObj.change_label}
      </span>
    );
  };

  // Dynamic calculations for User Trend SVG
  const maxUserTrendVal = Math.max(
    ...user_trend.map(d => Math.max(d.unique_users, d.new_users + d.returning_users)),
    5
  );
  const yCeil = maxUserTrendVal <= 10 ? 10 : (maxUserTrendVal <= 30 ? 30 : (maxUserTrendVal <= 60 ? 60 : (maxUserTrendVal <= 100 ? 100 : Math.ceil(maxUserTrendVal / 50) * 50)));
  const yMid = Math.round(yCeil / 2);
  const chartHeight = 90;
  const baseY = 130;

  const linePoints = user_trend.map((d, idx) => {
    const x = 55 + idx * 58 + 12;
    const y = baseY - (yCeil > 0 ? (d.unique_users / yCeil) * chartHeight : 0);
    return { x, y, val: d.unique_users };
  });
  const linePathD = linePoints.map((p, idx) => (idx === 0 ? `M ${p.x} ${p.y}` : `L ${p.x} ${p.y}`)).join(' ');

  // Dynamic calculations for User Composition Donut (r=38, C=238.76)
  const circ = 238.76;
  const newDash = (user_composition.new_users_pct / 100) * circ;
  const retDash = (user_composition.returning_users_pct / 100) * circ;
  const othDash = (user_composition.others_pct / 100) * circ;

  // Dynamic calculations for API Usage Trend SVG
  const maxApiUsageVal = Math.max(...api_usage_trend.map(p => p.requests), 5);
  const apiYCeil = maxApiUsageVal <= 10 ? 10 : (maxApiUsageVal <= 50 ? 50 : (maxApiUsageVal <= 100 ? 100 : Math.ceil(maxApiUsageVal / 100) * 100));
  const apiPoints = api_usage_trend.map((p, idx) => {
    const x = 40 + idx * 55;
    const y = 120 - (apiYCeil > 0 ? (p.requests / apiYCeil) * 90 : 0);
    return { x, y, req: p.requests, day: p.day };
  });
  const apiLineD = apiPoints.length > 0 ? apiPoints.map((p, idx) => (idx === 0 ? `M ${p.x} ${p.y}` : `L ${p.x} ${p.y}`)).join(' ') : 'M 40 120';
  const apiAreaD = apiPoints.length > 0 ? `${apiLineD} L ${apiPoints[apiPoints.length - 1].x} 120 L ${apiPoints[0].x} 120 Z` : '';

  return (
    <div className="space-y-4">
      {/* ========================================================================= */}
      {/* 1. TOP ROW: 7 COMPACT KPI CARDS (Matching Reference Layout Exactly)      */}
      {/* ========================================================================= */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
        {/* KPI 1: Total Users */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-3.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <Users className="w-4 h-4 text-[#126D65]" />
            </div>
            {renderTrendBadge(kpis.total_users)}
          </div>
          <div className="mt-2">
            <span className="text-[11px] font-medium text-[#68716D] block">Total Users</span>
            <span className="text-xl font-bold text-[#191D1B] tracking-tight">{kpis.total_users.value}</span>
          </div>
        </div>

        {/* KPI 2: New Users */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-3.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <UserPlus className="w-4 h-4 text-[#126D65]" />
            </div>
            {renderTrendBadge(kpis.new_users)}
          </div>
          <div className="mt-2">
            <span className="text-[11px] font-medium text-[#68716D] block">New Users</span>
            <span className="text-xl font-bold text-[#191D1B] tracking-tight">{kpis.new_users.value}</span>
          </div>
        </div>

        {/* KPI 3: Returning Users */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-3.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <RotateCcw className="w-4 h-4 text-[#126D65]" />
            </div>
            {renderTrendBadge(kpis.returning_users)}
          </div>
          <div className="mt-2">
            <span className="text-[11px] font-medium text-[#68716D] block">Returning Users</span>
            <span className="text-xl font-bold text-[#191D1B] tracking-tight">{kpis.returning_users.value}</span>
          </div>
        </div>

        {/* KPI 4: Unique Users */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-3.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <UserCheck className="w-4 h-4 text-[#126D65]" />
            </div>
            {renderTrendBadge(kpis.unique_users)}
          </div>
          <div className="mt-2">
            <span className="text-[11px] font-medium text-[#68716D] block">Unique Users</span>
            <span className="text-xl font-bold text-[#191D1B] tracking-tight">{kpis.unique_users.value}</span>
          </div>
        </div>

        {/* KPI 5: Total Sessions */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-3.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <MessageSquare className="w-4 h-4 text-[#126D65]" />
            </div>
            {renderTrendBadge(kpis.total_sessions)}
          </div>
          <div className="mt-2">
            <span className="text-[11px] font-medium text-[#68716D] block">Total Sessions</span>
            <span className="text-xl font-bold text-[#191D1B] tracking-tight">{kpis.total_sessions.value}</span>
          </div>
        </div>

        {/* KPI 6: Emails Sent */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-3.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
              <Mail className="w-4 h-4 text-[#126D65]" />
            </div>
            {renderTrendBadge(kpis.emails_sent)}
          </div>
          <div className="mt-2">
            <span className="text-[11px] font-medium text-[#68716D] block">Emails Sent</span>
            <span className="text-xl font-bold text-[#191D1B] tracking-tight">{kpis.emails_sent.value}</span>
          </div>
        </div>

        {/* KPI 7: API Usage */}
        <div className="bg-white border border-[#DDE2DE] rounded-2xl p-3.5 shadow-2xs col-span-2 sm:col-span-4 lg:col-span-1">
          <div className="flex items-center justify-between">
            <div className="w-7 h-7 rounded-lg bg-[#E8F2F0] text-[#126D65] flex items-center justify-center font-mono font-bold text-xs">
              &lt;/&gt;
            </div>
            <span className="text-[10px] font-medium text-[#68716D]">
              of {Math.round(kpis.api_usage.total_quota / 1000)}k ({kpis.api_usage.usage_pct}%)
            </span>
          </div>
          <div className="mt-2">
            <span className="text-[11px] font-medium text-[#68716D] block">API Usage</span>
            <span className="text-xl font-bold text-[#191D1B] tracking-tight">
              {kpis.api_usage.used.toLocaleString()}
            </span>
            <div className="w-full h-1.5 bg-[#F0F2EF] rounded-full overflow-hidden mt-1.5">
              <div 
                className="h-full bg-gradient-to-r from-[#126D65] to-emerald-500 rounded-full transition-all" 
                style={{ width: `${Math.min(100, kpis.api_usage.usage_pct)}%` }}
              ></div>
            </div>
          </div>
        </div>
      </div>

      {/* ========================================================================= */}
      {/* 2. MIDDLE TWO-COLUMN GRID: Analytics & Management Panels                   */}
      {/* ========================================================================= */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left Column (8 cols): Charts & Live Activity */}
        <div className="lg:col-span-8 space-y-4">
          {/* Row 1: User Trend (Bar + Line) + User Composition (Donut) */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            {/* User Trend Card (md:col-span-7) */}
            <div className="md:col-span-7 bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-[#126D65]" />
                  <h3 className="text-xs font-bold text-[#191D1B]">User Trend</h3>
                </div>

                {/* Filter Pills */}
                <div className="flex items-center gap-1 bg-[#F7F7F4] p-0.5 rounded-lg border border-[#DDE2DE] text-[11px] font-semibold">
                  <button
                    onClick={() => setUserTrendView('users')}
                    className={`px-2.5 py-0.5 rounded-md transition-all ${
                      userTrendView === 'users'
                        ? 'bg-[#104E49] text-white shadow-2xs'
                        : 'text-[#68716D] hover:text-[#191D1B]'
                    }`}
                  >
                    Users
                  </button>
                  <button
                    onClick={() => setUserTrendView('returning')}
                    className={`px-2.5 py-0.5 rounded-md transition-all ${
                      userTrendView === 'returning'
                        ? 'bg-[#104E49] text-white shadow-2xs'
                        : 'text-[#68716D] hover:text-[#191D1B]'
                    }`}
                  >
                    Returning
                  </button>
                  <button
                    onClick={() => setUserTrendView('unique')}
                    className={`px-2.5 py-0.5 rounded-md transition-all ${
                      userTrendView === 'unique'
                        ? 'bg-[#104E49] text-white shadow-2xs'
                        : 'text-[#68716D] hover:text-[#191D1B]'
                    }`}
                  >
                    Unique
                  </button>
                </div>
              </div>

              {/* Stacked Bars + Line Chart SVG Canvas */}
              <div className="h-44 w-full pt-2">
                <svg className="w-full h-full overflow-visible" viewBox="0 0 340 160">
                  {/* Grid Lines */}
                  {[0, 30, 60, 90].map((y, idx) => (
                    <line key={idx} x1="30" y1={y + 40} x2="330" y2={y + 40} stroke="#F0F2EF" strokeDasharray="3 3" />
                  ))}
                  {/* Dynamic Y Axis Labels */}
                  <text x="10" y="44" className="text-[10px] fill-[#8E9893]">{yCeil}</text>
                  <text x="10" y="74" className="text-[10px] fill-[#8E9893]">{Math.round(yCeil * 2 / 3)}</text>
                  <text x="10" y="104" className="text-[10px] fill-[#8E9893]">{Math.round(yCeil / 3)}</text>
                  <text x="20" y="134" className="text-[10px] fill-[#8E9893]">0</text>

                  {/* 5 Days Dynamic Bars */}
                  {user_trend.map((d, idx) => {
                    const x = 55 + idx * 58;
                    const newHeight = yCeil > 0 ? (d.new_users / yCeil) * chartHeight : 0;
                    const returningHeight = yCeil > 0 ? (d.returning_users / yCeil) * chartHeight : 0;
                    const uniqueHeight = yCeil > 0 ? (d.unique_users / yCeil) * chartHeight : 0;

                    return (
                      <g key={idx}>
                        {userTrendView === 'users' && (
                          <>
                            {/* New Users Bar (Bottom Dark Teal) */}
                            <rect
                              x={x}
                              y={baseY - newHeight}
                              width="24"
                              height={newHeight}
                              fill="#104E49"
                              rx="3"
                            />
                            {/* Returning Users Bar (Top Light Teal) */}
                            <rect
                              x={x}
                              y={baseY - (newHeight + returningHeight)}
                              width="24"
                              height={returningHeight}
                              fill="#66C1B6"
                              rx="3"
                            />
                          </>
                        )}
                        {userTrendView === 'returning' && (
                          <rect
                            x={x}
                            y={baseY - returningHeight}
                            width="24"
                            height={returningHeight}
                            fill="#66C1B6"
                            rx="3"
                          />
                        )}
                        {userTrendView === 'unique' && (
                          <rect
                            x={x}
                            y={baseY - uniqueHeight}
                            width="24"
                            height={uniqueHeight}
                            fill="#126D65"
                            rx="3"
                          />
                        )}
                        {/* X Axis Label */}
                        <text x={x + 12} y="148" textAnchor="middle" className="text-[10px] fill-[#68716D] font-medium">
                          {d.day}
                        </text>
                      </g>
                    );
                  })}

                  {/* Unique Users Line Overlay with Green Circles */}
                  {userTrendView !== 'returning' && (
                    <>
                      <path
                        d={linePathD}
                        fill="none"
                        stroke="#16A34A"
                        strokeWidth="2.5"
                      />
                      {linePoints.map((p, idx) => (
                        <g key={`dot-${idx}`}>
                          <circle cx={p.x} cy={p.y} r="4" fill="#FFFFFF" stroke="#16A34A" strokeWidth="2" />
                        </g>
                      ))}
                    </>
                  )}
                </svg>
              </div>

              {/* Chart Legend */}
              <div className="flex items-center justify-center gap-4 text-[10px] text-[#68716D] pt-1">
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-xs bg-[#104E49]"></span>
                  <span>New Users</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-xs bg-[#66C1B6]"></span>
                  <span>Returning Users</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-0.5 bg-[#16A34A]"></span>
                  <span>Unique Users</span>
                </div>
              </div>
            </div>

            {/* User Composition Donut Card (md:col-span-5) */}
            <div className="md:col-span-5 bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3 flex flex-col justify-between">
              <div className="flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-[#126D65]" />
                <h3 className="text-xs font-bold text-[#191D1B]">User Composition</h3>
              </div>

              {/* Donut Chart with Center Metric */}
              <div className="flex items-center justify-center py-2 relative">
                <svg className="w-32 h-32 transform -rotate-90" viewBox="0 0 100 100">
                  {/* Background Track */}
                  <circle cx="50" cy="50" r="38" fill="none" stroke="#F0F2EF" strokeWidth="12" />
                  {user_composition.unique_users > 0 && (
                    <>
                      {/* New Users Arc */}
                      <circle 
                        cx="50" 
                        cy="50" 
                        r="38" 
                        fill="none" 
                        stroke="#104E49" 
                        strokeWidth="12"
                        strokeDasharray={`${newDash} ${circ - newDash}`}
                        strokeDashoffset="0"
                      />
                      {/* Returning Users Arc */}
                      <circle 
                        cx="50" 
                        cy="50" 
                        r="38" 
                        fill="none" 
                        stroke="#66C1B6" 
                        strokeWidth="12"
                        strokeDasharray={`${retDash} ${circ - retDash}`}
                        strokeDashoffset={`${-newDash}`}
                      />
                      {/* Others Arc */}
                      {othDash > 0 && (
                        <circle 
                          cx="50" 
                          cy="50" 
                          r="38" 
                          fill="none" 
                          stroke="#DDE2DE" 
                          strokeWidth="12"
                          strokeDasharray={`${othDash} ${circ - othDash}`}
                          strokeDashoffset={`${-(newDash + retDash)}`}
                        />
                      )}
                    </>
                  )}
                </svg>
                {/* Center Text */}
                <div className="absolute text-center">
                  <span className="text-base font-bold text-[#191D1B] block leading-tight">
                    {user_composition.unique_users}
                  </span>
                  <span className="text-[10px] text-[#68716D] block leading-none">
                    Unique Users
                  </span>
                </div>
              </div>

              {/* Donut Legend */}
              <div className="space-y-1.5 text-xs pt-1">
                <div className="flex items-center justify-between text-[#191D1B]">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-xs bg-[#104E49]"></span>
                    <span className="text-[11px] font-medium">New Users</span>
                  </div>
                  <span className="font-bold text-[11px]">{user_composition.new_users_pct}% ({user_composition.new_users})</span>
                </div>
                <div className="flex items-center justify-between text-[#191D1B]">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-xs bg-[#66C1B6]"></span>
                    <span className="text-[11px] font-medium">Returning Users</span>
                  </div>
                  <span className="font-bold text-[11px]">{user_composition.returning_users_pct}% ({user_composition.returning_users})</span>
                </div>
                <div className="flex items-center justify-between text-[#191D1B]">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-xs bg-[#DDE2DE]"></span>
                    <span className="text-[11px] font-medium">Others</span>
                  </div>
                  <span className="font-bold text-[11px]">{user_composition.others_pct}%</span>
                </div>
              </div>
            </div>
          </div>

          {/* Row 2: Unique Users by Industry + API Usage (Last 5 Days) */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            {/* Unique Users by Industry (md:col-span-6) */}
            <div className="md:col-span-6 bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Users className="w-4 h-4 text-[#126D65]" />
                  <h3 className="text-xs font-bold text-[#191D1B]">Unique Users by Industry</h3>
                </div>
                <button
                  onClick={() => onNavigateTab('visitors')}
                  className="text-[11px] font-semibold text-[#126D65] hover:text-[#104E49]"
                >
                  View All →
                </button>
              </div>

              {/* Progress Bars */}
              <div className="space-y-2.5 pt-1">
                {industry_distribution.length === 0 ? (
                  <div className="py-8 text-center text-xs text-[#8E9893]">
                    No visitor industry data recorded for this period
                  </div>
                ) : (
                  industry_distribution.map((ind, idx) => (
                    <div key={idx} className="space-y-1">
                      <div className="flex items-center justify-between text-xs font-medium text-[#191D1B]">
                        <span>{ind.industry}</span>
                        <span className="font-bold text-[#126D65]">{ind.pct}% ({ind.count})</span>
                      </div>
                      <div className="w-full h-2 bg-[#F0F2EF] rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full transition-all duration-500"
                          style={{
                            width: `${ind.pct}%`,
                            backgroundColor: idx === 0 ? '#104E49' : idx === 1 ? '#126D65' : idx === 2 ? '#48A398' : '#72C7BB'
                          }}
                        ></div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* API Usage (Last 5 Days) (md:col-span-6) */}
            <div className="md:col-span-6 bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className="w-4 h-4 text-[#126D65] font-mono font-bold text-xs">&lt;/&gt;</div>
                  <h3 className="text-xs font-bold text-[#191D1B]">API Usage (Last 5 Days)</h3>
                </div>
                <button
                  onClick={() => onNavigateTab('api')}
                  className="text-[11px] font-semibold text-[#126D65] hover:text-[#104E49]"
                >
                  Details →
                </button>
              </div>

              {/* Line Area Chart */}
              <div className="h-44 w-full pt-1">
                <svg className="w-full h-full overflow-visible" viewBox="0 0 280 140">
                  {/* Grid Lines */}
                  {[0, 30, 60, 90].map((y, idx) => (
                    <line key={idx} x1="25" y1={y + 30} x2="275" y2={y + 30} stroke="#F0F2EF" strokeDasharray="3 3" />
                  ))}
                  {/* Dynamic Y Axis Labels */}
                  <text x="5" y="34" className="text-[9px] fill-[#8E9893]">{apiYCeil >= 1000 ? `${Math.round(apiYCeil / 1000)}k` : apiYCeil}</text>
                  <text x="5" y="64" className="text-[9px] fill-[#8E9893]">{apiYCeil >= 1000 ? `${Math.round((apiYCeil * 2 / 3) / 1000)}k` : Math.round(apiYCeil * 2 / 3)}</text>
                  <text x="5" y="94" className="text-[9px] fill-[#8E9893]">{apiYCeil >= 1000 ? `${Math.round((apiYCeil / 3) / 1000)}k` : Math.round(apiYCeil / 3)}</text>
                  <text x="15" y="124" className="text-[9px] fill-[#8E9893]">0</text>

                  {/* Gradient Area Fill */}
                  <defs>
                    <linearGradient id="apiAreaGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#126D65" stopOpacity="0.25" />
                      <stop offset="100%" stopColor="#126D65" stopOpacity="0.0" />
                    </linearGradient>
                  </defs>
                  {apiAreaD && (
                    <path
                      d={apiAreaD}
                      fill="url(#apiAreaGrad)"
                    />
                  )}
                  {/* Area Line */}
                  <path
                    d={apiLineD}
                    fill="none"
                    stroke="#126D65"
                    strokeWidth="2.5"
                  />
                  {/* Dynamic Dots & Labels */}
                  {apiPoints.map((p, idx) => (
                    <g key={idx}>
                      <circle cx={p.x} cy={p.y} r="3.5" fill="#FFFFFF" stroke="#126D65" strokeWidth="2" />
                      <text x={p.x} y="135" textAnchor="middle" className="text-[9px] fill-[#68716D]">
                        {p.day}
                      </text>
                    </g>
                  ))}
                </svg>
              </div>
            </div>
          </div>

          {/* Row 3: Live Activity Feed */}
          <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                <h3 className="text-xs font-bold text-[#191D1B]">Live Activity</h3>
              </div>
              <span className="text-[11px] text-[#8E9893]">Real-time operational event stream</span>
            </div>

            <div className="space-y-2">
              {live_activity.length === 0 ? (
                <div className="py-8 text-center text-xs text-[#8E9893]">
                  No live operational events recorded for this period
                </div>
              ) : (
                live_activity.map((act) => (
                  <div 
                    key={act.id} 
                    className="flex items-center justify-between p-2.5 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4]/50 hover:bg-white transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <span className="text-[11px] font-bold text-[#68716D] font-mono min-w-[60px]">
                        {act.time}
                      </span>
                      <span className="text-xs font-medium text-[#191D1B]">
                        {act.title}
                      </span>
                    </div>
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-[#E8F2F0] text-[#126D65]">
                      Logged
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Column (4 cols): API Limits, Email Communication & Recent Emails */}
        <div className="lg:col-span-4 space-y-4">
          {/* Card 1: API Usage & Limits */}
          <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3">
            <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
              <div className="flex items-center gap-2">
                <div className="w-4 h-4 text-[#126D65] font-mono font-bold text-xs">&lt;/&gt;</div>
                <h3 className="text-xs font-bold text-[#191D1B]">API Usage & Limits</h3>
              </div>
              <button
                onClick={onOpenManageLimit}
                className="text-[11px] font-semibold px-2.5 py-1 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-[#126D65] transition-colors"
              >
                Manage Limit
              </button>
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-[#68716D]">Total Quota</span>
                <span className="font-bold text-[#191D1B]">{api_limits.total_quota.toLocaleString()} requests</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[#68716D]">Used</span>
                <span className="font-bold text-[#126D65]">{api_limits.used.toLocaleString()} requests</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[#68716D]">Remaining</span>
                <span className="font-bold text-[#191D1B]">{api_limits.remaining.toLocaleString()} requests</span>
              </div>
              <div className="space-y-1 pt-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-[#68716D]">Usage</span>
                  <span className="font-bold text-[#104E49]">{api_limits.usage_pct}%</span>
                </div>
                <div className="w-full h-2 bg-[#F0F2EF] rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-[#126D65] to-emerald-500 rounded-full"
                    style={{ width: `${api_limits.usage_pct}%` }}
                  ></div>
                </div>
              </div>
            </div>
          </div>

          {/* Card 2: Email Communication */}
          <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3">
            <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
              <div className="flex items-center gap-2">
                <Mail className="w-4 h-4 text-[#126D65]" />
                <h3 className="text-xs font-bold text-[#191D1B]">Email Communication</h3>
              </div>
              <button
                onClick={() => onNavigateTab('email')}
                className="text-[11px] font-semibold text-[#126D65] hover:text-[#104E49] flex items-center gap-1"
              >
                <span>View Details</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            </div>

            {/* Mint Green Banner */}
            <div className="bg-[#E8F8F0] border border-emerald-200 rounded-xl p-3 flex items-center justify-between">
              <div className="flex items-center gap-2 text-emerald-900 text-xs font-bold">
                <Mail className="w-4 h-4 text-emerald-700" />
                <span>Emails Sent</span>
              </div>
              <span className="text-lg font-extrabold text-emerald-950">
                {email_communication.total_sent}
              </span>
            </div>

            {/* Breakdown Status */}
            <div className="space-y-2 text-xs pt-1">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-[#191D1B]">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                  <span>Delivered</span>
                </div>
                <span className="font-bold text-[#191D1B]">
                  {email_communication.delivered} ({email_communication.delivered_pct}%)
                </span>
              </div>

              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-[#191D1B]">
                  <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
                  <span>Failed</span>
                </div>
                <span className="font-bold text-rose-600">
                  {email_communication.failed} ({email_communication.failed_pct}%)
                </span>
              </div>

              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-[#191D1B]">
                  <Clock className="w-3.5 h-3.5 text-[#68716D]" />
                  <span>Pending</span>
                </div>
                <span className="font-bold text-[#68716D]">
                  {email_communication.pending}
                </span>
              </div>
            </div>
          </div>

          {/* Card 3: Recent Email Activity */}
          <div className="bg-white border border-[#DDE2DE] rounded-2xl p-4 shadow-2xs space-y-3">
            <div className="flex items-center justify-between pb-2 border-b border-[#DDE2DE]">
              <div className="flex items-center gap-2">
                <Mail className="w-4 h-4 text-[#126D65]" />
                <h3 className="text-xs font-bold text-[#191D1B]">Recent Email Activity</h3>
              </div>
              <button
                onClick={() => onNavigateTab('email')}
                className="text-[11px] font-semibold text-[#126D65] hover:text-[#104E49] flex items-center gap-1"
              >
                <span>All Emails</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            </div>

            <div className="space-y-2">
              {recent_emails.length === 0 ? (
                <div className="py-8 text-center text-xs text-[#8E9893]">
                  No email transmissions recorded for this period
                </div>
              ) : (
                recent_emails.map((em) => (
                  <div
                    key={em.id}
                    className="flex items-center justify-between p-2 rounded-xl border border-[#DDE2DE] bg-[#F7F7F4]/60 text-xs"
                  >
                    <div className="flex items-center gap-2 min-w-0 pr-2">
                      <Mail className="w-3.5 h-3.5 text-[#126D65] shrink-0" />
                      <span className="font-medium text-[#191D1B] truncate max-w-[140px]">
                        {em.subject}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-[10px] text-[#8E9893]">{em.time}</span>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        em.status === 'sent' 
                          ? 'bg-[#E8F8F0] text-emerald-800 border border-emerald-200' 
                          : 'bg-rose-50 text-rose-700 border border-rose-200'
                      }`}>
                        {em.status === 'sent' ? 'Sent' : 'Failed'}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

