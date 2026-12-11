import '../../global.css';
import '../i18n';

import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { AppearanceProvider } from '../appearance';
import { SessionProvider } from '../session';

export default function Layout() {
  useFonts({ Figtree: require('../../assets/Figtree.ttf') });
  return <AppearanceProvider><SessionProvider>
    <StatusBar style="auto" />
    <Stack screenOptions={{ headerShown: false }} />
  </SessionProvider></AppearanceProvider>;
}
