import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, TOKEN_KEY } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(localStorage.getItem(TOKEN_KEY)));

  const signOut = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
    setLoading(false);
  }, []);

  useEffect(() => {
    const expire = () => signOut();
    window.addEventListener("twiggy:session-expired", expire);
    return () => window.removeEventListener("twiggy:session-expired", expire);
  }, [signOut]);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    let active = true;
    api.get("/users/me")
      .then(({ data }) => { if (active) setUser(data); })
      .catch(() => { if (active) signOut(); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [token, signOut]);

  const acceptAuth = useCallback((data) => {
    localStorage.setItem(TOKEN_KEY, data.token);
    setToken(data.token);
    setUser(data.user);
    setLoading(false);
  }, []);

  const value = useMemo(() => ({
    token,
    user,
    loading,
    signOut,
    acceptAuth,
    refreshUser: async () => {
      const { data } = await api.get("/users/me");
      setUser(data);
      return data;
    },
  }), [token, user, loading, signOut, acceptAuth]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}

