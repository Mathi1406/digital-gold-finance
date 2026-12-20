import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Lock, Plus, Unlock } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { GoldAccount, GoldTransaction, PaginatedResponse } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatsCard } from '@/components/ui/StatsCard';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { FormDialog } from '@/components/ui/FormDialog';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { downloadProtectedFile } from '@/components/ui/ExportMenu';
import { formatDateTimeIN, formatGrams, formatINR, getApiErrorMessage } from '@/utils/format';

export function GoldAccountDetailPage() {
  const { id } = useParams();
  const { hasPermission } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();

  const [page, setPage] = useState(1);
  const [txnOpen, setTxnOpen] = useState(false);
  const [txnType, setTxnType] = useState('Credit');
  const [grams, setGrams] = useState('');
  const [desc, setDesc] = useState('');

  const canWrite = hasPermission('gold_accounts:write');

  const { data: account, isLoading, isError } = useQuery({
    queryKey: ['gold-account', id],
    queryFn: async () => (await apiClient.get<GoldAccount>(`/gold-accounts/${id}`)).data,
  });

  const { data: txns, isLoading: txnsLoading } = useQuery({
    queryKey: ['gold-account-txns', id, page],
    queryFn: async () => (await apiClient.get<PaginatedResponse<GoldTransaction>>(`/gold-accounts/${id}/transactions?page=${page}&page_size=15`)).data,
    enabled: Boolean(id),
  });

  const txnMutation = useMutation({
    mutationFn: () =>
      apiClient.post(`/gold-accounts/${id}/transactions`, {
        transaction_type: txnType,
        grams,
        description: desc || `${txnType} entry`,
      }),
    onSuccess: () => {
      toast('Ledger entry recorded', 'success');
      setTxnOpen(false);
      setGrams('');
      setDesc('');
      qc.invalidateQueries({ queryKey: ['gold-account', id] });
      qc.invalidateQueries({ queryKey: ['gold-account-txns', id] });
    },
    onError: (err) => toast('Transaction failed', 'error', getApiErrorMessage(err)),
  });

  const toggleStatus = useMutation({
    mutationFn: () =>
      apiClient.post(`/gold-accounts/${id}/${account?.account_status === 'Active' ? 'freeze' : 'activate'}`),
    onSuccess: () => {
      toast('Account status updated', 'success');
      qc.invalidateQueries({ queryKey: ['gold-account', id] });
    },
    onError: (err) => toast('Update failed', 'error', getApiErrorMessage(err)),
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (isError || !account) return <ErrorState message="Gold account not found" />;

  const columns: Column<GoldTransaction>[] = [
    { key: 'transaction_code', header: 'Txn ID', render: (t) => <span className="font-mono text-xs font-semibold text-navy">{t.transaction_code}</span> },
    { key: 'transaction_type', header: 'Type', render: (t) => <StatusBadge status={t.transaction_type} /> },
    { key: 'grams', header: 'Grams', align: 'right', render: (t) => <span className="text-xs font-bold">{formatGrams(t.grams)}</span> },
    { key: 'rate_per_gram', header: 'Rate/g', align: 'right', render: (t) => <span className="text-xs">{formatINR(t.rate_per_gram)}</span> },
    { key: 'amount', header: 'Amount', align: 'right', render: (t) => <span className="text-xs font-medium">{formatINR(t.amount)}</span> },
    { key: 'balance_after', header: 'Balance After', align: 'right', render: (t) => <span className="text-xs font-bold text-navy">{formatGrams(t.balance_after)}</span> },
    { key: 'description', header: 'Description', render: (t) => <span className="text-xs text-slate-600">{t.description || '-'}</span> },
    { key: 'transaction_date', header: 'Date', render: (t) => <span className="text-xs">{formatDateTimeIN(t.transaction_date)}</span> },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={`${account.account_number} (${account.account_type})`}
        subtitle={`Customer: ${account.customer_name} (${account.customer_code}) • Immutable Gold Ledger`}
        breadcrumbs={[{ label: 'Gold Accounts', to: '/gold-accounts' }, { label: account.account_number }]}
        actions={
          <>
            <StatusBadge status={account.account_status} />
            <button
              type="button"
              onClick={() => downloadProtectedFile(`/gold-accounts/${id}/statement/pdf`, `statement_${account.account_number}.pdf`)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Statement PDF
            </button>
            {canWrite && (
              <>
                <button
                  type="button"
                  onClick={() => toggleStatus.mutate()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium hover:bg-slate-50"
                >
                  {account.account_status === 'Active' ? <Lock className="h-3.5 w-3.5 text-amber-600" /> : <Unlock className="h-3.5 w-3.5 text-emerald-600" />}
                  {account.account_status === 'Active' ? 'Freeze' : 'Activate'}
                </button>
                <button
                  type="button"
                  onClick={() => setTxnOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700"
                >
                  <Plus className="h-4 w-4" /> Record Entry
                </button>
              </>
            )}
          </>
        }
      />

      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
        <StatsCard title="Current Balance" value={formatGrams(account.current_balance)} accent="gold" />
        <StatsCard title="Purchased Gold" value={formatGrams(account.total_purchased_gold)} accent="green" />
        <StatsCard title="Redeemed Gold" value={formatGrams(account.total_redeemed_gold)} accent="amber" />
        <StatsCard title="Demo Gold Rate" value={`${formatINR(account.current_rate)}/g`} subtitle="DEMO RATE" accent="navy" />
        <StatsCard title="Estimated Value" value={formatINR(account.estimated_value)} accent="gold" />
      </div>

      <DataTable
        columns={columns}
        data={txns?.items ?? []}
        loading={txnsLoading}
        rowKey={(t) => t.id}
        page={txns?.page ?? 1}
        totalPages={txns?.total_pages ?? 1}
        total={txns?.total ?? 0}
        onPageChange={setPage}
      />

      <FormDialog open={txnOpen} title="Record Gold Ledger Entry" subtitle="Immutable ledger: negative balances are blocked." onClose={() => setTxnOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            txnMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Transaction Type *</label>
            <select value={txnType} onChange={(e) => setTxnType(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="Purchase">Purchase (Credit)</option>
              <option value="Credit">Credit Gold</option>
              <option value="Debit">Debit Gold</option>
              <option value="Redemption">Redemption (Debit)</option>
              <option value="Adjustment">Adjustment</option>
              <option value="Reversal">Reversal</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Grams *</label>
            <input type="number" step="0.0001" min="0.0001" required value={grams} onChange={(e) => setGrams(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Description / Audit Note *</label>
            <input type="text" required value={desc} onChange={(e) => setDesc(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setTxnOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={txnMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {txnMutation.isPending ? 'Recording...' : 'Record Entry'}
            </button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
