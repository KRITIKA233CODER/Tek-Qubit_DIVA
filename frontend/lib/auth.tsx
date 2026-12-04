'use client';
import React, { createContext, useContext, useEffect, useState } from 'react';
import { api, type DemoUser, type LoginResponse } from './api';

type AuthUser = LoginResponse['user'];

type AuthContextType = {
  user: AuthUser | null;
  demoUsers: DemoUser[];
  login: (role: string, technicianId?: string) => Promise<void>;
  logout: () => void;
  loading: boolean;
};

const AuthContext = createContext<AuthContextType>({
  user: null,
  demoUsers: [],
  login: async () => {},
  logout: () => {},
  loading: true,
});

const STORAGE_KEY = 'garageos_user';
const COOKIE_ROLE_KEY = 'garageos_role';

const DEFAULT_DEMO_USER: AuthUser = {
  id: 'usr-mgr-01',
  name: 'Vikram M. (Manager)',
  username: 'manager',
  role: 'manager',
  workshop_id: 'ac1cd88d-83ad-558d-be7f-e1497a8f36ad',
  workshop_name: 'GarageOS AutoCare - Koramangala Hub',
};

function setCookie(name: string, value: string, days = 7) {
  if (typeof document === 'undefined') return;
  const expires = new Date(Date.now() + days * 864e5).toUTCString();
  document.cookie = `${name}=${encodeURIComponent(value)}; expires=${expires}; path=/; SameSite=Lax`;
}

function deleteCookie(name: string) {
  if (typeof document === 'undefined') return;
  document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/; SameSite=Lax`;
}

function getCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const match = document.cookie.match(new RegExp('(^|;\\s*)(' + name + ')=([^;]*)'));
  return match ? decodeURIComponent(match[3]) : null;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [demoUsers, setDemoUsers] = useState<DemoUser[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Restore session from localStorage or cookie with demo fallback
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (stored) {
        const parsed = JSON.parse(stored);
        setUser(parsed);
        setCookie(COOKIE_ROLE_KEY, parsed.role);
      } else {
        const roleCookie = getCookie(COOKIE_ROLE_KEY);
        if (roleCookie === 'technician') {
          // Keep technician session
        } else {
          // Default demo manager session for seamless deep linking in dev/demo
          setUser(DEFAULT_DEMO_USER);
          localStorage.setItem(STORAGE_KEY, JSON.stringify(DEFAULT_DEMO_USER));
          setCookie(COOKIE_ROLE_KEY, DEFAULT_DEMO_USER.role);
        }
      }
    } catch {
      setUser(DEFAULT_DEMO_USER);
    }

    api.listDemoUsers()
      .then(setDemoUsers)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const login = async (role: string, technicianId?: string) => {
    const res = await api.login(role, technicianId);
    setUser(res.user);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(res.user));
    setCookie(COOKIE_ROLE_KEY, res.user.role);
  };

  const logout = () => {
    setUser(null);
    localStorage.removeItem(STORAGE_KEY);
    deleteCookie(COOKIE_ROLE_KEY);
  };

  return (
    <AuthContext.Provider value={{ user, demoUsers, login, logout, loading }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
