import { ArtworkImage as Image } from './ArtworkImage';
import { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, Easing, Platform, StyleSheet, Text, View } from 'react-native';
import { useAppearance } from '../appearance';

// Seated illustrated guide: a still image with a small float. Her face never animates.
const mayaRest = require('../../assets/moments/maya-seated-rest.png');
export function MayaPortrait({ style }) {
  const [motion] = useState(() => new Animated.Value(0));
  const [reduced, setReduced] = useState(true); // reduced motion: no float at all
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
  return <Animated.View style={[style, { transform: [{ translateY: motion.interpolate({ inputRange: [0, 1], outputRange: [0, -2] }) }] }]}
    pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    <Image source={mayaRest} style={{ width: '100%', height: '100%' }} resizeMode="contain" accessible={false} />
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

// The questionnaire is silent: Maya's question is shown as text only (no speech, no "Listen to Maya").
export function MayaBubble({ text, stem, children }) {
  const { palette: basePalette } = useAppearance();
  const palette = { ...basePalette, tint: '#EFDDEB', rose: '#68254F', edge: '#E4CAD9', paper: '#FFF9F8', ink: '#422137', quiet: '#76586B' };
  return <MayaEntrance compact sceneKey={text} style={styles.scene}>
    <View style={[styles.bubble, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
      <Text style={[styles.name, { color: palette.rose }]}>Maya</Text>
      {stem ? <Text style={[styles.stem, { color: palette.quiet }]}>{stem}</Text> : null}
      <Text accessibilityRole="header" style={[styles.question, { color: palette.ink }]}>{text}</Text>
      <View pointerEvents="none" style={[styles.tail, { backgroundColor: palette.paper, borderColor: palette.edge }]} />
    </View>
    <View style={styles.character}>
      <View pointerEvents="none" style={[styles.light, { backgroundColor: palette.tint }]} />
      <MayaPortrait style={styles.portrait} />
    </View>
    {children}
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
});
