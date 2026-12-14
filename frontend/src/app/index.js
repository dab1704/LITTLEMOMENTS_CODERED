// Start (welcome) screen: looping video, dark green overlay, two buttons.
// The old health-check home screen now lives in home.js (unchanged).
import { DMSans_400Regular, DMSans_600SemiBold } from '@expo-google-fonts/dm-sans';
import { Fraunces_500Medium } from '@expo-google-fonts/fraunces';
import { useFonts } from 'expo-font';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import { Stack, useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, Image, Modal, Platform, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BackgroundVideo } from '../components/videos';
import { hasPin } from '../mother-pin';
import { storedMother } from '../session';
import { sizes, theme } from '../theme';

const DARK = theme.ink;
const MID = theme.primary;

// Button that shrinks to 0.97 while pressed and gives a light haptic on tap.
function PressButton({ onPress, label, hint, style, textStyle }) {
  const scale = useRef(new Animated.Value(1)).current;
  const to = (v) => Animated.timing(scale, { toValue: v, duration: 90, useNativeDriver: true }).start();
  return (
    <Animated.View style={{ transform: [{ scale }] }}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityHint={hint}
        onPressIn={() => to(0.97)}
        onPressOut={() => to(1)}
        onPress={() => {
          Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
          onPress();
        }}
        style={style}
      >
        <Text style={textStyle}>{label}</Text>
      </Pressable>
    </Animated.View>
  );
}

export default function Welcome() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { height } = useWindowDimensions();
  const [asking, setAsking] = useState(false); // the "who are you?" card
  const [fontsReady] = useFonts({ Fraunces_500Medium, DMSans_400Regular, DMSans_600SemiBold });
  // Fade-in: title, then tagline, then buttons (300 ms each, 120 ms apart).
  const fades = useRef([0, 1, 2].map(() => new Animated.Value(0))).current;
  useEffect(() => {
    let live = true;
    AccessibilityInfo.isReduceMotionEnabled().then((reduce) => {
      if (!live) return;
      if (reduce) {
        fades.forEach((f) => f.setValue(1)); // Reduce Motion: show everything now
        return;
      }
      Animated.stagger(
        120,
        fades.map((f) => Animated.timing(f, { toValue: 1, duration: 300, useNativeDriver: true })),
      ).start();
    });
    return () => {
      live = false;
    };
  }, [fades]);

  // Sign in: a mother with a saved login goes to her PIN; anyone else is asked who they are.
  const signIn = async () => {
    const saved = await storedMother().catch(() => null);
    if (!saved) return setAsking(true);
    router.push((await hasPin().catch(() => false)) ? '/mother/pin-entry' : '/mother/set-pin');
  };

  // Wait for fonts so text never flashes in the wrong face.
  if (!fontsReady) return <View style={{ flex: 1, backgroundColor: DARK }} />;

  return (
    <View style={styles.root}>
      <Stack.Screen options={{ headerShown: false }} />
      <StatusBar style="light" translucent />

      {/* poster at once, the shared video fades in over it (see components/videos.js) */}
      <LinearGradient colors={[DARK, MID]} style={StyleSheet.absoluteFill} />
      <BackgroundVideo which="intro" />

      {/* Dark overlay so white text is always readable */}
      <LinearGradient
        colors={theme.videoOverlay}
        style={StyleSheet.absoluteFill}
        pointerEvents="none"
      />

      <View style={[styles.top, { top: height * 0.18 }]}>
        <Animated.View style={{ opacity: fades[0] }}>
          {/* hidden demo shortcut: hold the logo for 1.5 seconds */}
          <Pressable
            accessible={false}
            importantForAccessibility="no"
            delayLongPress={1500}
            onLongPress={() => {
              Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
              router.push('/mother/demo');
            }}
            style={styles.logoHold}
          >
            <Image
              source={require('../../assets/logo-mark-light.png')}
              style={styles.logo}
              accessible={false}
              accessibilityElementsHidden
              importantForAccessibility="no"
            />
          </Pressable>
        </Animated.View>
        <Animated.Text accessibilityRole="header" style={[styles.title, { opacity: fades[0] }]}>
          LittleMoments
        </Animated.Text>
        <Animated.Text style={[styles.tagline, { opacity: fades[1] }]}>
          A quiet check-in for new mothers.
        </Animated.Text>
        {/* Web only: tells judges this browser build is a preview of the mobile prototype. */}
        {Platform.OS === 'web' ? (
          <Animated.Text style={[styles.demoNote, { opacity: fades[1] }]}>
            Live demo — this is just the web app, for the judges to get a feel of our app. The main prototype is the mobile app.
          </Animated.Text>
        ) : null}
      </View>

      <Animated.View style={[styles.bottom, { paddingBottom: Math.max(insets.bottom, 0) + 40, opacity: fades[2] }]}>
        <PressButton
          label="Create account"
          hint="Opens the sign-up screen"
          onPress={() => router.push('/mother/join')}
          style={styles.primary}
          textStyle={styles.primaryText}
        />
        <PressButton
          label="Sign in"
          hint="Opens the sign-in screen"
          onPress={signIn}
          style={styles.secondary}
          textStyle={styles.secondaryText}
        />
        <Text style={styles.legal}>
          By continuing you agree to the Terms and Privacy Policy. LittleMoments is screening support, not a diagnosis.
        </Text>
      </Animated.View>

      <Modal transparent visible={asking} animationType="fade" onRequestClose={() => setAsking(false)}>
        <Pressable style={styles.scrim} onPress={() => setAsking(false)} accessibilityLabel="Close" accessibilityRole="button">
          <View style={styles.sheet}>
            <Text accessibilityRole="header" style={styles.sheetTitle}>Who is signing in?</Text>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="I'm a mother"
              style={styles.sheetPrimary}
              onPress={() => { setAsking(false); router.push('/mother/join'); }}
            >
              <Text style={styles.sheetPrimaryText}>I'm a mother</Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="I'm a nurse or doctor"
              style={styles.sheetSecondary}
              onPress={() => { setAsking(false); router.push('/staff/login'); }}
            >
              <Text style={styles.sheetSecondaryText}>I'm a nurse or doctor</Text>
            </Pressable>
          </View>
        </Pressable>
      </Modal>
    </View>
  );
}


