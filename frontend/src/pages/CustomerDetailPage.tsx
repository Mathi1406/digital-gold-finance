import { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/api/client';
import type {
  ActivityLogItem,
  Customer,
  GoldAccount,
  GoldTransaction,
  Order,
  PaginatedResponse,
  Payment,
  SchemeEnrolment,
} from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { StatsCard } from '@/components/ui/StatsCard';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { formatDateIN, formatDateTimeIN, formatGrams, formatINR } from '@/utils/format';

const TABS = ['Overview', 'Gold Accounts', 'Transactions', 'Orders', 'Payments', 'Schemes', 'Activity History'] as const;

export function CustomerDetailPage() {
  const { id } = useParams();
  const [activeTab, setActiveTab] = useState<(typeof TABS)[number]>('Overview');

  const { data: customer, isLoading, isError } = useQuery({
    queryKey: ['customer', id],
    queryFn: async () => (await apiClient.get<Customer>(`/customers/${id}`)).data,
  });

  const { data: accounts } = useQuery({
    queryKey: ['customer-accounts', id],
    queryFn: async () => (await apiClient.get<PaginatedResponse<GoldAccount>>(`/gold-accounts?customer_id=${id}&page_size=50`)).data.items,
    enabled: Boolean(id),
  });

  const { data: orders } = useQuery({
    queryKey: ['customer-orders', id],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Order>>(`/orders?customer_id=${id}&page_size=50`)).data.items,
    enabled: Boolean(id),
  });

  const { data: payments } = useQuery({
    queryKey: ['customer-payments', id],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Payment>>(`/payments?customer_id=${id}&page_size=50`)).data.items,
    enabled: Boolean(id),
  });

  const { data: enrolments } = useQuery({
    queryKey: ['customer-schemes', id],
    queryFn: async () => (await apiClient.get<PaginatedResponse<SchemeEnrolment>>(`/schemes/enrolments/all?customer_id=${id}&page_size=50`)).data.items,
    enabled: Boolean(id),
  });

  const { data: txns } = useQuery({
    queryKey: ['customer-txns', id],
    queryFn: async () => (await apiClient.get<PaginatedResponse<GoldTransaction>>(`/gold-accounts/transactions/all?page_size=50`)).data.items,
    enabled: activeTab === 'Transactions',
  });

  const { data: activities } = useQuery({
    queryKey: ['customer-activities', customer?.customer_code],
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<ActivityLogItem>>(`/activity-logs?search=${encodeURIComponent(customer?.customer_code || '')}&page_size=30`)).data.items,
    enabled: activeTab === 'Activity History' && Boolean(customer?.customer_code),
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (isError || !customer) return <ErrorState message="Customer profile could not be loaded" />;

  const totalPaid = (payments ?? [])
    .filter((p) => p.payment_status === 'Successful')
    .reduce((sum, p) => sum + Number(p.payment_amount), 0);

  return (
    <div className="space-y-5">
      <PageHeader
        title={`${customer.full_name} (${customer.customer_code})`}
        subtitle={`${customer.customer_type} Customer • Registered ${formatDateIN(customer.registration_date)}`}
        breadcrumbs={[{ label: 'Customers', to: '/customers' }, { label: customer.customer_code }]}
        actions={
          <div className="flex items-center gap-2">
            <StatusBadge status={customer.kyc_status} />
            <StatusBadge status={customer.customer_status} />
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatsCard title="Total Gold Balance" value={formatGrams(customer.total_gold_balance)} accent="gold" />
        <StatsCard title="Active Gold Accounts" value={customer.active_accounts_count} accent="navy" />
        <StatsCard title="Total Orders" value={(orders ?? []).length} accent="navy" />
        <StatsCard title="Total Paid" value={formatINR(totalPaid)} accent="green" />
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-200 flex flex-wrap gap-1">
        {TABS.map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setActiveTab(tab)}
            className={`px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors ${
              activeTab === tab ? 'border-navy text-navy' : 'border-transparent text-slate-500 hover:text-charcoal'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === 'Overview' && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2.5 text-xs">
            <h3 className="text-sm font-semibold text-navy mb-2">Contact &amp; Demographics</h3>
            <p><span className="text-slate-500">Email:</span> <strong>{customer.email}</strong></p>
            <p><span className="text-slate-500">Mobile:</span> <strong>{customer.mobile_number}</strong></p>
            <p><span className="text-slate-500">Gender:</span> {customer.gender || '-'}</p>
            <p><span className="text-slate-500">Date of Birth:</span> {formatDateIN(customer.date_of_birth)}</p>
            <p><span className="text-slate-500">Address:</span> {customer.address || '-'}, {customer.city || ''} {customer.state || ''} {customer.pincode || ''}</p>
            <p><span className="text-slate-500">Assigned Staff:</span> {customer.assigned_staff_name || 'Unassigned'}</p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2.5 text-xs">
            <h3 className="text-sm font-semibold text-navy mb-2">Demo KYC Summary</h3>
            <p><span className="text-slate-500">KYC Status:</span> <StatusBadge status={customer.kyc_status} /></p>
            <p><span className="text-slate-500">Verification Status:</span> <StatusBadge status={customer.verification_status} /></p>
            <p><span className="text-slate-500">Verification Date:</span> {formatDateIN(customer.verification_date)}</p>
            <p><span className="text-slate-500">Document Type:</span> {customer.document_type || 'Demo ID Card'}</p>
            <p><span className="text-slate-500">Demo Reference:</span> <code className="font-mono">{customer.document_reference || '-'}</code></p>
          </div>
        </div>
      )}

      {activeTab === 'Gold Accounts' && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {(accounts ?? []).map((a) => (
            <Link key={a.id} to={`/gold-accounts/${a.id}`} className="rounded-xl border border-slate-200 bg-white p-4 hover:border-gold transition-colors">
              <div className="flex items-center justify-between">
                <p className="font-mono text-xs font-bold text-navy">{a.account_number}</p>
                <StatusBadge status={a.account_status} />
              </div>
              <p className="mt-1 text-xs text-slate-500">{a.account_type}</p>
              <div className="mt-3 flex items-baseline justify-between">
                <span className="text-lg font-bold text-charcoal">{formatGrams(a.current_balance)}</span>
                <span className="text-xs font-medium text-gold-700">Est. {formatINR(a.estimated_value)}</span>
              </div>
            </Link>
          ))}
        </div>
      )}

      {activeTab === 'Transactions' && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-ivory border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Txn ID</th>
                <th className="px-4 py-2.5">Account</th>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5 text-right">Grams</th>
                <th className="px-4 py-2.5 text-right">Amount</th>
                <th className="px-4 py-2.5">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(txns ?? [])
                .filter((t) => (accounts ?? []).some((a) => a.id === t.gold_account_id))
                .map((t) => (
                  <tr key={t.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold">{t.transaction_code}</td>
                    <td className="px-4 py-2.5">{t.account_number}</td>
                    <td className="px-4 py-2.5">{t.transaction_type}</td>
                    <td className="px-4 py-2.5 text-right font-semibold">{formatGrams(t.grams)}</td>
                    <td className="px-4 py-2.5 text-right">{formatINR(t.amount)}</td>
                    <td className="px-4 py-2.5">{formatDateTimeIN(t.transaction_date)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'Orders' && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-ivory border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Order ID</th>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5 text-right">Weight</th>
                <th className="px-4 py-2.5 text-right">Total</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(orders ?? []).map((o) => (
                <tr key={o.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold">
                    <Link to={`/orders/${o.id}`} className="text-navy hover:underline">{o.order_code}</Link>
                  </td>
                  <td className="px-4 py-2.5">{o.order_type}</td>
                  <td className="px-4 py-2.5 text-right">{formatGrams(o.gold_weight)}</td>
                  <td className="px-4 py-2.5 text-right font-semibold">{formatINR(o.total_amount)}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={o.order_status} /></td>
                  <td className="px-4 py-2.5">{formatDateIN(o.order_date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'Payments' && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-ivory border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Payment ID</th>
                <th className="px-4 py-2.5">Receipt</th>
                <th className="px-4 py-2.5">Method</th>
                <th className="px-4 py-2.5 text-right">Amount</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(payments ?? []).map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold">
                    <Link to={`/payments/${p.id}`} className="text-navy hover:underline">{p.payment_code}</Link>
                  </td>
                  <td className="px-4 py-2.5">{p.receipt_number}</td>
                  <td className="px-4 py-2.5">{p.payment_method}</td>
                  <td className="px-4 py-2.5 text-right font-semibold">{formatINR(p.payment_amount)}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={p.payment_status} /></td>
                  <td className="px-4 py-2.5">{formatDateIN(p.payment_date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'Schemes' && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-ivory border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Scheme Account</th>
                <th className="px-4 py-2.5">Scheme</th>
                <th className="px-4 py-2.5 text-right">Total Paid</th>
                <th className="px-4 py-2.5 text-right">Gold</th>
                <th className="px-4 py-2.5">Maturity</th>
                <th className="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(enrolments ?? []).map((e) => (
                <tr key={e.id}>
                  <td className="px-4 py-2.5 font-mono font-semibold">{e.scheme_account_code}</td>
                  <td className="px-4 py-2.5">{e.scheme_name}</td>
                  <td className="px-4 py-2.5 text-right">{formatINR(e.total_paid)}</td>
                  <td className="px-4 py-2.5 text-right font-semibold">{formatGrams(e.gold_accumulated)}</td>
                  <td className="px-4 py-2.5">{formatDateIN(e.maturity_date)}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={e.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'Activity History' && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
          {(activities ?? []).length === 0 ? (
            <p className="text-xs text-slate-500">No activity logs found for {customer.customer_code}.</p>
          ) : (
            (activities ?? []).map((a) => (
              <div key={a.id} className="border-b border-slate-100 pb-2 last:border-0 text-xs">
                <p className="font-semibold text-charcoal">{a.action} ({a.module})</p>
                <p className="text-slate-600">{a.description}</p>
                <p className="text-[10px] text-slate-400">{formatDateTimeIN(a.created_at)}</p>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
