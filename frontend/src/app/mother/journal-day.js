import { useCallback, useState } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { getDiaryEntries } from '../../../api';
import { Page } from '../../components/auth';
import { useSession } from '../../session';
import { fonts } from '../../theme';

function localDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value || '')) return null;
  const [year, month, day] = value.split('-').map(Number);
  const date = new Date(year, month - 1, day);
  return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day ? date : null;
}
export default function JournalDay() {
  const { date: selected } = useLocalSearchParams();
  const { mother } = useSession();
  const router = useRouter();
  const [state, setState] = useState({ loading: true, entries: [], error: false });
  const [retry, setRetry] = useState(0);
  useFocusEffect(useCallback(() => {
    let active = true;
    const day = localDate(selected);
    if (!day || !mother?.token) { setState({ loading: false, entries: [], error: true }); return () => { active = false; }; }
    const next = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
    setState({ loading: true, entries: [], error: false });
    getDiaryEntries(mother.token, day.toISOString(), next.toISOString()).then(data => {
      if (active) setState({ loading: false, entries: data.entries, error: false });
    }).catch(() => { if (active) setState({ loading: false, entries: [], error: true }); });
    return () => { active = false; };
  }, [mother?.token, selected, retry]));
  const date = localDate(selected);
  return <Page>
    <Text accessibilityRole="header" style={styles.title}>Your diary</Text>
    <Text style={styles.date}>{date ? date.toLocaleDateString('en', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }) : 'Selected day'}</Text>
    {state.loading ? <ActivityIndicator accessibilityLabel="Loading diary entries" color="#68224F" style={styles.loading} /> : null}
    {state.error ? <View style={styles.message}><Text accessibilityRole="alert" style={styles.text}>We couldn’t load your entries. Check your connection and try again.</Text><Pressable accessibilityRole="button" onPress={() => setRetry(value => value + 1)} style={styles.button}><Text style={styles.buttonText}>Try again</Text></Pressable></View> : null}
    {!state.loading && !state.error && !state.entries.length ? <View style={styles.message}><Text style={styles.text}>No written entries for this day.</Text></View> : null}
    {!state.loading && !state.error ? state.entries.map(entry => <View key={entry.id} style={styles.entry}>
      <Text style={styles.time}>{new Date(entry.created_at).toLocaleTimeString('en', { hour: 'numeric', minute: '2-digit' })}</Text><Text style={styles.entryText}>{entry.text}</Text>
    </View>) : null}
    <Pressable accessibilityRole="button" onPress={() => router.replace('/mother/home')} style={styles.back}><Text style={styles.backText}>Back to home</Text></Pressable>
  </Page>;
}
const styles = StyleSheet.create({
  title: { fontFamily: fonts.display, fontSize: 36, color: '#42152F' }, date: { marginTop: 8, marginBottom: 24, fontFamily: fonts.body, fontSize: 15, color: '#825673' },
  loading: { marginTop: 32 }, message: { padding: 20, borderRadius: 22, backgroundColor: '#FFF8F7', gap: 14 }, text: { fontFamily: fonts.body, fontSize: 16, lineHeight: 23, color: '#542D46' },
  entry: { padding: 20, borderRadius: 22, backgroundColor: '#FFF8F7', marginBottom: 12, borderWidth: 1, borderColor: '#EAD7E1' }, time: { fontFamily: fonts.bold, fontSize: 12, color: '#9A6083', marginBottom: 10 }, entryText: { fontFamily: fonts.body, fontSize: 17, lineHeight: 26, color: '#42152F' },
  button: { backgroundColor: '#68224F', borderRadius: 24, padding: 12, alignSelf: 'flex-start' }, buttonText: { color: '#fff', fontFamily: fonts.bold }, back: { minHeight: 48, justifyContent: 'center', marginTop: 10 }, backText: { fontFamily: fonts.bold, color: '#68224F' },
});
