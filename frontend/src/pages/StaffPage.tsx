import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { PaginatedResponse, StaffMember } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { FormDialog } from '@/components/ui/FormDialog';
import { formatDateIN, getApiErrorMessage } from '@/utils/format';

export function StaffPage() {
  const { hasPermission } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();
  const canWrite = hasPermission('staff:write');

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    mobile_number: '',
    role_name: 'Operation Staff',
    department: 'Customer Desk',
    status: 'Active',
  });

  const { data, isLoading } = useQuery({
    queryKey: ['staff'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<StaffMember>>('/staff?page_size=50')).data,
  });

  const createMutation = useMutation({
    mutationFn: () => apiClient.post('/staff', form),
    onSuccess: () => {
      toast('Staff member created', 'success');
      setOpen(false);
      qc.invalidateQueries({ queryKey: ['staff'] });
    },
    onError: (err) => toast('Failed', 'error', getApiErrorMessage(err)),
  });

  const toggleStatus = useMutation({
    mutationFn: (s: StaffMember) =>
      apiClient.put(`/staff/${s.id}`, { status: s.status === 'Active' ? 'Inactive' : 'Active' }),
    onSuccess: () => {
      toast('Staff status updated', 'success');
      qc.invalidateQueries({ queryKey: ['staff'] });
    },
  });

  const columns: Column<StaffMember>[] = [
    { key: 'staff_code', header: 'Staff ID', render: (s) => <span className="font-mono text-xs font-bold text-navy">{s.staff_code}</span> },
    { key: 'full_name', header: 'Name', render: (s) => <span className="text-xs font-semibold">{s.full_name}</span> },
    { key: 'email', header: 'Email & Mobile', render: (s) => <div className="text-xs"><p>{s.email}</p><p className="text-slate-500">{s.mobile_number}</p></div> },
    { key: 'role_name', header: 'Role', render: (s) => <span className="text-xs font-medium text-navy">{s.role_name}</span> },
    { key: 'department', header: 'Department', render: (s) => <span className="text-xs">{s.department}</span> },
    { key: 'assigned_customers_count', header: 'Customers', align: 'center', render: (s) => <span className="text-xs">{s.assigned_customers_count}</span> },
    { key: 'joining_date', header: 'Joined', render: (s) => <span className="text-xs">{formatDateIN(s.joining_date)}</span> },
    { key: 'status', header: 'Status', render: (s) => <StatusBadge status={s.status} /> },
    ...(canWrite
      ? [{
          key: 'actions',
          header: 'Action',
          align: 'right' as const,
          render: (s: StaffMember) => (
            <button type="button" onClick={() => toggleStatus.mutate(s)} className="rounded border border-slate-200 px-2.5 py-1 text-xs hover:bg-slate-50">
              {s.status === 'Active' ? 'Deactivate' : 'Activate'}
            </button>
          ),
        }]
      : []),
  ];

  return (
    <div>
      <PageHeader
        title="Staff Management"
        subtitle="Manage branch staff, roles, departments, and customer assignments"
        breadcrumbs={[{ label: 'Staff' }]}
        actions={
          canWrite && (
            <button type="button" onClick={() => setOpen(true)} className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700">
              <Plus className="h-4 w-4" /> Add Staff
            </button>
          )
        }
      />

      <DataTable columns={columns} data={data?.items ?? []} loading={isLoading} rowKey={(s) => s.id} />

      <FormDialog open={open} title="Add Staff Member" onClose={() => setOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="space-y-3"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Full Name *</label>
            <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Email *</label>
            <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Mobile *</label>
            <input required value={form.mobile_number} onChange={(e) => setForm({ ...form, mobile_number: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Role</label>
              <select value={form.role_name} onChange={(e) => setForm({ ...form, role_name: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <option value="Operation Staff">Operation Staff</option>
                <option value="Finance Staff">Finance Staff</option>
                <option value="Admin">Admin</option>
                <option value="Super Admin">Super Admin</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Department</label>
              <input value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={createMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">Create Staff</button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
