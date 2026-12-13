// Shared look for the sign-up screens: backdrop, back button, heading, cards, button, input boxes.
// Visual pieces only. The screens keep their own logic.
import { useFonts } from 'expo-font';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import { Stack, useFocusEffect, useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { Children, useCallback, useEffect, useRef, useState } from 'react';
import {
  AccessibilityInfo,
  ActivityIndicator,
  Animated,
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path } from 'react-native-svg';

import { fontFiles, shadow, sizes, theme } from '../theme';

// the sign-up screens' names for the shared colours (all values come from theme.js)
export const COLORS = {
  bg: theme.ground,
  mist: theme.ground2,
  ink: theme.ink,
  primary: theme.primary,
  sage: theme.accent, // the teal accent
  grey: theme.muted,
  border: theme.border,
  filled: theme.softTeal,
};

export function useAuthFonts() {
  return useFonts(fontFiles)[0];
}

// true when the phone has Reduce Motion turned on
export function useReduceMotion() {
  const [reduce, setReduce] = useState(false);
  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setReduce);
    const sub = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduce);
    return () => sub.remove();
  }, []);
  return reduce;
}

// Page change: 250 ms slide, or none when Reduce Motion is on.
export function screenOptions(reduce, animation = 'slide_from_right') {
  return { headerShown: false, animation: reduce ? 'none' : animation, animationDuration: 250 };
}

// Space above the question so it starts about 18 percent down the screen.
export function useTopGap() {
  const { height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  return Math.max(24, height * 0.18 - (insets.top + 4 + 48));
}

export const type = {
  title: { fontFamily: 'Fraunces_500Medium', fontSize: 36, lineHeight: 41, color: COLORS.ink },
  sub: { fontFamily: 'DMSans_400Regular', fontSize: 15, lineHeight: 22, color: COLORS.grey },
  body: { fontFamily: 'DMSans_400Regular', fontSize: 15, lineHeight: 22, color: COLORS.grey },
};

// Soft gradient, a huge faded logo mark cut off at the bottom-right, dark status bar.
export function Backdrop({ light = false }) {
  return (
    <>
      <StatusBar style={light ? 'light' : 'dark'} translucent />
      <LinearGradient colors={[COLORS.bg, COLORS.mist]} style={StyleSheet.absoluteFill} pointerEvents="none" />
      <Image
        source={require('../../assets/logo-mark-dark.png')}
        pointerEvents="none"
        accessible={false}
        importantForAccessibility="no"
        style={{ position: 'absolute', width: 340, height: 340, right: -110, bottom: -110, opacity: 0.05 }}
      />
    </>
  );
}

// Round back button: 44 px circle inside a 48 px tap area.
export function BackButton({ light = false }) {
  const router = useRouter();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel="Go back"
      onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))}
      style={{ width: 48, height: 48, alignItems: 'center', justifyContent: 'center' }}
    >
      <View
        style={{
          width: 44,
          height: 44,
          borderRadius: 22,
          backgroundColor: light ? 'rgba(255,255,255,0.14)' : '#fff',
          borderWidth: 1,
          borderColor: light ? 'rgba(255,255,255,0.35)' : COLORS.border,
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <Svg width={22} height={22} viewBox="0 0 24 24" fill="none" stroke={light ? '#fff' : COLORS.ink} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <Path d="M19 12H5M11 6l-6 6 6 6" />
        </Svg>
      </View>
    </Pressable>
  );
}

// Thin progress bar for the multi-step flows. step 2 of 4 fills half.
export function ProgressBar({ step, total }) {
  const reduce = useReduceMotion();
  const fill = useRef(new Animated.Value((step - 1) / total)).current;
  useEffect(() => {
    Animated.timing(fill, { toValue: step / total, duration: reduce ? 0 : 250, useNativeDriver: false }).start();
  }, [step, total, reduce, fill]);
  return (
    <View
      accessible
      accessibilityLabel={`Step ${step} of ${total}`}
      style={{ flex: 1, height: 4, borderRadius: 2, alignSelf: 'center', marginLeft: 16, backgroundColor: COLORS.border, overflow: 'hidden', marginRight: 28 }}
    >
      <Animated.View
        style={{
          height: 4,
          backgroundColor: COLORS.sage,
          width: fill.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }),
        }}
      />
    </View>
  );
}

