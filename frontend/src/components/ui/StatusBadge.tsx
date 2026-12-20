import { cn } from '@/utils/format';

const STATUS_STYLES: Record<string, string> = {
  Active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Verified: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Successful: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Paid: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'In Stock': 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Matured: 'bg-gold-100 text-gold-800 border-gold-300',
  Confirmed: 'bg-blue-50 text-blue-700 border-blue-200',
  Processing: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  Submitted: 'bg-blue-50 text-blue-700 border-blue-200',
  Scheduled: 'bg-blue-50 text-blue-700 border-blue-200',
  Pending: 'bg-amber-50 text-amber-700 border-amber-200',
  Draft: 'bg-slate-100 text-slate-700 border-slate-200',
  'Low Stock': 'bg-amber-50 text-amber-700 border-amber-200',
  Frozen: 'bg-amber-50 text-amber-700 border-amber-200',
  Suspended: 'bg-amber-50 text-amber-700 border-amber-200',
  Inactive: 'bg-slate-100 text-slate-600 border-slate-200',
  Unverified: 'bg-slate-100 text-slate-600 border-slate-200',
  Failed: 'bg-red-50 text-red-700 border-red-200',
  Cancelled: 'bg-red-50 text-red-700 border-red-200',
  Reversed: 'bg-red-50 text-red-700 border-red-200',
  'Out of Stock': 'bg-red-50 text-red-700 border-red-200',
};

export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const style = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap',
        style,
        className
      )}
    >
      {status}
    </span>
  );
}
