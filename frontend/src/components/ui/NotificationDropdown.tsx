import { useState } from 'react';
import { Bell, CheckCheck } from 'lucide-react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { apiClient } from '@/api/client';
import type { NotificationItem } from '@/types';
import { formatDateTimeIN } from '@/utils/format';

export function NotificationDropdown() {
  const [open, setOpen] = useState(false);
  const qc = useQueryClient();

  const { data } = useQuery({
    queryKey: ['notifications-header'],
    queryFn: async () => {
      const res = await apiClient.get<{ unread_count: number; items: NotificationItem[] }>('/notifications?limit=8');
      return res.data;
    },
    refetchInterval: 30000,
  });

  const markRead = useMutation({
    mutationFn: (id: number) => apiClient.put(`/notifications/${id}/read`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications-header'] }),
  });

  const markAll = useMutation({
    mutationFn: () => apiClient.put('/notifications/read-all'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications-header'] }),
  });

  const unread = data?.unread_count ?? 0;

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="relative rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50 hover:text-navy"
        aria-label="Notifications"
      >
        <Bell className="h-4 w-4" />
        {unread > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white shadow-xl z-40">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
            <span className="text-xs font-semibold text-navy">Notifications ({unread} unread)</span>
            <button
              type="button"
              onClick={() => markAll.mutate()}
              className="inline-flex items-center gap-1 text-[11px] font-medium text-gold-700 hover:underline"
            >
              <CheckCheck className="h-3.5 w-3.5" /> Mark all read
            </button>
          </div>
          <div className="max-h-72 divide-y divide-slate-100 overflow-y-auto">
            {(data?.items ?? []).length === 0 ? (
              <p className="p-4 text-center text-xs text-slate-500">No notifications</p>
            ) : (
              data?.items.map((n) => (
                <div
                  key={n.id}
                  onClick={() => !n.is_read && markRead.mutate(n.id)}
                  className={`cursor-pointer px-4 py-2.5 hover:bg-ivory/60 ${!n.is_read ? 'bg-gold-50/40' : ''}`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-charcoal">{n.title}</p>
                    {!n.is_read && <span className="h-2 w-2 rounded-full bg-gold" />}
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500 line-clamp-2">{n.message}</p>
                  <p className="mt-1 text-[10px] text-slate-400">{formatDateTimeIN(n.created_at)}</p>
                </div>
              ))
            )}
          </div>
          <div className="border-t border-slate-100 px-4 py-2 text-center">
            <Link
              to="/notifications"
              onClick={() => setOpen(false)}
              className="text-xs font-medium text-navy hover:underline"
            >
              View all notifications
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
