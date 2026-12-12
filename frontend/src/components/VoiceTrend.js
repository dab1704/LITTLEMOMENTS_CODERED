// Staff "Voice trend": one feature over time against her own baseline band.
// Voice change from her own baseline is a pilot signal, not a diagnosis.
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useTranslation } from 'react-i18next';
import Svg, { Circle, Line, Path, Rect } from 'react-native-svg';
import { theme } from '../theme';

const FEATURES = [
  ['pitch_spread_st', 'Pitch spread'], ['pause_share', 'Pauses'], ['speech_rate', 'Speech rate'], ['energy_db', 'Loudness'],
];
const HEIGHT = 150, PAD = 10, DAY = 86400000;

const SOURCES = [['talk', 'Talk'], ['baby', 'Baby diary']];

export default function VoiceTrend({ trend, source = 'talk', onSource }) {
  const { t } = useTranslation();
  const [feature, setFeature] = useState('pitch_spread_st');
  const [width, setWidth] = useState(0);
  const clips = trend?.clips || [];
  const counts = trend?.clip_counts || {};
  // hidden only when she has no voice clips at all, from either source
  if (!trend || (!clips.length && !(counts.talk || counts.baby))) return null;

  const chart = clips.length > 0;
  const end = chart ? Math.max(...clips.map(clip => Date.parse(clip.recorded_at))) : 0;
  const start = end - trend.days * DAY;
  const band = trend.baseline?.[feature];
  const values = clips.filter(clip => clip.usable && clip.features[feature] != null).map(clip => clip.features[feature]);
  const all = band ? [...values, band.band_low, band.band_high] : values;
  const low = chart ? Math.min(...all) : 0, high = chart ? Math.max(...all) : 1, span = high - low || 1;
  const x = time => PAD + ((Date.parse(time) - start) / (end - start)) * (width - 2 * PAD);
  const y = value => PAD + (1 - (value - low) / span) * (HEIGHT - 2 * PAD - 8);

  // the time axis in postpartum days (day 1 vs day 30), from the day of her latest clip
  const lastDay = chart ? clips[clips.length - 1].days_postpartum : 0;
  const ticks = [0, 1, 2, 3].map(i => Math.max(0, Math.round(lastDay - trend.days + (trend.days * i) / 3)));

  // a clip she could not be measured on breaks the line: it is a gap, never a zero
  const runs = [[]];
  const gaps = [];
  for (const clip of clips) {
    const value = clip.features[feature];
    if (clip.usable && value != null) runs[runs.length - 1].push({ x: x(clip.recorded_at), y: y(value) });
    else { gaps.push(clip); if (runs[runs.length - 1].length) runs.push([]); }
  }

  return <View style={styles.box} accessibilityLabel={t('queue.voiceTrend', { defaultValue: 'Voice trend' })}>
    <Text style={styles.title} accessibilityRole="header">{t('queue.voiceTrend', { defaultValue: 'Voice trend' })}</Text>
    <View style={styles.tabs}>{SOURCES.map(([key, label]) => <Pressable key={key} accessibilityRole="button"
      accessibilityState={{ selected: source === key }} onPress={() => onSource?.(key)}
      style={[styles.tab, source === key && styles.tabOn]}>
      <Text style={[styles.tabText, source === key && styles.tabTextOn]}>{label}{counts[key] != null ? ` (${counts[key]})` : ''}</Text>
    </Pressable>)}</View>
    {!chart ? <Text style={styles.small}>{t('queue.voiceNoSource', { defaultValue: 'No clips from this source yet.' })}</Text> : null}
    {chart ? <View style={styles.tabs}>{FEATURES.map(([key, label]) => <Pressable key={key} accessibilityRole="button"
      accessibilityState={{ selected: feature === key }} onPress={() => setFeature(key)}
      style={[styles.tab, feature === key && styles.tabOn]}>
      <Text style={[styles.tabText, feature === key && styles.tabTextOn]}>{label}</Text>
    </Pressable>)}</View> : null}
    {chart ? <View onLayout={event => setWidth(event.nativeEvent.layout.width)}>
      {width > 0 && values.length ? <Svg width={width} height={HEIGHT} accessible={false}>
        {band ? <Rect x={PAD} width={width - 2 * PAD} y={y(band.band_high)} height={Math.max(y(band.band_low) - y(band.band_high), 1)} fill={theme.softTeal} /> : null}
        {band ? <Line x1={PAD} x2={width - PAD} y1={y(band.median)} y2={y(band.median)} stroke={theme.accent} strokeWidth={1} strokeDasharray="4 4" /> : null}
        {runs.map((run, index) => run.length > 1 ? <Path key={index} d={run.map((p, i) => `${i ? 'L' : 'M'}${p.x} ${p.y}`).join(' ')} stroke={theme.primary} strokeWidth={2} fill="none" /> : null)}
        {runs.flat().map((p, index) => <Circle key={index} cx={p.x} cy={p.y} r={3} fill={theme.primary} />)}
        {gaps.map((clip, index) => <Circle key={`gap${index}`} cx={x(clip.recorded_at)} cy={HEIGHT - 6} r={3} fill="none" stroke={theme.muted} strokeWidth={1.5} />)}
      </Svg> : null}
      <View style={styles.axis} accessibilityLabel={`Postpartum days ${ticks.join(', ')}`}>
        {ticks.map((day, i) => <Text key={i} style={styles.small}>Day {day}</Text>)}
      </View>
    </View> : null}
    {chart ? <Text style={styles.small}>
      {band ? t('queue.voiceBand', { defaultValue: 'Shaded: her usual range. Dashed: her usual middle.' })
        : t('queue.voiceNoBaseline', { defaultValue: 'Her baseline needs 5 usable clips first.' })}
      {gaps.length ? ' ' + t('queue.voiceGaps', { defaultValue: 'Hollow circles: clips that could not be measured.' }) : ''}
    </Text> : null}
    <Text style={styles.caption}>{t('queue.voiceCaption', { defaultValue: 'Voice change from her own baseline. A pilot signal, not a diagnosis.' })}</Text>
  </View>;
}

const styles = StyleSheet.create({
  box: { gap: 10, padding: 16, borderRadius: 20, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.card },
  title: { fontSize: 18, fontWeight: '700', color: theme.ink },
  tabs: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  tab: { minHeight: 44, paddingHorizontal: 14, borderRadius: 999, borderWidth: 1, borderColor: theme.border, justifyContent: 'center' },
  tabOn: { backgroundColor: theme.primary, borderColor: theme.primary },
  tabText: { fontSize: 14, color: theme.ink }, tabTextOn: { color: theme.onPrimary },
  small: { fontSize: 13, color: theme.muted },
  axis: { flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: PAD },
  caption: { fontSize: 13, fontStyle: 'italic', color: theme.muted },
});
