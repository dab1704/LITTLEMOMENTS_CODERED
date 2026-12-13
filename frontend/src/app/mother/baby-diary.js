// Baby diary: the messages she has recorded for her baby, newest first. Kept on this phone only.
import { Redirect, router, useFocusEffect } from 'expo-router';
import { useAudioPlayer, useAudioPlayerStatus, setAudioModeAsync } from 'expo-audio';
import { useCallback, useEffect, useState } from 'react';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';

import { deleteMessage, listMessages } from '../../baby-diary';
import { stopMaya } from '../../mayaVoice';
import { Heading, Page, PrimaryButton, type } from '../../components/auth';
import { Icon } from '../../components/Moments';
import { useSession } from '../../session';
import { fonts, shadow, sizes, theme } from '../../theme';

const length = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

export default function BabyDiary() {
  const { mother } = useSession();
  const player = useAudioPlayer(null);
  const status = useAudioPlayerStatus(player);
  const [items, setItems] = useState(null);
  const [current, setCurrent] = useState(null); // the name of the message loaded in the player
  const [problem, setProblem] = useState('');

  const load = useCallback(() => {
    if (!mother) return;
    listMessages(mother.id).then((rows) => { setItems(rows); setProblem(''); })
      .catch(() => { setItems([]); setProblem('The messages could not be opened on this phone.'); });
  }, [mother]);
  useFocusEffect(useCallback(() => { load(); return () => { try { player.pause(); } catch { /* player already gone */ } }; }, [load, player]));
  useEffect(() => { void setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {}); }, []);

  if (!mother) return <Redirect href="/" />; // the diary lock: no mother signed in, no baby diary

  const toggle = (item) => {
    if (current === item.name && status.playing) return player.pause();
    stopMaya(); // one voice at a time: Maya is silent while her own message plays
    if (current !== item.name) { player.replace(item.uri); setCurrent(item.name); }
    else if (status.didJustFinish) player.seekTo(0);
    player.play();
  };
  const remove = (item) => Alert.alert('Delete this message? This cannot be undone.', undefined, [
    { text: 'Cancel', style: 'cancel' },
    { text: 'Delete', style: 'destructive', onPress: async () => {
      if (current === item.name) { player.pause(); setCurrent(null); }
      await deleteMessage(mother.id, item.name).catch(() => setProblem('That message could not be deleted.'));
      load();
    } },
  ]);

  return (
    <Page footer={<PrimaryButton label="Message for baby" onPress={() => router.push('/mother/baby-record')} />}>
      <Heading title="Baby diary" sub="Record a message for your baby." />
      <Text style={[type.sub, { marginTop: 12 }]}>Saved on this phone only. If you lose this phone, these messages cannot be recovered.</Text>
      <Text style={[type.sub, { marginTop: 8 }]}>If you were talking, a copy is analysed to notice changes in your voice, then deleted. Only numbers are kept.</Text>
      <View style={{ marginTop: 20, gap: 12 }}>
        {problem ? <Text accessibilityRole="alert" style={styles.problem}>{problem}</Text> : null}
        {items?.length === 0 && !problem ? <Text style={type.sub}>No messages yet.</Text> : null}
        {items?.map((item) => {
          const playing = current === item.name && status.playing;
          return (
            <View key={item.name} style={styles.row}>
              <Pressable accessibilityRole="button" accessibilityLabel={playing ? 'Pause' : 'Play'} onPress={() => toggle(item)} style={styles.play}>
                <Icon name={playing ? 'mute' : 'speaker'} color={theme.onPrimary} size={20} />
              </Pressable>
              <View style={{ flex: 1 }}>
                <Text style={styles.date}>{item.when.toLocaleDateString('en', { day: 'numeric', month: 'short', year: 'numeric' })}, {item.when.toLocaleTimeString('en', { hour: 'numeric', minute: '2-digit' })}</Text>
                <Text style={type.sub}>{length(item.seconds)}  ·  {item.kind === 'singing' ? 'Singing' : 'Talking'}</Text>
              </View>
              <Pressable accessibilityRole="button" accessibilityLabel="Delete this message" onPress={() => remove(item)} style={styles.delete}>
                <Text style={styles.deleteText}>Delete</Text>
              </Pressable>
            </View>
          );
        })}
      </View>
    </Page>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 14, borderRadius: sizes.radius, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.card, ...shadow },
  play: { width: 48, height: 48, borderRadius: 24, backgroundColor: theme.primary, alignItems: 'center', justifyContent: 'center' },
  date: { fontFamily: fonts.bold, fontSize: 15, color: theme.ink },
  delete: { minHeight: 48, minWidth: 48, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 6 },
  deleteText: { fontFamily: fonts.bold, fontSize: 14, color: theme.primary },
  problem: { fontFamily: fonts.bold, fontSize: 15, color: theme.primary },
});
