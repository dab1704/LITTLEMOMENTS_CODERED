// Diary history: every entry she has written, newest first, grouped by day. Text and time only:
// no levels, no scores, nothing from the care team. A voice note shows as a marker (no audio, no words).
import { useCallback, useState } from 'react';
import { useFocusEffect, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { getDiaryHistory } from '../../../api';
import { Page } from '../../components/auth';
import { useSession } from '../../session';
import { clock, dayKey } from '../../diaryDays';
import { fonts } from '../../theme';

export default function DiaryHistory() {
  const { mother } = useSession();
  const router = useRouter();
  const [state, setState] = useState({ loading: true, entries: [], error: false });
  const [retry, setRetry] = useState(0);
  useFocusEffect(useCallback(() => {
    let active = true;
    if (!mother?.token) { setState({ loading: false, entries: [], error: true }); return () => { active = false; }; }
    setState({ loading: true, entries: [], error: false });
    getDiaryHistory(mother.token)
      .then(data => { if (active) setState({ loading: false, entries: data.entries, error: false }); })
      .catch(() => { if (active) setState({ loading: false, entries: [], error: true }); });
    return () => { active = false; };
  }, [mother?.token, retry]));

  let lastDay = '';
  return <Page>
    <Text accessibilityRole="header" style={styles.title}>Your diary</Text>
    <Text style={styles.sub}>Everything you have written, newest first.</Text>
    {state.loading ? <ActivityIndicator accessibilityLabel="Loading diary entries" color="#68224F" style={{ marginTop: 32 }} /> : null}
    {state.error ? <View style={styles.message}>
      <Text accessibilityRole="alert" style={styles.text}>We couldn’t load your entries. Check your connection and try again.</Text>
      <Pressable accessibilityRole="button" onPress={() => setRetry(value => value + 1)} style={styles.button}><Text style={styles.buttonText}>Try again</Text></Pressable>
    </View> : null}
    {!state.loading && !state.error && !state.entries.length ? <View style={styles.message}><Text style={styles.text}>No entries yet.</Text></View> : null}
    {!state.loading && !state.error ? state.entries.map(entry => {
      const when = new Date(entry.created_at);
      const day = when.toLocaleDateString('en', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
      const heading = day !== lastDay ? day : null;
      lastDay = day;
      return <View key={entry.id}>
        {heading ? <Text style={styles.day}>{heading}</Text> : null}
        <Pressable accessibilityRole="button" accessibilityLabel={`Open ${day}`} onPress={() => router.push({ pathname: '/mother/journal-day', params: { date: dayKey(entry.created_at) } })} style={styles.entry}>
          <Text style={styles.time}>{when.toLocaleTimeString('en', { hour: 'numeric', minute: '2-digit' })}</Text>
          <Text style={styles.entryText}>{entry.voice_seconds ? `Voice note, ${clock(entry.voice_seconds)}` : entry.text}</Text>
        </Pressable>
      </View>;
    }) : null}
    <Pressable accessibilityRole="button" onPress={() => router.replace('/mother/home')} style={styles.back}><Text style={styles.backText}>Back to home</Text></Pressable>
  </Page>;
}

const styles = StyleSheet.create({
  title: { fontFamily: fonts.display, fontSize: 36, color: '#42152F' },
  sub: { marginTop: 8, marginBottom: 12, fontFamily: fonts.body, fontSize: 15, color: '#825673' },
  day: { marginTop: 18, marginBottom: 8, fontFamily: fonts.bold, fontSize: 14, color: '#825673' },
  message: { padding: 20, borderRadius: 22, backgroundColor: '#FFF8F7', gap: 14 },
  text: { fontFamily: fonts.body, fontSize: 16, lineHeight: 23, color: '#42152F' },
  entry: { padding: 18, borderRadius: 22, backgroundColor: '#FFF8F7', marginBottom: 10, borderWidth: 1, borderColor: '#EAD7E1' },
  time: { fontFamily: fonts.bold, fontSize: 12, color: '#825673', marginBottom: 6 },
  entryText: { fontFamily: fonts.body, fontSize: 16, lineHeight: 23, color: '#42152F' },
  button: { backgroundColor: '#68224F', borderRadius: 24, padding: 12, alignSelf: 'flex-start' },
  buttonText: { color: '#fff', fontFamily: fonts.bold },
  back: { minHeight: 48, justifyContent: 'center', marginTop: 20 },
  backText: { fontFamily: fonts.bold, fontSize: 15, color: '#913C79' },
});
