// Start (welcome) screen: looping video, dark green overlay, two buttons.
// The old health-check home screen now lives in home.js (unchanged).
import { DMSans_400Regular, DMSans_600SemiBold } from '@expo-google-fonts/dm-sans';
import { Fraunces_500Medium } from '@expo-google-fonts/fraunces';
import { useFonts } from 'expo-font';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import { Stack, useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef } from 'react';
import { AccessibilityInfo, Animated, Image, Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BackgroundVideo } from '../components/videos';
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
          onPress={() => router.push('/staff/login')}
          style={styles.secondary}
          textStyle={styles.secondaryText}
        />
        <Text style={styles.legal}>
          By continuing you agree to the Terms and Privacy Policy. LittleMoments is screening support, not a diagnosis.
        </Text>
      </Animated.View>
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
  legal: {
    color: 'rgba(255,255,255,0.6)',
    fontSize: 12,
    lineHeight: 17,
    textAlign: 'center',
    marginTop: 12,
    fontFamily: 'DMSans_400Regular',
  },
});
