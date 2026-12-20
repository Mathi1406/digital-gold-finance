import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeftRight, Eye, Plus } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { Customer, GoldAccount, PaginatedResponse } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { FilterPanel } from '@/components/ui/FilterPanel';
import { SearchInput } from '@/components/ui/SearchInput';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { FormDialog } from '@/components/ui/FormDialog';
import { formatDateIN, formatGrams, formatINR, getApiErrorMessage } from '@/utils/format';

export function GoldAccountsPage() {
  const { hasPermission } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [search, setSearch] = useState('');
  const [purity, setPurity] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [transferOpen, setTransferOpen] = useState(false);

  const [newCustomerId, setNewCustomerId] = useState('');
  const [newPurity, setNewPurity] = useState('22K');
  const [openingBal, setOpeningBal] = useState('0');

  const [fromId, setFromId] = useState('');
  const [toId, setToId] = useState('');
  const [transferGrams, setTransferGrams] = useState('');
  const [transferDesc, setTransferDesc] = useState('');

  const canWrite = hasPermission('gold_accounts:write');

  const { data, isLoading } = useQuery({
    queryKey: ['gold-accounts', search, purity, status, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), page_size: '15' });
      if (search) params.set('search', search);
      if (purity) params.set('gold_purity', purity);
      if (status) params.set('account_status', status);
      return (await apiClient.get<PaginatedResponse<GoldAccount>>(`/gold-accounts?${params.toString()}`)).data;
    },
  });

  const { data: customersList } = useQuery({
    queryKey: ['customers-dropdown'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Customer>>('/customers?page_size=100')).data.items,
    enabled: createOpen,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/gold-accounts', {
        customer_id: Number(newCustomerId),
        gold_purity: newPurity,
        opening_balance: openingBal || '0',
      }),
    onSuccess: () => {
      toast('Gold account created', 'success');
      setCreateOpen(false);
      qc.invalidateQueries({ queryKey: ['gold-accounts'] });
    },
    onError: (err) => toast('Creation failed', 'error', getApiErrorMessage(err)),
  });

  const transferMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/gold-accounts/transfer', {
        from_account_id: Number(fromId),
        to_account_id: Number(toId),
        grams: transferGrams,
        description: transferDesc || 'Demo gold transfer',
      }),
    onSuccess: () => {
      toast('Gold transfer completed', 'success');
      setTransferOpen(false);
      qc.invalidateQueries({ queryKey: ['gold-accounts'] });
    },
    onError: (err) => toast('Transfer failed', 'error', getApiErrorMessage(err)),
  });

  const columns: Column<GoldAccount>[] = [
    {
      key: 'account_number',
      header: 'Account Number',
      render: (a) => (
        <div>
          <p className="font-mono text-xs font-bold text-navy">{a.account_number}</p>
          <p className="text-[11px] text-slate-500">{a.account_code}</p>
        </div>
      ),
    },
    {
      key: 'customer_name',
      header: 'Customer',
      render: (a) => (
        <div>
          <p className="text-xs font-semibold text-charcoal">{a.customer_name}</p>
          <p className="text-[11px] text-slate-500">{a.customer_code}</p>
        </div>
      ),
    },
    { key: 'account_type', header: 'Type', render: (a) => <span className="text-xs font-medium">{a.account_type}</span> },
    { key: 'opening_date', header: 'Opened', render: (a) => <span className="text-xs">{formatDateIN(a.opening_date)}</span> },
    { key: 'current_balance', header: 'Balance', align: 'right', render: (a) => <span className="text-xs font-bold text-navy">{formatGrams(a.current_balance)}</span> },
    { key: 'estimated_value', header: 'Est. Value', align: 'right', render: (a) => <span className="text-xs font-semibold text-gold-700">{formatINR(a.estimated_value)}</span> },
    { key: 'account_status', header: 'Status', render: (a) => <StatusBadge status={a.account_status} /> },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (a) => (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            navigate(`/gold-accounts/${a.id}`);
          }}
          className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-navy hover:bg-slate-50"
        >
          <Eye className="h-3.5 w-3.5" /> View
        </button>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Digital Gold Accounts"
        subtitle="Manage 18K, 22K, and 24K customer gold wallets and immutable ledgers"
        breadcrumbs={[{ label: 'Gold Accounts' }]}
        actions={
          canWrite && (
            <>
              <button
                type="button"
                onClick={() => setTransferOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-charcoal hover:bg-slate-50"
              >
                <ArrowLeftRight className="h-4 w-4 text-gold-700" /> Transfer Gold
              </button>
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700"
              >
                <Plus className="h-4 w-4" /> New Gold Account
              </button>
            </>
          )
        }
      />

      <FilterPanel>
        <SearchInput value={search} onChange={(v) => { setSearch(v); setPage(1); }} placeholder="Search account # or customer..." className="w-full sm:w-72" />
        <select value={purity} onChange={(e) => { setPurity(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Purities</option>
          <option value="24K">24K Gold</option>
          <option value="22K">22K Gold</option>
          <option value="18K">18K Gold</option>
        </select>
        <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Status</option>
          <option value="Active">Active</option>
          <option value="Frozen">Frozen</option>
        </select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        rowKey={(a) => a.id}
        page={data?.page ?? 1}
        totalPages={data?.total_pages ?? 1}
        total={data?.total ?? 0}
        onPageChange={setPage}
        onRowClick={(a) => navigate(`/gold-accounts/${a.id}`)}
      />

      <FormDialog open={createOpen} title="Create Digital Gold Account" onClose={() => setCreateOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Customer *</label>
            <select required value={newCustomerId} onChange={(e) => setNewCustomerId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select customer...</option>
              {(customersList ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.customer_code} — {c.full_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Gold Purity *</label>
            <select value={newPurity} onChange={(e) => setNewPurity(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="22K">22K Gold</option>
              <option value="24K">24K Gold</option>
              <option value="18K">18K Gold</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Opening Balance (grams)</label>
            <input type="number" step="0.0001" min="0" value={openingBal} onChange={(e) => setOpeningBal(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={createMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {createMutation.isPending ? 'Creating...' : 'Create Account'}
            </button>
          </div>
        </form>
      </FormDialog>

      <FormDialog open={transferOpen} title="Transfer Gold Between Demo Accounts" subtitle="Accounts must share the same gold purity." onClose={() => setTransferOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            transferMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">From Account *</label>
            <select required value={fromId} onChange={(e) => setFromId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select source account...</option>
              {(data?.items ?? []).map((a) => (
                <option key={a.id} value={a.id}>{a.account_number} ({a.customer_name} — {formatGrams(a.current_balance)})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">To Account *</label>
            <select required value={toId} onChange={(e) => setToId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select destination account...</option>
              {(data?.items ?? []).map((a) => (
                <option key={a.id} value={a.id}>{a.account_number} ({a.customer_name} — {a.gold_purity})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Grams *</label>
            <input type="number" step="0.0001" min="0.0001" required value={transferGrams} onChange={(e) => setTransferGrams(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Description</label>
            <input type="text" value={transferDesc} onChange={(e) => setTransferDesc(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setTransferOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={transferMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {transferMutation.isPending ? 'Transferring...' : 'Confirm Transfer'}
            </button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
