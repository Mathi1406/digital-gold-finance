import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck } from 'lucide-react';
import { apiClient } from '@/api/client';
import type { NotificationItem } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { formatDateTimeIN } from '@/utils/format';

export function NotificationsPage() {
  const qc = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['notifications-page'],
    queryFn: async () => (await apiClient.get<{ unread_count: number; items: NotificationItem[] }>('/notifications?limit=100')).data,
  });

  const markRead = useMutation({
    mutationFn: (id: number) => apiClient.put(`/notifications/${id}/read`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications-page'] }),
  });

  const markAll = useMutation({
    mutationFn: () => apiClient.put('/notifications/read-all'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications-page'] }),
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Notification Centre"
        subtitle={`${data?.unread_count ?? 0} unread alerts`}
        breadcrumbs={[{ label: 'Notifications' }]}
        actions={
          <button
            type="button"
            onClick={() => markAll.mutate()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium hover:bg-slate-50"
          >
            <CheckCheck className="h-3.5 w-3.5" /> Mark All Read
          </button>
        }
      />

      <div className="rounded-xl border border-slate-200 bg-white divide-y divide-slate-100">
        {(data?.items ?? []).map((n) => (
          <div
            key={n.id}
            onClick={() => !n.is_read && markRead.mutate(n.id)}
            className={`flex items-start justify-between gap-4 p-4 cursor-pointer hover:bg-ivory/50 ${!n.is_read ? 'bg-gold-50/40' : ''}`}
          >
            <div className="flex items-start gap-3">
              <Bell className="h-4 w-4 text-gold-700 mt-0.5 shrink-0" />
              <div>
                <p className="text-xs font-bold text-navy">{n.title}</p>
                <p className="mt-0.5 text-xs text-slate-600">{n.message}</p>
                <p className="mt-1 text-[10px] text-slate-400">{n.category} • {formatDateTimeIN(n.created_at)}</p>
              </div>
            </div>
            {!n.is_read && <span className="h-2.5 w-2.5 rounded-full bg-gold shrink-0 mt-1" />}
          </div>
        ))}
      </div>
    </div>
  );
}
