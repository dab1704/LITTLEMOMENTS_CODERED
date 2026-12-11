import { Link, router } from 'expo-router';
import { useId } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useTranslation } from 'react-i18next';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';
import { useAppearance } from '../appearance';
import { BrandMark } from './BrandMark';

import { fonts, sizes, theme } from '../theme';

// Same names as before, now read from theme.js (plum and teal on ivory).
export const colors = {
  ink: theme.ink, muted: theme.muted, pearl: theme.ground, white: theme.card,
  indigo: theme.primary, dark: theme.ink, mist: theme.softTeal,
  amber: theme.muted, red: theme.alert, blush: '#FBEDEA', line: theme.border,
};

export const ui = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, flexWrap: 'wrap' },
  stack: { gap: 14 }, section: { gap: 8 },
  title: { fontSize: 36, lineHeight: 41, letterSpacing: -0.6, fontFamily: fonts.display, color: colors.ink },
  body: { color: colors.ink, fontSize: 16, lineHeight: 24 },
  small: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  h2: { color: colors.ink, fontFamily: fonts.display, fontSize: 23, lineHeight: 28 },
  label: { color: colors.muted, fontWeight: '700', fontSize: 13, lineHeight: 17 },
  surface: { borderRadius: sizes.radius, backgroundColor: colors.white, padding: 16, gap: 12, borderColor: colors.line, borderWidth: 1 },
});

