import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import { getBanner } from '../api';
import { clearPin } from './mother-pin';

const SessionContext = createContext(null);
// ONE place for the mother's login, whichever way she joined (demo login, link code or self sign-up).
// The same two keys are read by the talk screen too.
const ID_KEY = 'motherId';
const TOKEN_KEY = 'motherToken';
export const emergencyContacts = [
  { name: 'Tele MANAS', number: '14416' },
  { name: 'Emergency', number: '112' },
];

export function SessionProvider({ children }) {
  const [mother, setMother] = useState(null);
  const [staff, setStaff] = useState(null);
  const [safety, setSafety] = useState(null);
  const [bannerError, setBannerError] = useState(false);
  const [careSuggested, setCareSuggested] = useState(false); // the server suggested the clinic list
  const requestVersion = useRef(0);
  const notice = useCallback(response => {
    if (response?.suggested_care?.kind === 'clinic_list') setCareSuggested(true);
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

  // Open a mother's session (checks the token with the server). Works for every kind of mother.
  const openMother = useCallback(async (session, persist = true) => {
    const response = await getBanner(session.id, session.token);
    if (persist) await saveMotherLogin(session.id, session.token);
    requestVersion.current += 1;
    setSafety(response.active ? response : null);
    setBannerError(false);
    setMother(session);
  }, []);
  // Called by the demo, link-code and self sign-up screens right after the server gives a token.
  const signInMother = useCallback(async (id, token, language) => {
    await saveMotherLogin(id, token, language);
    requestVersion.current += 1;
    setSafety(null);
    setBannerError(false);
    setMother({ id, token });
  }, []);
  // Pick up the login saved on this phone. true = opened, false = nothing saved or it could not be opened.
  // onError (optional) is told why. The saved login is never removed here.
  const restoreMother = useCallback(async (onError) => {
    const saved = await storedMother();
    if (!saved) return false;
    try {
      await openMother(saved, false);
      return true;
    } catch (error) {
      onError?.(error);
      return false;
    }
  }, [openMother]);
  // Forget this mother on this phone (login and PIN), for "start again".
  const signOutMother = useCallback(async () => {
    requestVersion.current += 1;
    await forgetMotherLogin();
    setMother(null);
    setSafety(null);
    setCareSuggested(false);
  }, []);
  const lockMother = useCallback(() => {
    requestVersion.current += 1;
    setMother(null);
    setSafety(null);
    setBannerError(false);
  }, []);

  const value = useMemo(() => ({
    mother, staff, setStaff, safety, notice, bannerError, refreshBanner, openMother, signInMother, restoreMother, lockMother,
    signOutMother, careSuggested,
  }), [mother, staff, safety, notice, bannerError, refreshBanner, openMother, signInMother, restoreMother, lockMother, signOutMother, careSuggested]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  return useContext(SessionContext);
}

// Save the login in secure storage (not on the web, where there is none).
export async function saveMotherLogin(id, token, language) {
  if (Platform.OS === 'web') return;
  await clearPin(); // a new login needs a new PIN
  await SecureStore.setItemAsync(ID_KEY, id);
  await SecureStore.setItemAsync(TOKEN_KEY, token);
  if (language) await SecureStore.setItemAsync('motherLanguage', language);
}

export async function forgetMotherLogin() {
  if (Platform.OS === 'web') return;
  for (const key of [ID_KEY, TOKEN_KEY, 'motherLanguage']) await SecureStore.deleteItemAsync(key);
  await clearPin();
}

export async function storedMother() {
  if (Platform.OS === 'web') return null;
  const id = await SecureStore.getItemAsync(ID_KEY);
  const token = await SecureStore.getItemAsync(TOKEN_KEY);
  return id && token ? { id, token } : null;
}
