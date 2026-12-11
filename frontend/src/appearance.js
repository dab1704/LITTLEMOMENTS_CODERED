// One light look for the whole app (see theme.js). The old dark palette is gone.
import { createContext, useContext, useMemo, useState } from 'react';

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
  const [profile, setProfile] = useState(null);
  const value = useMemo(() => ({
    mode: 'light', palette, preference: 'light', setPreference: () => {}, profile, setProfile,
  }), [profile]);
  return <AppearanceContext.Provider value={value}>{children}</AppearanceContext.Provider>;
}

export function useAppearance() {
  return useContext(AppearanceContext);
}
