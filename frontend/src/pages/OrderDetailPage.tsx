import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, CreditCard, Download, RotateCcw, XCircle } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { Order } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { ErrorState } from '@/components/ui/ErrorState';
import { FormDialog } from '@/components/ui/FormDialog';
import { downloadProtectedFile } from '@/components/ui/ExportMenu';
import { formatDateTimeIN, formatGrams, formatINR, getApiErrorMessage } from '@/utils/format';

export function OrderDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { hasAnyPermission } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();

  const [payOpen, setPayOpen] = useState(false);
  const [payMethod, setPayMethod] = useState('UPI (simulated)');
  const [revOpen, setRevOpen] = useState(false);
  const [revReason, setRevReason] = useState('');

  const { data: order, isLoading, isError } = useQuery({
    queryKey: ['order', id],
    queryFn: async () => (await apiClient.get<Order>(`/orders/${id}`)).data,
  });

  const confirmMutation = useMutation({
    mutationFn: () => apiClient.post(`/orders/${id}/confirm`),
    onSuccess: () => {
      toast('Order status updated', 'success');
      qc.invalidateQueries({ queryKey: ['order', id] });
    },
    onError: (err) => toast('Action failed', 'error', getApiErrorMessage(err)),
  });

  const cancelMutation = useMutation({
    mutationFn: () => apiClient.post(`/orders/${id}/cancel`),
    onSuccess: () => {
      toast('Order cancelled', 'info');
      qc.invalidateQueries({ queryKey: ['order', id] });
    },
    onError: (err) => toast('Cancel failed', 'error', getApiErrorMessage(err)),
  });

  const reverseMutation = useMutation({
    mutationFn: () => apiClient.post(`/orders/${id}/reverse`, { reason: revReason }),
    onSuccess: () => {
      toast('Order reversed', 'info');
      setRevOpen(false);
      qc.invalidateQueries({ queryKey: ['order', id] });
    },
    onError: (err) => toast('Reversal failed', 'error', getApiErrorMessage(err)),
  });

  const payMutation = useMutation({
    mutationFn: async () => {
      const res = await apiClient.post('/payments', {
        customer_id: order!.customer_id,
        order_id: order!.id,
        gold_account_id: order!.gold_account_id,
        payment_amount: order!.total_amount,
        payment_method: payMethod,
        idempotency_key: `ORD-PAY-${order!.id}-${Date.now()}`,
        auto_simulate_success: true,
      });
      return res.data;
    },
    onSuccess: (p) => {
      toast('Simulated payment succeeded!', 'success', `Receipt ${p.receipt_number}`);
      setPayOpen(false);
      qc.invalidateQueries({ queryKey: ['order', id] });
      navigate(`/payments/${p.id}`);
    },
    onError: (err) => toast('Payment failed', 'error', getApiErrorMessage(err)),
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (isError || !order) return <ErrorState message="Order not found" />;

  const canApprove = hasAnyPermission('orders:approve', 'orders:write');
  const canPay = hasAnyPermission('payments:write', 'payments:write_own') && order.payment_status === 'Pending' && order.order_status !== 'Cancelled';

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Order ${order.order_code}`}
        subtitle={`${order.order_type} • Created ${formatDateTimeIN(order.order_date)}`}
        breadcrumbs={[{ label: 'Orders', to: '/orders' }, { label: order.order_code }]}
        actions={
          <>
            <StatusBadge status={order.order_status} />
            <StatusBadge status={order.payment_status} />
            <button
              type="button"
              onClick={() => downloadProtectedFile(`/orders/${id}/invoice/pdf`, `invoice_${order.order_code}.pdf`)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Invoice PDF
            </button>
            {canPay && (
              <button
                type="button"
                onClick={() => setPayOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-gold px-3.5 py-2 text-xs font-semibold text-navy hover:bg-gold-400"
              >
                <CreditCard className="h-4 w-4" /> Simulate Payment
              </button>
            )}
            {canApprove && !['Completed', 'Cancelled', 'Reversed'].includes(order.order_status) && (
              <button
                type="button"
                onClick={() => confirmMutation.mutate()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700"
              >
                <CheckCircle2 className="h-4 w-4" /> {order.order_type === 'Gold Redemption' ? 'Approve Redemption' : 'Confirm / Complete'}
              </button>
            )}
            {hasAnyPermission('orders:write') && !['Completed', 'Cancelled', 'Reversed'].includes(order.order_status) && (
              <button
                type="button"
                onClick={() => cancelMutation.mutate()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50"
              >
                <XCircle className="h-3.5 w-3.5" /> Cancel
              </button>
            )}
            {hasAnyPermission('orders:reverse') && order.order_status === 'Completed' && (
              <button
                type="button"
                onClick={() => setRevOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-medium text-amber-700 hover:bg-amber-50"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reverse
              </button>
            )}
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs space-y-2">
          <h3 className="text-sm font-semibold text-navy mb-2">Customer &amp; Gold Details</h3>
          <p><span className="text-slate-500">Customer:</span> <strong>{order.customer_name} ({order.customer_code})</strong></p>
          <p><span className="text-slate-500">Order Type:</span> {order.order_type}</p>
          <p><span className="text-slate-500">Gold Weight:</span> <strong>{formatGrams(order.gold_weight)} ({order.gold_purity})</strong></p>
          <p><span className="text-slate-500">Captured Demo Rate:</span> {formatINR(order.gold_rate)} / g</p>
          {order.reversal_reason && <p className="text-red-600"><strong>Reversal Reason:</strong> {order.reversal_reason}</p>}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs space-y-2">
          <h3 className="text-sm font-semibold text-navy mb-2">Financial Breakdown</h3>
          <div className="flex justify-between"><span className="text-slate-500">Gold / Product Amount</span><span>{formatINR(order.product_amount)}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Making Charges</span><span>{formatINR(order.making_charges)}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Wastage Charges</span><span>{formatINR(order.wastage_charges)}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">GST (3%)</span><span>{formatINR(order.gst_amount)}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Discount</span><span>-{formatINR(order.discount_amount)}</span></div>
          <div className="flex justify-between border-t border-slate-200 pt-2 text-sm font-bold text-navy">
            <span>Total Payable</span><span>{formatINR(order.total_amount)}</span>
          </div>
        </div>
      </div>

      <FormDialog open={payOpen} title="Simulate Payment for Order" subtitle="Simulated demo payment only. No real card/UPI credentials collected." onClose={() => setPayOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            payMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div className="rounded-lg bg-ivory p-3 text-xs">
            <p className="text-slate-500">Order Total</p>
            <p className="text-lg font-bold text-navy">{formatINR(order.total_amount)}</p>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Simulated Payment Method</label>
            <select value={payMethod} onChange={(e) => setPayMethod(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="UPI (simulated)">UPI (simulated)</option>
              <option value="Bank Transfer (simulated)">Bank Transfer (simulated)</option>
              <option value="Card (simulated)">Card (simulated)</option>
              <option value="Cash">Cash</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setPayOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={payMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {payMutation.isPending ? 'Processing...' : 'Confirm & Simulate Success'}
            </button>
          </div>
        </form>
      </FormDialog>

      <FormDialog open={revOpen} title="Reverse Completed Order" onClose={() => setRevOpen(false)}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            reverseMutation.mutate();
          }}
          className="space-y-3.5"
        >
          <div>
            <label className="block text-xs font-semibold mb-1">Authorization Reason *</label>
            <textarea required minLength={5} value={revReason} onChange={(e) => setRevReason(e.target.value)} rows={3} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setRevOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={reverseMutation.isPending} className="rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white">Reverse Order</button>
          </div>
        </form>
      </FormDialog>
    </div>
  );
}
