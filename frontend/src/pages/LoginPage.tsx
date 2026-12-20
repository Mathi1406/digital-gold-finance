import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useQuery } from '@tanstack/react-query';
import { Gem, Lock, Mail, ShieldAlert } from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import { apiClient } from '@/api/client';
import { getApiErrorMessage } from '@/utils/format';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(4, 'Password is required'),
});

type LoginForm = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });

  const { data: demoData } = useQuery({
    queryKey: ['demo-accounts'],
    queryFn: async () => {
      const res = await apiClient.get<{
        enabled: boolean;
        demo_password?: string;
        accounts: Array<{ role: string; email: string; label: string }>;
      }>('/auth/demo-accounts');
      return res.data;
    },
  });

  const onSubmit = async (values: LoginForm) => {
    setSubmitting(true);
    try {
      const u = await login(values.email, values.password);
      toast(`Welcome, ${u.full_name}`, 'success', `Signed in as ${u.role_name}`);
      navigate('/');
    } catch (err) {
      toast('Sign in failed', 'error', getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const quickFill = (email: string) => {
    setValue('email', email, { shouldValidate: true });
    if (demoData?.demo_password) {
      setValue('password', demoData.demo_password, { shouldValidate: true });
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-navy px-4 py-10">
      <div className="mx-auto w-full max-w-md rounded-2xl border border-gold/20 bg-white p-7 shadow-2xl">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-navy text-gold">
            <Gem className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-serif text-xl font-bold text-navy">DigitalGold Finance</h1>
            <p className="text-xs text-slate-500">Enterprise Digital Gold &amp; Finance Management</p>
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-charcoal mb-1">Email Address</label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="email"
                {...register('email')}
                placeholder="admin@demo.com"
                className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm focus:border-gold focus:outline-none focus:ring-1 focus:ring-gold"
              />
            </div>
            {errors.email && <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>}
          </div>

          <div>
            <label className="block text-xs font-semibold text-charcoal mb-1">Password</label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="password"
                {...register('password')}
                placeholder="••••••••"
                className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm focus:border-gold focus:outline-none focus:ring-1 focus:ring-gold"
              />
            </div>
            {errors.password && <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>}
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-navy py-2.5 text-sm font-semibold text-white hover:bg-navy-700 disabled:opacity-50"
          >
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        {demoData?.enabled && (
          <div className="mt-6 rounded-xl border border-gold-200 bg-ivory p-3.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-navy">Quick Demo Role Selector</span>
              <span className="text-[11px] text-slate-500">
                Password: <code className="font-mono font-semibold text-charcoal">{demoData.demo_password}</code>
              </span>
            </div>
            <div className="mt-2.5 grid grid-cols-1 gap-1.5">
              {demoData.accounts.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => quickFill(acc.email)}
                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-left text-xs hover:border-gold hover:bg-gold-50/40"
                >
                  <span className="font-semibold text-navy">{acc.role}</span>
                  <span className="text-slate-500">{acc.email}</span>
                </button>
              ))}
            </div>
            <div className="mt-2.5 flex items-start gap-1.5 text-[10px] text-slate-500">
              <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-600 mt-0.5" />
              <span>Local demo prototype only. Fictional data, demo rates &amp; simulated payments.</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
