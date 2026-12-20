import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Eye, Pencil, Plus, Trash2 } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { Customer, PaginatedResponse } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { FilterPanel } from '@/components/ui/FilterPanel';
import { SearchInput } from '@/components/ui/SearchInput';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { ExportMenu } from '@/components/ui/ExportMenu';
import { FormDialog } from '@/components/ui/FormDialog';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { formatDateIN, formatGrams, getApiErrorMessage } from '@/utils/format';

const customerSchema = z.object({
  full_name: z.string().min(2, 'Full name is required'),
  mobile_number: z.string().min(8, 'Mobile number is required'),
  email: z.string().email('Valid email required'),
  city: z.string().optional(),
  state: z.string().optional(),
  pincode: z.string().optional(),
  address: z.string().optional(),
  customer_type: z.string().default('Retail'),
  customer_status: z.string().default('Active'),
  kyc_status: z.string().default('Pending'),
  verification_status: z.string().default('Unverified'),
  document_type: z.string().optional(),
  document_reference: z.string().optional(),
});

type CustomerForm = z.infer<typeof customerSchema>;

export function CustomersPage() {
  const { hasPermission } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [kycFilter, setKycFilter] = useState('');
  const [sortBy, setSortBy] = useState('id');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Customer | null>(null);

  const canWrite = hasPermission('customers:write');
  const canDelete = hasPermission('customers:delete');

  const { data, isLoading } = useQuery({
    queryKey: ['customers', search, statusFilter, kycFilter, sortBy, sortDir, page],
    queryFn: async () => {
      const params = new URLSearchParams({
        page: String(page),
        page_size: '15',
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      if (search) params.set('search', search);
      if (statusFilter) params.set('customer_status', statusFilter);
      if (kycFilter) params.set('kyc_status', kycFilter);
      const res = await apiClient.get<PaginatedResponse<Customer>>(`/customers?${params.toString()}`);
      return res.data;
    },
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CustomerForm>({
    resolver: zodResolver(customerSchema),
  });

  const openCreate = () => {
    setEditing(null);
    reset({
      full_name: '',
      mobile_number: '',
      email: '',
      city: '',
      state: '',
      pincode: '',
      address: '',
      customer_type: 'Retail',
      customer_status: 'Active',
      kyc_status: 'Pending',
      verification_status: 'Unverified',
      document_type: 'Demo ID Card',
      document_reference: '',
    });
    setDialogOpen(true);
  };

  const openEdit = (c: Customer) => {
    setEditing(c);
    reset({
      full_name: c.full_name,
      mobile_number: c.mobile_number,
      email: c.email,
      city: c.city || '',
      state: c.state || '',
      pincode: c.pincode || '',
      address: c.address || '',
      customer_type: c.customer_type,
      customer_status: c.customer_status,
      kyc_status: c.kyc_status,
      verification_status: c.verification_status,
      document_type: c.document_type || 'Demo ID Card',
      document_reference: c.document_reference || '',
    });
    setDialogOpen(true);
  };

  const saveMutation = useMutation({
    mutationFn: async (values: CustomerForm) => {
      if (editing) {
        return apiClient.put(`/customers/${editing.id}`, values);
      }
      return apiClient.post('/customers', values);
    },
    onSuccess: () => {
      toast(editing ? 'Customer updated' : 'Customer registered', 'success');
      setDialogOpen(false);
      qc.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (err) => toast('Save failed', 'error', getApiErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => apiClient.delete(`/customers/${id}`),
    onSuccess: () => {
      toast('Customer deactivated', 'success');
      setDeleteTarget(null);
      qc.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (err) => toast('Delete failed', 'error', getApiErrorMessage(err)),
  });

  const handleSort = (key: string) => {
    if (sortBy === key) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(key);
      setSortDir('asc');
    }
  };

  const columns: Column<Customer>[] = [
    {
      key: 'customer_code',
      header: 'Customer ID',
      sortable: true,
      render: (c) => <span className="font-mono text-xs font-semibold text-navy">{c.customer_code}</span>,
    },
    {
      key: 'full_name',
      header: 'Customer Name',
      sortable: true,
      render: (c) => (
        <div>
          <p className="text-xs font-semibold text-charcoal">{c.full_name}</p>
          <p className="text-[11px] text-slate-500">{c.city || '-'}</p>
        </div>
      ),
    },
    {
      key: 'mobile_number',
      header: 'Mobile & Email',
      render: (c) => (
        <div className="text-xs">
          <p>{c.mobile_number}</p>
          <p className="text-slate-500">{c.email}</p>
        </div>
      ),
    },
    {
      key: 'registration_date',
      header: 'Registered',
      sortable: true,
      render: (c) => <span className="text-xs">{formatDateIN(c.registration_date)}</span>,
    },
    {
      key: 'total_gold_balance',
      header: 'Total Gold',
      align: 'right',
      render: (c) => <span className="text-xs font-semibold text-navy">{formatGrams(c.total_gold_balance)}</span>,
    },
    {
      key: 'active_accounts_count',
      header: 'Accounts',
      align: 'center',
      render: (c) => <span className="text-xs font-medium">{c.active_accounts_count}</span>,
    },
    {
      key: 'kyc_status',
      header: 'KYC',
      render: (c) => <StatusBadge status={c.kyc_status} />,
    },
    {
      key: 'customer_status',
      header: 'Status',
      render: (c) => <StatusBadge status={c.customer_status} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (c) => (
        <div className="inline-flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            onClick={() => navigate(`/customers/${c.id}`)}
            className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy"
            title="View Profile"
          >
            <Eye className="h-3.5 w-3.5" />
          </button>
          {canWrite && (
            <button
              type="button"
              onClick={() => openEdit(c)}
              className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-navy"
              title="Edit Customer"
            >
              <Pencil className="h-3.5 w-3.5" />
            </button>
          )}
          {canDelete && (
            <button
              type="button"
              onClick={() => setDeleteTarget(c)}
              className="rounded p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600"
              title="Soft Delete"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Customer Management"
        subtitle="Manage retail, HNI, and corporate demo customer profiles & KYC records"
        breadcrumbs={[{ label: 'Customers' }]}
        actions={
          <>
            {hasPermission('customers:read') && (
              <ExportMenu csvPath="/customers/export/csv" filenamePrefix="customers" />
            )}
            {canWrite && (
              <button
                type="button"
                onClick={openCreate}
                className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700"
              >
                <Plus className="h-4 w-4" /> Add Customer
              </button>
            )}
          </>
        }
      />

      <FilterPanel>
        <SearchInput
          value={search}
          onChange={(v) => {
            setSearch(v);
            setPage(1);
          }}
          placeholder="Search by ID, name, mobile, email, city..."
          className="w-full sm:w-72"
        />
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-charcoal"
        >
          <option value="">All Statuses</option>
          <option value="Active">Active</option>
          <option value="Inactive">Inactive</option>
        </select>
        <select
          value={kycFilter}
          onChange={(e) => {
            setKycFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-charcoal"
        >
          <option value="">All KYC Status</option>
          <option value="Verified">Verified</option>
          <option value="Submitted">Submitted</option>
          <option value="Pending">Pending</option>
        </select>
      </FilterPanel>

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        rowKey={(c) => c.id}
        page={data?.page ?? 1}
        totalPages={data?.total_pages ?? 1}
        total={data?.total ?? 0}
        onPageChange={setPage}
        onSort={handleSort}
        onRowClick={(c) => navigate(`/customers/${c.id}`)}
      />

      <FormDialog
        open={dialogOpen}
        title={editing ? `Edit Customer — ${editing.customer_code}` : 'Register New Customer'}
        subtitle="Fictional demo profile only. Do not enter real Aadhaar/PAN numbers."
        onClose={() => setDialogOpen(false)}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSubmit((v) => saveMutation.mutate(v))} className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold mb-1">Full Name *</label>
            <input {...register('full_name')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
            {errors.full_name && <p className="text-[11px] text-red-600 mt-0.5">{errors.full_name.message}</p>}
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Mobile Number *</label>
            <input {...register('mobile_number')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
            {errors.mobile_number && <p className="text-[11px] text-red-600 mt-0.5">{errors.mobile_number.message}</p>}
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Email *</label>
            <input {...register('email')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
            {errors.email && <p className="text-[11px] text-red-600 mt-0.5">{errors.email.message}</p>}
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Customer Type</label>
            <select {...register('customer_type')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="Retail">Retail</option>
              <option value="HNI">HNI</option>
              <option value="Corporate">Corporate</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">City</label>
            <input {...register('city')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">State</label>
            <input {...register('state')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">KYC Status (Demo)</label>
            <select {...register('kyc_status')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="Pending">Pending</option>
              <option value="Submitted">Submitted</option>
              <option value="Verified">Verified</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Demo Document Reference</label>
            <input {...register('document_reference')} placeholder="DEMO-DOC-001" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Customer Status</label>
            <select {...register('customer_status')} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="Active">Active</option>
              <option value="Inactive">Inactive</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold mb-1">Address</label>
            <textarea {...register('address')} rows={2} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setDialogOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium">
              Cancel
            </button>
            <button
              type="submit"
              disabled={saveMutation.isPending}
              className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white hover:bg-navy-700 disabled:opacity-50"
            >
              {saveMutation.isPending ? 'Saving...' : editing ? 'Update Customer' : 'Register Customer'}
            </button>
          </div>
        </form>
      </FormDialog>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Deactivate Customer"
        description={`Soft-delete ${deleteTarget?.full_name} (${deleteTarget?.customer_code})? Historical financial records remain preserved.`}
        confirmLabel="Deactivate"
        danger
        loading={deleteMutation.isPending}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
