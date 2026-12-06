import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  ChefHat,
  KeyRound,
  LayoutDashboard,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card } from '../../components/ui/Primitives';
import type { UserRole } from '../../types';

const PORTAL_TABS: {
  role: UserRole;
  label: string;
  demoEmail: string;
  hint: string;
  icon: React.ReactNode;
}[] = [
  {
    role: 'student',
    label: 'Student',
    demoEmail: 'student@messrescue.demo',
    hint: 'Access your hostel mess menu, pooled dinner batches, and personal orders.',
    icon: <Sparkles className="w-4 h-4" />,
  },
  {
    role: 'hostel_rep',
    label: 'Hostel Rep',
    demoEmail: 'rep@messrescue.demo',
    hint: 'Manage menus, campus events, and backup batches for your assigned hostel.',
    icon: <LayoutDashboard className="w-4 h-4" />,
  },
  {
    role: 'restaurant_partner',
    label: 'Restaurant',
    demoEmail: 'partner@messrescue.demo',
    hint: 'Manage your partner kitchen catalog and incoming pooled hostel orders.',
    icon: <ChefHat className="w-4 h-4" />,
  },
  {
    role: 'ops_admin',
    label: 'Ops Admin',
    demoEmail: 'admin@messrescue.demo',
    hint: 'Authorized cross-campus Swiggy operations, consolidation, and RBAC control.',
    icon: <Activity className="w-4 h-4" />,
  },
];

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const redirectParam = searchParams.get('redirect');
  const { login, loginAsDemoRole, isSupabaseReady } = useAuth();

  const [selectedRole, setSelectedRole] = useState<UserRole>('student');
  const [email, setEmail] = useState('student@messrescue.demo');
  const [password, setPassword] = useState('Password123!');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const activeTab = PORTAL_TABS.find((t) => t.role === selectedRole) ?? PORTAL_TABS[0];

  const handleTabSelect = (role: UserRole) => {
    setSelectedRole(role);
    const tab = PORTAL_TABS.find((t) => t.role === role);
    if (tab && !isSupabaseReady) {
      setEmail(tab.demoEmail);
    }
    setErrorMsg(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSubmitting(true);
    try {
      const { redirectPath } = await login({
        email,
        password,
        expectedRole: selectedRole,
      });
      navigate(redirectParam && selectedRole === 'student' ? redirectParam : redirectPath);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Sign-in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoQuickSignIn = (role: UserRole) => {
    const path = loginAsDemoRole(role);
    navigate(path);
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 sm:py-12 animate-fade-up">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <Card className="lg:col-span-7 p-6 sm:p-8 space-y-6">
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <Badge tone={isSupabaseReady ? 'green' : 'orange'}>
                {isSupabaseReady ? 'Supabase Auth Live' : 'Demo Auth Sandbox Mode'}
              </Badge>
              <Link
                to="/register"
                className="text-xs font-bold text-brand-orange hover:underline"
              >
                New Student? Register with Hostel →
              </Link>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-charcoal tracking-tight">
              Sign in to Mess Rescue
            </h1>
            <p className="text-sm text-charcoal-600">{activeTab.hint}</p>
          </div>

          {/* Role Tabs */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {PORTAL_TABS.map((tab) => {
              const active = tab.role === selectedRole;
              return (
                <button
                  key={tab.role}
                  type="button"
                  onClick={() => handleTabSelect(tab.role)}
                  className={`flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-bold border transition-all cursor-pointer ${
                    active
                      ? 'bg-charcoal text-white border-charcoal shadow-sm'
                      : 'bg-warm-surface text-charcoal-700 border-warm-border hover:bg-white'
                  }`}
                >
                  {tab.icon}
                  {tab.label}
                </button>
              );
            })}
          </div>

          {errorMsg && (
            <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-semibold flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-charcoal-600 mb-1.5">
                {activeTab.label} Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@campus.edu"
                className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-bold uppercase tracking-wider text-charcoal-600">
                  Password
                </label>
                <Link
                  to="/reset-password"
                  className="text-xs font-semibold text-brand-orange hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
              />
            </div>

            <Button type="submit" size="lg" className="w-full" disabled={submitting}>
              {submitting ? 'Authenticating...' : `Sign In as ${activeTab.label}`}
              <ArrowRight className="w-4 h-4" />
            </Button>
          </form>
        </Card>

        {/* Role Sandbox & RBAC Info */}
        <div className="lg:col-span-5 space-y-4">
          <Card className="p-6 bg-charcoal text-white border-none space-y-4">
            <div className="flex items-center gap-2 text-brand-orange text-xs font-bold uppercase tracking-wider">
              <ShieldCheck className="w-4 h-4" />
              Test All 4 Role Flows
            </div>
            <h2 className="text-lg font-extrabold">
              Instant Role-Scoped Sandbox Login
            </h2>
            <p className="text-xs text-stone-300 leading-relaxed">
              {isSupabaseReady
                ? 'Supabase Auth is active. You can also test local demo role routing below:'
                : 'VITE_SUPABASE_URL is not configured yet. Use these one-click demo sessions to test role isolation, protected routes, and dashboard redirects:'}
            </p>

            <div className="space-y-2.5">
              {PORTAL_TABS.map((tab) => (
                <button
                  key={tab.role}
                  type="button"
                  onClick={() => handleDemoQuickSignIn(tab.role)}
                  className="w-full p-3 rounded-xl bg-charcoal-800 hover:bg-charcoal-700 border border-stone-700 text-left flex items-center justify-between gap-2 transition-colors cursor-pointer"
                >
                  <div>
                    <p className="text-xs font-bold text-white flex items-center gap-1.5">
                      {tab.icon} {tab.label} Session
                    </p>
                    <p className="text-[11px] text-stone-400">{tab.demoEmail}</p>
                  </div>
                  <ArrowRight className="w-4 h-4 text-brand-orange shrink-0" />
                </button>
              ))}
            </div>
          </Card>

          <Card className="p-5 space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold text-charcoal">
              <KeyRound className="w-4 h-4 text-brand-orange" />
              Row Level Security Boundaries
            </div>
            <ul className="text-xs text-charcoal-600 space-y-1.5 list-disc pl-4">
              <li>Students access only their assigned hostel &amp; personal orders.</li>
              <li>Hostel Reps manage menus &amp; batches only for their hostel.</li>
              <li>Restaurant Partners access only their own orders &amp; catalog.</li>
              <li>Ops Admins hold authorized cross-campus operational access.</li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
};
