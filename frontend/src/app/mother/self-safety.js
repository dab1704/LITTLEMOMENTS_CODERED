// Self sign-up, last screen: honest limits, then create the account.
import * as Haptics from 'expo-haptics';
import { useLocalSearchParams, useRouter } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useState } from 'react';
import { Text } from 'react-native';

import { selfEnrol } from '../../../api';
import { Choices, COLORS, Heading, Page, PrimaryButton, type, useReduceMotion } from '../../components/auth';

const OFFLINE = 'Cannot reach the server. Check your connection and try again.';

export default function SelfSafety() {
  const router = useRouter();
  const reduce = useReduceMotion();
  const { days, language } = useLocalSearchParams();
  const [state, setState] = useState('idle'); // idle | loading | done
  const [message, setMessage] = useState('');

  const create = async () => {
    setMessage('');
    setState('loading');
    try {
      const data = await selfEnrol(Number(days), language === 'kn' ? 'kn' : 'en');
      // stored exactly like a normal login
      await SecureStore.setItemAsync('motherToken', data.token);
      await SecureStore.setItemAsync('motherId', data.mother_id);
      await SecureStore.setItemAsync('motherLanguage', data.language);
      setState('done');
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      setTimeout(() => router.replace('/mother/set-pin'), reduce ? 300 : 600);
    } catch (e) {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      setState('idle');
      setMessage(e.status === 429 ? 'Too many sign-ups from this network. Please wait a few minutes.' : OFFLINE);
    }
  };

  return (
    <Page
      progress={[4, 4]}
      footer={
        <>
          <PrimaryButton label="Create my account" onPress={create} state={state} />
          <Text accessibilityLiveRegion="polite" style={[type.body, { color: '#9A2F1F', marginTop: 10, minHeight: 22 }]}>
            {message}
          </Text>
        </>
      }
    >
      <Heading title="Before you start" sub="Please read these three lines." />
      <Choices gap={18}>
        <Text style={[type.body, { fontSize: 17, lineHeight: 25, color: COLORS.ink }]}>
          LittleMoments is screening support, not a diagnosis.
        </Text>
        <Text style={[type.body, { fontSize: 17, lineHeight: 25, color: COLORS.ink }]}>
          If you are not linked to a care team, we cannot call you.
        </Text>
        <Text style={[type.body, { fontSize: 17, lineHeight: 25, color: COLORS.ink }]}>
          If you ever feel unsafe, call 112 or the 14416 counsellor line.
        </Text>
      </Choices>
    </Page>
  );
}
