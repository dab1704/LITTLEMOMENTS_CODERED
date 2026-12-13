// LittleMoments theme: "plum and teal on ivory". Light mode only.
// Every colour, font and size in the app comes from this file.
import { DMSans_400Regular, DMSans_600SemiBold } from '@expo-google-fonts/dm-sans';
import { Fraunces_500Medium } from '@expo-google-fonts/fraunces';
import { Platform, StyleSheet, Text } from 'react-native';

export const theme = {
  ground: '#F8F4F0',
  ground2: '#ECE5E3',
  card: '#FFFFFF',
  border: '#E3D8D8',
  ink: '#2E1A26',
  muted: '#6B5560',
  primary: '#5A3447', // plum
  onPrimary: '#FFFFFF',
  accent: '#3C706C', // teal
  softTeal: '#DCE9E6',
  alert: '#B3261E', // emergency screens only
  // dark video: overlay from top to bottom, and the pill button that sits on it
  videoOverlay: ['rgba(46,26,38,.38)', 'rgba(34,20,30,.90)'],
  onVideoButton: '#F7F1EC',
  onVideoButtonText: '#5A3447',
};

export const sizes = {
  radius: 20, // cards
  pill: 999, // buttons are fully round
  button: 56, // button height
  screenPadding: 24,
};

// Fraunces for big questions and headings, DM Sans for everything else.
export const fonts = {
  display: 'Fraunces_500Medium',
  body: 'DMSans_400Regular',
  bold: 'DMSans_600SemiBold',
};

// pass this to expo-font's useFonts
export const fontFiles = { Fraunces_500Medium, DMSans_400Regular, DMSans_600SemiBold };

// A soft shadow shared by cards and buttons.
export const shadow = {
  shadowColor: theme.ink,
  shadowOffset: { width: 0, height: 6 },
  shadowOpacity: 0.07,
  shadowRadius: 18,
  elevation: 2,
};

// React Native has no "default font", so every <Text> gets DM Sans unless it sets its own.
// Called once from the root layout.
let applied = false;
export function applyDefaultFont() {
  if (applied || typeof Text.render !== 'function') return;
  applied = true;
  const render = Text.render;
  const familyFor = flat => (flat.fontWeight === '700' || flat.fontWeight === 'bold' || flat.fontWeight === '600' ? fonts.bold : fonts.body);
  Text.render = function patched(...args) {
    // In a browser the style must be added BEFORE react-native-web turns it into HTML (a list there crashes).
    if (Platform.OS === 'web') {
      const [props, ...rest] = args;
      const flat = StyleSheet.flatten(props.style) || {};
      if (flat.fontFamily) return render.apply(this, args); // it chose its own font
      return render.apply(this, [{ ...props, style: [{ fontFamily: familyFor(flat) }, props.style] }, ...rest]);
    }
    const element = render.apply(this, args);
    const style = element.props.style;
    const flat = Array.isArray(style) ? Object.assign({}, ...style.flat(3).filter(Boolean)) : style || {};
    if (flat.fontFamily) return element; // it chose its own font
    return { ...element, props: { ...element.props, style: [{ fontFamily: familyFor(flat) }, style] } };
  };
}
