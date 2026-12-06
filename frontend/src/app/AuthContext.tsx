import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiRequest } from '../lib/apiClient';
import { DEMO_HOSTELS, DEMO_RESTAURANTS } from '../lib/demoData';
import { isSupabaseConfigured, supabase } from '../lib/supabase';
import type { UserRole } from '../types';
import { useApp } from './AppContext';

export interface AuthUserProfile {
  id: string;
  email: string;
  fullName: string;
  phone?: string;
  role: UserRole;
  hostelId?: string;
  hostelName?: string;
  roomNumber?: string;
  restaurantId?: string;
  restaurantName?: string;
  dietaryPreferences: string[];
  authMode: 'supabase' | 'demo_sandbox';
}

export const ROLE_DASHBOARD_PATHS: Record<UserRole, string> = {
  student: '/student',
  hostel_rep: '/hostel-rep',
  restaurant_partner: '/restaurant-dashboard',
  ops_admin: '/ops-dashboard',
};

const DEMO_USERS_BY_ROLE: Record<UserRole, AuthUserProfile> = {
  student: {
    id: 'demo-student-1',
    email: 'student@messrescue.demo',
    fullName: 'Aarav Kulkarni',
    phone: '+91 98201 44120',
    role: 'student',
    hostelId: DEMO_HOSTELS[0].id,
    hostelName: DEMO_HOSTELS[0].name,
    roomNumber: 'B-214',
    dietaryPreferences: ['High Protein', 'Spice Medium', 'Dinner Pools'],
    authMode: 'demo_sandbox',
  },
  hostel_rep: {
    id: 'demo-rep-1',
    email: 'rep@messrescue.demo',
    fullName: 'Kabir Sharma (Mess Sec)',
    phone: '+91 98201 77810',
    role: 'hostel_rep',
    hostelId: DEMO_HOSTELS[0].id,
    hostelName: DEMO_HOSTELS[0].name,
    roomNumber: 'A-101',
    dietaryPreferences: [],
    authMode: 'demo_sandbox',
  },
  restaurant_partner: {
    id: 'demo-partner-1',
    email: 'partner@messrescue.demo',
    fullName: 'Deccan Handi Kitchen Ops',
    phone: '+91 98490 22319',
    role: 'restaurant_partner',
    restaurantId: DEMO_RESTAURANTS[0].id,
    restaurantName: DEMO_RESTAURANTS[0].name,
    dietaryPreferences: [],
    authMode: 'demo_sandbox',
  },
  ops_admin: {
    id: 'demo-admin-1',
    email: 'admin@messrescue.demo',
    fullName: 'Priya Menon (Swiggy Ops)',
    phone: '+91 99001 11900',
    role: 'ops_admin',
    dietaryPreferences: [],
    authMode: 'demo_sandbox',
  },
};

const DEMO_STORAGE_KEY = 'mess_rescue_demo_session_v1';

interface RegisterPayload {
  fullName: string;
  email: string;
  password: string;
  hostelId: string;
  roomNumber: string;
}

interface LoginPayload {
  email: string;
  password: string;
  expectedRole?: UserRole;
}

interface ProfilePatch {
  fullName?: string;
  phone?: string;
  roomNumber?: string;
  dietaryPreferences?: string[];
}

interface AuthContextValue {
  user: AuthUserProfile | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isSupabaseReady: boolean;
  registerStudent: (payload: RegisterPayload) => Promise<{ redirectPath: string; requiresVerification?: boolean }>;
  login: (payload: LoginPayload) => Promise<{ redirectPath: string }>;
  loginAsDemoRole: (role: UserRole) => string;
  requestPasswordReset: (email: string) => Promise<string>;
  updatePasswordWithRecovery: (newPassword: string) => Promise<void>;
  updateUserProfile: (patch: ProfilePatch) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { setRole, setSelectedHostelId, showToast } = useApp();
  const [user, setUser] = useState<AuthUserProfile | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const syncAppState = (profile: AuthUserProfile | null) => {
    if (!profile) return;
    setRole(profile.role);
    if (profile.hostelId) {
      setSelectedHostelId(profile.hostelId);
    }
  };

