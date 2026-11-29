import { createContext, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import * as authApi from "../../services/authApi";
import { ApiError, onUnauthorized } from "../../services/http";
import type { AuthStatus, LoginRequest, Me } from "../../types/auth";

export type LoginResult = { ok: true } | { ok: false; message: string };

export interface AuthContextValue {
  status: AuthStatus;
  user: Me | null;
  login: (credentials: LoginRequest) => Promise<LoginResult>;
  logout: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 401) return "Nesprávne používateľské meno alebo heslo.";
    if (error.status === 429) {
      if (error.retryAfterSeconds === undefined) {
        return "Príliš veľa pokusov. Skúste to znova neskôr.";
      }
      const minutes = Math.max(1, Math.ceil(error.retryAfterSeconds / 60));
      return `Príliš veľa pokusov. Skúste to znova o ${minutes} min.`;
    }
    if (error.status === 0) return "Server nie je dostupný. Skúste to neskôr.";
  }
  return "Prihlásenie zlyhalo. Skúste to neskôr.";
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<Me | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    const controller = new AbortController();
    const unsubscribe = onUnauthorized(() => {
      if (!mounted.current) return;
      setUser(null);
      setStatus("anonymous");
    });
    authApi
      .getMe(controller.signal)
      .then((me) => {
        if (!mounted.current) return;
        setUser(me);
        setStatus("authenticated");
      })
      .catch(() => {
        if (controller.signal.aborted || !mounted.current) return;
        setUser(null);
        setStatus("anonymous");
      });
    return () => {
      mounted.current = false;
      controller.abort();
      unsubscribe();
    };
  }, []);

  const login = useCallback(async (credentials: LoginRequest): Promise<LoginResult> => {
    try {
      const me = await authApi.login(credentials);
      setUser(me);
      setStatus("authenticated");
      return { ok: true };
    } catch (error) {
      return { ok: false, message: loginErrorMessage(error) };
    }
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      await authApi.logout();
    } catch {
      // Lokálne sa odhlásime aj pri chybe siete; server session po expirácii zanikne.
    }
    setUser(null);
    setStatus("anonymous");
  }, []);

  const value = useMemo(() => ({ status, user, login, logout }), [status, user, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
