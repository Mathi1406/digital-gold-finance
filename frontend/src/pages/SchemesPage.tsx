import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Plus, UserPlus } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { Customer, PaginatedResponse, Scheme, SchemeEnrolment } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { FormDialog } from '@/components/ui/FormDialog';
import { downloadProtectedFile } from '@/components/ui/ExportMenu';
import { formatDateIN, formatGrams, formatINR, getApiErrorMessage } from '@/utils/format';

export function SchemesPage() {
  const { hasPermission } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();

  const [tab, setTab] = useState<'schemes' | 'enrolments'>('schemes');
  const [createOpen, setCreateOpen] = useState(false);
  const [enrolOpen, setEnrolOpen] = useState(false);
  const [selectedSchemeId, setSelectedSchemeId] = useState('');

  const [schemeForm, setSchemeForm] = useState({
    scheme_name: '',
    scheme_type: 'Monthly Gold Savings',
    minimum_amount: '1000',
    maximum_amount: '50000',
    duration_months: '11',
    instalment_frequency: 'Monthly',
    number_of_instalments: '11',
    benefit_percentage: '6',
    benefit_description: '6% bonus gold on maturity',
    gold_purity: '22K',
  });

  const [enrolCustId, setEnrolCustId] = useState('');
  const [enrolAmount, setEnrolAmount] = useState('5000');
  const [payInitial, setPayInitial] = useState(true);

  const canWrite = hasPermission('schemes:write');
  const canEnrol = hasPermission('schemes:enrol');

  const { data: schemes } = useQuery({
    queryKey: ['schemes'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Scheme>>('/schemes?page_size=50')).data.items,
  });

  const { data: enrolments } = useQuery({
    queryKey: ['scheme-enrolments'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<SchemeEnrolment>>('/schemes/enrolments/all?page_size=50')).data.items,
  });

  const { data: customers } = useQuery({
    queryKey: ['schemes-customers'],
    queryFn: async () => (await apiClient.get<PaginatedResponse<Customer>>('/customers?page_size=100')).data.items,
    enabled: enrolOpen,
  });

  const createSchemeMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/schemes', {
        ...schemeForm,
        duration_months: Number(schemeForm.duration_months),
        number_of_instalments: Number(schemeForm.number_of_instalments),
      }),
    onSuccess: () => {
      toast('Scheme created', 'success');
      setCreateOpen(false);
      qc.invalidateQueries({ queryKey: ['schemes'] });
    },
    onError: (err) => toast('Failed', 'error', getApiErrorMessage(err)),
  });

  const enrolMutation = useMutation({
    mutationFn: () =>
      apiClient.post(`/schemes/${selectedSchemeId}/enrolments`, {
        customer_id: Number(enrolCustId),
        instalment_amount: enrolAmount,
        pay_initial_instalment: payInitial,
      }),
    onSuccess: () => {
      toast('Customer enrolled in scheme', 'success');
      setEnrolOpen(false);
      setTab('enrolments');
      qc.invalidateQueries({ queryKey: ['scheme-enrolments'] });
      qc.invalidateQueries({ queryKey: ['schemes'] });
    },
    onError: (err) => toast('Enrolment failed', 'error', getApiErrorMessage(err)),
  });

  const payInstalmentMutation = useMutation({
    mutationFn: (enrolmentId: number) =>
      apiClient.post(`/schemes/enrolments/${enrolmentId}/instalments`, {
        payment_method: 'UPI (simulated)',
        simulate_success: true,
      }),
    onSuccess: () => {
      toast('Instalment recorded & gold credited', 'success');
      qc.invalidateQueries({ queryKey: ['scheme-enrolments'] });
    },
    onError: (err) => toast('Instalment failed', 'error', getApiErrorMessage(err)),
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Gold Savings Schemes"
        subtitle="Configurable savings plans, customer enrolments, instalments & maturity tracking"
        breadcrumbs={[{ label: 'Schemes' }]}
        actions={
          <>
            {canEnrol && (
              <button
                type="button"
                onClick={() => {
                  setSelectedSchemeId(String(schemes?.[0]?.id || ''));
                  setEnrolOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-charcoal hover:bg-slate-50"
              >
                <UserPlus className="h-4 w-4 text-gold-700" /> Enrol Customer
              </button>
            )}
            {canWrite && (
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700"
              >
                <Plus className="h-4 w-4" /> Create Scheme
              </button>
            )}
          </>
        }
      />

      <div className="flex gap-2 border-b border-slate-200">
        <button type="button" onClick={() => setTab('schemes')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'schemes' ? 'border-navy text-navy' : 'border-transparent text-slate-500'}`}>
          Savings Schemes ({(schemes ?? []).length})
        </button>
        <button type="button" onClick={() => setTab('enrolments')} className={`px-4 py-2 text-xs font-semibold border-b-2 ${tab === 'enrolments' ? 'border-navy text-navy' : 'border-transparent text-slate-500'}`}>
          Customer Enrolments ({(enrolments ?? []).length})
        </button>
      </div>

      {tab === 'schemes' ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {(schemes ?? []).map((s) => (
            <div key={s.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-navy">{s.scheme_code}</span>
                  <StatusBadge status={s.status} />
                </div>
                <h3 className="mt-2 text-base font-bold text-navy">{s.scheme_name}</h3>
                <p className="text-xs text-gold-700 font-medium">{s.scheme_type} • {s.gold_purity}</p>
                <p className="mt-2 text-xs text-slate-600">{s.benefit_description}</p>
                <div className="mt-3 grid grid-cols-2 gap-2 rounded-lg bg-ivory p-2.5 text-[11px]">
                  <div><span className="text-slate-500">Min-Max:</span><br /><strong>{formatINR(s.minimum_amount)} - {formatINR(s.maximum_amount)}</strong></div>
                  <div><span className="text-slate-500">Duration:</span><br /><strong>{s.duration_months} mo ({s.number_of_instalments} inst)</strong></div>
                </div>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
                <span className="text-slate-500">{s.enrolments_count} enrolments</span>
                {canEnrol && (
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedSchemeId(String(s.id));
                      setEnrolOpen(true);
                    }}
                    className="rounded-lg bg-navy px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-700"
                  >
                    Enrol
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto shadow-xs">
          <table className="w-full text-left text-xs">
            <thead className="bg-ivory border-b border-slate-200 uppercase text-slate-600 font-semibold">
              <tr>
                <th className="px-4 py-3">Scheme Account</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Scheme</th>
                <th className="px-4 py-3 text-right">Paid</th>
                <th className="px-4 py-3 text-right">Gold</th>
                <th className="px-4 py-3">Instalments</th>
                <th className="px-4 py-3">Maturity</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(enrolments ?? []).map((e) => (
                <tr key={e.id}>
                  <td className="px-4 py-2.5 font-mono font-bold text-navy">{e.scheme_account_code}</td>
                  <td className="px-4 py-2.5 font-medium">{e.customer_name}</td>
                  <td className="px-4 py-2.5">{e.scheme_name}</td>
                  <td className="px-4 py-2.5 text-right font-semibold">{formatINR(e.total_paid)}</td>
                  <td className="px-4 py-2.5 text-right font-bold text-navy">{formatGrams(e.gold_accumulated)}</td>
                  <td className="px-4 py-2.5">{e.paid_instalments} / {e.paid_instalments + e.outstanding_instalments}</td>
                  <td className="px-4 py-2.5">{formatDateIN(e.maturity_date)}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={e.status} /></td>
                  <td className="px-4 py-2.5 text-right space-x-1">
                    {canEnrol && e.status === 'Active' && e.outstanding_instalments > 0 && (
                      <button
                        type="button"
                        onClick={() => payInstalmentMutation.mutate(e.id)}
                        className="rounded bg-gold px-2.5 py-1 text-[11px] font-semibold text-navy hover:bg-gold-400"
                      >
                        Pay Instalment
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => downloadProtectedFile(`/schemes/enrolments/${e.id}/statement/pdf`, `scheme_${e.scheme_account_code}.pdf`)}
                      className="rounded border border-slate-200 p-1 text-slate-600 hover:bg-slate-50"
                      title="Download Statement"
                    >
                      <Download className="h-3.5 w-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <FormDialog open={createOpen} title="Create Savings Scheme" onClose={() => setCreateOpen(false)} maxWidth="max-w-xl">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createSchemeMutation.mutate();
          }}
          className="grid grid-cols-1 gap-3 sm:grid-cols-2"
        >
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold mb-1">Scheme Name *</label>
            <input required value={schemeForm.scheme_name} onChange={(e) => setSchemeForm({ ...schemeForm, scheme_name: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Scheme Type</label>
            <select value={schemeForm.scheme_type} onChange={(e) => setSchemeForm({ ...schemeForm, scheme_type: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="Digital Gold Savings">Digital Gold Savings</option>
              <option value="Monthly Gold Savings">Monthly Gold Savings</option>
              <option value="Fixed Amount Savings">Fixed Amount Savings</option>
              <option value="Flexible Savings">Flexible Savings</option>
              <option value="One-Time Gold Savings">One-Time Gold Savings</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Gold Purity</label>
            <select value={schemeForm.gold_purity} onChange={(e) => setSchemeForm({ ...schemeForm, gold_purity: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="22K">22K</option>
              <option value="24K">24K</option>
              <option value="18K">18K</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Minimum Amount (INR)</label>
            <input type="number" required value={schemeForm.minimum_amount} onChange={(e) => setSchemeForm({ ...schemeForm, minimum_amount: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Maximum Amount (INR)</label>
            <input type="number" required value={schemeForm.maximum_amount} onChange={(e) => setSchemeForm({ ...schemeForm, maximum_amount: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Duration (Months)</label>
            <input type="number" required value={schemeForm.duration_months} onChange={(e) => setSchemeForm({ ...schemeForm, duration_months: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Instalments</label>
            <input type="number" required value={schemeForm.number_of_instalments} onChange={(e) => setSchemeForm({ ...schemeForm, number_of_instalments: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={createSchemeMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">Create Scheme</button>
          </div>
        </form>
      </FormDialog>

      <FormDialog open={enrolOpen} title="Enrol Customer in Scheme" onClose={() => setEnrolOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            enrolMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Scheme *</label>
            <select required value={selectedSchemeId} onChange={(e) => setSelectedSchemeId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select scheme...</option>
              {(schemes ?? []).map((s) => (
                <option key={s.id} value={s.id}>{s.scheme_code} — {s.scheme_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Customer *</label>
            <select required value={enrolCustId} onChange={(e) => setEnrolCustId(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="">Select customer...</option>
              {(customers ?? []).map((c) => (
                <option key={c.id} value={c.id}>{c.customer_code} — {c.full_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Instalment Amount (INR) *</label>
            <input type="number" step="0.01" required value={enrolAmount} onChange={(e) => setEnrolAmount(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input type="checkbox" checked={payInitial} onChange={(e) => setPayInitial(e.target.checked)} />
            Record initial simulated instalment payment immediately
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEnrolOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={enrolMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">Enrol Customer</button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
