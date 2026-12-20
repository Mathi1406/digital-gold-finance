import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Award,
  BarChart3,
  Bell,
  ChevronLeft,
  ChevronRight,
  Coins,
  CreditCard,
  Gem,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Search,
  Settings,
  ShieldCheck,
  ShoppingBag,
  TrendingUp,
  UserCircle,
  Users,
  UserCog,
  Wallet,
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { useAuth } from '@/contexts/AuthContext';
import { apiClient } from '@/api/client';
import { NotificationDropdown } from '@/components/ui/NotificationDropdown';

interface NavItem {
  label: string;
  to: string;
  icon: React.ReactNode;
  perms: string[];
}

const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', to: '/', icon: <LayoutDashboard className="h-4 w-4" />, perms: ['dashboard:read'] },
  { label: 'Customers', to: '/customers', icon: <Users className="h-4 w-4" />, perms: ['customers:read', 'customers:read_own'] },
  { label: 'Gold Accounts', to: '/gold-accounts', icon: <Wallet className="h-4 w-4" />, perms: ['gold_accounts:read', 'gold_accounts:read_own'] },
  { label: 'Gold Transactions', to: '/gold-transactions', icon: <Coins className="h-4 w-4" />, perms: ['gold_accounts:read', 'gold_accounts:read_own'] },
  { label: 'Gold Rates', to: '/gold-rates', icon: <TrendingUp className="h-4 w-4" />, perms: ['gold_rates:read'] },
  { label: 'Products', to: '/products', icon: <Package className="h-4 w-4" />, perms: ['products:read'] },
  { label: 'Orders', to: '/orders', icon: <ShoppingBag className="h-4 w-4" />, perms: ['orders:read', 'orders:read_own'] },
  { label: 'Payments', to: '/payments', icon: <CreditCard className="h-4 w-4" />, perms: ['payments:read', 'payments:read_own'] },
  { label: 'Schemes', to: '/schemes', icon: <Award className="h-4 w-4" />, perms: ['schemes:read'] },
  { label: 'Reports', to: '/reports', icon: <BarChart3 className="h-4 w-4" />, perms: ['reports:read', 'reports:finance'] },
  { label: 'Staff', to: '/staff', icon: <UserCog className="h-4 w-4" />, perms: ['staff:read'] },
  { label: 'Roles & RBAC', to: '/roles', icon: <ShieldCheck className="h-4 w-4" />, perms: ['roles:read'] },
  { label: 'Activity Logs', to: '/activity-logs', icon: <Activity className="h-4 w-4" />, perms: ['activity_logs:read'] },
  { label: 'Notifications', to: '/notifications', icon: <Bell className="h-4 w-4" />, perms: ['notifications:read'] },
  { label: 'Settings', to: '/settings', icon: <Settings className="h-4 w-4" />, perms: ['settings:manage'] },
];

