import React, { useState } from 'react';
import ReactDOM from 'react-dom/client';
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Coins, Landmark, PackageCheck, Settings2, TrendingUp } from 'lucide-react';
import { apiClient } from '@/api/client';
import type { GoldAccount, PaginatedResponse } from '@/types';
import { formatGrams, formatINR, getApiErrorMessage } from '@/utils/format';

const qc = new QueryClient();

function TradingDashboard() {
  const queryClient = useQueryClient();
  const [selectedAccountId, setSelectedAccountId] = useState<string>('');
  const [buyGrams, setBuyGrams] = useState('1.0000');
  const [sellGrams, setSellGrams] = useState('0.5000');
  const [deliveryGrams, setDeliveryGrams] = useState('1.0000');
  const [deliveryAddress, setDeliveryAddress] = useState('');
  const [loanGrams, setLoanGrams] = useState('1.0000');
  const [loanTenure, setLoanTenure] = useState('12');
  const [message, setMessage] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const notify = (type: 'ok' | 'err', text: string) => {
    setMessage({ type, text });
    setTimeout(() => setMessage(null), 4000);
  };

  const { data: accounts } = useQuery({
    queryKey: ['dg-accounts'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<GoldAccount>>('/gold-accounts?page_size=50')).data.items,
  });

  const { data: currentUser } = useQuery({
    queryKey: ['dg-current-user'],
    queryFn: async () => (await apiClient.get<{ permissions: string[] }>('/auth/me')).data,
  });
  const canManagePolicy = Boolean(
    currentUser?.permissions?.some((permission) => ['gold_rates:write', 'settings:manage'].includes(permission))
  );

  const activeAccId = selectedAccountId || (accounts?.[0]?.id ? String(accounts[0].id) : '');

  const { data: policy } = useQuery({
    queryKey: ['dg-policy'],
    queryFn: async () => (await apiClient.get('/digital-gold/policy')).data,
  });

  const { data: tiers } = useQuery({
    queryKey: ['dg-tiers'],
    queryFn: async () => (await apiClient.get('/digital-gold/tiers')).data,
  });

  const { data: holding } = useQuery({
    queryKey: ['dg-holding', activeAccId],
    queryFn: async () => (await apiClient.get(`/digital-gold/holdings/${activeAccId}/summary`)).data,
    enabled: Boolean(activeAccId),
  });

  const { data: trades } = useQuery({
    queryKey: ['dg-trades'],
    queryFn: async () => (await apiClient.get('/digital-gold/trades')).data,
  });

  const buyMutation = useMutation({
    mutationFn: () => apiClient.post('/digital-gold/buy', { gold_account_id: Number(activeAccId), grams: buyGrams }),
    onSuccess: (res) => {
      notify('ok', `Bought ${res.data.grams} g (${res.data.trade_code}) for ${formatINR(res.data.total_amount)}`);
      queryClient.invalidateQueries({ queryKey: ['dg-holding'] });
      queryClient.invalidateQueries({ queryKey: ['dg-trades'] });
      queryClient.invalidateQueries({ queryKey: ['dg-accounts'] });
    },
    onError: (err) => notify('err', getApiErrorMessage(err)),
  });

  const sellMutation = useMutation({
    mutationFn: (sellAll: boolean) =>
      apiClient.post('/digital-gold/sell', {
        gold_account_id: Number(activeAccId),
        grams: sellAll ? undefined : sellGrams,
        sell_all: sellAll,
      }),
    onSuccess: (res) => {
      notify('ok', `Sold ${res.data.grams} g | Realized Profit: ${formatINR(res.data.realized_profit)}`);
      queryClient.invalidateQueries({ queryKey: ['dg-holding'] });
      queryClient.invalidateQueries({ queryKey: ['dg-trades'] });
      queryClient.invalidateQueries({ queryKey: ['dg-accounts'] });
    },
    onError: (err) => notify('err', getApiErrorMessage(err)),
  });

  const policyMutation = useMutation({
    mutationFn: (patch: Record<string, unknown>) => apiClient.put('/digital-gold/policy', patch),
    onSuccess: () => {
      notify('ok', 'Company policy updated');
      queryClient.invalidateQueries({ queryKey: ['dg-policy'] });
    },
    onError: (err) => notify('err', getApiErrorMessage(err)),
  });

  const deliveryMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/digital-gold/delivery', {
        gold_account_id: Number(activeAccId),
        grams: deliveryGrams,
        delivery_address: deliveryAddress,
      }),
    onSuccess: (res) => {
      notify('ok', `Delivery ${res.data.delivery_code} requested (Service Charge: ${formatINR(res.data.service_charge)})`);
      setDeliveryAddress('');
      queryClient.invalidateQueries({ queryKey: ['dg-holding'] });
    },
    onError: (err) => notify('err', getApiErrorMessage(err)),
  });

  const loanMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/digital-gold/loans', {
        gold_account_id: Number(activeAccId),
        collateral_grams: loanGrams,
        tenure_months: Number(loanTenure),
      }),
    onSuccess: (res) => {
      notify('ok', `Collateral Loan ${res.data.loan_code} sanctioned for ${formatINR(res.data.loan_amount_inr)}`);
    },
    onError: (err) => notify('err', getApiErrorMessage(err)),
  });

  return (
    <div className="min-h-screen bg-ivory text-charcoal">
      <header className="bg-navy text-white px-6 py-4 flex items-center justify-between">
        <div>
          <h1 className="font-serif text-lg font-bold text-gold-200">DigitalGold Finance — Trading, Policies &amp; Tiers</h1>
          <p className="text-xs text-slate-300">Buy/Sell with Profit Tracking • 18K/22K/24K Tiers • Delivery &amp; Collateral Loans</p>
        </div>
        <a href="/" className="rounded-lg bg-gold px-3.5 py-1.5 text-xs font-semibold text-navy hover:bg-gold-400">
          Back to Main CRM
        </a>
      </header>

      <main className="mx-auto max-w-6xl p-6 space-y-6">
        {message && (
          <div className={`rounded-lg border px-4 py-2.5 text-xs font-semibold ${message.type === 'ok' ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-red-50 border-red-200 text-red-800'}`}>
            {message.text}
          </div>
        )}

        {/* Account Selector & Profit Summary */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-bold text-navy flex items-center gap-2">
              <Coins className="h-4 w-4 text-gold-700" /> Select Gold Account
            </h2>
            <select
              value={activeAccId}
              onChange={(e) => setSelectedAccountId(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-xs min-w-72"
            >
              {(accounts ?? []).map((a) => (
                <option key={a.id} value={a.id}>
                  {a.account_number} — {a.customer_name} ({a.gold_purity} | {formatGrams(a.current_balance)})
                </option>
              ))}
            </select>
          </div>

          {holding && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5 text-xs">
              <div className="rounded-lg bg-ivory p-3"><p className="text-slate-500">Holdings</p><p className="font-bold text-navy text-sm">{formatGrams(holding.current_balance_grams)}</p></div>
              <div className="rounded-lg bg-ivory p-3"><p className="text-slate-500">Avg Buy Rate</p><p className="font-bold text-sm">{formatINR(holding.avg_buy_rate_per_gram)}/g</p></div>
              <div className="rounded-lg bg-ivory p-3"><p className="text-slate-500">Current Rate</p><p className="font-bold text-gold-700 text-sm">{formatINR(holding.current_rate_per_gram)}/g</p></div>
              <div className="rounded-lg bg-ivory p-3"><p className="text-slate-500">Market Value</p><p className="font-bold text-navy text-sm">{formatINR(holding.current_market_value)}</p></div>
              <div className="rounded-lg bg-ivory p-3">
                <p className="text-slate-500">Unrealized Profit</p>
                <p className={`font-bold text-sm ${holding.unrealized_profit_inr >= 0 ? 'text-emerald-700' : 'text-red-600'}`}>
                  {formatINR(holding.unrealized_profit_inr)}
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Buy & Sell Panels */}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
            <h3 className="text-sm font-bold text-navy flex items-center gap-2"><TrendingUp className="h-4 w-4 text-emerald-600" /> Buy Digital Gold</h3>
            <label className="block text-xs font-semibold">Grams to Buy</label>
            <input type="number" step="0.0001" min="0.01" value={buyGrams} onChange={(e) => setBuyGrams(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
            <button type="button" onClick={() => buyMutation.mutate()} disabled={buyMutation.isPending} className="w-full rounded-lg bg-navy py-2 text-xs font-semibold text-white hover:bg-navy-700">
              {buyMutation.isPending ? 'Buying...' : 'Buy Gold (with Making & Wastage)'}
            </button>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
            <h3 className="text-sm font-bold text-navy flex items-center gap-2"><TrendingUp className="h-4 w-4 text-gold-700" /> Sell Digital Gold (Up to 100%)</h3>
            <p className="text-xs text-slate-500">You can sell any quantity up to your full available gold balance.</p>
            <label className="block text-xs font-semibold">Grams to Sell</label>
            <input type="number" step="0.0001" min="0.0001" max={holding?.current_balance_grams ?? undefined} value={sellGrams} onChange={(e) => setSellGrams(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
            <div className="grid grid-cols-2 gap-2">
              <button type="button" onClick={() => sellMutation.mutate(false)} disabled={sellMutation.isPending} className="rounded-lg border border-navy py-2 text-xs font-semibold text-navy hover:bg-slate-50">
                Sell Entered Grams
              </button>
              <button type="button" onClick={() => sellMutation.mutate(true)} disabled={sellMutation.isPending} className="rounded-lg bg-gold py-2 text-xs font-semibold text-navy hover:bg-gold-400">
                Sell 100% Holdings
              </button>
            </div>
          </div>
        </div>

        {/* Purity Tiers & Company Policy */}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
            <h3 className="text-sm font-bold text-navy">Metal Purity Tiers</h3>
            <p className="text-[11px] text-slate-500">Purity is the metal grade. Making charges and wastage are separate charge settings; net weight is recorded separately for each physical product.</p>
            <div className="divide-y divide-slate-100 text-xs">
              {(tiers ?? []).map((t: { purity: string; active_rate_per_gram: number; making_charge_per_gram: number; wastage_percentage: number }) => (
                <div key={t.purity} className="grid grid-cols-2 gap-2 py-2 sm:grid-cols-4">
                  <span className="font-bold text-navy">{t.purity === 'Silver' ? 'Silver' : t.purity + ' Gold'}</span>
                  <span>Rate: {formatINR(t.active_rate_per_gram)}/g</span>
                  <span>Making: {formatINR(t.making_charge_per_gram)}/g</span>
                  <span>Wastage: {t.wastage_percentage}%</span>
                </div>
              ))}
            </div>
          </div>

          {policy && canManagePolicy && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h3 className="text-sm font-bold text-navy flex items-center gap-2"><Settings2 className="h-4 w-4 text-navy" /> Company Policy Flags</h3>
              <label className="flex items-center justify-between text-xs">
                <span>Allow Physical Gold Delivery (Base {formatINR(policy.delivery_base_charge)} + {formatINR(policy.delivery_charge_per_gram)}/g)</span>
                <input type="checkbox" checked={policy.allow_physical_delivery} onChange={(e) => policyMutation.mutate({ allow_physical_delivery: e.target.checked })} />
              </label>
              <label className="flex items-center justify-between text-xs">
                <span>Allow Gold-Collateral Loans (Max LTV {policy.max_ltv_percentage}%, {policy.annual_interest_rate}% p.a.)</span>
                <input type="checkbox" checked={policy.allow_gold_collateral_loans} onChange={(e) => policyMutation.mutate({ allow_gold_collateral_loans: e.target.checked })} />
              </label>
            </div>
          )}
        </div>

        {/* Optional Delivery & Collateral Loan */}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {policy?.allow_physical_delivery && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h3 className="text-sm font-bold text-navy flex items-center gap-2"><PackageCheck className="h-4 w-4 text-navy" /> Request Physical Gold Delivery</h3>
              <input type="number" step="0.0001" value={deliveryGrams} onChange={(e) => setDeliveryGrams(e.target.value)} placeholder="Grams" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
              <input type="text" value={deliveryAddress} onChange={(e) => setDeliveryAddress(e.target.value)} placeholder="Delivery Address" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
              <button type="button" onClick={() => deliveryMutation.mutate()} className="w-full rounded-lg bg-navy py-2 text-xs font-semibold text-white">Request Delivery</button>
            </div>
          )}

          {policy?.allow_gold_collateral_loans && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h3 className="text-sm font-bold text-navy flex items-center gap-2"><Landmark className="h-4 w-4 text-gold-700" /> Request Gold-Collateral Loan</h3>
              <input type="number" step="0.0001" value={loanGrams} onChange={(e) => setLoanGrams(e.target.value)} placeholder="Collateral Grams" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
              <input type="number" min="1" max="60" value={loanTenure} onChange={(e) => setLoanTenure(e.target.value)} placeholder="Tenure (months)" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
              <button type="button" onClick={() => loanMutation.mutate()} className="w-full rounded-lg bg-gold py-2 text-xs font-semibold text-navy">Apply for Collateral Loan</button>
            </div>
          )}
        </div>

        {/* Recent Trades */}
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-ivory border-b border-slate-200 font-semibold text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-2.5">Trade ID</th>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5">Purity</th>
                <th className="px-4 py-2.5 text-right">Grams</th>
                <th className="px-4 py-2.5 text-right">Rate/g</th>
                <th className="px-4 py-2.5 text-right">Total</th>
                <th className="px-4 py-2.5 text-right">Realized Profit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(trades ?? []).slice(0, 10).map((t: { id: number; trade_code: string; trade_type: string; purity: string; grams: number; rate_per_gram: number; total_amount: number; realized_profit: number }) => (
                <tr key={t.id}>
                  <td className="px-4 py-2 font-mono font-bold text-navy">{t.trade_code}</td>
                  <td className="px-4 py-2 font-semibold">{t.trade_type}</td>
                  <td className="px-4 py-2">{t.purity}</td>
                  <td className="px-4 py-2 text-right">{formatGrams(t.grams)}</td>
                  <td className="px-4 py-2 text-right">{formatINR(t.rate_per_gram)}</td>
                  <td className="px-4 py-2 text-right font-semibold">{formatINR(t.total_amount)}</td>
                  <td className={`px-4 py-2 text-right font-bold ${Number(t.realized_profit) >= 0 ? 'text-emerald-700' : 'text-red-600'}`}>
                    {formatINR(t.realized_profit)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <TradingDashboard />
    </QueryClientProvider>
  </React.StrictMode>
);
