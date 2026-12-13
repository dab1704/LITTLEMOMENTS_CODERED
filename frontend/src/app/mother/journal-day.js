// Day view: one date of her own diary. Her note in full, a voice-note line (length only, nothing to play),
// and "Questionnaire completed". Never a score, an alert level or anything from the care team.
import { useCallback, useState } from 'react';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { getDiaryHistory } from '../../../api';
import { Page } from '../../components/auth';
import { addDays, clock, dayHeading, dayKey, parseDay, summarise } from '../../diaryDays';
import { useSession } from '../../session';
import { fonts } from '../../theme';

export default function JournalDay() {
  const { date: selected } = useLocalSearchParams();
  const { mother } = useSession();
  const router = useRouter();
  const [state, setState] = useState({ loading: true, summary: null, error: false });
  const [retry, setRetry] = useState(0);
  useFocusEffect(useCallback(() => {
    let active = true;
    if (!mother?.token) { setState({ loading: false, summary: null, error: true }); return () => { active = false; }; }
    setState({ loading: true, summary: null, error: false });
    getDiaryHistory(mother.token)
      .then(data => { if (active) setState({ loading: false, summary: summarise(data), error: false }); })
      .catch(() => { if (active) setState({ loading: false, summary: null, error: true }); });
    return () => { active = false; };
  }, [mother?.token, retry]));

  if (!parseDay(selected)) return <Page><Text style={styles.text}>That date is not valid.</Text>
    <Pressable accessibilityRole="button" onPress={() => router.replace('/mother/home')} style={styles.back}><Text style={styles.backText}>Back to home</Text></Pressable></Page>;
  const today = dayKey(new Date());
  const { summary } = state;
  const day = summary?.days[selected];
  const empty = summary && !(day && (day.notes.length || day.voice.length || day.questionnaire));
  const canGoBack = summary?.earliest ? selected > summary.earliest : false;     // nothing recorded before her first entry
  const canGoOn = selected < today;                                              // never into the future
  const go = (n) => router.setParams({ date: addDays(selected, n) });

  return <Page>
    <View style={styles.nav}>
      <Pressable accessibilityRole="button" accessibilityLabel="Previous day" disabled={!canGoBack} onPress={() => go(-1)} style={[styles.arrow, !canGoBack && { opacity: .3 }]}><Text style={styles.arrowText}>‹</Text></Pressable>
      <Text accessibilityRole="header" style={styles.title}>{dayHeading(selected)}</Text>
      <Pressable accessibilityRole="button" accessibilityLabel="Next day" disabled={!canGoOn} onPress={() => go(1)} style={[styles.arrow, !canGoOn && { opacity: .3 }]}><Text style={styles.arrowText}>›</Text></Pressable>
    </View>
    {state.loading ? <ActivityIndicator accessibilityLabel="Loading this day" color="#68224F" style={{ marginTop: 32 }} /> : null}
    {state.error ? <View style={styles.message}>
      <Text accessibilityRole="alert" style={styles.text}>We couldn’t load this day. Check your connection and try again.</Text>
      <Pressable accessibilityRole="button" onPress={() => setRetry(value => value + 1)} style={styles.button}><Text style={styles.buttonText}>Try again</Text></Pressable>
    </View> : null}
    {empty ? <View style={styles.message}>
      <Text style={styles.text}>Nothing recorded this day.</Text>
      <Pressable accessibilityRole="button" onPress={() => router.push('/mother/diary?entry=write')} style={styles.button}><Text style={styles.buttonText}>Write a note</Text></Pressable>
    </View> : null}
    {day?.notes.map(entry => <View key={entry.id} style={styles.entry}>
      <Text style={styles.time}>{new Date(entry.created_at).toLocaleTimeString('en', { hour: 'numeric', minute: '2-digit' })}</Text>
      <Text style={styles.entryText}>{entry.text}</Text>
    </View>)}
    {day?.voice.map((seconds, i) => <View key={`v${i}`} style={styles.entry}>
      <Text style={styles.entryText}>Voice note, {clock(seconds)}</Text>
      <Text style={styles.small}>Only numbers are kept, so there is nothing to play.</Text>
    </View>)}
    {day?.questionnaire ? <View style={styles.entry}><Text style={styles.entryText}>Questionnaire completed</Text></View> : null}
    <Pressable accessibilityRole="button" onPress={() => router.replace('/mother/home')} style={styles.back}><Text style={styles.backText}>Back to home</Text></Pressable>
  </Page>;
}

const styles = StyleSheet.create({
  nav: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 },
  title: { flex: 1, textAlign: 'center', fontFamily: fonts.display, fontSize: 26, color: '#42152F' },
  arrow: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  arrowText: { fontFamily: fonts.display, fontSize: 34, color: '#68224F' },
  message: { padding: 20, borderRadius: 22, backgroundColor: '#FFF8F7', gap: 14 },
  text: { fontFamily: fonts.body, fontSize: 16, lineHeight: 23, color: '#542D46' },
  entry: { padding: 20, borderRadius: 22, backgroundColor: '#FFF8F7', marginBottom: 12, borderWidth: 1, borderColor: '#EAD7E1' },
  time: { fontFamily: fonts.bold, fontSize: 12, color: '#9A6083', marginBottom: 10 },
  entryText: { fontFamily: fonts.body, fontSize: 17, lineHeight: 25, color: '#42152F' },
  small: { marginTop: 8, fontFamily: fonts.body, fontSize: 13, color: '#825673' },
  button: { backgroundColor: '#68224F', borderRadius: 24, padding: 12, alignSelf: 'flex-start' },
  buttonText: { color: '#fff', fontFamily: fonts.bold },
  back: { minHeight: 48, justifyContent: 'center', marginTop: 10 },
  backText: { fontFamily: fonts.bold, color: '#913C79' },
});
