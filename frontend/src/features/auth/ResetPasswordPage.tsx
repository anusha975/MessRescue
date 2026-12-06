import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowLeft, CheckCircle2, KeyRound } from 'lucide-react';
import { useAuth } from '../../app/AuthContext';
import { Badge, Button, Card } from '../../components/ui/Primitives';

export const ResetPasswordPage: React.FC = () => {
  const navigate = useNavigate();
  const { requestPasswordReset, updatePasswordWithRecovery, isSupabaseReady } = useAuth();

  const [mode, setMode] = useState<'request' | 'update'>('request');
  const [email, setEmail] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMessage(null);
    setSubmitting(true);
    try {
      const msg = await requestPasswordReset(email.trim());
      setStatusMessage(msg);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to send reset link.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (newPassword.length < 8) {
      setErrorMsg('New password must be at least 8 characters.');
      return;
    }
    setSubmitting(true);
    try {
      await updatePasswordWithRecovery(newPassword);
      navigate('/login');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to update password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto px-4 py-10 animate-fade-up">
      <Card className="p-6 sm:p-8 space-y-5">
        <div className="flex items-center justify-between">
          <Badge tone={isSupabaseReady ? 'green' : 'orange'}>
            {isSupabaseReady ? 'Supabase Recovery' : 'Demo Auth Sandbox'}
          </Badge>
          <Link to="/login" className="inline-flex items-center gap-1 text-xs font-bold text-charcoal-600 hover:text-charcoal">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Sign In
          </Link>
        </div>

        <div className="space-y-1">
          <h1 className="text-2xl font-extrabold text-charcoal flex items-center gap-2">
            <KeyRound className="w-5 h-5 text-brand-orange" />
            Password Reset
          </h1>
          <p className="text-xs text-charcoal-600">
            Request a Supabase recovery link or set a new password during a recovery session.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-2 bg-warm-surface p-1 rounded-xl border border-warm-border">
          <button
            type="button"
            onClick={() => setMode('request')}
            className={`py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
              mode === 'request' ? 'bg-charcoal text-white' : 'text-charcoal-600'
            }`}
          >
            Send Reset Email
          </button>
          <button
            type="button"
            onClick={() => setMode('update')}
            className={`py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
              mode === 'update' ? 'bg-charcoal text-white' : 'text-charcoal-600'
            }`}
          >
            Set New Password
          </button>
        </div>

        {errorMsg && (
          <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-semibold flex items-start gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}

        {statusMessage && (
          <div className="p-3 rounded-xl bg-savings-light border border-savings-border text-savings text-xs font-semibold flex items-start gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{statusMessage}</span>
          </div>
        )}

        {mode === 'request' ? (
          <form onSubmit={handleRequest} className="space-y-4">
            <div>
              <label className="block text-xs font-bold uppercase text-charcoal-600 mb-1.5">
                Registered Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@campus.edu"
                className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium"
              />
            </div>
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? 'Sending...' : 'Send Password Reset Link'}
            </Button>
          </form>
        ) : (
          <form onSubmit={handleUpdate} className="space-y-4">
            <div>
              <label className="block text-xs font-bold uppercase text-charcoal-600 mb-1.5">
                New Password
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Min 8 characters"
                className="w-full px-4 py-2.5 rounded-xl bg-warm-surface border border-warm-border text-sm font-medium"
              />
            </div>
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? 'Updating...' : 'Update Password'}
            </Button>
          </form>
        )}
      </Card>
    </div>
  );
};
