import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
// One light look for the whole app (see theme.js). The old dark palette is gone.
import { createContext, useContext, useMemo, useState, useEffect, useCallback, useRef } from 'react';

import { theme } from './theme';

const AppearanceContext = createContext(null);

// Same names the screens already use, now filled from theme.js.
const palette = {
  ground: theme.ground, backdrop: theme.ground2, paper: theme.card, ink: theme.ink, quiet: theme.muted,
  edge: theme.border, tint: theme.softTeal, rose: theme.primary, onRose: theme.onPrimary,
  accent: theme.accent,
  glass: 'rgba(255,255,255,.88)', specular: theme.border, rule: theme.border,
};

export function AppearanceProvider({ children }) {
  const [profile, updateProfile] = useState(null);
  const [profileReady, setProfileReady] = useState(false);
  const edited = useRef(false);
  useEffect(() => {
    let active = true;
    const restore = Promise.resolve().then(() => Platform.OS === 'web' ? globalThis.localStorage?.getItem('littlemoments-profile') : SecureStore.getItemAsync('littlemoments-profile'));
    restore.then(raw => {
      if (active && !edited.current && raw) updateProfile(JSON.parse(raw));
    }).catch(() => {}).finally(() => { if (active) setProfileReady(true); });
    return () => { active = false; };
  }, []);
  const setProfile = useCallback(async next => {
    const raw = JSON.stringify(next);
    if (Platform.OS === 'web') globalThis.localStorage?.setItem('littlemoments-profile', raw);
    else await SecureStore.setItemAsync('littlemoments-profile', raw);
    edited.current = true;
    updateProfile(next);
  }, []);
  const value = useMemo(() => ({
    mode: 'light', palette, preference: 'light', setPreference: () => {}, profile, setProfile, profileReady,
  }), [profile, profileReady, setProfile]);
  return <AppearanceContext.Provider value={value}>{children}</AppearanceContext.Provider>;
}

export function useAppearance() {
  return useContext(AppearanceContext);
}