export function Background({ start, end, radius = 0 }) {
  const gradientId = `surface-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;
  return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { overflow: 'hidden', borderRadius: radius, backgroundColor: start }]}>
    <Svg width="100%" height="100%">
      <Defs><LinearGradient id={gradientId} x1="0%" y1="0%" x2="100%" y2="100%">
        <Stop offset="0%" stopColor={start} /><Stop offset="100%" stopColor={end} />
      </LinearGradient></Defs>
      <Rect x={0} y={0} width="100%" height="100%" fill={`url(#${gradientId})`} />
    </Svg>
  </View>;
}

export function Screen({ children, color = colors.pearl, refreshControl = undefined, scroll = true, centerContent = false, contentGap = 20, footer = undefined }) {
  const content = <View style={[styles.content, { gap: contentGap }]}>{children}</View>;
  return <SafeAreaView style={[styles.flex, { backgroundColor: color }]}>
    <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      {scroll ? <ScrollView keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag" style={styles.flex}
        contentContainerStyle={[styles.scroll, centerContent && styles.centered]} refreshControl={refreshControl}>{content}</ScrollView>
        : <View style={styles.static}>{content}</View>}
      {footer && <View style={styles.footer}>{footer}</View>}
    </KeyboardAvoidingView>
  </SafeAreaView>;
}

export function Heading({ title, description, light }) {
  return <View style={{ gap: 7 }}>
    <Text accessibilityRole="header" style={[ui.title, light && styles.light]}>{title}</Text>
    {description ? <Text style={[ui.small, light && styles.mutedLight]}>{description}</Text> : null}
  </View>;
}

export function Brand({ light }) {
  return <View style={ui.row}>
    <BrandMark size={25} />
    <Text style={[ui.label, light && styles.mutedLight]}>LittleMoments</Text>
  </View>;
}

export function Button({ label, onPress, mode = 'primary', disabled = false, busy = false, selected = undefined, themed = false }) {
  const accents = mode === 'primary' || mode === 'danger' || mode === 'light';
  const isLight = mode === 'light';
  const { palette } = useAppearance();
  const themeColor = mode === 'primary' ? palette.onRose : palette.ink; // white on plum
  const themeSurface = {
    backgroundColor: selected ? palette.tint : mode === 'primary' ? palette.rose : mode === 'quiet' ? 'transparent' : palette.paper,
    borderColor: selected || mode === 'primary' ? palette.rose : mode === 'quiet' ? 'transparent' : palette.edge,
  };
  const useTheme = themed && mode !== 'danger';
  return <Pressable accessibilityRole="button" accessibilityState={{ busy: !!busy, disabled: !!(disabled || busy), selected }}
    disabled={disabled || busy} onPress={onPress}
    style={({ pressed }) => [styles.button, styles[mode], selected && styles.selected, useTheme && themeSurface, (pressed || disabled) && { opacity: .65 }]}>
    {busy ? <ActivityIndicator color={useTheme ? themeColor : accents && !isLight ? colors.white : colors.indigo} /> : null}
    <Text style={[styles.buttonLabel, accents && !isLight && styles.light, useTheme && { color: themeColor }]}>{label}</Text>
  </Pressable>;
}

export function NavButton({ href, label, mode }) {
  return <Button label={label} onPress={() => router.push(href)} mode={mode} />;
}

export function Back({ href = '/', light = false }) {
  const { t } = useTranslation();
  return <View style={ui.row}><Link href={href} style={[styles.back, light && styles.light]}>‹ {t('common.back')}</Link></View>;
}

export function Field({ label, multiline, style, light = false, ...props }) {
  return <View style={{ gap: 7 }}>
    <Text style={[ui.label, light && styles.mutedLight]}>{label}</Text>
    <TextInput {...props} accessibilityLabel={label} multiline={multiline} placeholderTextColor={colors.muted}
      style={[styles.field, multiline && styles.multiline, style]} />
  </View>;
}

export function Message({ children, good = false }) {
  return <Text accessibilityRole={good ? 'text' : 'alert'} accessibilityLiveRegion="polite"
    style={[ui.body, styles.message, good ? styles.good : styles.problem]}>{children}</Text>;
}

export function Busy({ label, light = false }) {
  return <View style={ui.row} accessibilityRole="progressbar" accessibilityLabel={label}>
    <ActivityIndicator color={light ? colors.white : colors.indigo} /><Text style={[ui.small, light && styles.mutedLight]}>{label}</Text>
  </View>;
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  scroll: { alignItems: 'center', paddingHorizontal: sizes.screenPadding, paddingVertical: 20 },
  centered: { flexGrow: 1, justifyContent: 'center' },
  static: { flex: 1, alignItems: 'center', paddingHorizontal: sizes.screenPadding, paddingVertical: 20 },
  content: { width: '100%', maxWidth: 620 },
  footer: { paddingHorizontal: sizes.screenPadding, alignSelf: 'center', paddingBottom: 13, width: '100%', maxWidth: 664 },
  light: { color: '#FFFFFF' }, mutedLight: { color: '#EDE3E8' },
  button: { minHeight: sizes.button, paddingVertical: 12, paddingHorizontal: 20, borderRadius: sizes.pill, alignItems: 'center',
    justifyContent: 'center', flexDirection: 'row', gap: 8, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.white },
  buttonLabel: { fontSize: 16, fontWeight: '700', color: colors.indigo, textAlign: 'center', flexShrink: 1 },
  primary: { backgroundColor: colors.indigo, borderColor: colors.indigo },
  danger: { backgroundColor: colors.red, borderColor: colors.red },
  secondary: { backgroundColor: colors.white },
  quiet: { backgroundColor: 'transparent', borderColor: 'transparent' },
  selected: { backgroundColor: colors.mist, borderColor: theme.accent },
  back: { color: colors.indigo, fontWeight: '700', fontSize: 16, paddingVertical: 11 },
  field: { backgroundColor: colors.white, borderWidth: 1, borderColor: colors.line, minHeight: sizes.button, padding: 13, borderRadius: 16,
    fontSize: 16, color: colors.ink },
  multiline: { minHeight: 115, textAlignVertical: 'top' },
  message: { padding: 13, borderRadius: 14 },
  problem: { backgroundColor: '#FBEAE7', color: '#7A2A22' },
  good: { backgroundColor: theme.softTeal, color: '#1F4744' },
});
