// A soft teal circle behind her. Louder voice = bigger and brighter.
// A radial gradient gives the blurred look and works the same on Android and iPhone.
import { memo } from 'react';
import Animated, { useAnimatedStyle } from 'react-native-reanimated';
import Svg, { Circle, Defs, RadialGradient, Stop } from 'react-native-svg';

import { theme } from '../../theme';

const COLOUR = theme.accent; // teal #3C706C
const SIZE = 240;

// level = shared value 0 to 1
function Glow({ level, reduceMotion }) {
  const style = useAnimatedStyle(() => {
    // Reduce Motion: the glow stays, but does not change
    const value = reduceMotion ? 0.35 : level.value;
    return {
      opacity: 0.25 + value * 0.65, // 0.25 to 0.9
      transform: [{ scale: 1 + value * 0.5 }], // 1.0 to 1.5
    };
  }, [reduceMotion]);

  return (
    <Animated.View style={[{ position: 'absolute', width: SIZE, height: SIZE }, style]} pointerEvents="none">
      <Svg width={SIZE} height={SIZE} viewBox="0 0 100 100">
        <Defs>
          <RadialGradient id="glow" cx="50%" cy="50%" r="50%">
            <Stop offset="0.45" stopColor={COLOUR} stopOpacity="1" />
            <Stop offset="0.75" stopColor={COLOUR} stopOpacity="0.45" />
            <Stop offset="1" stopColor={COLOUR} stopOpacity="0" />
          </RadialGradient>
        </Defs>
        <Circle cx="50" cy="50" r="50" fill="url(#glow)" />
      </Svg>
    </Animated.View>
  );
}

export default memo(Glow);
