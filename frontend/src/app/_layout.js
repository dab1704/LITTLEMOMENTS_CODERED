import { ArtworkImage, CORE_ARTWORK, preloadArtwork } from '../components/ArtworkImage';
import '../i18n';

import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useState, useRef } from 'react';
import { View, Text, Pressable } from 'react-native';
import { useTranslation } from 'react-i18next';

import { AppearanceProvider, useAppearance } from '../appearance';
import { SessionProvider } from '../session';
import { applyDefaultFont, fontFiles } from '../theme';

applyDefaultFont(); // DM Sans for every Text that does not choose its own font

import { preloadAssets, usePlayerReady, useVideos, VideoProvider } from '../components/videos';

// keep the native splash screen up until Boot says everything is ready
SplashScreen.preventAutoHideAsync().catch(() => {});

const MAX_WAIT_MS = 2500; // Video/font grace period; artwork must still finish.

// Artwork decodes under the splash. Videos have a bounded grace period.
function Boot({ children }) {
  const { intro, story } = useVideos();
  const { profileReady } = useAppearance();
  const [artReady, setArtReady] = useState(false);
  const [paintReady, setPaintReady] = useState(false);
  const painted = useRef(new Set());
  const [artError, setArtError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [fontsLoaded, fontsError] = useFonts(fontFiles);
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

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => { if (active) setArtError(true); }, 15000);
    preloadArtwork().then(() => {
      if (active) { clearTimeout(timer); setArtReady(true); setArtError(false); }
    }).catch(() => { if (active) { clearTimeout(timer); setArtError(true); } });
    return () => { active = false; clearTimeout(timer); };
  }, [attempt]);
  useEffect(() => {
    if (!artReady || paintReady) return;
    const timer = setTimeout(() => setArtError(true), 10000);
    return () => clearTimeout(timer);
  }, [artReady, paintReady]);
  const ready = artReady && paintReady && profileReady && (fontsLoaded || fontsError) && ((assetsDone && introReady && storyReady) || timedOut);
  useEffect(() => {
    if (ready || artError) SplashScreen.hideAsync().catch(() => {});
  }, [ready, artError]);

  return <View style={{ flex: 1 }}>
    {artReady ? <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, overflow: 'hidden' }}>
      {CORE_ARTWORK.slice(0, 4).map(([source], index) => <ArtworkImage key={index} source={source} resizeMode="contain" style={{ position: 'absolute', top: 0, left: 0, width: index === 1 ? 390 : 205, height: index === 1 ? 844 : 226 }} onDisplay={() => {
        painted.current.add(index);
        if (painted.current.size === 4) setPaintReady(true);
      }} onError={() => setArtError(true)} />)}
    </View> : null}
    <View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: '#FCF4F2' }} />
    {ready ? children : artError ? <View style={{ flex: 1, backgroundColor: '#FCF4F2', justifyContent: 'center', padding: 30, gap: 18 }}>
      <Text accessibilityRole="alert" style={{ color: '#543047', fontSize: 18 }}>The artwork couldn't load. Check your connection to the laptop and try again.</Text>
      <Pressable accessibilityRole="button" onPress={() => { painted.current.clear(); setPaintReady(false); setArtReady(false); setArtError(false); setAttempt(value => value + 1); }} style={{ padding: 18, borderRadius: 24, backgroundColor: '#68254F' }}><Text style={{ color: '#fff', textAlign: 'center' }}>Try again</Text></Pressable>
    </View> : null}
  </View>;
}

export default function Layout() {
  const { t } = useTranslation();
  // Appearance and Session are Mayank's providers; the videos and the splash wait are Debangshu's.
  return (
    <AppearanceProvider>
      <SessionProvider>
        <VideoProvider>
          <Boot>
            <StatusBar style="dark" />
            <Stack screenOptions={{ headerShown: false, title: t('appName') }} />
          </Boot>
        </VideoProvider>
      </SessionProvider>
    </AppearanceProvider>
  );
}
