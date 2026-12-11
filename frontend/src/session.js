import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import { getBanner, getThresholds } from '../api';

const SessionContext = createContext(null);
const storageKey = 'little-moments-mother-v1';
export const emergencyContacts = [
  { name: 'Tele MANAS', number: '14416' },
  { name: 'Emergency', number: '112' },
];

export function SessionProvider({ children }) {
  const [mother, setMother] = useState(null);
  const [staff, setStaff] = useState(null);
  const [safety, setSafety] = useState(null);
  const [bannerError, setBannerError] = useState(false);
  const requestVersion = useRef(0);
  const shownReminder = useRef(new Map());
  const claimWeeklyReminder = useCallback(id => {
    const day = new Date().toDateString();
    if (shownReminder.current.get(id) === day) return false;
    shownReminder.current.set(id, day);
    return true;
  }, []);
  const notice = useCallback(response => {
    if (response?.screen === 'emergency') {
      requestVersion.current += 1;
      setSafety({ active: true, message: response.message, helplines: response.helplines });
    }
  }, []);
  const refreshBanner = useCallback(async () => {
    if (!mother) return;
    const version = ++requestVersion.current;
    try {
      const response = await getBanner(mother.id, mother.token);
      if (version === requestVersion.current) {
        setSafety(response.active ? response : null);
        setBannerError(false);
      }
    } catch {
      if (version === requestVersion.current) setBannerError(true);
    }
  }, [mother]);

  useEffect(() => {
    if (!mother) return;
    const timer = setInterval(() => {
      if (AppState.currentState === 'active') void refreshBanner();
    }, 15000);
    const listener = AppState.addEventListener('change', state => {
      if (state === 'active') void refreshBanner();
    });
    return () => {
      clearInterval(timer);
      listener.remove();
      requestVersion.current += 1;
    };
  }, [mother, refreshBanner]);

  const openMother = useCallback(async (session, persist = true) => {
    const settings = await getThresholds();
    if (!settings.demo_mode) throw new Error('Demo mode required');
    const response = await getBanner(session.id, session.token);
    if (persist && Platform.OS !== 'web') await SecureStore.setItemAsync(storageKey, JSON.stringify(session));
    requestVersion.current += 1;
    setSafety(response.active ? response : null);
    setBannerError(false);
    setMother(session);
  }, []);
  const lockMother = useCallback(() => {
    requestVersion.current += 1;
    setMother(null);
    setSafety(null);
    setBannerError(false);
  }, []);

  const value = useMemo(() => ({
    mother, staff, setStaff, safety, notice, bannerError, refreshBanner, openMother, lockMother, claimWeeklyReminder,
  }), [mother, staff, safety, notice, bannerError, refreshBanner, openMother, lockMother, claimWeeklyReminder]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  return useContext(SessionContext);
}

export async function storedMother() {
  if (Platform.OS === 'web') return null;
  const raw = await SecureStore.getItemAsync(storageKey);
  if (!raw) return null;
  try {
    const value = JSON.parse(raw);
    return typeof value.id === 'string' && typeof value.token === 'string' ? value : null;
  } catch {
    return null;
  }
}
