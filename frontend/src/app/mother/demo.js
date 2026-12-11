// Hidden "Demo mode" screen: pick a seeded demo mother and log in as her.
// Reached only by holding the logo on the start screen for 1.5 seconds.
import * as Haptics from 'expo-haptics';
import { useRouter } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { demoAccounts, demoLogin } from '../../../api';
import { COLORS, Heading, Page, useAuthFonts, useReduceMotion } from '../../components/auth';

export default function DemoMode() {
  const router = useRouter();
  const reduce = useReduceMotion();
  const ready = useAuthFonts();

  const [view, setView] = useState('loading'); // loading | off | error | list
  const [accounts, setAccounts] = useState([]);
  const [busyId, setBusyId] = useState(null); // card showing a spinner
  const [doneId, setDoneId] = useState(null); // card showing a check
  const [message, setMessage] = useState('');

  const load = useCallback(() => {
    setView('loading');
    demoAccounts()
      .then((rows) => {
        setAccounts(rows);
        setView('list');
      })
      .catch((e) => setView(e.status === 404 ? 'off' : 'error')); // 404 = demo mode off on the server
  }, []);
  useEffect(load, [load]);

  const choose = async (account) => {
    if (busyId || doneId) return;
    setMessage('');
    setBusyId(account.id);
    try {
      const data = await demoLogin(account.id);
      // stored exactly like a real link-code login
      await SecureStore.setItemAsync('motherToken', data.token);
      await SecureStore.setItemAsync('motherId', data.mother_id);
      setBusyId(null);
      setDoneId(account.id);
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      // there is no mother home screen yet, so go to the "Coming next" placeholder
      setTimeout(() => router.replace('/mother/set-pin'), reduce ? 300 : 600);
    } catch (e) {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      setBusyId(null);
      setMessage(
        e.status === 429
          ? 'Too many tries. Please wait a minute.'
          : e.status === 404
            ? 'Demo mode is turned off on this server.'
            : 'Cannot reach the server. Check your connection and try again.',
      );
    }
  };

  if (!ready) return <View style={{ flex: 1, backgroundColor: COLORS.bg }} />;

  const body = {
    fontFamily: 'DMSans_400Regular',
    fontSize: 15,
    lineHeight: 21,
    color: COLORS.grey,
  };

  // a plain dark pill button (Back / Try again)
  const pill = (label, onPress) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      style={{
        height: 52,
        borderRadius: 999,
        backgroundColor: COLORS.primary,
        alignItems: 'center',
        justifyContent: 'center',
        paddingHorizontal: 28,
        alignSelf: 'flex-start',
        marginTop: 20,
      }}
    >
      <Text style={{ fontFamily: 'DMSans_600SemiBold', fontSize: 16, color: '#fff' }}>{label}</Text>
    </Pressable>
  );

  return (
    <Page animation="fade">
      <>
        <Heading title="Demo mode" />
        <View
          style={{
            alignSelf: 'flex-start',
            backgroundColor: '#FBEFC8',
            borderRadius: 999,
            paddingHorizontal: 10,
            paddingVertical: 4,
            marginTop: 10,
          }}
        >
          <Text style={{ color: '#6B4E00', fontSize: 11, fontFamily: 'DMSans_600SemiBold' }}>
            DEMO / SYNTHETIC DATA
          </Text>
        </View>

        {view === 'loading' && <ActivityIndicator color={COLORS.primary} style={{ marginTop: 40 }} />}

        {view === 'off' && (
          <>
            <Text style={[body, { marginTop: 24 }]}>Demo mode is turned off on this server.</Text>
            {pill('Back', () => router.back())}
          </>
        )}

        {view === 'error' && (
          <>
            <Text style={[body, { marginTop: 24 }]}>Cannot reach the server. Check your connection and try again.</Text>
            {pill('Try again', load)}
          </>
        )}

        {view === 'list' && (
          <>
            <Text style={[body, { marginTop: 14 }]}>Choose a demo mother to sign in as.</Text>
            <View style={{ marginTop: 20, gap: 12 }}>
              {accounts.map((a) => (
                <Pressable
                  key={a.id}
                  accessibilityRole="button"
                  accessibilityLabel={`Sign in as demo mother: ${a.label}`}
                  accessibilityState={{ busy: busyId === a.id, disabled: !!(busyId || doneId) }}
                  onPress={() => choose(a)}
                  style={({ pressed }) => ({
                    minHeight: 72,
                    borderRadius: 22,
                    backgroundColor: '#fff',
                    borderWidth: 1,
                    borderColor: doneId === a.id ? COLORS.sage : COLORS.border,
                    padding: 20,
                    shadowColor: COLORS.ink,
                    shadowOffset: { width: 0, height: 6 },
                    shadowOpacity: 0.06,
                    shadowRadius: 18,
                    elevation: 2,
                    flexDirection: 'row',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    opacity: pressed ? 0.85 : 1,
                  })}
                >
                  <Text style={{ fontFamily: 'DMSans_400Regular', fontSize: 17, color: COLORS.ink }}>{a.label}</Text>
                  {busyId === a.id && <ActivityIndicator color={COLORS.primary} />}
                  {doneId === a.id && (
                    <Svg width={26} height={26} viewBox="0 0 24 24" fill="none" stroke={COLORS.primary} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round">
                      <Path d="M5 12.5l4.5 4.5L19 7.5" />
                    </Svg>
                  )}
                </Pressable>
              ))}
            </View>
            {accounts.length === 0 && (
              <Text style={[body, { marginTop: 20 }]}>No demo mothers yet. Run the seed script on the laptop.</Text>
            )}
            <Text accessibilityLiveRegion="polite" style={[body, { color: '#9A2F1F', marginTop: 16 }]}>
              {message}
            </Text>
          </>
        )}
      </>
    </Page>
  );
}
