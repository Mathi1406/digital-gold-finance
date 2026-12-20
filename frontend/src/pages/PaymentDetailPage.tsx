import { useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Download, XCircle } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { Payment } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { downloadProtectedFile } from '@/components/ui/ExportMenu';
import { formatDateTimeIN, formatINR, getApiErrorMessage } from '@/utils/format';

export function PaymentDetailPage() {
  const { id } = useParams();
  const { hasAnyPermission } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();

  const { data: payment, isLoading, isError } = useQuery({
    queryKey: ['payment', id],
    queryFn: async () => (await apiClient.get<Payment>(`/payments/${id}`)).data,
  });

  const simSuccess = useMutation({
    mutationFn: () => apiClient.post(`/payments/${id}/simulate-success`),
    onSuccess: () => {
      toast('Simulated payment succeeded', 'success');
      qc.invalidateQueries({ queryKey: ['payment', id] });
    },
    onError: (err) => toast('Failed', 'error', getApiErrorMessage(err)),
  });

  const simFail = useMutation({
    mutationFn: () => apiClient.post(`/payments/${id}/simulate-failure`),
    onSuccess: () => {
      toast('Simulated payment marked Failed', 'info');
      qc.invalidateQueries({ queryKey: ['payment', id] });
    },
  });

  if (isLoading) return <LoadingSkeleton rows={4} />;
  if (isError || !payment) return <ErrorState message="Payment not found" />;

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Payment ${payment.payment_code}`}
        subtitle={`Receipt ${payment.receipt_number} • ${payment.payment_method}`}
        breadcrumbs={[{ label: 'Payments', to: '/payments' }, { label: payment.payment_code }]}
        actions={
          <>
            <StatusBadge status={payment.payment_status} />
            <button
              type="button"
              onClick={() => downloadProtectedFile(`/payments/${id}/receipt/pdf`, `receipt_${payment.receipt_number}.pdf`)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Receipt PDF
            </button>
            {hasAnyPermission('payments:write', 'payments:write_own') && payment.payment_status === 'Pending' && (
              <>
                <button type="button" onClick={() => simSuccess.mutate()} className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Simulate Success
                </button>
                <button type="button" onClick={() => simFail.mutate()} className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white">
                  <XCircle className="h-3.5 w-3.5" /> Simulate Failure
                </button>
              </>
            )}
          </>
        }
      />

      <div className="rounded-xl border border-slate-200 bg-white p-5 grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
        <p><span className="text-slate-500">Customer:</span> <strong>{payment.customer_name}</strong></p>
        <p><span className="text-slate-500">Amount:</span> <strong className="text-base text-navy">{formatINR(payment.payment_amount)}</strong></p>
        <p><span className="text-slate-500">Order:</span> {payment.order_code || '-'}</p>
        <p><span className="text-slate-500">Reference:</span> <code className="font-mono">{payment.transaction_reference}</code></p>
        <p><span className="text-slate-500">Date:</span> {formatDateTimeIN(payment.payment_date)}</p>
        <p><span className="text-slate-500">Reconciled:</span> {payment.is_reconciled ? 'Yes' : 'No'}</p>
      </div>
    </div>
  );
}
