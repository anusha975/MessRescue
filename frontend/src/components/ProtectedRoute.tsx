import React from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Lock } from 'lucide-react';
import { ROLE_DASHBOARD_PATHS, useAuth } from '../app/AuthContext';
import type { UserRole } from '../types';
import { Badge, Button, Card } from './ui/Primitives';
import { LoadingSkeleton } from './ui/StateViews';

export const ProtectedRoute: React.FC<{
  allowedRoles: UserRole[];
  children: React.ReactNode;
}> = ({ allowedRoles, children }) => {
  const { isAuthenticated, isLoading, user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  if (isLoading) {
    return (
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
        <LoadingSkeleton cards={3} />
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to={`/login?redirect=${encodeURIComponent(location.pathname)}`} replace />;
  }

  if (!allowedRoles.includes(user.role)) {
    const homePath = ROLE_DASHBOARD_PATHS[user.role];
    return (
      <div className="max-w-lg mx-auto px-4 py-14 animate-fade-up">
        <Card className="p-7 text-center space-y-4 border-red-200">
          <div className="w-12 h-12 rounded-2xl bg-red-50 text-red-700 flex items-center justify-center mx-auto">
            <Lock className="w-6 h-6" />
          </div>
          <Badge tone="red">403 · Role Access Restricted</Badge>
          <h2 className="text-xl font-extrabold text-charcoal">
            This screen is not permitted for your account role
          </h2>
          <p className="text-sm text-charcoal-600 leading-relaxed">
            You are signed in as <span className="font-bold text-charcoal">{user.email}</span> (
            <span className="font-semibold">{user.role.replace('_', ' ')}</span>). Only{' '}
            <span className="font-semibold">
              {allowedRoles.map((r) => r.replace('_', ' ')).join(' / ')}
            </span>{' '}
            accounts can access this workspace.
          </p>
          <div className="flex flex-col sm:flex-row gap-2.5 pt-2">
            <Button className="flex-1" onClick={() => navigate(homePath)}>
              Go to My Dashboard
              <ArrowRight className="w-4 h-4" />
            </Button>
            <Button variant="outline" className="flex-1" onClick={() => navigate('/login')}>
              Switch Account
            </Button>
          </div>
        </Card>
      </div>
    );
  }

  return <>{children}</>;
};
