import { GlassSheen } from '../../components/Moments';
// "Find care near you": clinics a mother can call. We cannot contact the clinic for her.
import { useRouter } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import { getClinics } from '../../../api';
import { Heading, Page, type } from '../../components/auth';
import { useSession } from '../../session';
import { openPhoneLink } from '../../call';
import { fonts, shadow, sizes, theme } from '../../theme';

export default function FindCare() {
  const router = useRouter();
  const { mother } = useSession();
  const [clinics, setClinics] = useState(null); // null = loading
  const [failed, setFailed] = useState(false);
  const [callError, setCallError] = useState(false);

  const load = useCallback(() => {
    if (!mother) return;
    setFailed(false);
    setClinics(null);
    getClinics(mother.token)
      .then(setClinics)
      .catch(() => setFailed(true));
  }, [mother]);
  useEffect(load, [load]);

  const call = async (phone) => {
    setCallError(false);
    try {
      await openPhoneLink(`tel:${phone.replace(/[^\d+]/g, '')}`);
    } catch {
      setCallError(true);
    }
  };

  return (
    <Page>
      <Heading title="Here are places that can support you." sub="Please reach out to one of them." />

      {clinics === null && !failed ? <ActivityIndicator color={theme.primary} style={{ marginTop: 32 }} /> : null}

      {failed ? (
        <View style={{ marginTop: 24, gap: 12 }}>
          <Text style={[type.body, { color: theme.ink }]}>We could not load the list. Check your connection and try again.</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Try again" onPress={load} style={styles.retry}>
            <Text style={styles.retryText}>Try again</Text>
          </Pressable>
        </View>
      ) : null}

      <View style={{ marginTop: 24, gap: 14 }}>
        {(clinics || []).map((clinic) => (
          <View key={`${clinic.name}-${clinic.area}`} style={styles.card}>
            {clinic.verified === false ? (
              <Text style={styles.sample}>Sample clinic (prototype)</Text>
            ) : null}
            <Text style={styles.name}>{clinic.name}</Text>
            <Text style={type.body}>{clinic.area}</Text>
            {clinic.hours ? <Text style={type.body}>{clinic.hours}</Text> : null}
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`Call ${clinic.name}`}
              onPress={() => call(clinic.phone)}
              style={styles.call}
            >
              <GlassSheen /><Text style={styles.callText}>Call {clinic.phone}</Text>
            </Pressable>
          </View>
        ))}
      </View>
      {clinics && clinics.length === 0 ? <Text style={[type.body, { marginTop: 20 }]}>No places are listed yet.</Text> : null}
      {callError ? (
        <Text style={[type.sub, { color: theme.primary, fontFamily: fonts.bold, marginTop: 16 }]}>
          This phone could not open the dialler. The number is on the button.
        </Text>
      ) : null}

      <Text style={[type.sub, { marginTop: 24 }]}>We cannot contact a clinic for you. Please call or visit.</Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Need help right now? Open emergency numbers"
        onPress={() => router.push('/mother/emergency')}
        style={{ minHeight: 48, justifyContent: 'center', marginTop: 8 }}
      >
        <Text style={[type.sub, { color: theme.accent, textDecorationLine: 'underline' }]}>Need help right now?</Text>
      </Pressable>
    </Page>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: theme.card, borderRadius: sizes.radius, borderWidth: 1, borderColor: theme.border, padding: 18, gap: 6, ...shadow },
  sample: {
    alignSelf: 'flex-start', backgroundColor: theme.softTeal, color: theme.accent, fontFamily: fonts.bold,
    fontSize: 12, paddingHorizontal: 10, paddingVertical: 4, borderRadius: sizes.pill, overflow: 'hidden', marginBottom: 4,
  },
  name: { fontFamily: fonts.display, fontSize: 21, lineHeight: 26, color: theme.ink },
  call: { height: sizes.button, borderRadius: sizes.pill, backgroundColor: '#F0DFEB', borderWidth: 1, borderColor: '#FFFFFF', overflow: 'hidden', alignItems: 'center', justifyContent: 'center', marginTop: 10 },
  callText: { color: '#68254F', fontSize: 17, fontFamily: fonts.bold },
  retry: { height: sizes.button, borderRadius: sizes.pill, backgroundColor: '#F0DFEB', borderWidth: 1, borderColor: '#FFFFFF', overflow: 'hidden', alignItems: 'center', justifyContent: 'center' },
  retryText: { color: '#68254F', fontSize: 17, fontFamily: fonts.bold },
});
