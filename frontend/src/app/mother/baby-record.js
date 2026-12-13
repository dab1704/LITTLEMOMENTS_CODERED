// Record a message for her baby. Talking, baby voice or singing: any voice is fine.
// Recording uses the SAME recorder screen as the first voice check-in (VoiceRecorder, local mode):
// no minimum length, no scores, no Maya, and nothing is sent from the recorder. The message is saved on this
// phone; only "Talking to baby" then sends a background COPY for voice analysis. Singing is never sent.
import { Redirect, useFocusEffect, useRouter } from 'expo-router';
import { File } from 'expo-file-system';
import { useCallback, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { sendVoice } from '../../../api';
import { deleteMessage, saveMessage, setKind } from '../../baby-diary';
import { sendBabyCopy } from '../../baby-copy';
import { playMaya, stopMaya } from '../../mayaVoice';
import { ChoiceCard, Choices, Heading, Page, type } from '../../components/auth';
import { VoiceRecorder } from '../../components/VoiceRecorder';
import { useSession } from '../../session';
import { theme } from '../../theme';

const removeFile = (uri) => { try { if (uri) new File(uri).delete(); } catch { /* already gone */ } };

export default function BabyRecord() {
  const router = useRouter();
  const { mother } = useSession();
  const [phase, setPhase] = useState('record'); // record | choose | saving
  const [message, setMessage] = useState('');
  const kept = useRef(null); // { name, uri } of the message already saved in the diary folder
  const busy = useRef(false);

  useFocusEffect(useCallback(() => () => stopMaya(), [])); // leaving the screen: Maya stops

  if (!mother) return <Redirect href="/" />; // the diary lock: no mother signed in, no baby diary

  const guard = async (action) => {
    if (busy.current) return;
    busy.current = true;
    try { await action(); } finally { busy.current = false; }
  };

  const back = () => { if (router.canGoBack()) router.back(); else router.replace('/mother/baby-diary'); };

  // The clip is copied into the diary folder (app document directory) the moment recording ends, while the
  // recorder still exists, as "Talking". She then picks Talking or Singing, which only changes the label.
  // Saving never needs the network.
  const onRecorded = async (clip) => {
    kept.current = await saveMessage(mother.id, clip.uri, 'talking', clip.seconds);
    removeFile(clip.uri); // the cache copy is no longer needed
    setPhase('choose');
  };

  const discard = () => guard(async () => {
    if (kept.current) await deleteMessage(mother.id, kept.current.name).catch(() => {});
    kept.current = null;
    back();
  });

  const save = (kind) => guard(async () => {
    setPhase('saving');
    try {
      await setKind(mother.id, kept.current.name, kind);
      // "Talking" only: a COPY goes for voice analysis in the background. It is never awaited, never
      // shown to her, and may fail silently (airplane mode). Singing is never sent.
      void sendBabyCopy(sendVoice, mother.id, kept.current.uri, kind, mother.token);
      // the only line Maya has on this screen: "I understand." when she chose Singing (waits, so it is heard)
      if (kind === 'singing') await playMaya('understand');
      back(); // the list reloads when it comes back into view
    } catch {
      setPhase('choose');
      setMessage('That could not be saved on this phone. Please try again.');
    }
  });

  const quiet = { minHeight: 48, alignItems: 'center', justifyContent: 'center' };
  const discardLink = (
    <Pressable accessibilityRole="button" accessibilityLabel="Discard" onPress={discard} style={quiet}>
      <Text style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>Discard</Text>
    </Pressable>
  );

  // the recorder screen: orb, timer, "Start recording" and "Back"
  if (phase === 'record') {
    return <VoiceRecorder
      motherId={mother.id}
      title="Message for baby"
      description="Talk, use a baby voice, or sing. Take as long as you like."
      guide={null}
      backLabel="Back"
      minimumSeconds={0}
      onBack={back}
      onRecorded={onRecorded}
    />;
  }

  return (
    <Page footer={phase === 'choose' ? discardLink : null}>
      <Heading title="How was this message?" sub="Tap one to keep it." />
      <Choices>
        <ChoiceCard label="Talking to baby" onPress={() => save('talking')} />
        <ChoiceCard label="Singing" onPress={() => save('singing')} />
      </Choices>
      <View style={{ minHeight: 44, marginTop: 16 }}>
        <Text accessibilityLiveRegion="polite" style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>{message}</Text>
      </View>
    </Page>
  );
}
