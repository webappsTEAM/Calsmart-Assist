import React from 'react';
import { AlertCircle, RefreshCw, Inbox } from 'lucide-react';

interface AdminSectionCardProps {
  children: React.ReactNode;
  className?: string;
}

/** Standard crisp 12px white enterprise card surface for Admin modules. */
export const AdminSectionCard: React.FC<AdminSectionCardProps> = ({ children, className = '' }) => (
  <div className={`bg-white border border-[#DDE2DE] rounded-xl shadow-[0_1px_2px_rgba(5,41,30,0.04)] ${className}`}>
    {children}
  </div>
);

interface AdminModuleHeaderProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  actions?: React.ReactNode;
}

/** Shared sub-module header bar matching CALDIM emerald/mint hierarchy. */
export const AdminModuleHeader: React.FC<AdminModuleHeaderProps> = ({
  icon,
  title,
  description,
  actions,
}) => (
  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-[#E6ECE7]">
    <div className="flex items-start sm:items-center gap-3 min-w-0">
      <div className="w-10 h-10 rounded-lg bg-[#E8F4ED] text-[#0B5A42] flex items-center justify-center shrink-0">
        {icon}
      </div>
      <div className="min-w-0">
        <h2 className="text-[15px] font-bold text-[#191D1B] tracking-tight truncate">{title}</h2>
        <p className="text-xs text-[#5E6763] mt-0.5 leading-snug">{description}</p>
      </div>
    </div>
    {actions && <div className="flex items-center flex-wrap gap-2 shrink-0">{actions}</div>}
  </div>
);

export type StatusTone = 'success' | 'neutral' | 'warning' | 'danger' | 'brand';

const TONE_CLASSES: Record<StatusTone, string> = {
  success: 'bg-[#E8F5EE] text-[#0B5A42] border-[#BCE0CB]',
  brand: 'bg-[#E6F1ED] text-[#0D4F3C] border-[#C5DDD3]',
  neutral: 'bg-[#F2F4F2] text-[#4E5A54] border-[#DCE2DE]',
  warning: 'bg-[#FEF6E6] text-[#94560E] border-[#F4DBAB]',
  danger: 'bg-[#FDF0F0] text-[#B43C3C] border-[#F3C8C8]',
};

interface AdminStatusBadgeProps {
  tone?: StatusTone;
  children: React.ReactNode;
  className?: string;
}

/** Unified CALDIM semantic badge (no blue/purple gradients). */
export const AdminStatusBadge: React.FC<AdminStatusBadgeProps> = ({
  tone = 'neutral',
  children,
  className = '',
}) => (
  <span
    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-semibold capitalize ${TONE_CLASSES[tone]} ${className}`}
  >
    {children}
  </span>
);

interface AdminErrorBannerProps {
  message: string;
  onRetry?: () => void;
}

/** Accessible inline error notice with optional retry button. */
export const AdminErrorBanner: React.FC<AdminErrorBannerProps> = ({ message, onRetry }) => (
  <div
    role="alert"
    className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 py-3 rounded-xl bg-[#FDF0F0] border border-[#F3C8C8] text-[#9B2C2C] text-xs"
  >
    <div className="flex items-center gap-2 font-medium">
      <AlertCircle className="w-4 h-4 shrink-0 text-[#B43C3C]" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-[#E7B6B6] hover:bg-[#FAF2F2] text-[#9B2C2C] font-semibold text-xs transition-colors shrink-0 cursor-pointer"
      >
        <RefreshCw className="w-3.5 h-3.5" />
        <span>Retry</span>
      </button>
    )}
  </div>
);

interface AdminEmptyStateProps {
  message: string;
  action?: React.ReactNode;
}

/** Clean centered empty state without decorative clutter. */
export const AdminEmptyState: React.FC<AdminEmptyStateProps> = ({ message, action }) => (
  <div className="py-12 px-4 text-center bg-[#F7F9F7] border border-[#E5EAE6] rounded-xl flex flex-col items-center justify-center gap-2">
    <Inbox className="w-6 h-6 text-[#8B9690]" strokeWidth={1.6} />
    <p className="text-xs font-medium text-[#5E6763] max-w-md">{message}</p>
    {action && <div className="mt-1">{action}</div>}
  </div>
);

interface AdminLoadingStateProps {
  label?: string;
}

export const AdminLoadingState: React.FC<AdminLoadingStateProps> = ({
  label = 'Loading operational data...',
}) => (
  <div className="py-12 text-center text-xs text-[#5E6763] flex items-center justify-center gap-2">
    <RefreshCw className="w-4 h-4 animate-spin text-[#0D664D]" />
    <span>{label}</span>
  </div>
);

