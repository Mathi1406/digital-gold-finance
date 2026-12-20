import React from 'react';
import { cn } from '@/utils/format';

interface StatsCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  accent?: 'navy' | 'gold' | 'green' | 'amber' | 'red';
  className?: string;
}

const ACCENT_MAP = {
  navy: 'bg-navy-50 text-navy',
  gold: 'bg-gold-100 text-gold-700',
  green: 'bg-emerald-50 text-emerald-700',
  amber: 'bg-amber-50 text-amber-700',
  red: 'bg-red-50 text-red-700',
};

export function StatsCard({ title, value, subtitle, icon, accent = 'navy', className }: StatsCardProps) {
  return (
    <div className={cn('rounded-xl border border-slate-200/80 bg-white p-4 shadow-sm', className)}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500 truncate">{title}</p>
          <p className="mt-1.5 text-xl font-bold text-charcoal tracking-tight truncate">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-slate-500 truncate">{subtitle}</p>}
        </div>
        {icon && (
          <div className={cn('flex h-9 w-9 shrink-0 items-center justify-center rounded-lg', ACCENT_MAP[accent])}>
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}
