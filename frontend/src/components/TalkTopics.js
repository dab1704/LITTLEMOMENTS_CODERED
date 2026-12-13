// Staff only: what a mother talked about on the Talk screen (last 14 days), as small chips.
// Counts of automatically picked topics. No words, no recordings. Never shown to mothers, never changes a level.
import { StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';

// the label staff read for each topic the app can pick
export const TOPIC_LABELS = {
  tired: 'Tired', worried: 'Worried', low_mood: 'Low mood', overwhelmed: 'Overwhelmed', alone: 'Alone',
  baby_feeding: 'Feeding', physical: 'Physical discomfort', positive: 'Better moments',
};

// [[label, count], ...] most frequent first; unknown labels are left out
const chipsOf = (topics) => Object.entries(topics?.counts || {})
  .filter(([key, count]) => TOPIC_LABELS[key] && count > 0)
  .sort((a, b) => b[1] - a[1])
  .map(([key, count]) => [TOPIC_LABELS[key], count]);

function Chip({ label, count }) {
  return <View style={styles.chip}><Text style={styles.chipText}>{label} ×{count}</Text></View>;
}

// under her name in the queue: her 2 most frequent topics, or nothing
export function TopicChips({ topics }) {
  const chips = chipsOf(topics).slice(0, 2);
  if (!chips.length) return null;
  return <View style={styles.row} accessibilityLabel="Most frequent Talk topics">
    {chips.map(([label, count]) => <Chip key={label} label={label} count={count} />)}
  </View>;
}

const shortDate = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString('en', { day: 'numeric', month: 'short', year: 'numeric' });

// mother detail: every chip, how many Talk check-ins, and the latest date
export function TalkTopicsSection({ topics }) {
  const chips = chipsOf(topics);
  const days = topics?.days ?? 14;
  return <View style={styles.box} accessibilityLabel="What she talked about">
    <Text accessibilityRole="header" style={styles.title}>What she talked about (last {days} days)</Text>
    {chips.length ? <View style={styles.row}>{chips.map(([label, count]) => <Chip key={label} label={label} count={count} />)}</View>
      : <Text style={styles.line}>No Talk topics yet.</Text>}
    {topics?.total ? <Text style={styles.line}>
      {topics.total} Talk check-in{topics.total === 1 ? '' : 's'}{topics.latest ? `, latest ${shortDate(topics.latest)}` : ''}
    </Text> : null}
    <Text style={styles.caption}>From her Talk recordings. Topics are picked automatically and can be wrong. No recordings or words are kept.</Text>
  </View>;
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 },
  chip: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: 14, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.card },
  chipText: { fontSize: 13, color: theme.ink },
  box: { gap: 8, padding: 16, borderRadius: 20, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.card },
  title: { fontSize: 18, fontWeight: '700', color: theme.ink },
  line: { fontSize: 15, lineHeight: 22, color: theme.ink },
  caption: { fontSize: 13, color: theme.muted },
});
