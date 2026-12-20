import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  Award,
  CheckCircle2,
  Clock,
  Coins,
  CreditCard,
  IndianRupee,
  ShoppingBag,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient } from '@/api/client';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatsCard } from '@/components/ui/StatsCard';
import { DateRangePicker, type DateRangeValue } from '@/components/ui/DateRangePicker';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { formatDateIN, formatDateTimeIN, formatGrams, formatINR } from '@/utils/format';

const PIE_COLORS = ['#101B2D', '#C6A15B', '#10B981', '#F59E0B', '#EF4444', '#6366F1'];

export function DashboardPage() {
  const [dateRange, setDateRange] = useState<DateRangeValue>({
    preset: 'all',
    startDate: '',
    endDate: '',
  });

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['dashboard', dateRange],
    queryFn: async () => {
      const params = new URLSearchParams({ preset: dateRange.preset });
      if (dateRange.preset === 'custom' && dateRange.startDate && dateRange.endDate) {
        params.set('start_date', dateRange.startDate);
        params.set('end_date', dateRange.endDate);
      }
      const res = await apiClient.get(`/reports/dashboard?${params.toString()}`);
      return res.data;
    },
  });

  if (isLoading) return <LoadingSkeleton rows={8} />;
  if (isError || !data) return <ErrorState message="Could not load dashboard metrics" onRetry={() => refetch()} />;

  const { kpis, today_gold_rates: rates, charts, sections } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Dashboard"
        subtitle="Real-time database aggregations across customers, digital gold vaults, orders & collections"
        actions={<DateRangePicker value={dateRange} onChange={setDateRange} />}
      />

      {/* Today's Demo Gold Rates Strip */}
      <div className="rounded-xl border border-gold-300 bg-navy p-4 text-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-gold" />
            <span className="text-xs font-semibold uppercase tracking-wider text-gold-200">
              Today&apos;s Gold &amp; Silver Rates
            </span>
            <span className="rounded bg-gold/20 px-2 py-0.5 text-[10px] font-bold text-gold-200 border border-gold/40">
              DEMO RATE
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs">
            {(['24K', '22K', '18K', 'Silver'] as const).map((p) => (
              <div key={p} className="flex items-center gap-1.5">
                <span className="text-slate-300">{p}:</span>
                <span className="font-bold text-gold-200">{formatINR(rates?.[p] ?? 0)}/g</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* 10 KPI Cards */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
        <StatsCard title="Total Customers" value={kpis.total_customers} icon={<Users className="h-4 w-4" />} accent="navy" />
        <StatsCard title="Active Customers" value={kpis.active_customers} icon={<Users className="h-4 w-4" />} accent="green" />
        <StatsCard title="Digital Gold Accounts" value={kpis.total_gold_accounts} icon={<Wallet className="h-4 w-4" />} accent="gold" />
        <StatsCard title="Total Gold Balance" value={formatGrams(kpis.total_gold_balance_grams)} icon={<Coins className="h-4 w-4" />} accent="gold" />
        <StatsCard title="Total Collection" value={formatINR(kpis.total_collection)} icon={<IndianRupee className="h-4 w-4" />} accent="green" />
        <StatsCard title="Total Payments" value={kpis.total_payments} icon={<CreditCard className="h-4 w-4" />} accent="navy" />
        <StatsCard title="Pending Payments" value={kpis.pending_payments} icon={<Clock className="h-4 w-4" />} accent="amber" />
        <StatsCard title="Active Schemes" value={kpis.total_active_schemes} icon={<Award className="h-4 w-4" />} accent="gold" />
        <StatsCard title="Pending Orders" value={kpis.pending_orders} icon={<ShoppingBag className="h-4 w-4" />} accent="amber" />
        <StatsCard title="Completed Orders" value={kpis.completed_orders} icon={<CheckCircle2 className="h-4 w-4" />} accent="green" />
      </div>

      {/* 6 Charts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-navy mb-3">Monthly Customer Registrations</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.monthly_registrations}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#101B2D" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-navy mb-3">Monthly Payment Collections (INR)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.monthly_collections}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number) => formatINR(v)} />
                <Area type="monotone" dataKey="amount" stroke="#C6A15B" fill="#F5EEDB" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-navy mb-3">Gold Accumulation Trend (grams)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.gold_accumulation_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number) => `${v} g`} />
                <Line type="monotone" dataKey="grams" stroke="#C6A15B" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-navy mb-3">Order Status Distribution</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={charts.order_status_distribution} dataKey="count" nameKey="status" cx="50%" cy="50%" outerRadius={78} label>
                  {charts.order_status_distribution.map((_: unknown, idx: number) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-navy mb-3">Scheme Performance (Enrolments &amp; Paid)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.scheme_performance}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="scheme_name" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="total_paid" name="Total Paid (INR)" fill="#C6A15B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <h3 className="text-sm font-semibold text-navy mb-3">Revenue &amp; Collection Overview</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.revenue_overview}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number) => formatINR(v)} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="orders" name="Orders Value" fill="#101B2D" radius={[4, 4, 0, 0]} />
                <Bar dataKey="collections" name="Collections" fill="#10B981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Dashboard Recent Sections */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy">Recent Customer Registrations</h3>
            <Link to="/customers" className="text-xs font-medium text-gold-700 hover:underline">View all</Link>
          </div>
          <div className="divide-y divide-slate-100">
            {sections.recent_customers.map((c: { id: number; customer_code: string; full_name: string; city: string; registration_date: string; kyc_status: string }) => (
              <Link key={c.id} to={`/customers/${c.id}`} className="flex items-center justify-between py-2 hover:bg-ivory/50 px-1 rounded">
                <div>
                  <p className="text-xs font-semibold text-charcoal">{c.full_name}</p>
                  <p className="text-[11px] text-slate-500">{c.customer_code} • {c.city || '-'}</p>
                </div>
                <StatusBadge status={c.kyc_status} />
              </Link>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy">Recent Gold Transactions</h3>
            <Link to="/gold-transactions" className="text-xs font-medium text-gold-700 hover:underline">View all</Link>
          </div>
          <div className="divide-y divide-slate-100">
            {sections.recent_transactions.map((t: { id: number; transaction_code: string; transaction_type: string; grams: number; amount: number; transaction_date: string }) => (
              <div key={t.id} className="flex items-center justify-between py-2">
                <div>
                  <p className="text-xs font-semibold text-charcoal">{t.transaction_code} • {t.transaction_type}</p>
                  <p className="text-[11px] text-slate-500">{formatDateIN(t.transaction_date)}</p>
                </div>
                <div className="text-right">
                  <p className="text-xs font-bold text-navy">{formatGrams(t.grams)}</p>
                  <p className="text-[11px] text-slate-500">{formatINR(t.amount)}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy">Recent Orders</h3>
            <Link to="/orders" className="text-xs font-medium text-gold-700 hover:underline">View all</Link>
          </div>
          <div className="divide-y divide-slate-100">
            {sections.recent_orders.map((o: { id: number; order_code: string; customer_name: string; order_type: string; total_amount: number; order_status: string }) => (
              <Link key={o.id} to={`/orders/${o.id}`} className="flex items-center justify-between py-2 hover:bg-ivory/50 px-1 rounded">
                <div>
                  <p className="text-xs font-semibold text-charcoal">{o.order_code} • {o.customer_name}</p>
                  <p className="text-[11px] text-slate-500">{o.order_type} • {formatINR(o.total_amount)}</p>
                </div>
                <StatusBadge status={o.order_status} />
              </Link>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy">Pending Payment Alerts</h3>
            <Link to="/payments" className="text-xs font-medium text-gold-700 hover:underline">Manage</Link>
          </div>
          <div className="divide-y divide-slate-100">
            {sections.pending_payment_alerts.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-500">No pending payments</p>
            ) : (
              sections.pending_payment_alerts.map((p: { id: number; payment_code: string; customer_name: string; payment_amount: number; payment_method: string }) => (
                <Link key={p.id} to={`/payments/${p.id}`} className="flex items-center justify-between py-2 hover:bg-ivory/50 px-1 rounded">
                  <div>
                    <p className="text-xs font-semibold text-charcoal">{p.payment_code} • {p.customer_name}</p>
                    <p className="text-[11px] text-slate-500">{p.payment_method}</p>
                  </div>
                  <span className="text-xs font-bold text-amber-700">{formatINR(p.payment_amount)}</span>
                </Link>
              ))
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy">Upcoming Scheme Maturities</h3>
            <Link to="/schemes" className="text-xs font-medium text-gold-700 hover:underline">View all</Link>
          </div>
          <div className="divide-y divide-slate-100">
            {sections.upcoming_maturities.map((m: { id: number; scheme_account_code: string; customer_name: string; scheme_name: string; maturity_date: string; gold_accumulated: number }) => (
              <div key={m.id} className="flex items-center justify-between py-2">
                <div>
                  <p className="text-xs font-semibold text-charcoal">{m.scheme_account_code} • {m.customer_name}</p>
                  <p className="text-[11px] text-slate-500">{m.scheme_name} • Due {formatDateIN(m.maturity_date)}</p>
                </div>
                <span className="text-xs font-bold text-navy">{formatGrams(m.gold_accumulated)}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-navy">Recent Activities</h3>
            <Link to="/activity-logs" className="text-xs font-medium text-gold-700 hover:underline">Audit log</Link>
          </div>
          <div className="divide-y divide-slate-100">
            {sections.recent_activities.map((a: { id: number; action: string; module: string; description: string; created_at: string }) => (
              <div key={a.id} className="py-2">
                <p className="text-xs font-semibold text-charcoal">{a.action} <span className="text-slate-400">({a.module})</span></p>
                <p className="text-[11px] text-slate-500 truncate">{a.description}</p>
                <p className="text-[10px] text-slate-400">{formatDateTimeIN(a.created_at)}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
