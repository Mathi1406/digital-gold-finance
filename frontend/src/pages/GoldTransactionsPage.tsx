import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/api/client';
import type { GoldTransaction, PaginatedResponse } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { FilterPanel } from '@/components/ui/FilterPanel';
import { SearchInput } from '@/components/ui/SearchInput';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { formatDateTimeIN, formatGrams, formatINR } from '@/utils/format';

export function GoldTransactionsPage() {
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ['gold-transactions-all', search, typeFilter, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), page_size: '20' });
      if (search) params.set('search', search);
      if (typeFilter) params.set('transaction_type', typeFilter);
      return (await apiClient.get<PaginatedResponse<GoldTransaction>>(`/gold-accounts/transactions/all?${params.toString()}`)).data;
    },
  });

  const columns: Column<GoldTransaction>[] = [
    { key: 'transaction_code', header: 'Txn ID', render: (t) => <span className="font-mono text-xs font-semibold text-navy">{t.transaction_code}</span> },
    { key: 'account_number', header: 'Account', render: (t) => <span className="font-mono text-xs">{t.account_number}</span> },
    { key: 'customer_name', header: 'Customer', render: (t) => <span className="text-xs font-medium">{t.customer_name}</span> },
    { key: 'transaction_type', header: 'Type', render: (t) => <StatusBadge status={t.transaction_type} /> },
    { key: 'grams', header: 'Grams', align: 'right', render: (t) => <span className="text-xs font-bold text-navy">{formatGrams(t.grams)}</span> },
    { key: 'rate_per_gram', header: 'Rate/g', align: 'right', render: (t) => <span className="text-xs">{formatINR(t.rate_per_gram)}</span> },
    { key: 'amount', header: 'Amount', align: 'right', render: (t) => <span className="text-xs">{formatINR(t.amount)}</span> },
    { key: 'balance_after', header: 'Balance After', align: 'right', render: (t) => <span className="text-xs font-semibold">{formatGrams(t.balance_after)}</span> },
    { key: 'transaction_date', header: 'Date', render: (t) => <span className="text-xs">{formatDateTimeIN(t.transaction_date)}</span> },
  ];

  return (
    <div>
      <PageHeader
        title="Immutable Gold Transaction Ledger"
        subtitle="Audit-ready record of all digital gold credits, debits, transfers, and redemptions"
        breadcrumbs={[{ label: 'Gold Transactions' }]}
      />
      <FilterPanel>
        <SearchInput value={search} onChange={(v) => { setSearch(v); setPage(1); }} placeholder="Search Txn ID or description..." className="w-full sm:w-72" />
        <select value={typeFilter} onChange={(e) => { setTypeFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Types</option>
          <option value="Purchase">Purchase</option>
          <option value="Credit">Credit</option>
          <option value="Debit">Debit</option>
          <option value="Redemption">Redemption</option>
          <option value="Transfer In">Transfer In</option>
          <option value="Transfer Out">Transfer Out</option>
        </select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        rowKey={(t) => t.id}
        page={data?.page ?? 1}
        totalPages={data?.total_pages ?? 1}
        total={data?.total ?? 0}
        onPageChange={setPage}
      />
    </div>
  );
}
