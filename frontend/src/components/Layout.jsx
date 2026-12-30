import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Boxes,
  ScanLine,
  Receipt,
  TrendingUp,
  ShieldAlert,
  Sparkles,
  ArrowLeftRight,
  Truck,
  BellRing,
  BarChart3,
  Cpu,
  Settings,
  Menu,
  X,
  Sun,
  Moon,
  LogOut,
  Activity,
  Building2,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/inventory', label: 'Medicine Inventory', icon: Boxes },
  { to: '/scanner', label: 'Add Medicine / Smart Scanner', icon: ScanLine },
  { to: '/billing', label: 'Billing & FEFO Dispensing', icon: Receipt },
  { to: '/forecasting', label: 'AI Demand Forecasting', icon: TrendingUp },
  { to: '/expiry-risk', label: 'Predictive Expiry Risk', icon: ShieldAlert },
  { to: '/recommendations', label: 'Smart Recommendations', icon: Sparkles },
  { to: '/redistribution', label: 'Stock Redistribution', icon: ArrowLeftRight },
  { to: '/suppliers', label: 'Supplier Management', icon: Truck },
  { to: '/alerts', label: 'Expiry Alerts & Quarantine', icon: BellRing },
  { to: '/reports', label: 'Reports & Analytics', icon: BarChart3 },
  { to: '/model-performance', label: 'Model Performance', icon: Cpu },
  { to: '/settings', label: 'Settings & About', icon: Settings },
];

export default function Layout({ selectedBranch, setSelectedBranch, branches = [], alertCount = 0 }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-navy-900 text-slate-900 dark:text-slate-100">
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden no-print"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`no-print fixed lg:sticky top-0 left-0 z-40 h-screen flex flex-col bg-navy-950 text-slate-200 border-r border-slate-800 transition-all duration-200 ${
          collapsed ? 'lg:w-20' : 'lg:w-64'
        } ${mobileOpen ? 'translate-x-0 w-64' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-slate-800 shrink-0">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-9 h-9 rounded-lg bg-teal-600 text-white flex items-center justify-center shrink-0">
              <Activity className="w-5 h-5" />
            </div>
            {!collapsed && (
              <div className="leading-tight">
                <div className="font-bold text-white tracking-tight">MediStock AI</div>
                <div className="text-[10px] uppercase tracking-wider text-teal-400">Predictive Pharmacy</div>
              </div>
            )}
          </div>
          <button
            className="lg:hidden text-slate-400 hover:text-white"
            onClick={() => setMobileOpen(false)}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-teal-600/20 text-teal-300 border-l-2 border-teal-400'
                      : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!collapsed && <span className="truncate flex-1">{item.label}</span>}
                {!collapsed && item.to === '/alerts' && alertCount > 0 && (
                  <span className="px-1.5 py-0.5 text-[11px] font-semibold rounded-full bg-rose-500 text-white">
                    {alertCount}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-800 shrink-0">
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium text-rose-300 hover:bg-rose-950/50 transition-colors"
          >
            <LogOut className="w-4 h-4 shrink-0" />
            {!collapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="no-print h-16 sticky top-0 z-20 bg-white/95 dark:bg-navy-800/95 backdrop-blur border-b border-slate-200 dark:border-slate-800 px-4 lg:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <button
              onClick={() => setCollapsed((c) => !c)}
              className="hidden lg:inline-flex p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle sidebar"
            >
              <Menu className="w-4 h-4" />
            </button>

            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <Building2 className="w-4 h-4 text-teal-600" />
              <select
                value={selectedBranch}
                onChange={(e) => setSelectedBranch(e.target.value)}
                className="bg-transparent font-medium text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 rounded-md px-2 py-1 focus:outline-none focus:ring-1 focus:ring-teal-500"
                aria-label="Select pharmacy branch"
              >
                <option value="all" className="dark:bg-slate-900">All Branches (Network)</option>
                {branches.map((b) => (
                  <option key={b.id} value={String(b.id)} className="dark:bg-slate-900">
                    {b.name} ({b.demand_profile})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? (
                <>
                  <Sun className="w-4 h-4 text-amber-400" />
                  <span className="hidden sm:inline">Light</span>
                </>
              ) : (
                <>
                  <Moon className="w-4 h-4 text-slate-600" />
                  <span className="hidden sm:inline">Dark</span>
                </>
              )}
            </button>

            <div className="flex items-center gap-2 pl-2 border-l border-slate-200 dark:border-slate-700">
              <div className="w-8 h-8 rounded-full bg-teal-600 text-white flex items-center justify-center text-xs font-bold">
                {(user?.full_name || 'U')[0]}
              </div>
              <div className="hidden md:block leading-tight">
                <div className="text-xs font-semibold">{user?.full_name}</div>
                <div className="text-[11px] uppercase tracking-wide text-teal-600 dark:text-teal-400 font-medium">
                  {user?.role}
                </div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>

        <footer className="no-print border-t border-slate-200 dark:border-slate-800 px-6 py-3 text-xs text-slate-500 dark:text-slate-400 flex flex-wrap justify-between gap-2">
          <span>MediStock AI &bull; Predictive Medicine Inventory & Expiry Optimization Platform</span>
          <span>Dataset Mode: Synthetic Demonstration Dataset (Clearly Labelled) &bull; FEFO Compliant</span>
        </footer>
      </div>
    </div>
  );
}
