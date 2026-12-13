// Staff "Day 1 vs Day 40": her first and latest voice numbers side by side, and pitch spread over the days.
// Staff only (it lives on the staff mother detail screen; a mother's app never imports it).
// Voice change from her own baseline: a pilot signal, not a diagnosis.
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Line, Path, Rect } from 'react-native-svg';
import { theme } from '../theme';

const ROWS = [
  ['pitch_spread_st', 'Pitch spread', value => `${value.toFixed(1)} st`],
  ['pause_share', 'Pauses', value => `${Math.round(value * 100)}%`],
  ['speech_rate', 'Speech rate', value => value.toFixed(1)],
  ['energy_db', 'Loudness', value => `${value.toFixed(0)} dB`],
];
const HEIGHT = 130, PAD = 10;

// "▼ 43%" or "▲ 77%": the change from the first number to the latest, against the size of the first
function change(from, to) {
  const percent = Math.round(Math.abs((to - from) / Math.abs(from)) * 100);
  if (percent === 0) return '– no change';
  return `${to < from ? '▼' : '▲'} ${percent}%`;
}

export default function DayCompare({ trend, demo = false }) {
  const [width, setWidth] = useState(0);
  const clips = trend?.clips || [];
  const usable = clips.filter(clip => clip.usable && clip.features.pitch_spread_st != null);
  if (usable.length < 2) return null;
  const first = usable[0], last = usable[usable.length - 1];
  const band = trend.baseline?.pitch_spread_st;

  const values = usable.map(clip => clip.features.pitch_spread_st);
  const all = band ? [...values, band.band_low, band.band_high] : values;
  const low = Math.min(...all), high = Math.max(...all), span = high - low || 1;
  const days = [first.days_postpartum, last.days_postpartum];
  const x = day => PAD + ((day - days[0]) / ((days[1] - days[0]) || 1)) * (width - 2 * PAD);
  const y = value => PAD + (1 - (value - low) / span) * (HEIGHT - 2 * PAD);
  const line = usable.map((clip, i) => `${i ? 'L' : 'M'}${x(clip.days_postpartum)} ${y(clip.features.pitch_spread_st)}`).join(' ');
  const counted = usable.filter(clip => clip.counted);

  return <View style={styles.box} accessibilityLabel={`Day ${days[0]} vs Day ${days[1]}`}>
    <Text style={styles.title} accessibilityRole="header">Day {days[0]} vs Day {days[1]}</Text>
    <Text style={styles.sub}>Voice change from her own baseline</Text>
    {demo ? <Text style={styles.tag}>Synthetic demo data</Text> : null}
    <View>
      {ROWS.map(([key, label, show]) => {
        const a = first.features[key], b = last.features[key];
        if (a == null || b == null) return null;
        return <View key={key} style={styles.row} accessible accessibilityLabel={`${label}: ${show(a)} then ${show(b)}, ${change(a, b)}`}>
          <Text style={[styles.label, { flex: 1.2 }]}>{label}</Text>
          <Text style={styles.value}>{show(a)}</Text>
          <Text style={styles.value}>{show(b)}</Text>
          <Text style={[styles.value, styles.change]}>{change(a, b)}</Text>
        </View>;
      })}
      <View style={styles.row}>
        <Text style={[styles.small, { flex: 1.2 }]} />
        <Text style={styles.small}>Day {days[0]}</Text><Text style={styles.small}>Day {days[1]}</Text><Text style={[styles.small, styles.change]}>Change</Text>
      </View>
    </View>
    <Text style={styles.small}>Pitch spread over the days</Text>
    <View onLayout={event => setWidth(event.nativeEvent.layout.width)}>
      {width > 0 ? <Svg width={width} height={HEIGHT} accessible={false}>
        {band ? <Rect x={PAD} width={width - 2 * PAD} y={y(band.band_high)} height={Math.max(y(band.band_low) - y(band.band_high), 1)} fill={theme.softTeal} /> : null}
        {band ? <Line x1={PAD} x2={width - PAD} y1={y(band.median)} y2={y(band.median)} stroke={theme.accent} strokeWidth={1} strokeDasharray="4 4" /> : null}
        <Path d={line} stroke={theme.primary} strokeWidth={2} fill="none" />
        {usable.map((clip, i) => <Circle key={i} cx={x(clip.days_postpartum)} cy={y(clip.features.pitch_spread_st)} r={2.5} fill={theme.primary} />)}
        {counted.map((clip, i) => <Circle key={`m${i}`} cx={x(clip.days_postpartum)} cy={y(clip.features.pitch_spread_st)} r={7} fill="none" stroke={theme.ink} strokeWidth={2} />)}
      </Svg> : null}
      <View style={styles.axis}><Text style={[styles.small, { flex: 0 }]}>Day {days[0]}</Text><Text style={[styles.small, { flex: 0 }]}>Day {days[1]}</Text></View>
    </View>
    <Text style={styles.small}>
      Shaded: her usual range.{counted.length ? ` Ringed: the ${counted.length} low days counted in the last 7 days.` : ''}
    </Text>
    <Text style={styles.caption}>Pilot signal, not a diagnosis.</Text>
  </View>;
}

const styles = StyleSheet.create({
  box: { gap: 8, padding: 16, borderRadius: 20, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.card },
  title: { fontSize: 18, fontWeight: '700', color: theme.ink },
  sub: { fontSize: 15, color: theme.ink },
  tag: { alignSelf: 'flex-start', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, overflow: 'hidden', fontSize: 12, fontWeight: '700', color: theme.ink, backgroundColor: theme.softTeal },
  row: { flexDirection: 'row', alignItems: 'center', minHeight: 36, gap: 6 },
  label: { fontSize: 15, color: theme.ink },
  value: { flex: 1, fontSize: 15, color: theme.ink },
  change: { flex: 1.1, fontWeight: '700' },
  small: { flex: 1, fontSize: 13, color: theme.muted },
  axis: { flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: PAD },
  caption: { fontSize: 13, fontStyle: 'italic', color: theme.muted },
});
