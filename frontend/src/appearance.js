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
    ground: '#130D17', backdrop: '#382132', paper: '#2C1C2D', ink: '#FFF1F6', quiet: '#DABDD0',
    edge: '#684A64', tint: '#52304E', rose: '#F4A9D9', onRose: '#36152E',
    accent: '#C8ACFF',
    glass: 'rgba(58,36,56,.74)', specular: 'rgba(255,217,244,.40)', rule: '#543A51',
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
