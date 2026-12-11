// "Enter the code your nurse gave you": 8 boxes, one hidden input behind them.
// Real code format (backend/sncu.py): 8 characters from the letters and digits below.
import * as Haptics from 'expo-haptics';
import { Link, Stack, useRouter } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useEffect, useRef, useState } from 'react';
import { Animated, KeyboardAvoidingView, Platform, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { linkMother } from '../../../api';
import {
  Backdrop,
  BackButton,
  boxStyle,
  COLORS,
  Heading,
  PrimaryButton,
  screenOptions,
  useAuthFonts,
  useReduceMotion,
  useTopGap,
} from '../../components/auth';

const LENGTH = 8;
const ALLOWED = '23456789ABCDEFGHJKMNPQRSTUVWXYZ'; // no 0 O 1 I L

// Upper-case, drop spaces and any character a code never contains, cut to 8.
// This also makes a pasted code like "cwqz r7qv " fill all the boxes.
const clean = (text) =>
  text
    .toUpperCase()
    .split('')
    .filter((c) => ALLOWED.includes(c))
    .join('')
    .slice(0, LENGTH);

const ERROR_TEXT = 'That code did not work. Please check it or ask your nurse for a new one.';
const RATE_TEXT = 'Too many tries. Please wait a minute.';
const OFFLINE_TEXT = 'Cannot reach the server. Check your connection and try again.';

export default function LinkCode() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const reduce = useReduceMotion();
  const ready = useAuthFonts();
  const topGap = useTopGap();
  const inputRef = useRef(null);
  const shake = useRef(new Animated.Value(0)).current;

  const [code, setCode] = useState('');
  const [focused, setFocused] = useState(true);
  const [state, setState] = useState('idle'); // idle | loading | done
  const [message, setMessage] = useState('');

  // keep the keyboard up when she comes back to this screen
  useEffect(() => {
    const t = setTimeout(() => inputRef.current?.focus(), 300);
    return () => clearTimeout(t);
  }, []);

  if (!ready) return <View style={{ flex: 1, backgroundColor: COLORS.bg }} />;

  const full = code.length === LENGTH;
  const busy = state !== 'idle';

  // one 150 ms shake (skipped with Reduce Motion)
  const doShake = () => {
    if (reduce) return;
    const step = (to) => Animated.timing(shake, { toValue: to, duration: 30, useNativeDriver: true });
    Animated.sequence([step(8), step(-8), step(6), step(-4), step(0)]).start();
  };

  const fail = (text, clear) => {
    Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
    setMessage(text);
    setState('idle');
    if (clear) {
      doShake();
      setCode('');
      inputRef.current?.focus();
    }
  };

  const submit = async () => {
    if (!full || busy) return;
    setMessage('');
    setState('loading');
    try {
      const data = await linkMother(code);
      // keep her token in secure storage (never in plain storage)
      await SecureStore.setItemAsync('motherToken', data.token);
      await SecureStore.setItemAsync('motherId', data.mother_id);
      setState('done');
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      setTimeout(() => router.replace('/mother/set-pin'), reduce ? 300 : 600);
    } catch (e) {
      if (e.status === 429) fail(RATE_TEXT, false);
      else if (e.status === 400) fail(ERROR_TEXT, true); // wrong, used or expired: one message
      else fail(OFFLINE_TEXT, false); // no network, timeout, server error
    }
  };

  // one box
  const box = (i) => {
    const active = focused && !busy && i === Math.min(code.length, LENGTH - 1);
    return (
      <View
        key={i}
        accessible
        accessibilityLabel={`Character ${i + 1} of ${LENGTH}`}
        accessibilityValue={{ text: code[i] || 'empty' }}
        style={boxStyle(active, !!code[i])}
      >
        <Text style={{ fontFamily: 'Fraunces_500Medium', fontSize: 26, color: COLORS.ink }}>{code[i] || ''}</Text>
      </View>
    );
  };

  const row = (from) => (
    <View style={{ flexDirection: 'row', gap: 10 }}>{[0, 1, 2, 3].map((n) => box(from + n))}</View>
  );

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: COLORS.bg }}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
    >
      <Stack.Screen options={screenOptions(reduce)} />
      <Backdrop />
      <View style={{ flex: 1, paddingTop: insets.top + 4, paddingHorizontal: 28 }}>
        <View style={{ marginLeft: -6 }}>
          <BackButton />
        </View>

        <View style={{ marginTop: Math.min(topGap, 56) }}>
          <Heading
            title="Enter the code your nurse gave you."
            sub="It links you to your care team. It works once and expires in 7 days."
          />
        </View>

        {/* boxes: the invisible input on top takes typing, paste and taps */}
        <Animated.View style={{ marginTop: 24, gap: 10, transform: [{ translateX: shake }] }}>
          {row(0)}
          {row(4)}
          <TextInput
            ref={inputRef}
            value={code}
            onChangeText={(t) => {
              setMessage('');
              setCode(clean(t));
            }}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            onSubmitEditing={submit}
            editable={!busy}
            autoFocus
            autoCapitalize="characters"
            autoCorrect={false}
            autoComplete="off"
            spellCheck={false}
            keyboardType="default"
            returnKeyType="done"
            textContentType="oneTimeCode"
            caretHidden
            selection={{ start: code.length, end: code.length }}
            accessibilityLabel="Link code"
            style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, opacity: 0.02, color: 'transparent' }}
          />
        </Animated.View>

        {/* one generic message, read aloud when it appears */}
        <Text
          accessibilityLiveRegion="polite"
          style={{ fontFamily: 'DMSans_400Regular', fontSize: 14, lineHeight: 20, color: '#9A2F1F', marginTop: 16, minHeight: 20 }}
        >
          {message}
        </Text>

        <View style={{ flex: 1 }} />

        <Link
          href="/mother/no-code"
          accessibilityRole="link"
          style={{
            fontFamily: 'DMSans_600SemiBold',
            fontSize: 15,
            color: COLORS.primary,
            textAlign: 'center',
            textDecorationLine: 'underline',
            paddingVertical: 14,
            minHeight: 48,
          }}
        >
          I do not have a code
        </Link>
      </View>

      {/* Continue sits just above the keyboard (the view moves up with it) */}
      <View style={{ paddingHorizontal: 28, paddingBottom: Math.max(insets.bottom, 12) + 8, paddingTop: 4 }}>
        <PrimaryButton
          label="Continue"
          onPress={submit}
          disabled={!full}
          state={state}
          reason={full ? '' : `Enter all ${LENGTH} characters`}
        />
      </View>
    </KeyboardAvoidingView>
  );
}
