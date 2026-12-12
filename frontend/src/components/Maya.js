import { useCallback, useEffect, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { useFocusEffect } from 'expo-router';
import * as Speech from 'expo-speech';
import { useTranslation } from 'react-i18next';
import { Icon } from './Moments';
import { useAppearance } from '../appearance';
import { speechOptions } from '../speech';
import Svg, { Circle, Ellipse, G, Path } from 'react-native-svg';

const mouthShapes = [
  'M56 65Q64 69 73 64Q65 72 56 65Z',
  'M56 65Q65 60 73 64Q65 75 56 65Z',
  'M60 66Q65 60 70 65Q66 72 60 66Z',
  'M55 65Q64 62 74 64Q65 69 55 65Z',
];

export function MayaPortrait({ style, speaking = false, word = 0 }) {
  const [motion] = useState(() => new Animated.Value(0));
  const [frame, setFrame] = useState(0);
  const [reduced, setReduced] = useState(true);
  useEffect(() => {
    let active = true;
    AccessibilityInfo.isReduceMotionEnabled().then(value => { if (active) setReduced(value); }).catch(() => {});
    const listener = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => { active = false; listener.remove(); };
  }, []);
  useEffect(() => {
    if (reduced) return;
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(motion, { toValue: 1, duration: speaking ? 550 : 2300, easing: Easing.inOut(Easing.sin), useNativeDriver: Platform.OS !== 'web', isInteraction: false }),
      Animated.timing(motion, { toValue: 0, duration: speaking ? 600 : 2200, easing: Easing.inOut(Easing.sin), useNativeDriver: Platform.OS !== 'web', isInteraction: false }),
    ]));
    loop.start();
    const timer = setInterval(() => setFrame(value => value + 1), speaking ? 115 : 165);
    return () => { clearInterval(timer); loop.stop(); motion.setValue(0); };
  }, [motion, reduced, speaking]);

  const blinking = !reduced && frame % (speaking ? 38 : 28) === 12;
  const mouth = speaking && !reduced ? mouthShapes[(frame + word) % mouthShapes.length] : mouthShapes[0];

  return <Animated.View style={[style, {
    transform: [{ translateY: motion.interpolate({ inputRange: [0, 1], outputRange: [0, speaking ? -3 : -2] }) }],
  }]} pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    <Svg width="100%" height="100%" viewBox="0 0 128 132" accessible={false}>
      <Path fill="#322036" d="M28 68C14 51 24 22 39 14c9-10 26-12 37-7 20 2 34 21 33 37 0 12-4 20 3 30 4 7 7 19-4 26-11 6-25 2-43 3-25 0-42 5-47-7-4-10 7-20 10-28Z" />
      <Path fill="#2F5855" d="M3 131c3-21 13-33 33-37l16-5h25l19 5c19 5 28 17 30 37Z" />
      <Path fill="#3C706C" d="M5 131c6-19 16-27 32-31l17-7h22l18 6c15 5 23 14 29 32Z" />
      <Path fill="#5A3447" d="M75 96c12 1 17 5 28 9 6 3 13 19 14 26H86l-14-24Z" />
      <Path fill="#D79879" d="M54 72h23v21c-1 9-10 14-14 14-5 0-15-5-16-13l7-5Z" />
      <Path fill="#BE775F" d="M55 78h22v12c-8 5-14 4-22 0Z" />
      <Path fill="#DB9678" d="M38 48c-12-8-13 17-2 19 4 10 11 17 24 20 14 4 28-6 34-20 10-3 12-21 2-20l-4-13-26-15-22 7Z" />
      <Path fill="#F0AD87" d="M40 43c2-9 11-16 22-16 6 10 17 14 29 15l-1 19c-1 13-14 25-26 24-12-1-23-11-25-24Z" />
      <Path fill="#322036" d="M33 47c0-19 12-30 28-36 17 0 32 8 37 28 2 8 1 11-3 15-2-16-9-15-16-18-10-4-16-7-20-14-4 12-14 17-23 21l1 11Z" />
      <Path fill="none" stroke="#63405B" strokeWidth="1.8" strokeLinecap="round" d="M29 42c2-11 10-23 21-27m22 2c13 4 19 13 23 23m-74 48c5 4 14 4 19 1" />
      <Path fill="none" stroke="#663B40" strokeWidth="1.7" strokeLinecap="round" d="M45 45q6-4 12-1m14 0q6-4 12 0" />
      {blinking ? <Path d="M45 51q6 3 12 0m14 0q6 3 12 0" fill="none" stroke="#553440" strokeWidth="1.6" strokeLinecap="round" />
        : <G fill="#442E38"><Ellipse cx="52" cy="51" rx="2.6" ry="3" /><Ellipse cx="77" cy="51" rx="2.6" ry="3" /></G>}
      <Path d="M63 50q-1 5-2 9l4 1" fill="none" stroke="#BC735D" strokeWidth="1.3" strokeLinecap="round" />
      <Ellipse cx="46" cy="61" rx="5.5" ry="2.2" fill="#DA7A77" opacity=".45" />
      <Ellipse cx="83" cy="61" rx="5.5" ry="2.2" fill="#DA7A77" opacity=".45" />
      <Path d={mouth} fill="#934859" />
      <Circle cx="35" cy="66" r="3" fill="#F8D9A8" /><Circle cx="94" cy="65" r="3" fill="#F8D9A8" />
      <Path d="M48 97q11 13 18 15 9-5 14-14" fill="none" stroke="#F7D9EE" strokeWidth="1.65" opacity=".82" />
    </Svg>
  </Animated.View>;
}

