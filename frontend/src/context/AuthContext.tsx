import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch, refreshSessionToken, setAccessToken } from '../api/client';
import type { TokenResponse, User } from '../types/clinical';

interface RegisterInput {
  full_name: string;
  email: string;
  password: string;
  role: 'DOCTOR' | 'NURSE';
  department: string;
  designation?: string;
}

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    let active = true;
    (async () => {
      const refreshed = await refreshSessionToken();
      if (active) {
        setUser(refreshed?.user ?? null);
        setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const resp = await apiFetch<TokenResponse>(
      '/auth/login',
      {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      },
      false,
    );
    setAccessToken(resp.access_token);
    setUser(resp.user);
  }, []);

  const register = useCallback(async (data: RegisterInput) => {
    const resp = await apiFetch<TokenResponse>(
      '/auth/register',
      {
        method: 'POST',
        body: JSON.stringify(data),
      },
      false,
    );
    setAccessToken(resp.access_token);
    setUser(resp.user);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch('/auth/logout', { method: 'POST' }, false);
    } catch {
      // ignore network errors on logout
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
