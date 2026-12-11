import { useEffect, useState } from 'react';
import { AccessibilityInfo, ActivityIndicator, Animated, Easing, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { GlassView, isLiquidGlassAvailable } from 'expo-glass-effect';
import Svg, { Circle, Path } from 'react-native-svg';
import { useAppearance } from '../appearance';

const paths = {
  home: 'M3 10 12 3l9 7v10H3z M9 20v-6h6v6',
  book: 'M12 5v15 M3 4h5q4 0 4 3 0-3 4-3h5v15h-5q-4 0-4 2 0-2-4-2H3z',
  maya: 'M5 5h14q2 0 2 2v8q0 2-2 2H9l-5 4V7q0-2 1-2z M8 11h1m3 0h1m3 0h1',
  help: 'M12 20 4 12a5 5 0 0 1 8-6 5 5 0 0 1 8 6z M8 12h2l2-3 2 5 1-2h2',
  menu: 'M4 7h16M4 12h16M4 17h16',
  siren: 'M3 21h18M5 18h14M7 18v-6a5 5 0 0 1 10 0v6M12 2v3M3 6l2 2m16-2-2 2',
  more: 'M5.8 12h.4m5.6 0h.4m5.6 0h.4',
  close: 'M5 5l14 14M19 5 5 19',
  chevron: 'm9 4 8 8-8 8',
  back: 'm15 4-8 8 8 8',
  mic: 'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0z M5 11v1a7 7 0 0 0 14 0v-1M12 19v3',
  trash: 'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  image: 'M3 4h18v16H3z M3 17l5-5 4 4 3-3 6 5',
  speaker: 'M3 10h4l5-4v12l-5-4H3z M16 9a5 5 0 0 1 0 6m3-8a8 8 0 0 1 0 10',
  mute: 'M3 10h4l5-4v12l-5-4H3z M16 9l5 6m0-6-5 6',
  moon: 'M21 14A9 9 0 1 1 10 3a7 7 0 0 0 11 11z',
  device: 'M6 3h12v18H6z M11 18h2',
  sun: 'M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
};

export function Icon({ name, color, size = 22 }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessible={false}>
    <Path d={paths[name]} stroke={color} strokeWidth={name === 'more' ? 2.5 : 1.65} strokeLinecap="round" strokeLinejoin="round" fill="none" />
    {name === 'sun' ? <Circle cx="12" cy="12" r="4.5" stroke={color} strokeWidth="1.65" fill="none" /> : null}
  </Svg>;
}

export function useOneShot(duration, native = Platform.OS !== 'web') {
  const [value] = useState(() => new Animated.Value(0));
  useEffect(() => {
    let active = true;
    let animation;
    AccessibilityInfo.isReduceMotionEnabled().then(reduced => {
      if (!active) return;
      if (reduced) { value.setValue(1); return; }
      animation = Animated.timing(value, {
        toValue: 1, duration, useNativeDriver: native, easing: Easing.out(Easing.cubic),
      });
      animation.start();
    }).catch(() => { if (active) value.setValue(1); });
    return () => { active = false; animation?.stop(); };
  }, [duration, native, value]);
  return value;
}

export function Glass({ children = undefined, style = undefined, radius = 26, tint = undefined, material = undefined, colorScheme = undefined, ...props }) {
  const { palette, mode } = useAppearance();
  const { glass, specular } = material ?? palette;
  const native = Platform.OS === 'ios' && isLiquidGlassAvailable();
  return <View {...props} style={[{ borderRadius: radius }, style]}>
    <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: radius, overflow: 'hidden' }]}>
      {native ? <GlassView glassEffectStyle="regular" colorScheme={colorScheme ?? mode} tintColor={tint} style={[StyleSheet.absoluteFill, { borderRadius: radius }]} /> :
        <View style={[StyleSheet.absoluteFill, { backgroundColor: tint || glass },
          Platform.OS === 'web' && { backdropFilter: 'blur(18px)' }]} />}
      {[0, 2, 4, 6].map((inset, index) => <View key={inset} style={{
        position: 'absolute', inset, borderWidth: 1, borderRadius: radius - inset,
        borderColor: specular, opacity: [0.9, 0.29, 0.15, 0.08][index],
      }} />)}
    </View>
    {children}
  </View>;
}

