import { PageHeader } from '@/components/ui/PageHeader';
import { ShieldAlert } from 'lucide-react';

export function SettingsPage() {
  return (
    <div className="space-y-5 max-w-3xl">
      <PageHeader title="System Settings & Demo Boundary" subtitle="Configuration & compliance notice for the prototype" breadcrumbs={[{ label: 'Settings' }]} />
      <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-5 text-xs text-amber-900 space-y-2">
        <div className="flex items-center gap-2 font-bold text-sm">
          <ShieldAlert className="h-5 w-5 text-amber-700" />
          Production-Readiness Boundary Notice
        </div>
        <p>This Digital Gold CRM &amp; Finance Management System is a functional enterprise prototype using fictional Indian demo data, fictional demo gold rates, and simulated payments.</p>
        <ul className="list-disc pl-5 space-y-1">
          <li>No actual money or physical/digital gold is transferred.</li>
          <li>No live payment gateway or live gold pricing API is connected.</li>
          <li>No real Aadhaar, PAN, card numbers, UPI PINs, or OTPs are collected or verified.</li>
          <li>Before commercial deployment, legal, financial, security, privacy, KYC/AML, and regulatory reviews are required.</li>
        </ul>
      </div>
    </div>
  );
}
