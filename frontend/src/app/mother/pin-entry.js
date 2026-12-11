// A mother coming back to this phone: PIN, then home.
import * as Haptics from 'expo-haptics';
import { useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import { Animated, Pressable, Text } from 'react-native';

import { Heading, Page, PinBoxes, resetTo, type, useReduceMotion } from '../../components/auth';
import { checkPin } from '../../mother-pin';
import { useSession } from '../../session';
import { theme } from '../../theme';

export default function PinEntry() {
  const router = useRouter();
  const reduce = useReduceMotion();
  const { restoreMother, signOutMother } = useSession();
  const shake = useRef(new Animated.Value(0)).current;
  const [value, setValue] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  const wobble = () => {
    if (reduce) return;
    const step = (to) => Animated.timing(shake, { toValue: to, duration: 30, useNativeDriver: true });
    Animated.sequence([step(8), step(-8), step(6), step(-4), step(0)]).start();
  };

  const change = async (next) => {
    setValue(next);
    if (next.length < 4 || busy) return;
    setBusy(true);
    const result = await checkPin(next);
    if (result.ok) {
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      if (await restoreMother()) {
        resetTo(router, '/mother/home');
        return;
      }
      setMessage('We could not open your account on this phone. Please start again.');
    } else {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      wobble();
      setMessage(
        result.locked
          ? `Too many tries. Please wait ${result.minutes} minute${result.minutes === 1 ? '' : 's'}.`
          : `That PIN did not work. ${result.triesLeft} ${result.triesLeft === 1 ? 'try' : 'tries'} left.`,
      );
    }
    setValue('');
    setBusy(false);
  };

  const startAgain = async () => {
    await signOutMother();
    resetTo(router, '/');
  };

  return (
    <Page back={false}>
      <Heading title="Welcome back" sub="Enter your PIN to open your diary on this phone." />
      <Animated.View style={{ marginTop: 28 }}>
        <PinBoxes value={value} onChange={change} disabled={busy} shake={shake} label="Your PIN" />
      </Animated.View>
      <Text accessibilityLiveRegion="polite" style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold', marginTop: 16, minHeight: 44 }]}>
        {message}
      </Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Forgot your PIN? Start again"
        onPress={startAgain}
        style={{ minHeight: 48, justifyContent: 'center', marginTop: 12 }}
      >
        <Text style={[type.sub, { color: theme.accent, textDecorationLine: 'underline' }]}>
          Forgot your PIN? Start again with a new account or a new code from your nurse.
        </Text>
      </Pressable>
      {/* nurses and doctors share this phone sometimes: the saved mother session is NOT cleared */}
      <Pressable
        accessibilityRole="link"
        accessibilityLabel="I'm a nurse or doctor"
        onPress={() => router.push('/staff/login')}
        style={{ minHeight: 48, justifyContent: 'center' }}
      >
        <Text style={[type.sub, { color: theme.accent, textDecorationLine: 'underline' }]}>I'm a nurse or doctor</Text>
      </Pressable>
    </Page>
  );
}
