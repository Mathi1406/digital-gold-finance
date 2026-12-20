import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/api/client';
import type { ActivityLogItem, PaginatedResponse } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { FilterPanel } from '@/components/ui/FilterPanel';
import { SearchInput } from '@/components/ui/SearchInput';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { formatDateTimeIN } from '@/utils/format';

export function ActivityLogsPage() {
  const [search, setSearch] = useState('');
  const [moduleFilter, setModuleFilter] = useState('');
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery({
    queryKey: ['activity-logs', search, moduleFilter, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), page_size: '25' });
      if (search) params.set('search', search);
      if (moduleFilter) params.set('module', moduleFilter);
      return (await apiClient.get<PaginatedResponse<ActivityLogItem>>(`/activity-logs?${params.toString()}`)).data;
    },
  });

  const columns: Column<ActivityLogItem>[] = [
    { key: 'created_at', header: 'Timestamp', render: (a) => <span className="text-xs">{formatDateTimeIN(a.created_at)}</span> },
    { key: 'user_email', header: 'User', render: (a) => <span className="text-xs font-medium">{a.user_email || 'System'}</span> },
    { key: 'module', header: 'Module', render: (a) => <span className="rounded bg-ivory px-2 py-0.5 text-[11px] font-semibold text-navy">{a.module}</span> },
    { key: 'action', header: 'Action', render: (a) => <span className="text-xs font-semibold">{a.action}</span> },
    { key: 'record_id', header: 'Record ID', render: (a) => <span className="font-mono text-xs">{a.record_id || '-'}</span> },
    { key: 'description', header: 'Description', render: (a) => <span className="text-xs text-slate-600">{a.description}</span> },
  ];

  return (
    <div>
      <PageHeader
        title="Activity & Audit Logs"
        subtitle="Comprehensive trail of user actions across all CRM & finance modules"
        breadcrumbs={[{ label: 'Activity Logs' }]}
      />
      <FilterPanel>
        <SearchInput value={search} onChange={(v) => { setSearch(v); setPage(1); }} placeholder="Search user, action, record ID..." className="w-full sm:w-72" />
        <select value={moduleFilter} onChange={(e) => { setModuleFilter(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Modules</option>
          <option value="Auth">Auth</option>
          <option value="Customers">Customers</option>
          <option value="Gold Accounts">Gold Accounts</option>
          <option value="Gold Rates">Gold Rates</option>
          <option value="Orders">Orders</option>
          <option value="Payments">Payments</option>
          <option value="Schemes">Schemes</option>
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
      />
    </div>
  );
}
