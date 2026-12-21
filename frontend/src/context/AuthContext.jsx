import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import {
  clearStoredToken,
  getStoredToken,
  setStoredToken,
} from "../services/api";
import { getMeApi, loginApi } from "../services/authService";
import { AUTH_EXPIRED_EVENT } from "../utils/constants";

export const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setAuthToken] = useState(() => getStoredToken());
  const [isInitializing, setIsInitializing] = useState(Boolean(getStoredToken()));

  const logout = useCallback(() => {
    clearStoredToken();
    setAuthToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    let mounted = true;

    async function validateSession() {
      const existingToken = getStoredToken();
      if (!existingToken) {
        if (mounted) {
          setIsInitializing(false);
        }
        return;
      }

      try {
        const data = await getMeApi();
        if (mounted) {
          setAuthToken(existingToken);
          setUser(data.user);
        }
      } catch {
        if (mounted) {
          clearStoredToken();
          setAuthToken(null);
          setUser(null);
        }
      } finally {
        if (mounted) {
          setIsInitializing(false);
        }
      }
    }

    validateSession();

    const handleExpired = () => {
      if (mounted) {
        setAuthToken(null);
        setUser(null);
      }
    };

    window.addEventListener(AUTH_EXPIRED_EVENT, handleExpired);
    return () => {
      mounted = false;
      window.removeEventListener(AUTH_EXPIRED_EVENT, handleExpired);
    };
  }, []);

  const login = useCallback(async ({ email, password, remember = false }) => {
    const data = await loginApi({ email, password });
    setStoredToken(data.access_token, remember);
    setAuthToken(data.access_token);
    setUser(data.user);
    return data;
  }, []);

  const refreshUser = useCallback(async () => {
    const data = await getMeApi();
    setUser(data.user);
    return data.user;
  }, []);

  const value = useMemo(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(token && user),
      isInitializing,
      login,
      logout,
      refreshUser,
    }),
    [user, token, isInitializing, login, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
