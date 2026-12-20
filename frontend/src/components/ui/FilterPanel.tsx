import React from 'react';

export function FilterPanel({ children }: { children: React.ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2.5 rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
      {children}
    </div>
  );
}
