// Choose a 4-digit PIN (twice). It only locks the diary on this phone.
import * as Haptics from 'expo-haptics';
import { useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import { Animated, Text } from 'react-native';

import { Heading, Page, PinBoxes, resetTo, type, useReduceMotion } from '../../components/auth';
import { PlumButton } from '../../components/Screen';
import { setPin } from '../../mother-pin';
import { welcomePending } from '../../onboarding';
import { useSession } from '../../session';
import { theme } from '../../theme';

export default function SetPin() {
  const router = useRouter();
  const { mother } = useSession();
  const reduce = useReduceMotion();
  const shake = useRef(new Animated.Value(0)).current;
  const [first, setFirst] = useState(null); // the PIN from step 1, once entered
  const [value, setValue] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  const wobble = () => {
    if (reduce) return;
    const step = (to) => Animated.timing(shake, { toValue: to, duration: 30, useNativeDriver: true });
    Animated.sequence([step(8), step(-8), step(6), step(-4), step(0)]).start();
  };

  const change = (next) => {
    setValue(next);
    setMessage('');
  };

  // "Continue": first press keeps the PIN and asks again, second press checks both match and saves
  const next = async () => {
    if (value.length < 4 || busy) return;
    if (first === null) {
      setFirst(value);
      setValue('');
      return;
    }
    if (value !== first) {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      wobble();
      setMessage('The two PINs did not match. Please choose it again.');
      setFirst(null);
      setValue('');
      return;
    }
    setBusy(true);
    try {
      await setPin(value);
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      // a brand-new sign-up sees the welcome screens first; everyone else goes straight home
      resetTo(router, (await welcomePending(mother?.id)) ? '/mother/welcome' : '/mother/home'); // Back never returns to sign-up
    } catch {
      setBusy(false);
      setMessage('Could not save the PIN on this phone. Please try again.');
      setFirst(null);
      setValue('');
    }
  };

  return (
    <Page back={false}>
      <Heading
        title={first === null ? 'Choose a 4-digit PIN' : 'Enter it once more'}
        sub="This PIN locks your diary on this phone. It is not sent anywhere, so please remember it."
      />
      <Animated.View style={{ marginTop: 28 }}>
        <PinBoxes
          key={first === null ? 'one' : 'two'}
          value={value}
          onChange={change}
          disabled={busy}
          shake={shake}
          label={first === null ? 'Choose a PIN' : 'Enter the PIN again'}
        />
      </Animated.View>
      <Text accessibilityLiveRegion="polite" style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold', marginTop: 16, minHeight: 22 }]}>
        {message}
      </Text>
      <PlumButton label="Continue" onPress={next} busy={busy} disabled={value.length < 4} />
    </Page>
  );
}
