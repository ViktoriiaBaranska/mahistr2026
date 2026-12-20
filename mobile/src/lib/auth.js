import { createContext, createElement, useContext, useEffect, useState } from "react";
import { auth, loadToken, setOnUnauthorized, setToken } from "./api";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  const refresh = async () => {
    try {
      setUser(await auth.me());
    } catch {
      setUser(null);
    }
  };

  const logout = async () => {
    await setToken(null);
    setUser(null);
  };

  useEffect(() => {
    setOnUnauthorized(logout);
    loadToken().then((t) => (t ? refresh() : null)).finally(() => setReady(true));
  }, []);

  const login = async (email, password) => {
    const { access_token } = await auth.login({ email, password });
    await setToken(access_token);
    await refresh();
  };

  return createElement(Ctx.Provider, { value: { user, ready, login, logout, refresh, setUser } }, children);
}

export const useAuth = () => useContext(Ctx);
