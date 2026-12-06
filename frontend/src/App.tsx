import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppProvider } from './app/AppContext';
import { AuthProvider } from './app/AuthContext';
import { AppShell } from './components/AppShell';
import { ProtectedRoute } from './components/ProtectedRoute';
import { LandingPage } from './features/auth/LandingPage';
import { LoginPage } from './features/auth/LoginPage';
import { RegisterPage } from './features/auth/RegisterPage';
import { ResetPasswordPage } from './features/auth/ResetPasswordPage';

const AiFoodAssistantPage = lazy(() =>
  import('./features/assistant/AiFoodAssistantPage').then((m) => ({ default: m.AiFoodAssistantPage }))
);
const HostelRepDashboardPage = lazy(() =>
  import('./features/hostel-rep/HostelRepDashboardPage').then((m) => ({ default: m.HostelRepDashboardPage }))
);
const MenuVerificationPage = lazy(() =>
  import('./features/menu-ai/MenuVerificationPage').then((m) => ({ default: m.MenuVerificationPage }))
);
const SkipRiskCardsPage = lazy(() =>
  import('./features/menu-ai/SkipRiskCardsPage').then((m) => ({ default: m.SkipRiskCardsPage }))
);
const WeeklyMenuCalendarPage = lazy(() =>
  import('./features/menu-ai/WeeklyMenuCalendarPage').then((m) => ({ default: m.WeeklyMenuCalendarPage }))
);
const SwiggyOpsDashboardPage = lazy(() =>
  import('./features/ops-admin/SwiggyOpsDashboardPage').then((m) => ({ default: m.SwiggyOpsDashboardPage }))
);
const RestaurantPartnerDashboardPage = lazy(() =>
  import('./features/restaurant/RestaurantPartnerDashboardPage').then((m) => ({
    default: m.RestaurantPartnerDashboardPage,
  }))
);
const CheckoutPage = lazy(() =>
  import('./features/student/CheckoutPage').then((m) => ({ default: m.CheckoutPage }))
);
const LivePoolMeterPage = lazy(() =>
  import('./features/student/LivePoolMeterPage').then((m) => ({ default: m.LivePoolMeterPage }))
);
const OrderDetailsPage = lazy(() =>
  import('./features/student/OrderDetailsPage').then((m) => ({ default: m.OrderDetailsPage }))
);
const OrderTrackingPage = lazy(() =>
  import('./features/student/OrderTrackingPage').then((m) => ({ default: m.OrderTrackingPage }))
);
const RescuePassPage = lazy(() =>
  import('./features/student/RescuePassPage').then((m) => ({ default: m.RescuePassPage }))
);
const RestaurantSelectionPage = lazy(() =>
  import('./features/student/RestaurantSelectionPage').then((m) => ({ default: m.RestaurantSelectionPage }))
);
const SlotDropPointPage = lazy(() =>
  import('./features/student/SlotDropPointPage').then((m) => ({ default: m.SlotDropPointPage }))
);
const StudentDashboardPage = lazy(() =>
  import('./features/student/StudentDashboardPage').then((m) => ({ default: m.StudentDashboardPage }))
);
const StudentProfilePage = lazy(() =>
  import('./features/student/StudentProfilePage').then((m) => ({ default: m.StudentProfilePage }))
);
const TonightBackupBatchPage = lazy(() =>
  import('./features/student/TonightBackupBatchPage').then((m) => ({ default: m.TonightBackupBatchPage }))
);

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AppProvider>
        <AuthProvider>
          <AppShell>
            <Suspense
              fallback={
                <div className="max-w-7xl mx-auto px-6 py-16 text-sm font-semibold text-charcoal-500">
                  Loading workspace…
                </div>
              }
            >
              <Routes>
              {/* Public Routes */}
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />

              {/* Student-Scoped Routes */}
              <Route
                path="/student"
                element={
                  <ProtectedRoute allowedRoles={['student', 'ops_admin']}>
                    <StudentDashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/slot-drop"
                element={
                  <ProtectedRoute allowedRoles={['student', 'ops_admin']}>
                    <SlotDropPointPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/checkout"
                element={
                  <ProtectedRoute allowedRoles={['student']}>
                    <CheckoutPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/tracking"
                element={
                  <ProtectedRoute allowedRoles={['student', 'ops_admin']}>
                    <OrderTrackingPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/orders/:orderId"
                element={
                  <ProtectedRoute allowedRoles={['student', 'hostel_rep', 'restaurant_partner', 'ops_admin']}>
                    <OrderDetailsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/pass"
                element={
                  <ProtectedRoute allowedRoles={['student']}>
                    <RescuePassPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/profile"
                element={
                  <ProtectedRoute allowedRoles={['student', 'hostel_rep', 'restaurant_partner', 'ops_admin']}>
                    <StudentProfilePage />
                  </ProtectedRoute>
                }
              />

              {/* Shared Student + Hostel Rep / Partner Views */}
              <Route
                path="/weekly-menu"
                element={
                  <ProtectedRoute allowedRoles={['student', 'hostel_rep', 'ops_admin']}>
                    <WeeklyMenuCalendarPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/skip-risk"
                element={
                  <ProtectedRoute allowedRoles={['student', 'hostel_rep', 'ops_admin']}>
                    <SkipRiskCardsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/tonight-batch"
                element={
                  <ProtectedRoute allowedRoles={['student', 'hostel_rep', 'ops_admin']}>
                    <TonightBackupBatchPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/assistant"
                element={
                  <ProtectedRoute allowedRoles={['student', 'hostel_rep', 'ops_admin']}>
                    <AiFoodAssistantPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/pool-meter"
                element={
                  <ProtectedRoute allowedRoles={['student', 'restaurant_partner', 'ops_admin']}>
                    <LivePoolMeterPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/restaurants"
                element={
                  <ProtectedRoute allowedRoles={['student', 'restaurant_partner', 'ops_admin']}>
                    <RestaurantSelectionPage />
                  </ProtectedRoute>
                }
              />

              {/* Hostel Rep Workspace */}
              <Route
                path="/hostel-rep"
                element={
                  <ProtectedRoute allowedRoles={['hostel_rep', 'ops_admin']}>
                    <HostelRepDashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/menu-verification"
                element={
                  <ProtectedRoute allowedRoles={['hostel_rep', 'ops_admin']}>
                    <MenuVerificationPage />
                  </ProtectedRoute>
                }
              />

              {/* Restaurant Partner Workspace */}
              <Route
                path="/restaurant-dashboard"
                element={
                  <ProtectedRoute allowedRoles={['restaurant_partner', 'ops_admin']}>
                    <RestaurantPartnerDashboardPage />
                  </ProtectedRoute>
                }
              />

              {/* Swiggy Operations Admin Workspace */}
              <Route
                path="/ops-dashboard"
                element={
                  <ProtectedRoute allowedRoles={['ops_admin']}>
                    <SwiggyOpsDashboardPage />
                  </ProtectedRoute>
                }
              />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            </Suspense>
          </AppShell>
        </AuthProvider>
      </AppProvider>
    </BrowserRouter>
  );
};

export default App;