export function AppLayout() {
  const { user, logout, hasAnyPermission } = useAuth();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [profileOpen, setProfileOpen] = useState(false);

  const visibleNav = NAV_ITEMS.filter((item) => hasAnyPermission(...item.perms));

  const { data: searchResults } = useQuery({
    queryKey: ['global-search', searchTerm],
    queryFn: async () => {
      const res = await apiClient.get(`/search?q=${encodeURIComponent(searchTerm.trim())}`);
      return res.data as {
        customers: Array<{ id: number; code: string; name: string; link: string }>;
        gold_accounts: Array<{ id: number; code: string; name: string; link: string }>;
        orders: Array<{ id: number; code: string; name: string; link: string }>;
        products: Array<{ id: number; code: string; name: string; link: string }>;
      };
    },
    enabled: searchTerm.trim().length >= 2,
  });

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-navy text-white">
      <div className="flex h-16 items-center justify-between border-b border-white/10 px-4">
        <Link to="/" className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gold text-navy">
            <Gem className="h-4 w-4" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="font-serif text-sm font-bold tracking-wide text-gold-200 truncate">DIGITALGOLD FINANCE</p>
              <p className="text-[10px] uppercase tracking-widest text-slate-400">CRM &amp; Finance</p>
            </div>
          )}
        </Link>
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          className="hidden lg:flex rounded-md p-1 text-slate-400 hover:bg-white/10 hover:text-white"
          aria-label="Toggle sidebar"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-4">
        {visibleNav.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                isActive
                  ? 'bg-gold/20 text-gold-200 border border-gold/30'
                  : 'text-slate-300 hover:bg-white/10 hover:text-white'
              }`
            }
            title={collapsed ? item.label : undefined}
          >
            <span className="shrink-0">{item.icon}</span>
            {!collapsed && <span className="truncate">{item.label}</span>}
          </NavLink>
        ))}
      </nav>

      {!collapsed && (
        <div className="border-t border-white/10 p-3 text-[11px] text-slate-400">
          <div className="rounded-lg bg-white/5 px-2.5 py-2">
            <p className="font-semibold text-gold-300">DEMO PROTOTYPE</p>
            <p className="mt-0.5 leading-tight text-slate-400">Fictional data &amp; simulated payments only.</p>
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-ivory text-charcoal">
      {/* Desktop Sidebar */}
      <aside className={`hidden lg:block shrink-0 transition-all duration-200 ${collapsed ? 'w-16' : 'w-60'}`}>
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64">{sidebarContent}</div>
          <div className="flex-1 bg-black/50" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs lg:px-6">
          <div className="flex items-center gap-3 flex-1 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>

            {/* Global Search */}
            <div className="relative w-full max-w-md">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search customers, accounts, orders, products..."
                className="w-full rounded-lg border border-slate-200 bg-ivory/60 py-1.5 pl-9 pr-3 text-xs text-charcoal placeholder:text-slate-400 focus:border-gold focus:bg-white focus:outline-none"
              />
              {searchTerm.trim().length >= 2 && searchResults && (
                <div className="absolute left-0 right-0 mt-1.5 rounded-xl border border-slate-200 bg-white p-2 shadow-xl z-40 max-h-80 overflow-y-auto">
                  {[
                    { title: 'Customers', items: searchResults.customers },
                    { title: 'Gold Accounts', items: searchResults.gold_accounts },
                    { title: 'Orders', items: searchResults.orders },
                    { title: 'Products', items: searchResults.products },
                  ].map(
                    (grp) =>
                      grp.items.length > 0 && (
                        <div key={grp.title} className="mb-2 last:mb-0">
                          <p className="px-2 py-1 text-[10px] font-semibold uppercase text-slate-400">{grp.title}</p>
                          {grp.items.map((it) => (
                            <button
                              key={`${grp.title}-${it.id}`}
                              type="button"
                              onClick={() => {
                                setSearchTerm('');
                                navigate(it.link);
                              }}
                              className="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-xs hover:bg-ivory"
                            >
                              <span className="font-medium text-charcoal">{it.name}</span>
                              <span className="text-[11px] text-slate-500">{it.code}</span>
                            </button>
                          ))}
                        </div>
                      )
                  )}
                  {searchResults.customers.length === 0 &&
                    searchResults.gold_accounts.length === 0 &&
                    searchResults.orders.length === 0 &&
                    searchResults.products.length === 0 && (
                      <p className="p-2 text-center text-xs text-slate-500">No matches found</p>
                    )}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex items-center gap-1 rounded-full border border-gold-300 bg-gold-50 px-2.5 py-1 text-[11px] font-semibold text-gold-800">
              DEMO RATE
            </span>

            <NotificationDropdown />

            <div className="relative">
              <button
                type="button"
                onClick={() => setProfileOpen((v) => !v)}
                className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left hover:bg-slate-50"
              >
                <UserCircle className="h-5 w-5 text-navy" />
                <div className="hidden md:block">
                  <p className="text-xs font-semibold text-charcoal leading-none">{user?.full_name}</p>
                  <p className="text-[10px] text-slate-500 mt-0.5">{user?.role_name}</p>
                </div>
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-2 w-52 rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl z-40">
                  <div className="border-b border-slate-100 px-3 py-2">
                    <p className="text-xs font-semibold text-charcoal">{user?.full_name}</p>
                    <p className="text-[11px] text-slate-500 truncate">{user?.email}</p>
                  </div>
                  <Link
                    to="/profile"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs text-charcoal hover:bg-ivory"
                  >
                    <UserCircle className="h-3.5 w-3.5" /> Profile
                  </Link>
                  <Link
                    to="/settings"
                    onClick={() => setProfileOpen(false)}
                    className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs text-charcoal hover:bg-ivory"
                  >
                    <Settings className="h-3.5 w-3.5" /> Settings
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs text-red-600 hover:bg-red-50"
                  >
                    <LogOut className="h-3.5 w-3.5" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">
          <Outlet />
        </main>

        <footer className="border-t border-slate-200 bg-white px-6 py-2.5 text-center text-[11px] text-slate-500">
          Aurelia Digital Gold CRM Prototype — Fictional demo data, simulated payments, and demo rates only. Not for live commercial funds.
        </footer>
      </div>
    </div>
  );
}
