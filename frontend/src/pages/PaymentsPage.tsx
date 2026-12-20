import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Eye, Plus, XCircle } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { Customer, PaginatedResponse, Payment } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { FilterPanel } from '@/components/ui/FilterPanel';
import { SearchInput } from '@/components/ui/SearchInput';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { FormDialog } from '@/components/ui/FormDialog';
import { formatDateTimeIN, formatINR, getApiErrorMessage } from '@/utils/format';

export function PaymentsPage() {
  const { hasAnyPermission, hasPermission } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [tab, setTab] = useState<'all' | 'reconciliation'>('all');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [customerId, setCustomerId] = useState('');
  const [amount, setAmount] = useState('5000');
  const [method, setMethod] = useState('UPI (simulated)');
  const [autoSuccess, setAutoSuccess] = useState(true);

  const canWrite = hasAnyPermission('payments:write', 'payments:write_own');
  const canReconcile = hasPermission('payments:reconcile');

  const { data, isLoading } = useQuery({
    queryKey: ['payments', search, statusFilter, methodFilter, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), page_size: '15' });
      if (search) params.set('search', search);
      if (statusFilter) params.set('payment_status', statusFilter);
      if (methodFilter) params.set('payment_method', methodFilter);
      return (await apiClient.get<PaginatedResponse<Payment>>(`/payments?${params.toString()}`)).data;
    },
  });

  const { data: reconData } = useQuery({
    queryKey: ['payments-reconciliation'],
    queryFn: async () => (await apiClient.get<{ summary: Array<{ payment_method: string; payment_status: string; count: number; total_amount: number }>; unreconciled_items: Payment[] }>('/payments/reconciliation')).data,
    enabled: tab === 'reconciliation' && canReconcile,
  });

  const { data: customers } = useQuery({
    queryKey: ['payments-customers'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Customer>>('/customers?page_size=100')).data.items,
    enabled: createOpen,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/payments', {
        customer_id: Number(customerId),
        payment_amount: amount,
        payment_method: method,
        idempotency_key: `PAY-UI-${Date.now()}`,
        auto_simulate_success: autoSuccess,
      }),
    onSuccess: () => {
      toast('Simulated payment recorded', 'success');
      setCreateOpen(false);
      qc.invalidateQueries({ queryKey: ['payments'] });
    },
    onError: (err) => toast('Failed', 'error', getApiErrorMessage(err)),
  });

  const simSuccess = useMutation({
    mutationFn: (id: number) => apiClient.post(`/payments/${id}/simulate-success`),
    onSuccess: () => {
      toast('Payment marked Successful', 'success');
      qc.invalidateQueries({ queryKey: ['payments'] });
    },
    onError: (err) => toast('Error', 'error', getApiErrorMessage(err)),
  });

  const simFail = useMutation({
    mutationFn: (id: number) => apiClient.post(`/payments/${id}/simulate-failure`),
    onSuccess: () => {
      toast('Payment marked Failed', 'info');
      qc.invalidateQueries({ queryKey: ['payments'] });
    },
  });

  const reconcileMutation = useMutation({
    mutationFn: (id: number) => apiClient.post(`/payments/${id}/reconcile`),
    onSuccess: () => {
      toast('Payment reconciled', 'success');
      qc.invalidateQueries({ queryKey: ['payments-reconciliation'] });
    },
  });

  const columns: Column<Payment>[] = [
    { key: 'payment_code', header: 'Payment ID', render: (p) => <span className="font-mono text-xs font-bold text-navy">{p.payment_code}</span> },
    { key: 'receipt_number', header: 'Receipt #', render: (p) => <span className="font-mono text-xs">{p.receipt_number}</span> },
    { key: 'customer_name', header: 'Customer', render: (p) => <span className="text-xs font-medium">{p.customer_name}</span> },
    { key: 'payment_method', header: 'Method', render: (p) => <span className="text-xs">{p.payment_method}</span> },
    { key: 'payment_amount', header: 'Amount', align: 'right', render: (p) => <span className="text-xs font-bold text-navy">{formatINR(p.payment_amount)}</span> },
    { key: 'payment_status', header: 'Status', render: (p) => <StatusBadge status={p.payment_status} /> },
    { key: 'payment_date', header: 'Date', render: (p) => <span className="text-xs">{formatDateTimeIN(p.payment_date)}</span> },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (p) => (
        <div className="inline-flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
          <button type="button" onClick={() => navigate(`/payments/${p.id}`)} className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy" title="View Receipt">
            <Eye className="h-3.5 w-3.5" />
          </button>
          {canWrite && p.payment_status === 'Pending' && (
            <>
              <button type="button" onClick={() => simSuccess.mutate(p.id)} className="rounded p-1.5 text-emerald-600 hover:bg-emerald-50" title="Simulate Success">
                <CheckCircle2 className="h-3.5 w-3.5" />
              </button>
              <button type="button" onClick={() => simFail.mutate(p.id)} className="rounded p-1.5 text-red-600 hover:bg-red-50" title="Simulate Failure">
                <XCircle className="h-3.5 w-3.5" />
              </button>
            </>
          )}
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Payment Management (Simulated)"
        subtitle="Simulated payment workflows only — no real gateway, card numbers, or UPI PINs"
        breadcrumbs={[{ label: 'Payments' }]}
        actions={
          canWrite && (
            <button type="button" onClick={() => setCreateOpen(true)} className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700">
              <Plus className="h-4 w-4" /> Record Payment
            </button>
          )
        }
      />

      {canReconcile && (
        <div className="mb-4 flex gap-2 border-b border-slate-200">
          <button type="button" onClick={() => setTab('all')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'all' ? 'border-navy text-navy' : 'border-transparent text-slate-500'}`}>
            All Payments
          </button>
          <button type="button" onClick={() => setTab('reconciliation')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'reconciliation' ? 'border-navy text-navy' : 'border-transparent text-slate-500'}`}>
            Payment Reconciliation
          </button>
        </div>
      )}

      {tab === 'all' ? (
        <>
          <FilterPanel>
            <SearchInput value={search} onChange={(v) => { setSearch(v); setPage(1); }} placeholder="Search payment, receipt, reference..." className="w-full sm:w-72" />
            <select value={methodFilter} onChange={(e) => { setMethodFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
              <option value="">All Methods</option>
              <option value="UPI (simulated)">UPI (simulated)</option>
              <option value="Bank Transfer (simulated)">Bank Transfer (simulated)</option>
              <option value="Card (simulated)">Card (simulated)</option>
              <option value="Cash">Cash</option>
            </select>
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
              <option value="">All Statuses</option>
              <option value="Successful">Successful</option>
              <option value="Pending">Pending</option>
              <option value="Failed">Failed</option>
            </select>
          </FilterPanel>

          <DataTable
            columns={columns}
            data={data?.items ?? []}
            loading={isLoading}
            rowKey={(p) => p.id}
            page={data?.page ?? 1}
            totalPages={data?.total_pages ?? 1}
            total={data?.total ?? 0}
            onPageChange={setPage}
            onRowClick={(p) => navigate(`/payments/${p.id}`)}
          />
        </>
      ) : (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-ivory border-b border-slate-200 font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Payment ID</th>
                  <th className="px-4 py-3">Receipt</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Method</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(reconData?.unreconciled_items ?? []).map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-2.5 font-mono font-bold text-navy">{p.payment_code}</td>
                    <td className="px-4 py-2.5">{p.receipt_number}</td>
                    <td className="px-4 py-2.5">{p.customer_name}</td>
                    <td className="px-4 py-2.5">{p.payment_method}</td>
                    <td className="px-4 py-2.5 text-right font-bold">{formatINR(p.payment_amount)}</td>
                    <td className="px-4 py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => reconcileMutation.mutate(p.id)}
                        className="rounded-lg bg-navy px-3 py-1 text-xs font-semibold text-white hover:bg-navy-700"
                      >
                        Mark Reconciled
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <FormDialog open={createOpen} title="Record Simulated Payment" onClose={() => setCreateOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Customer *</label>
            <select required value={customerId} onChange={(e) => setCustomerId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select customer...</option>
              {(customers ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.customer_code} — {c.full_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Amount (INR) *</label>
            <input type="number" step="0.01" min="1" required value={amount} onChange={(e) => setAmount(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Payment Method *</label>
            <select value={method} onChange={(e) => setMethod(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="UPI (simulated)">UPI (simulated)</option>
              <option value="Bank Transfer (simulated)">Bank Transfer (simulated)</option>
              <option value="Card (simulated)">Card (simulated)</option>
              <option value="Cash">Cash</option>
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={autoSuccess} onChange={(e) => setAutoSuccess(e.target.checked)} />
            Auto-simulate payment success immediately
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={createMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {createMutation.isPending ? 'Recording...' : 'Record Payment'}
            </button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
