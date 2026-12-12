import { memo, useId } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, { useAnimatedStyle, useFrameCallback, useSharedValue, withTiming } from 'react-native-reanimated';
import Svg, { Circle, Defs, RadialGradient, Stop } from 'react-native-svg';

const SIZE = 246;
const BAR_COUNT = 25;
export const emptyWave = () => Array(BAR_COUNT).fill(0);

function WaveBar({ samples, index, reduceMotion }) {
  const style = useAnimatedStyle(() => ({
    height: reduceMotion ? 4 : withTiming(4 + (samples.value[index] || 0) * 32, { duration: 90 }),
    opacity: .35 + (samples.value[index] || 0) * .65,
  }));
  return <Animated.View style={[styles.bar, style]} />;
}

export const VoiceWave = memo(function VoiceWave({ samples, reduceMotion }) {
  return <View pointerEvents="none" accessible={false} style={styles.wave}>{Array.from({ length: BAR_COUNT }, (_, index) => <WaveBar key={index} index={index} samples={samples} reduceMotion={reduceMotion} />)}</View>;
});

// Audio is sampled on JS; attack/release interpolation runs once per display frame.
function Glow({ level, samples, reduceMotion }) {
  const envelope = useSharedValue(0);
  const drift = useSharedValue(0);
  const id = useId().replace(/[^a-zA-Z0-9]/g, '');
  useFrameCallback(frame => {
    const dt = Math.min(frame.timeSincePreviousFrame ?? 16, 64);
    const target = Math.min(1, Math.max(0, level.value));
    const tau = target > envelope.value ? 70 : 240;
    envelope.value += (target - envelope.value) * (1 - Math.exp(-dt / tau));
    if (!reduceMotion) drift.value = (drift.value + dt * (.002 + envelope.value * .008)) % 360;
  });
  const shell = useAnimatedStyle(() => ({
    transform: [{ scale: reduceMotion ? 1 : 1 + envelope.value * .09 }],
  }));
  const halo = useAnimatedStyle(() => ({
    opacity: .22 + envelope.value * .32,
    transform: [{ scale: reduceMotion ? 1 : 1 + envelope.value * .22 }],
  }));
  const fluid = useAnimatedStyle(() => ({
    transform: [{ rotate: `${drift.value}deg` }, { scale: 1.03 + (reduceMotion ? 0 : envelope.value * .07) }],
  }));
  return <View pointerEvents="none" accessible={false} style={styles.scene}>
    <View style={styles.orbStage}>
      <Animated.View style={[styles.halo, halo]}>
        <Svg width={310} height={310}><Defs><RadialGradient id={`${id}halo`}><Stop offset="0" stopColor="#CD8CBF" stopOpacity=".8" /><Stop offset="1" stopColor="#EBD8E7" stopOpacity="0" /></RadialGradient></Defs><Circle cx={155} cy={155} r={155} fill={`url(#${id}halo)`} /></Svg>
      </Animated.View>
      <Animated.View style={[styles.shell, shell]}>
        <Svg width={SIZE} height={SIZE}><Defs><RadialGradient id={`${id}base`} cx="34%" cy="26%" r="85%"><Stop offset="0" stopColor="#F8E5F7" /><Stop offset=".4" stopColor="#BA8DCD" /><Stop offset=".75" stopColor="#98588D" /><Stop offset="1" stopColor="#6F366D" /></RadialGradient></Defs><Circle cx={123} cy={123} r={122} fill={`url(#${id}base)`} /></Svg>
        <Animated.View style={[StyleSheet.absoluteFill, fluid]}>
          <Svg width={SIZE} height={SIZE}><Defs>
            <RadialGradient id={`${id}peach`}><Stop offset="0" stopColor="#FAD4CC" stopOpacity=".95" /><Stop offset="1" stopColor="#F3C5DD" stopOpacity="0" /></RadialGradient>
            <RadialGradient id={`${id}violet`}><Stop offset="0" stopColor="#8159C3" stopOpacity=".8" /><Stop offset="1" stopColor="#A97CC6" stopOpacity="0" /></RadialGradient>
          </Defs><Circle cx={169} cy={153} r={106} fill={`url(#${id}peach)`} /><Circle cx={82} cy={112} r={100} fill={`url(#${id}violet)`} /></Svg>
        </Animated.View>
        <View style={styles.reflection} /><View style={styles.rim} />
      </Animated.View>
    </View>
    <VoiceWave samples={samples} reduceMotion={reduceMotion} />
  </View>;
}
const styles = StyleSheet.create({
  scene: { alignItems: 'center', width: '100%' },
  orbStage: { height: 300, width: 310, alignItems: 'center', justifyContent: 'center' },
  halo: { position: 'absolute', width: 310, height: 310 },
  shell: { width: SIZE, height: SIZE, borderRadius: SIZE / 2, overflow: 'hidden', backgroundColor: '#C79BCB' },
  rim: { ...StyleSheet.absoluteFillObject, borderRadius: SIZE / 2, borderWidth: 1.5, borderColor: 'rgba(255,255,255,.65)' },
  reflection: { position: 'absolute', top: 25, left: 43, width: 54, height: 17, borderRadius: 20, transform: [{ rotate: '-37deg' }], backgroundColor: 'rgba(255,255,255,.32)' },
  wave: { height: 42, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 4 },
  bar: { width: 3, borderRadius: 2, backgroundColor: '#97568F' },
});
export default memo(Glow);
