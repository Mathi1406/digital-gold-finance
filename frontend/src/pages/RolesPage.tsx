import { useQuery } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import { apiClient } from '@/api/client';
import { PageHeader } from '@/components/ui/PageHeader';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';

export function RolesPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['roles-permissions'],
    queryFn: async () =>
      (await apiClient.get<{ roles: Array<{ id: number; name: string; display_name: string; description: string; permissions: string[] }> }>('/staff/roles')).data,
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Role-Based Access Control (RBAC)"
        subtitle="Backend-enforced permission matrix across all 5 enterprise roles"
        breadcrumbs={[{ label: 'Roles & RBAC' }]}
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {(data?.roles ?? []).map((r) => (
          <div key={r.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-gold-700" />
              <div>
                <h3 className="text-sm font-bold text-navy">{r.name}</h3>
                <p className="text-xs text-slate-500">{r.description}</p>
              </div>
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {r.permissions.map((p) => (
                <span key={p} className="rounded-md bg-ivory px-2 py-0.5 font-mono text-[11px] text-charcoal border border-slate-200">
                  {p}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
