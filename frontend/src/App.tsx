import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from '@/contexts/AuthContext';
import { ToastProvider } from '@/contexts/ToastContext';
import { AppLayout } from '@/layouts/AppLayout';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { LoginPage } from '@/pages/LoginPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { CustomersPage } from '@/pages/CustomersPage';
import { CustomerDetailPage } from '@/pages/CustomerDetailPage';
import { GoldAccountsPage } from '@/pages/GoldAccountsPage';
import { GoldAccountDetailPage } from '@/pages/GoldAccountDetailPage';
import { GoldTransactionsPage } from '@/pages/GoldTransactionsPage';
import { GoldRatesPage } from '@/pages/GoldRatesPage';
import { ProductsPage } from '@/pages/ProductsPage';
import { OrdersPage } from '@/pages/OrdersPage';
import { OrderDetailPage } from '@/pages/OrderDetailPage';
import { PaymentsPage } from '@/pages/PaymentsPage';
import { PaymentDetailPage } from '@/pages/PaymentDetailPage';
import { SchemesPage } from '@/pages/SchemesPage';
import { StaffPage } from '@/pages/StaffPage';
import { RolesPage } from '@/pages/RolesPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { NotificationsPage } from '@/pages/NotificationsPage';
import { ActivityLogsPage } from '@/pages/ActivityLogsPage';
import { ProfilePage } from '@/pages/ProfilePage';
import { SettingsPage } from '@/pages/SettingsPage';
import { AccessDeniedPage } from '@/pages/AccessDeniedPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15000,
      retry: 1,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="p-8">
        <LoadingSkeleton rows={6} />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function PermissionGuard({ perms, children }: { perms: string[]; children: React.ReactNode }) {
  const { hasAnyPermission } = useAuth();
  if (!hasAnyPermission(...perms)) {
    return <AccessDeniedPage />;
  }
  return <>{children}</>;
}

function DashboardRoute() {
  const { hasPermission } = useAuth();
  if (!hasPermission("dashboard:read")) {
    return <Navigate to="/gold-accounts" replace />;
  }
  return <DashboardPage />;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<DashboardRoute />} />
                <Route path="customers" element={<PermissionGuard perms={['customers:read', 'customers:read_own']}><CustomersPage /></PermissionGuard>} />
                <Route path="customers/:id" element={<PermissionGuard perms={['customers:read', 'customers:read_own']}><CustomerDetailPage /></PermissionGuard>} />
                <Route path="gold-accounts" element={<PermissionGuard perms={['gold_accounts:read', 'gold_accounts:read_own']}><GoldAccountsPage /></PermissionGuard>} />
                <Route path="gold-accounts/:id" element={<PermissionGuard perms={['gold_accounts:read', 'gold_accounts:read_own']}><GoldAccountDetailPage /></PermissionGuard>} />
                <Route path="gold-transactions" element={<PermissionGuard perms={['gold_accounts:read', 'gold_accounts:read_own']}><GoldTransactionsPage /></PermissionGuard>} />
                <Route path="gold-rates" element={<PermissionGuard perms={['gold_rates:read']}><GoldRatesPage /></PermissionGuard>} />
                <Route path="products" element={<PermissionGuard perms={['products:read']}><ProductsPage /></PermissionGuard>} />
                <Route path="orders" element={<PermissionGuard perms={['orders:read', 'orders:read_own']}><OrdersPage /></PermissionGuard>} />
                <Route path="orders/:id" element={<PermissionGuard perms={['orders:read', 'orders:read_own']}><OrderDetailPage /></PermissionGuard>} />
                <Route path="payments" element={<PermissionGuard perms={['payments:read', 'payments:read_own']}><PaymentsPage /></PermissionGuard>} />
                <Route path="payments/:id" element={<PermissionGuard perms={['payments:read', 'payments:read_own']}><PaymentDetailPage /></PermissionGuard>} />
                <Route path="schemes" element={<PermissionGuard perms={['schemes:read']}><SchemesPage /></PermissionGuard>} />
                <Route path="staff" element={<PermissionGuard perms={['staff:read']}><StaffPage /></PermissionGuard>} />
                <Route path="roles" element={<PermissionGuard perms={['roles:read']}><RolesPage /></PermissionGuard>} />
                <Route path="reports" element={<PermissionGuard perms={['reports:read', 'reports:finance']}><ReportsPage /></PermissionGuard>} />
                <Route path="notifications" element={<NotificationsPage />} />
                <Route path="activity-logs" element={<PermissionGuard perms={['activity_logs:read']}><ActivityLogsPage /></PermissionGuard>} />
                <Route path="profile" element={<ProfilePage />} />
                <Route path="settings" element={<PermissionGuard perms={["settings:manage"]}><SettingsPage /></PermissionGuard>} />
                <Route path="*" element={<AccessDeniedPage title="Page Not Found (404)" message="The requested page could not be found." />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

export default App;