export function Action({ label, onPress, secondary = false, disabled = false, busy = false, icon = undefined }) {
  const { palette } = useAppearance();
  const textColor = secondary ? palette.ink : palette.onRose;
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled: disabled || busy, busy }}
    disabled={disabled || busy} onPress={onPress}
    style={({ pressed }) => [styles.action, { backgroundColor: secondary ? palette.paper : palette.rose,
      borderColor: secondary ? palette.edge : palette.rose, opacity: disabled ? .55 : pressed ? .86 : 1 }]}>
    {busy ? <ActivityIndicator color={textColor} /> : icon ? <Icon name={icon} color={textColor} size={19} /> : null}
    <Text style={[styles.actionText, { color: textColor }]}>{label}</Text>
  </Pressable>;
}

const AnimatedPath = Animated.createAnimatedComponent(Path);
const violetGlass = { glass: '#64358CEB', specular: '#E8C9FF' };

function VioletRim() {
  const progress = useOneShot(1350, false);
  return <View pointerEvents="none" style={StyleSheet.absoluteFill} accessibilityElementsHidden>
    <Svg width="100%" height="100%" viewBox="0 0 350 56" preserveAspectRatio="none" accessible={false}>
      <AnimatedPath d="M28 2H322A26 26 0 0 1 322 54H28A26 26 0 0 1 28 2Z"
        fill="none" stroke="#FFF1FF" strokeWidth={2} strokeLinecap="round" strokeDasharray="86 680"
        strokeDashoffset={progress.interpolate({ inputRange: [0, 1], outputRange: [87, -679] })}
        opacity={progress.interpolate({ inputRange: [0, .12, .85, 1], outputRange: [0, .9, .9, 0] })} />
    </Svg>
  </View>;
}

export function VioletAction({ label, onPress, sweep = false, busy = false, disabled = false, icon = 'chevron' }) {
  return <Glass radius={28} tint={violetGlass.glass} material={violetGlass}>
    <Pressable accessibilityRole="button" accessibilityState={{ busy, disabled: disabled || busy }}
      disabled={disabled || busy} onPress={onPress} style={({ pressed }) => [styles.violetAction, { opacity: disabled ? .62 : pressed ? .81 : 1 }]}>
      <View pointerEvents="none" style={styles.violetReflection} />
      <Text style={[styles.actionText, { color: '#FFFFFF' }]}>{label}</Text>
      {busy ? <ActivityIndicator color="#FFFFFF" /> : <Icon name={icon} size={18} color="#FBEFFF" />}
    </Pressable>
    {sweep ? <VioletRim /> : null}
  </Glass>;
}

export function Title({ children, size = 42, style }) {
  const { palette } = useAppearance();
  return <Text accessibilityRole="header" style={[{ color: palette.ink, fontFamily: 'Figtree', fontSize: size,
    lineHeight: size * 1.07, letterSpacing: -size * .035 }, style]}>{children}</Text>;
}

const styles = StyleSheet.create({
  violetAction: { zIndex: 1, minHeight: 56, borderRadius: 28, overflow: 'hidden', flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, paddingHorizontal: 18 },
  violetReflection: { position: 'absolute', top: 2, left: 13, right: 13, height: 16, borderTopLeftRadius: 24, borderTopRightRadius: 24, backgroundColor: '#FFFFFF16' },
  action: { minHeight: 53, paddingHorizontal: 18, paddingVertical: 11, borderRadius: 28, borderWidth: 1,
    alignItems: 'center', justifyContent: 'center', flexDirection: 'row', gap: 9 },
  actionText: { fontSize: 16, fontWeight: '700', textAlign: 'center', flexShrink: 1 },
});
