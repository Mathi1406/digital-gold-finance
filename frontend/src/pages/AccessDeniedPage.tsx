import { Link } from 'react-router-dom';
import { ShieldOff } from 'lucide-react';

export function AccessDeniedPage({ title = 'Access Denied', message = 'You do not have permission to view this page.' }: { title?: string; message?: string }) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center px-4">
      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-red-50 text-red-600">
        <ShieldOff className="h-7 w-7" />
      </div>
      <h1 className="mt-4 text-xl font-bold text-navy">{title}</h1>
      <p className="mt-1 text-sm text-slate-500 max-w-md">{message}</p>
      <Link to="/" className="mt-5 rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white hover:bg-navy-700">
        Return to Dashboard
      </Link>
    </div>
  );
}