// Fades up 12 px over 250 ms. index * 60 ms delay gives the stagger. No animation with Reduce Motion.
export function Reveal({ index = 0, children, style }) {
  const reduce = useReduceMotion();
  const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (reduce) {
      v.setValue(1);
      return;
    }
    Animated.timing(v, { toValue: 1, duration: 250, delay: index * 60, useNativeDriver: true }).start();
  }, [reduce, index, v]);
  return (
    <Animated.View style={[{ opacity: v, transform: [{ translateY: v.interpolate({ inputRange: [0, 1], outputRange: [12, 0] }) }] }, style]}>
      {children}
    </Animated.View>
  );
}

// The question and its reassurance line.
export function Heading({ title, sub }) {
  return (
    <Reveal index={0}>
      <Text accessibilityRole="header" style={type.title}>
        {title}
      </Text>
      {sub ? <Text style={[type.sub, { marginTop: 10, maxWidth: '80%' }]}>{sub}</Text> : null}
    </Reveal>
  );
}

// A list of options: 24 px under the heading, each one fading in after the last.
export function Choices({ children, gap = 12, from = 1 }) {
  return (
    <View style={{ marginTop: 24, gap }}>
      {Children.toArray(children).map((child, i) => (
        <Reveal key={child.key ?? i} index={from + i}>
          {child}
        </Reveal>
      ))}
    </View>
  );
}

// A full screen: backdrop, round back button, optional progress bar, then the content.
export function Page({ children, back = true, progress = null, footer = null, animation = 'slide_from_right' }) {
  const insets = useSafeAreaInsets();
  const reduce = useReduceMotion();
  const ready = useAuthFonts();
  const gap = useTopGap();
  if (!ready) return <View style={{ flex: 1, backgroundColor: COLORS.bg }} />;
  return (
    <View style={{ flex: 1, backgroundColor: COLORS.bg }}>
      <Stack.Screen options={screenOptions(reduce, animation)} />
      <Backdrop />
      <View style={{ paddingTop: insets.top + 4, paddingHorizontal: sizes.screenPadding - 2, flexDirection: 'row', alignItems: 'center', minHeight: 48 + insets.top + 4 }}>
        {back && <BackButton />}
        {progress && <ProgressBar step={progress[0]} total={progress[1]} />}
      </View>
      <ScrollView
        contentContainerStyle={{ paddingHorizontal: sizes.screenPadding, paddingTop: gap, paddingBottom: 24 }}
        keyboardShouldPersistTaps="handled"
      >
        {children}
      </ScrollView>
      {footer && <View style={{ paddingHorizontal: sizes.screenPadding, paddingBottom: Math.max(insets.bottom, 12) + 8 }}>{footer}</View>}
    </View>
  );
}

const SHADOW = shadow;

// A white rounded choice. On tap it fills dark green with a check (200 ms), then moves on after 350 ms.
export function ChoiceCard({ label, onPress }) {
  const reduce = useReduceMotion();
  const fill = useRef(new Animated.Value(0)).current;
  const scale = useRef(new Animated.Value(1)).current;
  const timer = useRef(null);
  const [picked, setPicked] = useState(false);

  // when she comes back to this screen, the card is plain again
  useFocusEffect(
    useCallback(
      () => () => {
        clearTimeout(timer.current);
        setPicked(false);
        fill.setValue(0);
      },
      [fill],
    ),
  );

  const press = (v) => Animated.timing(scale, { toValue: v, duration: 90, useNativeDriver: true }).start();
  const choose = () => {
    if (picked) return;
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    setPicked(true);
    Animated.timing(fill, { toValue: 1, duration: reduce ? 0 : 200, useNativeDriver: false }).start();
    timer.current = setTimeout(onPress, 350);
  };
  const mix = (a, b) => fill.interpolate({ inputRange: [0, 1], outputRange: [a, b] });

  return (
    <Animated.View style={{ transform: [{ scale }] }}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityState={{ selected: picked }}
        onPressIn={() => press(0.98)}
        onPressOut={() => press(1)}
        onPress={choose}
      >
        <Animated.View
          style={[
            SHADOW,
            {
              minHeight: 56,
              borderRadius: sizes.radius,
              padding: 20,
              borderWidth: 1,
              borderColor: mix(COLORS.border, COLORS.primary),
              backgroundColor: mix('#FFFFFF', COLORS.primary),
              flexDirection: 'row',
              alignItems: 'center',
              justifyContent: 'space-between',
            },
          ]}
        >
          <Animated.Text style={{ flex: 1, fontFamily: 'DMSans_400Regular', fontSize: 17, lineHeight: 24, color: mix(COLORS.ink, '#FFFFFF') }}>
            {label}
          </Animated.Text>
          <Animated.View style={{ opacity: fill, marginLeft: 12 }}>
            <Svg width={22} height={22} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
              <Path d="M5 12.5l4.5 4.5L19 7.5" />
            </Svg>
          </Animated.View>
        </Animated.View>
      </Pressable>
    </Animated.View>
  );
}

