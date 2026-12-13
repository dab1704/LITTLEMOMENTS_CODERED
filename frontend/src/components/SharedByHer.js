// Staff "Shared by her": plain context she chose to share while getting to know the app.
// Calm card, theme colours only. Hidden when she shared nothing. It never changes her screening result.
import { StyleSheet, Text, View } from 'react-native';
import { theme } from '../theme';

export default function SharedByHer({ context }) {
  const shared = context?.shared_by_her || [];
  if (!shared.length) return null;
  return <View style={styles.box} accessibilityLabel="Shared by her">
    <Text style={styles.title} accessibilityRole="header">Shared by her</Text>
    {shared.map(item => <Text key={item.field} style={styles.line}>{item.text}, self-reported</Text>)}
    {typeof context.days_since_delivery === 'number' ? <Text style={styles.line}>Day {context.days_since_delivery} since delivery, from her discharge date</Text> : null}
    <Text style={styles.caption}>Context she chose to share. It does not change her screening result.</Text>
  </View>;
}

const styles = StyleSheet.create({
  box: { gap: 8, padding: 16, borderRadius: 20, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.card },
  title: { fontSize: 18, fontWeight: '700', color: theme.ink },
  line: { fontSize: 15, lineHeight: 22, color: theme.ink },
  caption: { fontSize: 13, fontStyle: 'italic', color: theme.muted },
});