export function MayaBubble({ text, stem, language, enabled, onToggle, children }) {
  const { t } = useTranslation();
  const [speech, setSpeech] = useState(enabled ? 'pending' : 'idle');
  const [word, setWord] = useState(0);
  const { palette } = useAppearance();
  const speaking = speech === 'speaking' && enabled;
  useFocusEffect(useCallback(() => {
    if (!enabled || !text) return;
    let current = true;
    const spoken = stem ? `${stem} ${text}` : text;
    const finish = value => {
      clearTimeout(deadline);
      if (current) setSpeech(value);
    };
    const deadline = setTimeout(() => {
      if (!current) return;
      finish('error');
      void Speech.stop().catch(() => {});
    }, Math.max(12000, spoken.length * 160));
    Speech.stop().catch(() => {}).then(() => {
      if (!current) return;
      setSpeech('pending');
      return speechOptions(language === 'kn' ? 'kn-IN' : 'en-IN');
    }).then(options => {
      if (!current) return;
      Speech.speak(spoken, {
        ...options,
        onBoundary: event => { if (current) setWord(event.charIndex ?? 0); },
        onStart: () => { if (current) setSpeech('speaking'); }, onDone: () => finish('idle'),
        onStopped: () => finish('idle'), onError: () => finish('error'),
      });
    }).catch(() => finish('error'));
    return () => { current = false; clearTimeout(deadline); void Speech.stop().catch(() => {}); };
  }, [enabled, language, stem, text]));

  const waitingForSpeech = enabled && (speech === 'pending' || speaking);
  return <View style={styles.scene}>
    <View style={[styles.bubble, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
      <Text style={[styles.name, { color: palette.rose }]}>Maya</Text>
      {stem ? <Text style={[styles.stem, { color: palette.quiet }]}>{stem}</Text> : null}
      <Text accessibilityRole="header" style={[styles.question, { color: palette.ink }]}>{text}</Text>
      <View pointerEvents="none" style={[styles.tail, { backgroundColor: palette.paper, borderColor: palette.edge }]} />
    </View>
    <View style={styles.character}>
      <View pointerEvents="none" style={[styles.light, { backgroundColor: palette.tint }]} />
      <MayaPortrait speaking={speaking} word={word} style={styles.portrait} />
    </View>
    <Pressable accessibilityRole="button" accessibilityState={{ selected: enabled }} style={styles.listen} onPress={() => {
      setSpeech(enabled ? 'idle' : 'pending');
      onToggle();
    }}>
      <Icon name={enabled ? 'mute' : 'speaker'} size={17} color={palette.rose} />
      <Text style={[styles.listenLabel, { color: palette.rose }]}>{t(enabled ? 'moments.stopMaya' : 'moments.hearMaya')}</Text>
    </Pressable>
    {waitingForSpeech ? <Text accessibilityLiveRegion="polite" style={{ color: palette.quiet }}>{t('moments.mayaSpeaking')}</Text> : children}
    {speech === 'error' && enabled ? <Text accessibilityRole="alert" style={{ color: palette.quiet }}>{t('moments.mayaReadingError')}</Text> : null}
  </View>;
}

const styles = StyleSheet.create({
  scene: { gap: 8 },
  bubble: { padding: 15, borderRadius: 22, gap: 5, borderWidth: 1 },
  tail: { position: 'absolute', width: 16, height: 16, bottom: -9, alignSelf: 'center', borderRightWidth: 1, borderBottomWidth: 1, transform: [{ rotate: '45deg' }] },
  character: { height: 132, alignItems: 'center', justifyContent: 'flex-end', marginTop: 4 },
  light: { position: 'absolute', width: 123, height: 107, bottom: 3, borderRadius: 60, opacity: .83 },
  portrait: { width: 120, height: 124 },
  name: { fontSize: 13, fontWeight: '800' },
  stem: { fontSize: 13, lineHeight: 18 },
  question: { fontSize: 23, lineHeight: 29, fontFamily: 'Fraunces_500Medium' },
  listen: { alignSelf: 'center', flexDirection: 'row', alignItems: 'center', minHeight: 44, paddingHorizontal: 12, gap: 6 },
  listenLabel: { fontWeight: '700' },
});
