import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, Building2, CheckCircle2, UserPlus } from 'lucide-react';
import { useApp } from '../../app/AppContext';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card } from '../../components/ui/Primitives';

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { hostels } = useApp();
  const { registerStudent, isSupabaseReady } = useAuth();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [hostelId, setHostelId] = useState(hostels[0].id);
  const [roomNumber, setRoomNumber] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [verificationSent, setVerificationSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (password.length < 8) {
      setErrorMsg('Password must be at least 8 characters long.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await registerStudent({
        fullName: fullName.trim(),
        email: email.trim(),
        password,
        hostelId,
        roomNumber: roomNumber.trim(),
      });
      if (res.requiresVerification) {
        setVerificationSent(true);
      } else {
        navigate(res.redirectPath);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  if (verificationSent) {
    return (
      <div className="max-w-md mx-auto px-4 py-12 animate-fade-up">
        <Card className="p-7 text-center space-y-4">
          <div className="w-12 h-12 rounded-2xl bg-savings-light text-savings flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-extrabold text-charcoal">Verify Your Campus Email</h2>
          <p className="text-sm text-charcoal-600">
            We sent a confirmation link to <span className="font-bold text-charcoal">{email}</span>.
            Once verified, sign in to access your hostel dashboard.
          </p>
          <Button className="w-full" onClick={() => navigate('/login')}>
            Go to Sign In
          </Button>
        </Card>
      </div>
    );
  }

  return (
    <div className="max-w-xl mx-auto px-4 sm:px-6 py-8 sm:py-12 animate-fade-up">
      <Card className="p-6 sm:p-8 space-y-6">
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <Badge tone={isSupabaseReady ? 'green' : 'orange'}>
              {isSupabaseReady ? 'Supabase Auth Signup' : 'Demo Sandbox Signup'}
            </Badge>
            <Link to="/login" className="text-xs font-bold text-brand-orange hover:underline">
              Already registered? Sign In
            </Link>
          </div>
          <h1 className="text-2xl font-extrabold text-charcoal tracking-tight flex items-center gap-2">
            <UserPlus className="w-6 h-6 text-brand-orange" />
            Student Registration
          </h1>
          <p className="text-sm text-charcoal-600">
            Select your campus hostel to scope your mess menus, skip-risk alerts, and pooled drop points.
          </p>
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
              Full Name
            </label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g., Rohan Deshmukh"
              className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-charcoal-600 mb-1.5">
                Campus Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="rohan@campus.edu"
                className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
              />
            </div>
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-charcoal-600 mb-1.5">
                Room Number
              </label>
              <input
                type="text"
                required
                value={roomNumber}
                onChange={(e) => setRoomNumber(e.target.value)}
                placeholder="e.g., B-214"
                className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
              />
            </div>
          </div>

          {/* Hostel Selection */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-charcoal-600 mb-2">
              Select Your Hostel (Required for RLS Scope)
            </label>
            <div className="space-y-2">
              {hostels.map((h) => {
                const selected = h.id === hostelId;
                return (
                  <button
                    key={h.id}
                    type="button"
                    onClick={() => setHostelId(h.id)}
                    className={`w-full p-3.5 rounded-xl border text-left flex items-center justify-between transition-all cursor-pointer ${
                      selected
                        ? 'bg-brand-orange-soft border-brand-orange ring-1 ring-brand-orange'
                        : 'bg-white border-warm-border hover:bg-warm-surface'
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <Building2 className={`w-4 h-4 ${selected ? 'text-brand-orange' : 'text-charcoal-600'}`} />
                      <div>
                        <p className="text-sm font-bold text-charcoal">{h.name}</p>
                        <p className="text-xs text-charcoal-600">
                          {h.code} · {h.campusName} · {h.studentCapacity} beds
                        </p>
                      </div>
                    </div>
                    {selected && <CheckCircle2 className="w-4 h-4 text-brand-orange shrink-0" />}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-charcoal-600 mb-1.5">
              Password (min 8 characters)
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a strong password"
              className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand-orange/30"
            />
          </div>

          <Button type="submit" size="lg" className="w-full" disabled={submitting}>
            {submitting ? 'Creating Student Account...' : 'Create Student Account'}
            <ArrowRight className="w-4 h-4" />
          </Button>
        </form>
      </Card>
    </div>
  );
};
