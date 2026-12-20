import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiClient } from '@/api/client';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatsCard } from '@/components/ui/StatsCard';
import { ExportMenu } from '@/components/ui/ExportMenu';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { formatDateIN, formatGrams, formatINR } from '@/utils/format';

type ReportTab = 'payments' | 'customers' | 'gold' | 'orders' | 'schemes';

export function ReportsPage() {
  const [tab, setTab] = useState<ReportTab>('payments');
  const [paymentMethod, setPaymentMethod] = useState('');

  const { data, isLoading } = useQuery({
    queryKey: ['report', tab, paymentMethod],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (tab === 'payments' && paymentMethod) params.set('payment_method', paymentMethod);
      return (await apiClient.get(`/reports/${tab}?${params.toString()}`)).data;
    },
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Reports & Analytics"
        subtitle="Database-backed customer, gold, finance, order, and scheme reports with CSV & PDF exports"
        breadcrumbs={[{ label: 'Reports' }]}
        actions={<ExportMenu csvPath={`/reports/export/${tab}/csv`} pdfPath={`/reports/export/${tab}/pdf`} filenamePrefix={`${tab}_report`} />}
      />

      <div className="flex flex-wrap gap-1 border-b border-slate-200">
        {([
          ['payments', 'Finance & Collections'],
          ['customers', 'Customer Reports'],
          ['gold', 'Gold Vault Reports'],
          ['orders', 'Order Reports'],
          ['schemes', 'Scheme Reports'],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`px-4 py-2.5 text-xs font-semibold border-b-2 ${tab === key ? 'border-navy text-navy' : 'border-transparent text-slate-500'}`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'payments' && (
        <div className="flex items-center gap-2">
          <select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
            <option value="">All Payment Methods</option>
            <option value="UPI (simulated)">UPI (simulated)</option>
            <option value="Bank Transfer (simulated)">Bank Transfer (simulated)</option>
            <option value="Card (simulated)">Card (simulated)</option>
            <option value="Cash">Cash</option>
          </select>
        </div>
      )}

      {isLoading || !data ? (
        <LoadingSkeleton rows={6} />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(data.summary)
              .filter(([, v]) => typeof v !== 'object')
              .map(([k, v]) => (
                <StatsCard
                  key={k}
                  title={k.replace(/_/g, ' ')}
                  value={
                    k.includes('amount') || k.includes('value') || k.includes('collected')
                      ? formatINR(v as number)
                      : k.includes('grams') || k.includes('gold')
                      ? formatGrams(v as number)
                      : String(v)
                  }
                  accent="navy"
                />
              ))}
          </div>

          {tab === 'payments' && data.summary.by_method && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <h3 className="text-sm font-semibold text-navy mb-3">Collections by Payment Method</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.summary.by_method}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="method" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: number) => formatINR(v)} />
                    <Bar dataKey="amount" fill="#C6A15B" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto shadow-xs">
            <table className="w-full text-left text-xs">
              <thead className="bg-ivory border-b border-slate-200 font-semibold text-slate-600 uppercase">
                <tr>
                  {data.items[0] &&
                    Object.keys(data.items[0]).map((col) => (
                      <th key={col} className="px-4 py-3">{col.replace(/_/g, ' ')}</th>
                    ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.slice(0, 50).map((row: Record<string, unknown>, idx: number) => (
                  <tr key={idx} className="hover:bg-ivory/40">
                    {Object.entries(row).map(([col, val]) => (
                      <td key={col} className="px-4 py-2.5">
                        {col.includes('date') ? formatDateIN(String(val)) : String(val ?? '-')}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
