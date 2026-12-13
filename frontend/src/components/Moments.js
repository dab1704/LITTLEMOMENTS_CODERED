import { LinearGradient as GlossGradient } from 'expo-linear-gradient';
import { useEffect, useState } from 'react';
import { AccessibilityInfo, ActivityIndicator, Animated, Easing, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { useAppearance } from '../appearance';
import { fonts, shadow, sizes } from '../theme';

const paths = {
  home: 'M3 10 12 3l9 7v10H3z M9 20v-6h6v6',
  book: 'M12 5v15 M3 4h5q4 0 4 3 0-3 4-3h5v15h-5q-4 0-4 2 0-2-4-2H3z',
  maya: 'M5 5h14q2 0 2 2v8q0 2-2 2H9l-5 4V7q0-2 1-2z M8 11h1m3 0h1m3 0h1',
  help: 'M12 20 4 12a5 5 0 0 1 8-6 5 5 0 0 1 8 6z M8 12h2l2-3 2 5 1-2h2',
  menu: 'M4 7h16M4 12h16M4 17h16',
  more: 'M5.8 12h.4m5.6 0h.4m5.6 0h.4',
  close: 'M5 5l14 14M19 5 5 19',
  chevron: 'm9 4 8 8-8 8',
  back: 'm15 4-8 8 8 8',
  mic: 'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0z M5 11v1a7 7 0 0 0 14 0v-1M12 19v3',
  trash: 'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  image: 'M3 4h18v16H3z M3 17l5-5 4 4 3-3 6 5',
  speaker: 'M3 10h4l5-4v12l-5-4H3z M16 9a5 5 0 0 1 0 6m3-8a8 8 0 0 1 0 10',
  mute: 'M3 10h4l5-4v12l-5-4H3z M16 9l5 6m0-6-5 6',
};

export function Icon({ name, color, size = 22 }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessible={false}>
    <Path d={paths[name]} stroke={color} strokeWidth={name === 'more' ? 2.5 : 1.65} strokeLinecap="round" strokeLinejoin="round" fill="none" />
  </Svg>;
}

export function useOneShot(duration) {
  const [value] = useState(() => new Animated.Value(0));
  useEffect(() => {
    let active = true;
    let animation;
    AccessibilityInfo.isReduceMotionEnabled().then(reduced => {
      if (!active) return;
      if (reduced) { value.setValue(1); return; }
      animation = Animated.timing(value, {
        toValue: 1, duration, useNativeDriver: Platform.OS !== 'web', easing: Easing.out(Easing.cubic),
      });
      animation.start();
    }).catch(() => { if (active) value.setValue(1); });
    return () => { active = false; animation?.stop(); };
  }, [duration, value]);
  return value;
}

// A calm white card with a thin border and a soft shadow (used to be a "glass" panel).
export function Glass({ children = undefined, style = undefined, radius = sizes.radius, tint = undefined, material = undefined, colorScheme = undefined, ...props }) {
  const { palette } = useAppearance();
  const fill = tint ?? (material ?? palette).glass;
  return <View {...props} style={[{ borderRadius: radius, backgroundColor: fill, borderWidth: 1, borderColor: palette.edge }, shadow, style]}>
    {children}
  </View>;
}

export function Action({ label, onPress, secondary = false, disabled = false, busy = false, icon = undefined }) {
  const { palette } = useAppearance();
  const textColor = secondary ? palette.ink : palette.onRose;
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled: disabled || busy, busy }}
    disabled={disabled || busy} onPress={onPress}
    style={({ pressed }) => [styles.action, { backgroundColor: secondary ? palette.paper : disabled ? palette.quiet : palette.rose,
      borderColor: secondary ? palette.edge : disabled ? palette.quiet : palette.rose, opacity: secondary && disabled ? .55 : pressed ? .86 : 1,
      transform: [{ scale: pressed ? 0.97 : 1 }] }]}>
    {busy ? <ActivityIndicator color={textColor} /> : icon ? <Icon name={icon} color={textColor} size={19} /> : null}
    <Text style={[styles.actionText, { color: textColor }]}>{label}</Text>
  </Pressable>;
}

export function Title({ children, size = 42, style }) {
  const { palette } = useAppearance();
  return <Text accessibilityRole="header" style={[{ color: palette.ink, fontFamily: fonts.display, fontSize: size,
    lineHeight: size * 1.12 }, style]}>{children}</Text>;
}

const styles = StyleSheet.create({
  action: { minHeight: sizes.button, paddingHorizontal: 20, paddingVertical: 11, borderRadius: sizes.pill, borderWidth: 1,
    alignItems: 'center', justifyContent: 'center', flexDirection: 'row', gap: 9 },
  actionText: { fontSize: 16, fontFamily: fonts.bold, textAlign: 'center', flexShrink: 1 },
});

export function GlassSheen() {
  return <GlossGradient pointerEvents="none" colors={['rgba(255,255,255,.76)', 'rgba(255,255,255,.06)', 'rgba(255,255,255,.26)']} locations={[0, .52, 1]} style={[StyleSheet.absoluteFill, { borderRadius: 28 }]} />;
}
