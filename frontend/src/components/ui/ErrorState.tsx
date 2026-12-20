import { AlertTriangle } from 'lucide-react';

export function ErrorState({
  message = 'Failed to load data.',
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-red-200 bg-red-50/60 px-6 py-10 text-center">
      <AlertTriangle className="h-7 w-7 text-red-600" />
      <p className="mt-2 text-sm font-semibold text-red-800">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-lg bg-navy px-3.5 py-1.5 text-xs font-medium text-white hover:bg-navy-700"
        >
          Retry
        </button>
      )}
    </div>
  );
}
