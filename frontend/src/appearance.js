import { createContext, useContext, useMemo, useState } from 'react';
import { useColorScheme } from 'react-native';

const AppearanceContext = createContext(null);

const palettes = {
  light: {
    ground: '#FFF5F2', backdrop: '#EFA79F', paper: '#FFF9F8', ink: '#301E2C', quiet: '#6E4D63',
    edge: '#D7AABA', tint: '#F4D3E8', rose: '#942B76', onRose: '#FFFFFF',
    accent: '#7950A3',
    glass: 'rgba(255,249,248,.71)', specular: 'rgba(255,255,255,.94)', rule: '#E8CEDB',
  },
  dark: {
    ground: '#281D30', backdrop: '#533A52', paper: '#3E2E46', ink: '#FFF4F7', quiet: '#ECD0E2',
    edge: '#8D6787', tint: '#654768', rose: '#F4A9D9', onRose: '#36152E',
    accent: '#C8ACFF',
    glass: 'rgba(79,55,85,.89)', specular: 'rgba(255,222,244,.58)', rule: '#725371',
  },
};

export function AppearanceProvider({ children }) {
  const system = useColorScheme();
  const [preference, setPreference] = useState('system');
  const [profile, setProfile] = useState(null);
  const mode = preference === 'system' ? system === 'dark' ? 'dark' : 'light' : preference;
  const value = useMemo(() => ({
    mode, palette: palettes[mode], preference, setPreference, profile, setProfile,
  }), [mode, preference, profile]);
  return <AppearanceContext.Provider value={value}>{children}</AppearanceContext.Provider>;
}

export function useAppearance() {
  return useContext(AppearanceContext);
}