// The dark pill. state: 'idle' | 'loading' | 'done' shows the label, a spinner or a check.
// "reason" is a small line under it (for example why it is disabled).
export function PrimaryButton({ label, onPress, disabled = false, state = 'idle', reason = null }) {
  const scale = useRef(new Animated.Value(1)).current;
  const off = disabled || state !== 'idle';
  const press = (v) => Animated.timing(scale, { toValue: v, duration: 90, useNativeDriver: true }).start();
  return (
    <View>
      <Animated.View style={{ transform: [{ scale }] }}>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={label}
          accessibilityState={{ disabled: off, busy: state === 'loading' }}
          disabled={off}
          onPressIn={() => press(0.97)}
          onPressOut={() => press(1)}
          onPress={onPress}
          style={[
            disabled ? null : { ...SHADOW, shadowOpacity: 0.18, shadowOffset: { width: 0, height: 8 }, elevation: 4 },
            {
              height: sizes.button,
              borderRadius: sizes.pill,
              backgroundColor: disabled ? theme.border : COLORS.primary,
              alignItems: 'center',
              justifyContent: 'center',
            },
          ]}
        >
          {state === 'loading' ? (
            <ActivityIndicator color="#fff" />
          ) : state === 'done' ? (
            <Svg width={26} height={26} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
              <Path d="M5 12.5l4.5 4.5L19 7.5" />
            </Svg>
          ) : (
            <Text style={{ fontFamily: 'DMSans_600SemiBold', fontSize: 17, color: disabled ? COLORS.grey : theme.onPrimary }}>{label}</Text>
          )}
        </Pressable>
      </Animated.View>
      {reason !== null && (
        <Text style={[type.sub, { fontSize: 13, textAlign: 'center', marginTop: 8, minHeight: 18 }]}>{reason}</Text>
      )}
    </View>
  );
}

// One input box (link code, PIN): white, rounded, dark border + soft sage glow when active, mint when filled.
export function boxStyle(active, filled) {
  return {
    width: 52,
    height: 60,
    borderRadius: 16,
    backgroundColor: filled ? COLORS.filled : '#fff',
    borderWidth: 1.5,
    borderColor: active ? COLORS.primary : COLORS.border,
    alignItems: 'center',
    justifyContent: 'center',
    ...(active ? { shadowColor: theme.accent, shadowOffset: { width: 0, height: 0 }, shadowOpacity: 0.45, shadowRadius: 8, elevation: 3 } : null),
  };
}

// ---- PIN boxes and navigation reset (used by set-pin and pin-entry) ----

// Go to a screen and clear the screens behind it, so Back never returns to sign-up.
export function resetTo(router, href) {
  // only dismiss when there is a stack to dismiss (otherwise React Navigation warns POP_TO_TOP)
  try {
    if (router.canDismiss?.()) router.dismissAll();
  } catch {
    // already at the first screen
  }
  router.replace(href);
}

// Four boxes for a PIN. One hidden number input sits on top; digits show as dots.
export function PinBoxes({ value, onChange, length = 4, disabled = false, shake = null, label = 'PIN' }) {
  const inputRef = useRef(null);
  const [focused, setFocused] = useState(true);
  useEffect(() => {
    const t = setTimeout(() => inputRef.current?.focus(), 300);
    return () => clearTimeout(t);
  }, []);
  return (
    <Animated.View style={{ flexDirection: 'row', gap: 12, transform: [{ translateX: shake || 0 }] }}>
      {Array.from({ length }, (_, i) => (
        <View
          key={i}
          accessible
          accessibilityLabel={`Digit ${i + 1} of ${length}`}
          accessibilityValue={{ text: value[i] ? 'filled' : 'empty' }}
          style={boxStyle(focused && !disabled && i === Math.min(value.length, length - 1), !!value[i])}
        >
          <Text style={{ fontFamily: 'Fraunces_500Medium', fontSize: 30, color: COLORS.ink }}>{value[i] ? '•' : ''}</Text>
        </View>
      ))}
      <TextInput
        ref={inputRef}
        value={value}
        onChangeText={(t) => onChange(t.replace(/\D/g, '').slice(0, length))}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        editable={!disabled}
        autoFocus
        keyboardType="number-pad"
        maxLength={length}
        secureTextEntry
        caretHidden
        accessibilityLabel={label}
        style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, opacity: 0.02, color: 'transparent' }}
      />
    </Animated.View>
  );
}
