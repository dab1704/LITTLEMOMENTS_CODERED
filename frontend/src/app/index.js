import { useCallback, useEffect, useState } from 'react';
import { AccessibilityInfo, Animated, AppState, Easing, Image, Platform, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { router, useFocusEffect } from 'expo-router';
import { useTranslation } from 'react-i18next';
import Svg, { Defs, Ellipse, RadialGradient, Stop } from 'react-native-svg';
import { useAppearance } from '../appearance';
import { Icon, useOneShot, VioletAction } from '../components/Moments';
import { art } from '../components/MomentsArt';
import { MayaPortrait } from '../components/Maya';
import { BrandMark } from '../components/BrandMark';
import { Background } from '../components/Screen';

const chapters = [
  { headline: 'welcomeTitle', body: 'welcomeBody', next: 'start' },
  { headline: 'journalStoryTitle', body: 'journalStoryBody', next: 'nextStory', focus: 'journal' },
  { headline: 'bootiesStoryTitle', body: 'bootiesStoryBody', next: 'nextStory', focus: 'booties' },
  { headline: 'flowersStoryTitle', body: 'flowersStoryBody', next: 'nextStory', focus: 'flowers' },
  { headline: 'voiceStoryTitle', body: 'voiceStoryBody', next: 'nextStory', focus: 'microphone' },
  { headline: 'moonStoryTitle', body: 'moonStoryBody', next: 'nextStory', focus: 'moonGlass' },
  { headline: 'starStoryTitle', body: 'starStoryBody', next: 'nextStory', focus: 'star' },
  { headline: 'storyMayaTitle', body: 'storyMayaBody', next: 'setUpProfile', focus: 'maya' },
];

const objects = [
  { key: 'journal', x: .46, y: .53, size: .62, angle: -13 },
  { key: 'booties', x: .76, y: .20, size: .39, angle: 11 },
  { key: 'moonGlass', x: .22, y: .22, size: .34, angle: -18 },
  { key: 'microphone', x: .85, y: .61, size: .35, angle: 17 },
  { key: 'flowers', x: .16, y: .71, size: .37, angle: -13 },
  { key: 'star', x: .53, y: .84, size: .21, angle: 20 },
  { key: 'maya', x: .825, y: .83, size: .24, angle: 8 },
];

function useDrift() {
  const [progress] = useState(() => new Animated.Value(0));
  useFocusEffect(useCallback(() => {
    let active = true;
    let reduced = true;
    let animation;
    function refresh() {
      animation?.stop();
      progress.setValue(0);
      if (!active || reduced || AppState.currentState === 'background') return;
      animation = Animated.loop(Animated.timing(progress, {
        toValue: 1, duration: 6600, easing: Easing.linear,
        useNativeDriver: Platform.OS !== 'web', isInteraction: false,
      }));
      animation.start();
    }
    const motion = value => { reduced = value; refresh(); };
    AccessibilityInfo.isReduceMotionEnabled().then(value => { if (active) motion(value); }).catch(() => {});
    const motionListener = AccessibilityInfo.addEventListener('reduceMotionChanged', motion);
    const appListener = AppState.addEventListener('change', refresh);
    return () => { active = false; animation?.stop(); motionListener.remove(); appListener.remove(); };
  }, [progress]));
  return progress;
}

function ObjectInMotion({ object, index, focus, size, height, pop, float, reduced }) {
  const [state] = useState(() => new Animated.Value(0));
  const diameter = size * object.size;
  const direction = index % 2 ? -1 : 1;
  useEffect(() => {
    const next = focus === object.key ? 1 : focus ? -1 : 0;
    if (reduced) {
      state.setValue(next);
      return;
    }
    const transition = Animated.spring(state, {
      toValue: next, stiffness: 91, damping: 15, mass: 1, useNativeDriver: Platform.OS !== 'web', isInteraction: false,
    });
    transition.start();
    return () => transition.stop();
  }, [focus, object.key, reduced, state]);

  const place = values => state.interpolate({ inputRange: [-1, 0, 1], outputRange: values });
  const opacity = state.interpolate({ inputRange: [-1, 0, 1], outputRange: [.09, 1, 1], extrapolate: 'clamp' });
  const drift = distance => float.interpolate({
    inputRange: [0, .25, .5, .75, 1], outputRange: [0, direction * distance, 0, -direction * distance, 0],
  });
  const bounce = pop.interpolate({
    inputRange: [0, index * .04 + .05, .47 + index * .035, .79 + index * .017, 1],
    outputRange: [70, 70, -23, 8, 0], extrapolate: 'clamp',
  });

  return <Animated.View style={[styles.object, {
    width: diameter, height: diameter, zIndex: focus === object.key ? 12 : object.key === 'journal' ? 8 : index,
    left: size * object.x - diameter / 2, top: height * object.y - diameter / 2,
    opacity: Animated.multiply(opacity, pop.interpolate({ inputRange: [0, .26 + index * .038, 1], outputRange: [0, .95, 1] })),
    transform: [
      { translateX: Animated.add(place([direction * 33, 0, (.5 - object.x) * size]), drift(6)) },
      { translateY: Animated.add(place([direction * 38, 0, (.51 - object.y) * height]), Animated.add(bounce, drift(12))) },
      { perspective: 780 },
      { rotateY: place([direction * 25 + 'deg', '0deg', direction * -7 + 'deg']) },
      { rotate: place([object.angle + direction * 18 + 'deg', object.angle + 'deg', '0deg']) },
      { scale: place([.54, 1, size * (object.key === 'maya' ? .77 : .94) / diameter]) },
    ],
  }]}>{object.key === 'maya' ? <MayaPortrait style={styles.asset} /> : <Image source={art[object.key]} style={styles.asset} />}</Animated.View>;
}

function Stage({ focus, dark }) {
  const { width, height } = useWindowDimensions();
  const size = Math.min(width, 560);
  const stageHeight = Math.min(570, Math.max(276, height * .49));
  const [measuredHeight, setMeasuredHeight] = useState(0);
  const [reduced, setReduced] = useState(true);
  const pop = useOneShot(1280);
  const float = useDrift();
  useEffect(() => {
    let active = true;
    AccessibilityInfo.isReduceMotionEnabled().then(value => { if (active) setReduced(value); }).catch(() => {});
    const subscription = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => { active = false; subscription.remove(); };
  }, []);

  return <View pointerEvents="none" onLayout={event => setMeasuredHeight(event.nativeEvent.layout.height)}
    style={[styles.stage, { width: size, height: stageHeight }]} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    <Svg width="100%" height="100%" style={StyleSheet.absoluteFill} preserveAspectRatio="none">
      <Defs><RadialGradient id="stageLight" cx="50%" cy="50%" rx="50%" ry="50%">
        <Stop offset="0%" stopColor={dark ? '#B87982' : '#FFF7DB'} stopOpacity={dark ? .43 : .82} />
        <Stop offset="63%" stopColor={dark ? '#625284' : '#DAAEA8'} stopOpacity=".36" />
        <Stop offset="100%" stopColor={dark ? '#30223D' : '#E6C8C1'} stopOpacity="0" />
      </RadialGradient></Defs>
      <Ellipse cx="50%" cy="51%" rx="50%" ry="49%" fill="url(#stageLight)" />
    </Svg>
    {objects.map((object, index) => <ObjectInMotion key={object.key} object={object} index={index} focus={focus}
      size={size} height={measuredHeight || stageHeight} pop={pop} float={float} reduced={reduced} />)}
  </View>;
}

export default function Welcome() {
  const { t } = useTranslation();
  const { palette, mode } = useAppearance();
  const [step, setStep] = useState(-1);
  const chapter = chapters[step];
  const dark = mode === 'dark';

  if (!chapter) return <SafeAreaView style={[styles.safe, { backgroundColor: palette.ground }]}>
    <Background start={dark ? '#503755' : '#FFF2E9'} end={dark ? '#2A1D31' : '#E9BFD3'} />
    <View style={styles.entryToolbar}>
      <Pressable accessibilityRole="button" accessibilityLabel={t('diary.help')} style={styles.topButton}
        onPress={() => router.push('/mother/emergency')}><Icon name="help" color={palette.ink} /></Pressable>
    </View>
    <View style={styles.entry}>
      <BrandMark size={113} />
      <Text accessibilityRole="header" style={[styles.entryTitle, { color: palette.ink }]}>Little Moments</Text>
    </View>
    <View style={styles.bottom}>
      <VioletAction sweep label={t('moments.enterApp')} onPress={() => setStep(0)} />
      <Pressable accessibilityRole="button" onPress={() => router.push('/mother/pin')} style={styles.link}>
        <Text style={[styles.demo, { color: palette.ink }]}>{t('moments.demoLogin')}</Text>
      </Pressable>
    </View>
  </SafeAreaView>;

  return <SafeAreaView style={[styles.safe, { backgroundColor: palette.ground }]}>
    <Background start={dark ? '#513651' : '#D7BAB9'} end={dark ? '#291F36' : '#FBF0DF'} />
    <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={styles.scroll}>
      <View style={styles.top}>
        <View style={styles.brand}>
          <BrandMark size={23} />
          <Text style={[styles.brandText, { color: palette.ink }]}>Little Moments</Text>
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel={t('common.back')} style={styles.topButton}
          onPress={() => setStep(step - 1)}>
          <Icon name="back" color={palette.ink} />
        </Pressable>
      </View>
      <Stage focus={chapter.focus} dark={dark} />
      <View style={styles.editorial}>
        <Text accessibilityRole="header" style={[styles.headline, { color: palette.ink }]}>{t(`moments.${chapter.headline}`)}</Text>
        <Text style={[styles.description, { color: palette.quiet }]}>{t(`moments.${chapter.body}`)}</Text>
      </View>
    </ScrollView>
    <View style={styles.bottom}>
      <VioletAction key={step} sweep label={t(`moments.${chapter.next}`)} onPress={() => step < chapters.length - 1 ? setStep(step + 1) : router.push('/mother/profile')} />
      <Pressable accessibilityRole="button" onPress={() => router.push('/mother/pin')} style={styles.link}>
        <Text style={[styles.demo, { color: palette.ink }]}>{t('moments.demoLogin')}</Text>
      </Pressable>
    </View>
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  scroll: { flexGrow: 1, alignItems: 'center', overflow: 'hidden' },
  top: { width: '100%', maxWidth: 595, height: 52, paddingHorizontal: 22, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  brand: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  entryToolbar: { flexDirection: 'row', justifyContent: 'flex-end', paddingHorizontal: 20 },
  entry: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 24, padding: 20 },
  entryTitle: { textAlign: 'center', fontFamily: 'Figtree', fontSize: 46, letterSpacing: -2.1 },
  brandText: { fontSize: 14, fontWeight: '700', letterSpacing: -.15 },
  topButton: { width: 48, height: 48, justifyContent: 'center', alignItems: 'center' },
  stage: { flexGrow: 1, flexShrink: 0, maxHeight: 590, position: 'relative' },
  object: { position: 'absolute' },
  asset: { width: '100%', height: '100%', resizeMode: 'contain' },
  editorial: { width: '100%', maxWidth: 540, paddingHorizontal: 25, paddingBottom: 9, paddingTop: 6, gap: 8 },
  bottom: { width: '100%', maxWidth: 540, alignSelf: 'center', paddingHorizontal: 25, paddingTop: 6, paddingBottom: 4 },
  headline: { fontFamily: Platform.select({ android: 'serif', default: 'Georgia' }), fontSize: 40, lineHeight: 43, letterSpacing: -1.5 },
  description: { fontSize: 15, lineHeight: 22 },
  demo: { fontSize: 15, fontWeight: '700' },
  link: { minHeight: 46, justifyContent: 'center', alignItems: 'center' },
});
