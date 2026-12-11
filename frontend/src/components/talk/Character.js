// Our own flat-colour woman, drawn waist-up with react-native-svg.
// Each part is separate so it can move: hair, body, arms, head, eyes, mouth.
import { memo, useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import Animated, {
  useAnimatedReaction,
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from 'react-native-reanimated';
import Svg, { Circle, Ellipse, G, Path } from 'react-native-svg';

const SKIN = '#C98A63';
const SKIN_SHADE = '#B0744F';
const HAIR = '#33211D';
const TOP = '#E07A5F';
const TOP_SHADE = '#C8644B';
const TRIM = '#F4D58D';
const INK = '#2B1B17';

const LOUD = 0.5; // smoothed voice level (0 to 1) that makes her nod

// every layer uses the same drawing board, so the parts line up
function Layer({ children }) {
  return (
    <Svg style={StyleSheet.absoluteFill} viewBox="0 0 240 280">
      {children}
    </Svg>
  );
}

function HairBack() {
  return (
    <Layer>
      <Circle cx="164" cy="52" r="24" fill={HAIR} />
      <Path d="M66 108 C62 54 92 34 122 34 C158 34 180 62 176 110 C174 138 186 154 170 166 C150 178 90 178 72 164 C58 152 68 134 66 108 Z" fill={HAIR} />
    </Layer>
  );
}

function Body() {
  return (
    <Layer>
      <Path d="M106 140 L134 140 L136 178 C128 188 112 188 104 178 Z" fill={SKIN_SHADE} />
      <Path d="M52 280 C52 214 68 178 106 170 C112 186 128 186 134 170 C172 178 188 214 188 280 Z" fill={TOP} />
      <Path d="M106 170 C112 186 128 186 134 170" stroke={TRIM} strokeWidth="5" fill="none" strokeLinecap="round" />
      <Circle cx="120" cy="196" r="3" fill={TRIM} />
      <Circle cx="120" cy="210" r="3" fill={TRIM} />
    </Layer>
  );
}

function Arms() {
  return (
    <Layer>
      {/* sleeves, then forearms, then her hands resting together */}
      <Path d="M70 190 C48 208 44 240 52 256 C60 268 74 266 78 254 C74 236 80 216 90 204 Z" fill={TOP_SHADE} />
      <Path d="M170 190 C192 208 196 240 188 256 C180 268 166 266 162 254 C166 236 160 216 150 204 Z" fill={TOP_SHADE} />
      <Path d="M63 254 C76 262 96 260 112 252" stroke={SKIN} strokeWidth="17" fill="none" strokeLinecap="round" />
      <Path d="M177 254 C164 262 144 260 128 252" stroke={SKIN} strokeWidth="17" fill="none" strokeLinecap="round" />
      <Ellipse cx="120" cy="250" rx="17" ry="11" fill={SKIN} />
      <Path d="M110 249 C116 254 124 254 130 249" stroke={SKIN_SHADE} strokeWidth="2" fill="none" strokeLinecap="round" />
    </Layer>
  );
}

function Eyes({ closed }) {
  if (closed) {
    return (
      <G stroke={INK} strokeWidth="3" fill="none" strokeLinecap="round">
        <Path d="M95 102 Q102 106 109 102" />
        <Path d="M131 102 Q138 106 145 102" />
      </G>
    );
  }
  return (
    <G>
      <Ellipse cx="102" cy="101" rx="5" ry="6.5" fill={INK} />
      <Ellipse cx="138" cy="101" rx="5" ry="6.5" fill={INK} />
      <Circle cx="104" cy="98.5" r="1.8" fill="#FFFFFF" />
      <Circle cx="140" cy="98.5" r="1.8" fill="#FFFFFF" />
    </G>
  );
}

function Mouth({ listening }) {
  if (listening) return <Ellipse cx="120" cy="129" rx="5" ry="6" fill="#7A2E2A" />;
  return <Path d="M109 126 Q120 135 131 126" stroke="#7A2E2A" strokeWidth="3.5" fill="none" strokeLinecap="round" />;
}

function Head({ blinking, listening }) {
  return (
    <Layer>
      <Circle cx="76" cy="104" r="9" fill={SKIN} />
      <Circle cx="164" cy="104" r="9" fill={SKIN} />
      <Circle cx="75" cy="114" r="3.5" fill={TRIM} />
      <Circle cx="165" cy="114" r="3.5" fill={TRIM} />
      <Path d="M78 90 C78 62 96 50 120 50 C144 50 162 62 162 90 C164 130 144 156 120 156 C96 156 76 130 78 90 Z" fill={SKIN} />
      {/* front hair with a side parting */}
      <Path d="M74 100 C68 58 92 40 122 40 C154 40 172 62 166 100 C160 78 150 68 138 60 C124 76 100 86 80 86 C77 90 75 95 74 100 Z" fill={HAIR} />
      <Circle cx="120" cy="80" r="2.5" fill="#B23A48" />
      <G stroke={HAIR} strokeWidth="2.5" fill="none" strokeLinecap="round">
        <Path d="M93 90 Q102 85 111 89" />
        <Path d="M129 89 Q138 85 147 90" />
      </G>
      <Eyes closed={blinking} />
      <Path d="M120 104 Q116 115 121 116" stroke={SKIN_SHADE} strokeWidth="2.5" fill="none" strokeLinecap="round" />
      <Ellipse cx="93" cy="118" rx="8" ry="5" fill="#E07A5F" opacity="0.35" />
      <Ellipse cx="147" cy="118" rx="8" ry="5" fill="#E07A5F" opacity="0.35" />
      <Mouth listening={listening} />
    </Layer>
  );
}

// true for a moment every 3 to 5 seconds
function useBlink(enabled) {
  const [blinking, setBlinking] = useState(false);
  useEffect(() => {
    if (!enabled) return undefined;
    let timer;
    const next = () => {
      timer = setTimeout(() => {
        setBlinking(true);
        timer = setTimeout(() => {
          setBlinking(false);
          next();
        }, 140);
      }, 3000 + Math.random() * 2000);
    };
    next();
    return () => clearTimeout(timer);
  }, [enabled]);
  return blinking;
}

// level = shared value 0 to 1 (how loud the voice is)
function Character({ level, listening, reduceMotion }) {
  const blinking = useBlink(!reduceMotion);
  const breath = useSharedValue(1);
  const nod = useSharedValue(0);

  useEffect(() => {
    // slow breathing: 1 to 1.02 and back, forever
    breath.value = reduceMotion ? 1 : withRepeat(withTiming(1.02, { duration: 2200 }), -1, true);
  }, [reduceMotion, breath]);

  // one small nod each time the voice goes from quiet to louder
  useAnimatedReaction(
    () => level.value > LOUD,
    (loud, wasLoud) => {
      if (loud && wasLoud === false && !reduceMotion) {
        nod.value = withSequence(withTiming(1, { duration: 220 }), withTiming(0, { duration: 380 }));
      }
    },
    [reduceMotion],
  );

  const breathStyle = useAnimatedStyle(() => ({ transform: [{ scale: breath.value }] }));
  const nodStyle = useAnimatedStyle(() => ({ transform: [{ translateY: nod.value * 6 }] }));

  return (
    <Animated.View
      style={[styles.box, breathStyle]}
      accessible
      accessibilityRole="image"
      accessibilityLabel={listening ? 'A friendly woman, listening to you' : 'A friendly woman, smiling'}
    >
      <Animated.View style={[StyleSheet.absoluteFill, nodStyle]}>
        <HairBack />
      </Animated.View>
      <View style={StyleSheet.absoluteFill}>
        <Body />
      </View>
      <Animated.View style={[StyleSheet.absoluteFill, nodStyle]}>
        <Head blinking={blinking} listening={listening} />
      </Animated.View>
      <View style={StyleSheet.absoluteFill}>
        <Arms />
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({ box: { width: 240, height: 280 } });

// memo: the screen updates 12 times a second while recording, she does not need to
export default memo(Character);