const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: DARK },
  top: { position: 'absolute', left: sizes.screenPadding, right: sizes.screenPadding },
  logoHold: { alignSelf: 'center', marginBottom: 12 },
  logo: { width: 84, height: 84 },
  title: { color: '#fff', fontSize: 44, letterSpacing: -0.9, fontFamily: 'Fraunces_500Medium' },
  tagline: { color: 'rgba(255,255,255,0.85)', fontSize: 18, marginTop: 6, fontFamily: 'DMSans_400Regular' },
  demoNote: {
    color: 'rgba(255,255,255,0.6)',
    fontSize: 13,
    lineHeight: 18,
    marginTop: 8,
    maxWidth: 460,
    fontFamily: 'DMSans_400Regular',
  },
  bottom: { position: 'absolute', left: 0, right: 0, bottom: 0, paddingHorizontal: sizes.screenPadding },
  primary: {
    height: sizes.button,
    borderRadius: sizes.pill,
    backgroundColor: theme.onVideoButton,
    alignItems: 'center',
    justifyContent: 'center',
  },
  primaryText: { color: theme.onVideoButtonText, fontSize: 17, fontFamily: 'DMSans_600SemiBold' },
  secondary: { minHeight: 48, alignItems: 'center', justifyContent: 'center', marginTop: 8 },
  secondaryText: { color: '#fff', fontSize: 16, fontFamily: 'DMSans_600SemiBold' },
  scrim: { flex: 1, backgroundColor: 'rgba(46,26,38,.55)', justifyContent: 'flex-end', padding: sizes.screenPadding },
  sheet: { backgroundColor: theme.card, borderRadius: sizes.radius, padding: 20, gap: 12, marginBottom: 24 },
  sheetTitle: { fontFamily: 'Fraunces_500Medium', fontSize: 24, color: theme.ink, marginBottom: 4 },
  sheetPrimary: { height: sizes.button, borderRadius: sizes.pill, backgroundColor: theme.primary, alignItems: 'center', justifyContent: 'center' },
  sheetPrimaryText: { color: theme.onPrimary, fontSize: 17, fontFamily: 'DMSans_600SemiBold' },
  sheetSecondary: { height: sizes.button, borderRadius: sizes.pill, borderWidth: 1, borderColor: theme.border, alignItems: 'center', justifyContent: 'center' },
  sheetSecondaryText: { color: theme.primary, fontSize: 17, fontFamily: 'DMSans_600SemiBold' },
  legal: {
    color: 'rgba(255,255,255,0.6)',
    fontSize: 12,
    lineHeight: 17,
    textAlign: 'center',
    marginTop: 12,
    fontFamily: 'DMSans_400Regular',
  },
});