  useEffect(() => {
    let active = true;

    const hydrate = async () => {
      if (isSupabaseConfigured && supabase) {
        const { data } = await supabase.auth.getSession();
        const session = data.session;
        if (session && active) {
          setAccessToken(session.access_token);
          try {
            const backendProfile = await apiRequest<{
              id: string;
              email: string;
              full_name: string;
              phone?: string;
              role: UserRole;
              hostel_id?: string;
              hostel_name?: string;
              room_number?: string;
              restaurant_id?: string;
              restaurant_name?: string;
              dietary_preferences?: string[];
            }>('/auth/me', { token: session.access_token });
            const mapped: AuthUserProfile = {
              id: backendProfile.id,
              email: backendProfile.email,
              fullName: backendProfile.full_name,
              phone: backendProfile.phone,
              role: backendProfile.role,
              hostelId: backendProfile.hostel_id,
              hostelName: backendProfile.hostel_name,
              roomNumber: backendProfile.room_number,
              restaurantId: backendProfile.restaurant_id,
              restaurantName: backendProfile.restaurant_name,
              dietaryPreferences: backendProfile.dietary_preferences ?? [],
              authMode: 'supabase',
            };
            setUser(mapped);
            syncAppState(mapped);
          } catch {
            // Fallback to Supabase user metadata if backend API isn't running yet
            const meta = session.user.user_metadata ?? {};
            const fallbackProfile: AuthUserProfile = {
              id: session.user.id,
              email: session.user.email ?? '',
              fullName: (meta.full_name as string) || session.user.email?.split('@')[0] || 'Student',
              role: 'student',
              hostelId: (meta.hostel_id as string) || DEMO_HOSTELS[0].id,
              roomNumber: (meta.room_number as string) || '',
              dietaryPreferences: [],
              authMode: 'supabase',
            };
            setUser(fallbackProfile);
            syncAppState(fallbackProfile);
          }
        }
        if (active) setIsLoading(false);
        return;
      }

      // Demo Sandbox Session Restore
      try {
        const raw = localStorage.getItem(DEMO_STORAGE_KEY);
        if (raw && active) {
          const parsed = JSON.parse(raw) as AuthUserProfile;
          setUser(parsed);
          syncAppState(parsed);
        } else if (active) {
          // Auto-load Student Demo Sandbox on first visit so prototype remains immediately explorable
          const defaultDemo = DEMO_USERS_BY_ROLE.student;
          setUser(defaultDemo);
          syncAppState(defaultDemo);
          localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(defaultDemo));
        }
      } catch {
        // ignore storage errors
      }
      if (active) setIsLoading(false);
    };

    hydrate();

    if (isSupabaseConfigured && supabase) {
      const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
        if (!session) {
          setUser(null);
          setAccessToken(null);
        } else {
          setAccessToken(session.access_token);
        }
      });
      return () => {
        active = false;
        sub.subscription.unsubscribe();
      };
    }

    return () => {
      active = false;
    };
  }, []);

  const registerStudent = async (payload: RegisterPayload) => {
    const hostel = DEMO_HOSTELS.find((h) => h.id === payload.hostelId) ?? DEMO_HOSTELS[0];

    if (isSupabaseConfigured && supabase) {
      const { data, error } = await supabase.auth.signUp({
        email: payload.email,
        password: payload.password,
        options: {
          data: {
            full_name: payload.fullName,
            hostel_id: payload.hostelId,
            room_number: payload.roomNumber,
          },
        },
      });
      if (error) throw new Error(error.message);

      if (!data.session) {
        return { redirectPath: '/login', requiresVerification: true };
      }

      const profile: AuthUserProfile = {
        id: data.user?.id ?? 'supa-user',
        email: payload.email,
        fullName: payload.fullName,
        role: 'student',
        hostelId: hostel.id,
        hostelName: hostel.name,
        roomNumber: payload.roomNumber,
        dietaryPreferences: [],
        authMode: 'supabase',
      };
      setAccessToken(data.session.access_token);
      setUser(profile);
      syncAppState(profile);
      showToast(`Welcome ${payload.fullName}! Registered for ${hostel.code}`);
      return { redirectPath: ROLE_DASHBOARD_PATHS.student, requiresVerification: false };
    }

    // Demo Sandbox Registration
    const demoStudent: AuthUserProfile = {
      id: `demo-stu-${Date.now()}`,
      email: payload.email,
      fullName: payload.fullName,
      role: 'student',
      hostelId: hostel.id,
      hostelName: hostel.name,
      roomNumber: payload.roomNumber,
      dietaryPreferences: ['Dinner Pools'],
      authMode: 'demo_sandbox',
    };
    setUser(demoStudent);
    syncAppState(demoStudent);
    localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(demoStudent));
    showToast(`Registered ${payload.fullName} at ${hostel.name} (Demo Sandbox)`);
    return { redirectPath: ROLE_DASHBOARD_PATHS.student, requiresVerification: false };
  };

  const login = async (payload: LoginPayload) => {
    if (isSupabaseConfigured && supabase) {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: payload.email,
        password: payload.password,
      });
      if (error || !data.session) {
        throw new Error(error?.message || 'Invalid email or password.');
      }

      setAccessToken(data.session.access_token);
      let resolvedProfile: AuthUserProfile;
      try {
        const me = await apiRequest<{
          id: string;
          email: string;
          full_name: string;
          phone?: string;
          role: UserRole;
          hostel_id?: string;
          hostel_name?: string;
          room_number?: string;
          restaurant_id?: string;
          restaurant_name?: string;
          dietary_preferences?: string[];
        }>('/auth/me', { token: data.session.access_token });
        resolvedProfile = {
          id: me.id,
          email: me.email,
          fullName: me.full_name,
          phone: me.phone,
          role: me.role,
          hostelId: me.hostel_id,
          hostelName: me.hostel_name,
          roomNumber: me.room_number,
          restaurantId: me.restaurant_id,
          restaurantName: me.restaurant_name,
          dietaryPreferences: me.dietary_preferences ?? [],
          authMode: 'supabase',
        };
      } catch {
        resolvedProfile = {
          id: data.user.id,
          email: data.user.email ?? payload.email,
          fullName: (data.user.user_metadata?.full_name as string) || payload.email.split('@')[0],
          role: 'student',
          hostelId: (data.user.user_metadata?.hostel_id as string) || DEMO_HOSTELS[0].id,
          dietaryPreferences: [],
          authMode: 'supabase',
        };
      }

      if (payload.expectedRole && resolvedProfile.role !== payload.expectedRole) {
        await supabase.auth.signOut();
        setAccessToken(null);
        throw new Error(
          `This tab is for ${payload.expectedRole.replace('_', ' ')} accounts. Your account role is ${resolvedProfile.role.replace('_', ' ')}.`
        );
      }

      setUser(resolvedProfile);
      syncAppState(resolvedProfile);
      showToast(`Signed in as ${resolvedProfile.fullName}`);
      return { redirectPath: ROLE_DASHBOARD_PATHS[resolvedProfile.role] };
    }

    // Demo Sandbox Credential Match
    const matchedRole = (Object.keys(DEMO_USERS_BY_ROLE) as UserRole[]).find(
      (r) => DEMO_USERS_BY_ROLE[r].email.toLowerCase() === payload.email.trim().toLowerCase()
    );
    const chosenRole: UserRole = matchedRole ?? payload.expectedRole ?? 'student';
    if (payload.expectedRole && matchedRole && matchedRole !== payload.expectedRole) {
      throw new Error(
        `Account ${payload.email} belongs to role '${matchedRole}', not '${payload.expectedRole}'.`
      );
    }

    const demoProfile: AuthUserProfile = {
      ...DEMO_USERS_BY_ROLE[chosenRole],
      email: payload.email.trim() || DEMO_USERS_BY_ROLE[chosenRole].email,
    };
    setUser(demoProfile);
    syncAppState(demoProfile);
    localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(demoProfile));
    showToast(`Signed in to ${chosenRole.replace('_', ' ')} workspace (Demo Sandbox)`);
    return { redirectPath: ROLE_DASHBOARD_PATHS[demoProfile.role] };
  };

  const loginAsDemoRole = (targetRole: UserRole): string => {
    const profile = DEMO_USERS_BY_ROLE[targetRole];
    setUser(profile);
    syncAppState(profile);
    localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(profile));
    showToast(`Signed in as ${profile.fullName} (Demo Sandbox)`);
    return ROLE_DASHBOARD_PATHS[targetRole];
  };

  const requestPasswordReset = async (email: string): Promise<string> => {
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.auth.resetPasswordForEmail(email, {
        redirectTo: `${window.location.origin}/reset-password`,
      });
      if (error) throw new Error(error.message);
      return 'Password reset link sent via Supabase Auth. Check your inbox.';
    }
    return `Demo Sandbox: Password reset instructions queued for ${email}. Configure VITE_SUPABASE_URL to send live emails.`;
  };

  const updatePasswordWithRecovery = async (newPassword: string) => {
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.auth.updateUser({ password: newPassword });
      if (error) throw new Error(error.message);
      showToast('Password updated successfully.');
      return;
    }
    showToast('Password updated in Demo Sandbox.');
  };

  const updateUserProfile = async (patch: ProfilePatch) => {
    if (!user) return;
    const updated: AuthUserProfile = {
      ...user,
      fullName: patch.fullName ?? user.fullName,
      phone: patch.phone ?? user.phone,
      roomNumber: patch.roomNumber ?? user.roomNumber,
      dietaryPreferences: patch.dietaryPreferences ?? user.dietaryPreferences,
    };

    if (isSupabaseConfigured && accessToken) {
      await apiRequest('/auth/me', {
        method: 'PATCH',
        token: accessToken,
        body: JSON.stringify({
          full_name: updated.fullName,
          phone: updated.phone,
          room_number: updated.roomNumber,
          dietary_preferences: updated.dietaryPreferences,
        }),
      });
    } else {
      localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(updated));
    }

    setUser(updated);
    showToast('Profile settings saved.');
  };

  const logout = async () => {
    if (isSupabaseConfigured && supabase) {
      await supabase.auth.signOut();
    }
    localStorage.removeItem(DEMO_STORAGE_KEY);
    setUser(null);
    setAccessToken(null);
    showToast('Signed out cleanly.');
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isAuthenticated: Boolean(user),
        isLoading,
        isSupabaseReady: isSupabaseConfigured,
        registerStudent,
        login,
        loginAsDemoRole,
        requestPasswordReset,
        updatePasswordWithRecovery,
        updateUserProfile,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
