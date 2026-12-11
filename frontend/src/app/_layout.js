import '../../global.css';
import '../i18n';

import { DMSans_400Regular, DMSans_600SemiBold } from '@expo-google-fonts/dm-sans';
import { Fraunces_500Medium } from '@expo-google-fonts/fraunces';
import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { AppearanceProvider } from '../appearance';
import { SessionProvider } from '../session';

import { preloadAssets, usePlayerReady, useVideos, VideoProvider } from '../components/videos';

// keep the native splash screen up until Boot says everything is ready
SplashScreen.preventAutoHideAsync().catch(() => {});

const MAX_WAIT_MS = 2500; // never hang: show the app after this long, ready or not

// Waits for fonts, posters and both videos, then hides the splash screen.
function Boot({ children }) {
  const { intro, story } = useVideos();
  const [fontsLoaded, fontsError] = useFonts({
    Fraunces_500Medium,
    DMSans_400Regular,
    DMSans_600SemiBold,
    Figtree: require('../../assets/Figtree.ttf'), // used by Mayank's screens
  });
  const [assetsDone, setAssetsDone] = useState(false);
  const [timedOut, setTimedOut] = useState(false);
  const introReady = usePlayerReady(intro);
  const storyReady = usePlayerReady(story);

  useEffect(() => {
    preloadAssets()
      .catch(() => {}) // a failed preload is not fatal: the screens still work
      .finally(() => setAssetsDone(true));
    const timer = setTimeout(() => setTimedOut(true), MAX_WAIT_MS);
    return () => clearTimeout(timer);
  }, []);

  const ready = ((fontsLoaded || fontsError) && assetsDone && introReady && storyReady) || timedOut;
  useEffect(() => {
    if (ready) SplashScreen.hideAsync().catch(() => {});
  }, [ready]);

  return ready ? children : null;
}

export default function Layout() {
  const { t } = useTranslation();
  // Appearance and Session are Mayank's providers; the videos and the splash wait are Debangshu's.
  return (
    <AppearanceProvider>
      <SessionProvider>
        <VideoProvider>
          <Boot>
            <StatusBar style="auto" />
            <Stack screenOptions={{ headerShown: false, title: t('appName') }} />
          </Boot>
        </VideoProvider>
      </SessionProvider>
    </AppearanceProvider>
  );
}
