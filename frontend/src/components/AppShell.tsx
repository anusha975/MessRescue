import React, { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  Bot,
  CalendarDays,
  ChefHat,
  Crown,
  Flame,
  Home,
  LayoutDashboard,
  LogIn,
  LogOut,
  MapPin,
  Menu,
  PackageCheck,
  ShoppingBag,
  Sparkles,
  Store,
  User,
  Users,
  UtensilsCrossed,
  X,
} from 'lucide-react';
import { useApp, type UiStateMode } from '../app/AppContext';
import { useAuth } from '../app/AuthContext';
import { cn } from '../lib/formatters';
import type { UserRole } from '../types';
import { Badge } from './ui/Primitives';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
}

const ROLE_CONFIG: Record<
  UserRole,
  { label: string; defaultRoute: string; nav: NavItem[] }
> = {
  student: {
    label: 'Student',
    defaultRoute: '/student',
    nav: [
      { to: '/student', label: "Today's Mess", icon: <Home className="w-4 h-4" /> },
      { to: '/weekly-menu', label: 'Weekly Menu', icon: <CalendarDays className="w-4 h-4" /> },
      { to: '/tonight-batch', label: "Tonight's Batch", icon: <Flame className="w-4 h-4" /> },
      { to: '/pool-meter', label: 'Pool Meter', icon: <Users className="w-4 h-4" /> },
      { to: '/restaurants', label: 'Restaurants', icon: <Store className="w-4 h-4" /> },
      { to: '/assistant', label: 'AI Assistant', icon: <Bot className="w-4 h-4" /> },
      { to: '/tracking', label: 'Track Order', icon: <PackageCheck className="w-4 h-4" /> },
      { to: '/pass', label: 'Rescue Pass', icon: <Crown className="w-4 h-4" /> },
      { to: '/profile', label: 'Profile', icon: <User className="w-4 h-4" /> },
    ],
  },
  hostel_rep: {
    label: 'Hostel Rep',
    defaultRoute: '/hostel-rep',
    nav: [
      { to: '/hostel-rep', label: 'Rep Dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
      { to: '/menu-verification', label: 'AI Menu Upload & Verify', icon: <Sparkles className="w-4 h-4" /> },
      { to: '/weekly-menu', label: 'Weekly Calendar', icon: <CalendarDays className="w-4 h-4" /> },
      { to: '/tonight-batch', label: 'Active Batches', icon: <Flame className="w-4 h-4" /> },
      { to: '/assistant', label: 'AI Assistant', icon: <Bot className="w-4 h-4" /> },
      { to: '/profile', label: 'Profile', icon: <User className="w-4 h-4" /> },
    ],
  },
  restaurant_partner: {
    label: 'Restaurant Partner',
    defaultRoute: '/restaurant-dashboard',
    nav: [
      { to: '/restaurant-dashboard', label: 'Kitchen Queue', icon: <ChefHat className="w-4 h-4" /> },
      { to: '/restaurants', label: 'Catalog Preview', icon: <UtensilsCrossed className="w-4 h-4" /> },
      { to: '/pool-meter', label: 'Pool Tiers', icon: <Users className="w-4 h-4" /> },
      { to: '/profile', label: 'Profile', icon: <User className="w-4 h-4" /> },
    ],
  },
  ops_admin: {
    label: 'Swiggy Ops',
    defaultRoute: '/ops-dashboard',
    nav: [
      { to: '/ops-dashboard', label: 'Swiggy Ops HQ', icon: <Activity className="w-4 h-4" /> },
      { to: '/hostel-rep', label: 'Hostel Risk View', icon: <LayoutDashboard className="w-4 h-4" /> },
      { to: '/restaurant-dashboard', label: 'Partner Kitchens', icon: <ChefHat className="w-4 h-4" /> },
      { to: '/pool-meter', label: 'Live Pool Meter', icon: <Users className="w-4 h-4" /> },
      { to: '/profile', label: 'Profile', icon: <User className="w-4 h-4" /> },
    ],
  },
};

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const {
    role,
    uiStateMode,
    setUiStateMode,
    hostels,
    selectedHostelId,
    setSelectedHostelId,
    cartCount,
    toastMessage,
    notifications,
    markAllNotificationsRead,
  } = useApp();
  const { user, isAuthenticated, isSupabaseReady, loginAsDemoRole, logout } = useAuth();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const unreadCount = notifications.filter((n) => !n.isRead).length;
  const navigate = useNavigate();
  const location = useLocation();

  const isAuthPage = ['/login', '/register', '/reset-password'].includes(location.pathname);
  const isLanding = location.pathname === '/';
  const currentRoleCfg = ROLE_CONFIG[role];

  const handleDemoRoleSwitch = (nextRole: UserRole) => {
    const path = loginAsDemoRole(nextRole);
    navigate(path);
    setMobileMenuOpen(false);
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
    setMobileMenuOpen(false);
  };

  return (
    <div className="min-h-screen flex flex-col bg-warm-bg text-charcoal">
      {/* Top Auth/Demo Banner */}
      <div className="bg-charcoal text-white text-xs px-4 py-1.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-brand-orange text-[10px] font-extrabold uppercase tracking-wider">
            {isSupabaseReady ? 'Supabase Auth' : 'Demo Sandbox'}
          </span>
          <span className="text-stone-300 hidden sm:inline">
            {isAuthenticated && user
              ? `Signed in as ${user.fullName} (${user.role.replace('_', ' ')})`
              : 'Not signed in — select a role or register to access protected dashboards'}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="text-stone-400 text-[11px] hidden md:inline">UI State:</span>
          {(['ready', 'loading', 'empty', 'error'] as UiStateMode[]).map((m) => (
            <button
              key={m}
              onClick={() => setUiStateMode(m)}
              className={cn(
                'px-2 py-0.5 rounded text-[11px] font-semibold capitalize transition-colors cursor-pointer',
                uiStateMode === m
                  ? 'bg-white text-charcoal'
                  : 'text-stone-300 hover:bg-charcoal-800'
              )}
            >
              {m}
            </button>
          ))}
        </div>
      </div>

      {/* Main Header */}
      <header className="sticky top-0 z-40 bg-warm-bg/95 backdrop-blur-md border-b border-warm-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/')}
              className="flex items-center gap-2.5 text-left group cursor-pointer"
            >
              <div className="w-9 h-9 rounded-xl bg-brand-orange text-white flex items-center justify-center shadow-sm group-hover:scale-105 transition-transform">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <span className="font-extrabold text-lg tracking-tight text-charcoal block leading-none">
                  Mess Rescue
                </span>
                <span className="text-[10px] font-semibold text-charcoal-600 tracking-wide uppercase">
                  Campus Meal Pooling
                </span>
              </div>
            </button>

            {!isLanding && !isAuthPage && isAuthenticated && (
              <div className="hidden md:flex items-center gap-1.5 bg-white border border-warm-border rounded-xl px-2.5 py-1.5">
                <MapPin className="w-3.5 h-3.5 text-brand-orange shrink-0" />
                {role === 'ops_admin' ? (
                  <select
                    aria-label="Select Hostel"
                    value={selectedHostelId}
                    onChange={(e) => setSelectedHostelId(e.target.value)}
                    className="bg-transparent text-xs font-semibold text-charcoal focus:outline-none cursor-pointer"
                  >
                    {hostels.map((h) => (
                      <option key={h.id} value={h.id}>
                        {h.name}
                      </option>
                    ))}
                  </select>
                ) : (
                  <span className="text-xs font-semibold text-charcoal">
                    {hostels.find((h) => h.id === selectedHostelId)?.name ?? 'Permitted Hostel'}
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Role Switcher (Demo Sandbox only) + Auth Session Actions */}
          <div className="flex items-center gap-2 sm:gap-3">
            {!isSupabaseReady && (
              <div className="hidden xl:flex items-center bg-warm-surface p-1 rounded-xl border border-warm-border">
                {(Object.keys(ROLE_CONFIG) as UserRole[]).map((r) => (
                  <button
                    key={r}
                    onClick={() => handleDemoRoleSwitch(r)}
                    className={cn(
                      'px-2.5 py-1 rounded-lg text-xs font-semibold transition-all cursor-pointer',
                      isAuthenticated && role === r
                        ? 'bg-charcoal text-white shadow-sm'
                        : 'text-charcoal-600 hover:text-charcoal'
                    )}
                  >
                    {ROLE_CONFIG[r].label}
                  </button>
                ))}
              </div>
            )}

            {isAuthenticated && (
              <div className="relative">
                <button
                  aria-label="Order Notifications"
                  onClick={() => setNotifOpen((v) => !v)}
                  className="relative p-2 rounded-xl border border-warm-border bg-white text-charcoal hover:bg-warm-surface cursor-pointer"
                >
                  <Bell className="w-4 h-4" />
                  {unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-brand-orange text-white text-[10px] font-extrabold flex items-center justify-center">
                      {unreadCount}
                    </span>
                  )}
                </button>
                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 bg-white rounded-2xl border border-warm-border shadow-elevated p-3 space-y-2 z-50">
                    <div className="flex items-center justify-between px-1">
                      <span className="text-xs font-extrabold text-charcoal">
                        Order Notifications
                      </span>
                      <button
                        onClick={markAllNotificationsRead}
                        className="text-[11px] font-semibold text-brand-orange hover:underline cursor-pointer"
                      >
                        Mark all read
                      </button>
                    </div>
                    <div className="max-h-64 overflow-y-auto space-y-1.5">
                      {notifications.map((n) => (
                        <button
                          key={n.id}
                          onClick={() => {
                            setNotifOpen(false);
                            if (n.orderId) navigate(`/orders/${n.orderId}`);
                          }}
                          className={cn(
                            'w-full text-left p-2.5 rounded-xl border text-xs cursor-pointer transition-colors',
                            n.isRead
                              ? 'bg-warm-surface/50 border-warm-border text-charcoal-600'
                              : 'bg-brand-orange-soft/60 border-brand-orange-border text-charcoal'
                          )}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold">{n.title}</span>
                            <span className="text-[10px] text-charcoal-500">{n.createdAtLabel}</span>
                          </div>
                          <p className="text-[11px] mt-0.5 leading-snug">{n.message}</p>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {isAuthenticated && role === 'student' && (
              <button
                onClick={() => navigate('/checkout')}
                className="relative inline-flex items-center gap-2 px-3 py-2 rounded-xl bg-brand-orange text-white text-xs font-bold hover:bg-brand-orange-hover transition-colors cursor-pointer"
              >
                <ShoppingBag className="w-4 h-4" />
                <span className="hidden sm:inline">Pool Basket</span>
                {cartCount > 0 && (
                  <span className="px-1.5 py-0.5 rounded-full bg-white text-brand-orange text-[10px] font-extrabold leading-none">
                    {cartCount}
                  </span>
                )}
              </button>
            )}

            {isAuthenticated ? (
              <button
                onClick={handleLogout}
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-warm-border bg-white text-xs font-bold text-charcoal hover:bg-warm-surface cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" />
                Sign Out
              </button>
            ) : (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => navigate('/login')}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-warm-border bg-white text-xs font-bold text-charcoal hover:bg-warm-surface cursor-pointer"
                >
                  <LogIn className="w-3.5 h-3.5" />
                  Sign In
                </button>
                <button
                  onClick={() => navigate('/register')}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-brand-orange text-white text-xs font-bold hover:bg-brand-orange-hover cursor-pointer"
                >
                  Register
                </button>
              </div>
            )}

            <button
              aria-label="Toggle Menu"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="lg:hidden p-2 rounded-xl border border-warm-border bg-white text-charcoal cursor-pointer"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Desktop Sub-Nav */}
        {!isLanding && !isAuthPage && isAuthenticated && (
          <nav className="hidden lg:block border-t border-warm-border/60 bg-white/80">
            <div className="max-w-7xl mx-auto px-6 flex items-center gap-1 overflow-x-auto py-1.5">
              {currentRoleCfg.nav.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    cn(
                      'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-colors',
                      isActive
                        ? 'bg-brand-orange-soft text-brand-orange'
                        : 'text-charcoal-600 hover:bg-warm-surface hover:text-charcoal'
                    )
                  }
                >
                  {item.icon}
                  {item.label}
                </NavLink>
              ))}
              {role === 'student' && (
                <NavLink
                  to="/slot-drop"
                  className={({ isActive }) =>
                    cn(
                      'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-colors ml-auto',
                      isActive
                        ? 'bg-brand-orange-soft text-brand-orange'
                        : 'text-charcoal-600 hover:bg-warm-surface hover:text-charcoal'
                    )
                  }
                >
                  <MapPin className="w-3.5 h-3.5" />
                  Slot &amp; Drop Point
                </NavLink>
              )}
            </div>
          </nav>
        )}

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-warm-border bg-white p-4 space-y-4 shadow-elevated">
            {!isSupabaseReady && (
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-charcoal-600 mb-2">
                  Switch Demo Role Session
                </p>
                <div className="grid grid-cols-2 gap-2">
                  {(Object.keys(ROLE_CONFIG) as UserRole[]).map((r) => (
                    <button
                      key={r}
                      onClick={() => handleDemoRoleSwitch(r)}
                      className={cn(
                        'px-3 py-2 rounded-xl text-xs font-bold border text-left cursor-pointer',
                        isAuthenticated && role === r
                          ? 'bg-charcoal text-white border-charcoal'
                          : 'bg-warm-surface text-charcoal border-warm-border'
                      )}
                    >
                      {ROLE_CONFIG[r].label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {isAuthenticated ? (
              <div className="space-y-1">
                <p className="text-[11px] font-bold uppercase tracking-wider text-charcoal-600 mb-1.5">
                  Screens
                </p>
                {currentRoleCfg.nav.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        'flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-semibold',
                        isActive
                          ? 'bg-brand-orange-soft text-brand-orange'
                          : 'text-charcoal-700 hover:bg-warm-surface'
                      )
                    }
                  >
                    {item.icon}
                    {item.label}
                  </NavLink>
                ))}
                <button
                  onClick={handleLogout}
                  className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-semibold text-red-700 hover:bg-red-50 cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                  Sign Out
                </button>
              </div>
            ) : (
              <div className="flex gap-2">
                <button
                  onClick={() => {
                    navigate('/login');
                    setMobileMenuOpen(false);
                  }}
                  className="flex-1 py-2.5 rounded-xl border border-warm-border text-sm font-bold"
                >
                  Sign In
                </button>
                <button
                  onClick={() => {
                    navigate('/register');
                    setMobileMenuOpen(false);
                  }}
                  className="flex-1 py-2.5 rounded-xl bg-brand-orange text-white text-sm font-bold"
                >
                  Register
                </button>
              </div>
            )}
          </div>
        )}
      </header>

      {/* Page Body */}
      <main className="flex-1 pb-20 lg:pb-12">{children}</main>

      {/* Mobile Bottom Nav for Student */}
      {!isLanding && !isAuthPage && isAuthenticated && role === 'student' && (
        <nav className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-white border-t border-warm-border px-2 py-1.5 flex items-center justify-around">
          {[
            { to: '/student', label: 'Mess', icon: <Home className="w-4 h-4" /> },
            { to: '/tonight-batch', label: 'Batches', icon: <Flame className="w-4 h-4" /> },
            { to: '/restaurants', label: 'Order', icon: <Store className="w-4 h-4" /> },
            { to: '/assistant', label: 'AI Help', icon: <Bot className="w-4 h-4" /> },
            { to: '/tracking', label: 'Track', icon: <PackageCheck className="w-4 h-4" /> },
          ].map((tab) => (
            <NavLink
              key={tab.to}
              to={tab.to}
              className={({ isActive }) =>
                cn(
                  'flex flex-col items-center gap-0.5 px-2.5 py-1 rounded-xl text-[11px] font-semibold',
                  isActive ? 'text-brand-orange' : 'text-charcoal-600'
                )
              }
            >
              {tab.icon}
              {tab.label}
            </NavLink>
          ))}
        </nav>
      )}

      {/* Toast Notification */}
      {toastMessage && (
        <div className="fixed bottom-20 lg:bottom-6 right-4 sm:right-6 z-50 max-w-sm bg-charcoal text-white px-4 py-3 rounded-2xl shadow-elevated flex items-center gap-2.5 animate-fade-up border border-charcoal-700">
          <Badge tone="green">Live</Badge>
          <span className="text-xs sm:text-sm font-medium">{toastMessage}</span>
        </div>
      )}
    </div>
  );
};
