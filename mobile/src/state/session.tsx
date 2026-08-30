/**
 * Session: the device identity, the auth token, and the coin balance.
 *
 * The device id is generated once and kept in SecureStore, so a user's coins
 * and unlocks survive app restarts. It is a random UUID, not a hardware
 * identifier — Play restricts those, and we do not need one.
 */

import * as Crypto from 'expo-crypto';
import * as SecureStore from 'expo-secure-store';
import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';

import { api, setToken, setUnauthorizedHandler } from '@/api/client';
import type { Me } from '@/api/types';

const DEVICE_KEY = 'eridian.device_id';
const TOKEN_KEY = 'eridian.token';

type SessionValue = {
  ready: boolean;
  user: Me | null;
  error: string | null;
  signIn: () => Promise<void>;
  refresh: () => Promise<void>;
  confirmAge: () => Promise<void>;
  deleteAccount: () => Promise<void>;
  /** Apply a balance the server just returned, without another round trip. */
  setCoins: (coins: number) => void;
};

const SessionContext = createContext<SessionValue | null>(null);

async function getDeviceId(): Promise<string> {
  const existing = await SecureStore.getItemAsync(DEVICE_KEY);
  if (existing) return existing;
  const generated = Crypto.randomUUID();
  await SecureStore.setItemAsync(DEVICE_KEY, generated);
  return generated;
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [user, setUser] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);
  const signingIn = useRef<Promise<void> | null>(null);

  const signIn = useCallback(async () => {
    // Several screens can hit a 401 at once; collapse them into one exchange.
    if (signingIn.current) return signingIn.current;

    const run = (async () => {
      try {
        const deviceId = await getDeviceId();
        const result = await api.authDevice(deviceId);
        setToken(result.token);
        await SecureStore.setItemAsync(TOKEN_KEY, result.token);
        setUser(result.user);
        setError(null);
      } catch (e) {
        setError((e as Error).message);
      } finally {
        signingIn.current = null;
      }
    })();

    signingIn.current = run;
    return run;
  }, []);

  const refresh = useCallback(async () => {
    try {
      setUser(await api.me());
      setError(null);
    } catch {
      // A 401 triggers the unauthorized handler, which re-authenticates.
    }
  }, []);

  const confirmAge = useCallback(async () => {
    setUser(await api.confirmAge());
  }, []);

  const deleteAccount = useCallback(async () => {
    await api.deleteAccount();
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    await SecureStore.deleteItemAsync(DEVICE_KEY);
    setToken(null);
    setUser(null);
    await signIn();
  }, [signIn]);

  const setCoins = useCallback((coins: number) => {
    setUser((prev) => (prev ? { ...prev, coins } : prev));
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setToken(null);
      void signIn();
    });
    return () => setUnauthorizedHandler(null);
  }, [signIn]);

  useEffect(() => {
    (async () => {
      const stored = await SecureStore.getItemAsync(TOKEN_KEY);
      if (stored) {
        setToken(stored);
        try {
          setUser(await api.me());
          setReady(true);
          return;
        } catch {
          // Stored token is stale — fall through to a fresh exchange.
        }
      }
      await signIn();
      setReady(true);
    })();
  }, [signIn]);

  const value = useMemo(
    () => ({ ready, user, error, signIn, refresh, confirmAge, deleteAccount, setCoins }),
    [ready, user, error, signIn, refresh, confirmAge, deleteAccount, setCoins],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) throw new Error('useSession must be used inside SessionProvider');
  return context;
}
