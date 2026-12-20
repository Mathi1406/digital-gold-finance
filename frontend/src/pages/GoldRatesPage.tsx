import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, TrendingUp } from 'lucide-react';
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { GoldRate } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatsCard } from '@/components/ui/StatsCard';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { FormDialog } from '@/components/ui/FormDialog';
import { formatDateIN, formatINR, getApiErrorMessage } from '@/utils/format';

export function GoldRatesPage() {
  const { hasPermission } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = hasPermission('gold_rates:write');

  const [open, setOpen] = useState(false);
  const [purity, setPurity] = useState('22K');
  const [ratePerGram, setRatePerGram] = useState('12000');
  const [effectiveDate, setEffectiveDate] = useState('');
  const [status, setStatus] = useState('Active');

  const { data } = useQuery({
    queryKey: ['gold-rates'],
    queryFn: async () =>
      (await apiClient.get<{ demo_notice: string; active_rates: Record<string, number>; items: GoldRate[] }>('/gold-rates')).data,
  });

  const { data: historyData } = useQuery({
    queryKey: ['gold-rates-history'],
    queryFn: async () => (await apiClient.get<{ items: GoldRate[] }>('/gold-rates/history?limit=80')).data,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/gold-rates', {
        metal_type: purity === 'Silver' ? 'Silver' : 'Gold',
        purity,
        rate_per_gram: ratePerGram,
        effective_date: effectiveDate || undefined,
        status,
      }),
    onSuccess: () => {
      toast('Demo rate updated', 'success');
      setOpen(false);
      qc.invalidateQueries({ queryKey: ['gold-rates'] });
      qc.invalidateQueries({ queryKey: ['gold-rates-history'] });
    },
    onError: (err) => toast('Failed to set rate', 'error', getApiErrorMessage(err)),
  });

  const activateMutation = useMutation({
    mutationFn: (id: number) => apiClient.put(`/gold-rates/${id}`, { status: 'Active' }),
    onSuccess: () => {
      toast('Rate activated', 'success');
      qc.invalidateQueries({ queryKey: ['gold-rates'] });
    },
  });

  // Build chart series grouped by date
  const chartMap = new Map<string, Record<string, number | string>>();
  (historyData?.items ?? []).forEach((r) => {
    const key = formatDateIN(r.effective_date);
    const existing = chartMap.get(key) || { date: key };
    existing[r.purity] = Number(r.rate_per_gram);
    chartMap.set(key, existing);
  });
  const chartRows = Array.from(chartMap.values());

  return (
    <div className="space-y-5">
      <PageHeader
        title="Gold & Silver Rate Management"
        subtitle="DEMO RATE — Fictional test values only, not live market prices."
        breadcrumbs={[{ label: 'Gold Rates' }]}
        actions={
          canWrite && (
            <button
              type="button"
              onClick={() => setOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700"
            >
              <Plus className="h-4 w-4" /> Set / Schedule Rate
            </button>
          )
        }
      />

      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        {(['24K', '22K', '18K', 'Silver'] as const).map((p) => (
          <StatsCard
            key={p}
            title={`${p} Active Rate (DEMO)`}
            value={`${formatINR(data?.active_rates?.[p] ?? 0)} / g`}
            subtitle="Historical orders retain their rate"
            icon={<TrendingUp className="h-4 w-4" />}
            accent="gold"
          />
        ))}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <h3 className="text-sm font-semibold text-navy mb-3">Demo Gold Rate Trend Chart (INR / gram)</h3>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartRows}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: number) => formatINR(v)} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="24K" stroke="#101B2D" strokeWidth={2} />
              <Line type="monotone" dataKey="22K" stroke="#C6A15B" strokeWidth={2} />
              <Line type="monotone" dataKey="18K" stroke="#4069A0" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto shadow-xs">
        <table className="w-full text-left text-xs">
          <thead className="bg-ivory border-b border-slate-200 font-semibold text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-3">Rate ID</th>
              <th className="px-4 py-3">Metal &amp; Purity</th>
              <th className="px-4 py-3 text-right">Rate / gram</th>
              <th className="px-4 py-3">Effective Date</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Created By</th>
              {canWrite && <th className="px-4 py-3 text-right">Action</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data?.items ?? []).slice(0, 30).map((r) => (
              <tr key={r.id} className="hover:bg-ivory/40">
                <td className="px-4 py-2.5 font-mono font-semibold text-navy">{r.rate_code}</td>
                <td className="px-4 py-2.5">{r.metal_type} ({r.purity})</td>
                <td className="px-4 py-2.5 text-right font-bold">{formatINR(r.rate_per_gram)}</td>
                <td className="px-4 py-2.5">{formatDateIN(r.effective_date)} {r.effective_time}</td>
                <td className="px-4 py-2.5"><StatusBadge status={r.status} /></td>
                <td className="px-4 py-2.5 text-slate-500">{r.created_by_name || 'System'}</td>
                {canWrite && (
                  <td className="px-4 py-2.5 text-right">
                    {r.status !== 'Active' && (
                      <button
                        type="button"
                        onClick={() => activateMutation.mutate(r.id)}
                        className="rounded border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-navy hover:bg-slate-50"
                      >
                        Activate
                      </button>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <FormDialog open={open} title="Configure Demo Gold / Silver Rate" subtitle="DEMO RATE only. Never connects to live pricing." onClose={() => setOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Metal Purity *</label>
            <select value={purity} onChange={(e) => setPurity(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="24K">24K Gold</option>
              <option value="22K">22K Gold</option>
              <option value="18K">18K Gold</option>
              <option value="Silver">Silver</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Rate Per Gram (INR) *</label>
            <input type="number" step="0.01" min="1" required value={ratePerGram} onChange={(e) => setRatePerGram(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Effective Date (optional for today)</label>
            <input type="date" value={effectiveDate} onChange={(e) => setEffectiveDate(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Status *</label>
            <select value={status} onChange={(e) => setStatus(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="Active">Active (Immediate)</option>
              <option value="Scheduled">Scheduled (Future)</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={createMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {createMutation.isPending ? 'Saving...' : 'Save Rate'}
            </button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
