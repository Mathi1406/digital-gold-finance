import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Eye, Plus } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { Customer, GoldAccount, Order, PaginatedResponse, Product } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { FilterPanel } from '@/components/ui/FilterPanel';
import { SearchInput } from '@/components/ui/SearchInput';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { FormDialog } from '@/components/ui/FormDialog';
import { formatDateIN, formatGrams, formatINR, getApiErrorMessage } from '@/utils/format';

export function OrdersPage() {
  const { user, hasAnyPermission } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [page, setPage] = useState(1);

  const [createOpen, setCreateOpen] = useState(false);
  const [customerId, setCustomerId] = useState(user?.customer_id ? String(user.customer_id) : '');
  const [goldAccountId, setGoldAccountId] = useState('');
  const [orderType, setOrderType] = useState('Digital Gold Purchase');
  const [purity, setPurity] = useState('22K');
  const [goldWeight, setGoldWeight] = useState('1.0000');
  const [productId, setProductId] = useState('');
  const [isDraft, setIsDraft] = useState(false);

  const canCreate = hasAnyPermission('orders:write', 'orders:write_own');

  const { data, isLoading } = useQuery({
    queryKey: ['orders', search, statusFilter, typeFilter, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), page_size: '15' });
      if (search) params.set('search', search);
      if (statusFilter) params.set('order_status', statusFilter);
      if (typeFilter) params.set('order_type', typeFilter);
      return (await apiClient.get<PaginatedResponse<Order>>(`/orders?${params.toString()}`)).data;
    },
  });

  const { data: customers } = useQuery({
    queryKey: ['orders-customers'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Customer>>('/customers?page_size=100')).data.items,
    enabled: createOpen,
  });

  const { data: accounts } = useQuery({
    queryKey: ['orders-accounts', customerId],
    queryFn: async () => (await apiClient.get<PaginatedResponse<GoldAccount>>(`/gold-accounts?customer_id=${customerId}&page_size=50`)).data.items,
    enabled: createOpen && Boolean(customerId),
  });

  const { data: products } = useQuery({
    queryKey: ['orders-products'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Product>>('/products?page_size=50')).data.items,
    enabled: createOpen && orderType === 'Jewellery Purchase',
  });

  const createMutation = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = {
        customer_id: Number(customerId),
        gold_account_id: goldAccountId ? Number(goldAccountId) : undefined,
        order_type: orderType,
        gold_purity: purity,
        is_draft: isDraft,
      };
      if (orderType === 'Jewellery Purchase' && productId) {
        payload.items = [{ product_id: Number(productId), quantity: 1 }];
      } else {
        payload.gold_weight = goldWeight;
      }
      return apiClient.post('/orders', payload);
    },
    onSuccess: (res) => {
      toast('Order created', 'success', res.data.order_code);
      setCreateOpen(false);
      qc.invalidateQueries({ queryKey: ['orders'] });
      navigate(`/orders/${res.data.id}`);
    },
    onError: (err) => toast('Order creation failed', 'error', getApiErrorMessage(err)),
  });

  const columns: Column<Order>[] = [
    { key: 'order_code', header: 'Order ID', render: (o) => <span className="font-mono text-xs font-bold text-navy">{o.order_code}</span> },
    { key: 'customer_name', header: 'Customer', render: (o) => <span className="text-xs font-medium">{o.customer_name}</span> },
    { key: 'order_type', header: 'Order Type', render: (o) => <span className="text-xs">{o.order_type}</span> },
    { key: 'gold_weight', header: 'Weight', align: 'right', render: (o) => <span className="text-xs font-semibold">{formatGrams(o.gold_weight)} ({o.gold_purity})</span> },
    { key: 'total_amount', header: 'Total Amount', align: 'right', render: (o) => <span className="text-xs font-bold text-navy">{formatINR(o.total_amount)}</span> },
    { key: 'payment_status', header: 'Payment', render: (o) => <StatusBadge status={o.payment_status} /> },
    { key: 'order_status', header: 'Status', render: (o) => <StatusBadge status={o.order_status} /> },
    { key: 'order_date', header: 'Date', render: (o) => <span className="text-xs">{formatDateIN(o.order_date)}</span> },
    {
      key: 'actions',
      header: 'View',
      align: 'right',
      render: (o) => (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            navigate(`/orders/${o.id}`);
          }}
          className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-xs font-medium text-navy hover:bg-slate-50"
        >
          <Eye className="h-3.5 w-3.5" /> Details
        </button>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Order Management"
        subtitle="Create and manage Digital Gold Purchases, Redemptions, Jewellery Orders & Exchanges"
        breadcrumbs={[{ label: 'Orders' }]}
        actions={
          canCreate && (
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700"
            >
              <Plus className="h-4 w-4" /> Create Order
            </button>
          )
        }
      />

      <FilterPanel>
        <SearchInput value={search} onChange={(v) => { setSearch(v); setPage(1); }} placeholder="Search order ID or customer..." className="w-full sm:w-72" />
        <select value={typeFilter} onChange={(e) => { setTypeFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Order Types</option>
          <option value="Digital Gold Purchase">Digital Gold Purchase</option>
          <option value="Gold Redemption">Gold Redemption</option>
          <option value="Jewellery Purchase">Jewellery Purchase</option>
          <option value="Gold Exchange">Gold Exchange</option>
        </select>
        <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Statuses</option>
          <option value="Draft">Draft</option>
          <option value="Pending">Pending</option>
          <option value="Confirmed">Confirmed</option>
          <option value="Completed">Completed</option>
          <option value="Cancelled">Cancelled</option>
          <option value="Reversed">Reversed</option>
        </select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        rowKey={(o) => o.id}
        page={data?.page ?? 1}
        totalPages={data?.total_pages ?? 1}
        total={data?.total ?? 0}
        onPageChange={setPage}
        onRowClick={(o) => navigate(`/orders/${o.id}`)}
      />

      <FormDialog open={createOpen} title="Create New Order" subtitle="Uses current active DEMO RATE + 3% GST." onClose={() => setCreateOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Customer *</label>
            <select required value={customerId} onChange={(e) => { setCustomerId(e.target.value); setGoldAccountId(''); }} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select customer...</option>
              {(customers ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.customer_code} — {c.full_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Order Type *</label>
            <select value={orderType} onChange={(e) => setOrderType(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="Digital Gold Purchase">Digital Gold Purchase</option>
              <option value="Gold Redemption">Gold Redemption</option>
              <option value="Jewellery Purchase">Jewellery Purchase</option>
              <option value="Gold Exchange">Gold Exchange</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Gold Account {orderType === 'Gold Redemption' ? '*' : '(optional)'}</label>
            <select required={orderType === 'Gold Redemption'} value={goldAccountId} onChange={(e) => setGoldAccountId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select gold account...</option>
              {(accounts ?? []).map((a) => (
                <option key={a.id} value={a.id}>{a.account_number} ({a.gold_purity} — {formatGrams(a.current_balance)})</option>
              ))}
            </select>
          </div>
          {orderType === 'Jewellery Purchase' ? (
            <div>
              <label className="block text-xs font-semibold mb-1">Select Product *</label>
              <select required value={productId} onChange={(e) => setProductId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <option value="">Select jewellery item...</option>
                {(products ?? []).map((p) => (
                  <option key={p.id} value={p.id}>{p.product_code} — {p.name} ({p.purity}, {formatGrams(p.net_weight, 2)})</option>
                ))}
              </select>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Gold Purity</label>
                <select value={purity} onChange={(e) => setPurity(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
                  <option value="22K">22K</option>
                  <option value="24K">24K</option>
                  <option value="18K">18K</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Gold Weight (grams) *</label>
                <input type="number" step="0.0001" min="0.01" required value={goldWeight} onChange={(e) => setGoldWeight(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
              </div>
            </div>
          )}
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={isDraft} onChange={(e) => setIsDraft(e.target.checked)} />
            Save as Draft order
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={createMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {createMutation.isPending ? 'Creating...' : 'Create Order'}
            </button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
