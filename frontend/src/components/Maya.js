import { ArtworkImage as Image } from './ArtworkImage';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, Easing,  Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { useFocusEffect } from 'expo-router';
import * as Speech from 'expo-speech';
import { useTranslation } from 'react-i18next';
import { Icon } from './Moments';
import { useAppearance } from '../appearance';

// Seated illustrated guide; the mouth overlay only appears during device speech.
const mayaRest = require('../../assets/moments/maya-seated-rest.png');
const mayaSpeaking = require('../../assets/moments/maya-seated-speaking.png');
export function MayaPortrait({ style, speaking = false }) {
  const [motion] = useState(() => new Animated.Value(0));
  const [frame, setFrame] = useState(false);
  const [reduced, setReduced] = useState(true);
  const [size, setSize] = useState({ width: 0, height: 0 });
  useEffect(() => {
    let active = true;
    AccessibilityInfo.isReduceMotionEnabled().then(value => { if (active) setReduced(value); }).catch(() => {});
    const listener = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => { active = false; listener.remove(); };
  }, []);
  useEffect(() => {
    if (reduced) return;
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(motion, { toValue: 1, duration: 2400, easing: Easing.inOut(Easing.sin), useNativeDriver: Platform.OS !== 'web', isInteraction: false }),
      Animated.timing(motion, { toValue: 0, duration: 2400, easing: Easing.inOut(Easing.sin), useNativeDriver: Platform.OS !== 'web', isInteraction: false }),
    ]));
    loop.start();
    return () => { loop.stop(); motion.setValue(0); };
  }, [motion, reduced]);
  useEffect(() => {
    if (!speaking || reduced) { setFrame(false); return; }
    const timer = setInterval(() => setFrame(value => !value), 220);
    return () => clearInterval(timer);
  }, [speaking, reduced]);
  const width = Math.min(size.width, size.height * 1199 / 1312);
  const height = width * 1312 / 1199;
  const left = (size.width - width) / 2;
  const top = (size.height - height) / 2;
  return <Animated.View style={[style, { transform: [{ translateY: motion.interpolate({ inputRange: [0, 1], outputRange: [0, -2] }) }] }]}
    onLayout={event => setSize(event.nativeEvent.layout)} pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    <Image source={mayaRest} style={{ width: '100%', height: '100%' }} resizeMode="contain" accessible={false} />
    {frame && width > 0 ? <View style={{ position: 'absolute', left: left + width * .46, top: top + height * .125, width: width * .09, height: height * .035, overflow: 'hidden' }}>
      <Image source={mayaSpeaking} resizeMode="stretch" accessible={false} style={{ position: 'absolute', width, height, left: -width * .46, top: -height * .125 }} />
    </View> : null}
  </Animated.View>;
}


const enteredScenes = new Set();

// One restrained entrance per scene. Question changes use the shorter variant.
export function MayaEntrance({ children, sceneKey = 'welcome', compact = false, style }) {
  const progress = useRef(new Animated.Value(enteredScenes.has(sceneKey) ? 1 : 0)).current;
  useEffect(() => {
    let active = true;
    let animation;
    if (enteredScenes.has(sceneKey)) { progress.setValue(1); return; }
    enteredScenes.add(sceneKey);
    progress.setValue(0);
    AccessibilityInfo.isReduceMotionEnabled().then(reduced => {
      if (!active) return;
      if (reduced) { progress.setValue(1); return; }
      animation = Animated.timing(progress, {
        toValue: 1, duration: compact ? 240 : 650,
        easing: Easing.out(Easing.cubic), useNativeDriver: Platform.OS !== 'web',
      });
      animation.start();
    }).catch(() => progress.setValue(1));
    return () => { active = false; animation?.stop(); };
  }, [progress, sceneKey, compact]);
  return <Animated.View style={[style, { transform: [
    { perspective: 1000 },
    { translateY: progress.interpolate({ inputRange: [0, 1], outputRange: [compact ? 12 : 32, 0] }) },
    { scale: progress.interpolate({ inputRange: [0, 1], outputRange: [compact ? .985 : .94, 1] }) },
    { rotateY: progress.interpolate({ inputRange: [0, 1], outputRange: [compact ? '0deg' : '-7deg', '0deg'] }) },
  ] }]}>{children}</Animated.View>;
}

export function MayaBubble({ text, stem, language, enabled, onToggle, children }) {
  const { t } = useTranslation();
  const [speech, setSpeech] = useState(enabled ? 'pending' : 'idle');
  const { palette: basePalette } = useAppearance();
  const palette = { ...basePalette, tint: '#EFDDEB', rose: '#68254F', edge: '#E4CAD9', paper: '#FFF9F8', ink: '#422137', quiet: '#76586B' };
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
      Speech.speak(spoken, {
        language: language === 'kn' ? 'kn-IN' : 'en-IN', rate: .91,
        onStart: () => { if (current) setSpeech('speaking'); }, onDone: () => finish('idle'),
        onStopped: () => finish('idle'), onError: () => finish('error'),
      });
    }).catch(() => finish('error'));
    return () => { current = false; clearTimeout(deadline); void Speech.stop().catch(() => {}); };
  }, [enabled, language, stem, text]));

  const waitingForSpeech = enabled && (speech === 'pending' || speaking);
  return <MayaEntrance compact sceneKey={text} style={styles.scene}>
    <View style={[styles.bubble, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
      <Text style={[styles.name, { color: palette.rose }]}>Maya</Text>
      {stem ? <Text style={[styles.stem, { color: palette.quiet }]}>{stem}</Text> : null}
      <Text accessibilityRole="header" style={[styles.question, { color: palette.ink }]}>{text}</Text>
      <View pointerEvents="none" style={[styles.tail, { backgroundColor: palette.paper, borderColor: palette.edge }]} />
    </View>
    <View style={styles.character}>
      <View pointerEvents="none" style={[styles.light, { backgroundColor: palette.tint }]} />
      <MayaPortrait speaking={speaking} style={styles.portrait} />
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
  </MayaEntrance>;
}

const styles = StyleSheet.create({
  scene: { gap: 8 },
  bubble: { padding: 15, borderRadius: 22, gap: 5, borderWidth: 1 },
  tail: { position: 'absolute', width: 16, height: 16, bottom: -9, alignSelf: 'center', borderRightWidth: 1, borderBottomWidth: 1, transform: [{ rotate: '45deg' }] },
  character: { height: 200, alignItems: 'center', justifyContent: 'flex-end', marginTop: 4 },
  light: { position: 'absolute', width: 220, height: 180, bottom: 8, borderRadius: 100, opacity: .76 },
  portrait: { width: 190, height: 200 },
  name: { fontSize: 13, fontWeight: '800' },
  stem: { fontSize: 13, lineHeight: 18 },
  question: { fontSize: 23, lineHeight: 29, fontFamily: 'Fraunces_500Medium' },
  listen: { alignSelf: 'center', flexDirection: 'row', alignItems: 'center', minHeight: 44, paddingHorizontal: 12, gap: 6 },
  listenLabel: { fontWeight: '700' },
});
