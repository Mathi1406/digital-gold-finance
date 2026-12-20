import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import { PageHeader } from '@/components/ui/PageHeader';
import { getApiErrorMessage } from '@/utils/format';

export function ProfilePage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');

  const pwMutation = useMutation({
    mutationFn: () =>
      apiClient.post('/auth/change-password', {
        current_password: currentPassword,
        new_password: newPassword,
      }),
    onSuccess: () => {
      toast('Password updated', 'success');
      setCurrentPassword('');
      setNewPassword('');
    },
    onError: (err) => toast('Password update failed', 'error', getApiErrorMessage(err)),
  });

  return (
    <div className="space-y-5 max-w-2xl">
      <PageHeader title="My Profile" subtitle="Account details and security settings" breadcrumbs={[{ label: 'Profile' }]} />

      <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs space-y-2">
        <p><span className="text-slate-500">Full Name:</span> <strong>{user?.full_name}</strong></p>
        <p><span className="text-slate-500">Email:</span> <strong>{user?.email}</strong></p>
        <p><span className="text-slate-500">Role:</span> <strong>{user?.role_display_name} ({user?.role_name})</strong></p>
        <p><span className="text-slate-500">Demo Account:</span> {user?.is_demo ? 'Yes (Development Demo)' : 'No'}</p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          pwMutation.mutate();
        }}
        className="rounded-xl border border-slate-200 bg-white p-5 space-y-3"
      >
        <h3 className="text-sm font-semibold text-navy">Change Password</h3>
        <div>
          <label className="block text-xs font-semibold mb-1">Current Password</label>
          <input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
        </div>
        <div>
          <label className="block text-xs font-semibold mb-1">New Password (min 8 chars)</label>
          <input type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
        </div>
        <button type="submit" disabled={pwMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
          Update Password
        </button>
      </form>
    </div>
  );
}
