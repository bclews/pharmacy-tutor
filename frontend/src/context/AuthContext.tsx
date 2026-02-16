import { createContext, useContext, useState, useCallback, useEffect, type ReactNode } from "react";
import { registerClearToken } from "../api";

interface AuthContextType {
  token: string | null;
  setToken: (token: string | null) => void;
  clearToken: () => void;
}

const AuthContext = createContext<AuthContextType | null>(null);

const TOKEN_KEY = "auth_token";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => {
    return sessionStorage.getItem(TOKEN_KEY);
  });

  const setToken = useCallback((t: string | null) => {
    setTokenState(t);
    if (t) {
      sessionStorage.setItem(TOKEN_KEY, t);
    } else {
      sessionStorage.removeItem(TOKEN_KEY);
    }
  }, []);

  const clearToken = useCallback(() => setToken(null), [setToken]);

  useEffect(() => {
    registerClearToken(clearToken);
  }, [clearToken]);

  return (
    <AuthContext.Provider value={{ token, setToken, clearToken }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
