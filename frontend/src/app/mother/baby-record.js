// Record a message for her baby. Talking, baby voice or singing: any voice is fine.
// No minimum length, no scores, no Maya, and NOTHING is sent anywhere: it is saved on this phone.
import { RecordingPresets, requestRecordingPermissionsAsync, setAudioModeAsync, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import { File } from 'expo-file-system';
import { Redirect, useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { sendVoice } from '../../../api';
import { saveMessage } from '../../baby-diary';
import { sendBabyCopy } from '../../baby-copy';
import { playMaya } from '../../mayaVoice';
import { ChoiceCard, Choices, Heading, Page, PrimaryButton, type } from '../../components/auth';
import { useSession } from '../../session';
import { theme } from '../../theme';

const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
const removeFile = (uri) => { try { if (uri) new File(uri).delete(); } catch { /* already gone */ } };

export default function BabyRecord() {
  const router = useRouter();
  const { mother } = useSession();
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const state = useAudioRecorderState(recorder, 250);
  const [phase, setPhase] = useState('idle'); // idle | recording | choose | saving
  const [message, setMessage] = useState('');
  const [seconds, setSeconds] = useState(0);
  const uri = useRef(null);
  const saved = useRef(false);
  const busy = useRef(false);

  // leaving without saving: nothing stays on the phone
  useEffect(() => () => { if (!saved.current) removeFile(uri.current); }, []);

  if (!mother) return <Redirect href="/" />; // the diary lock: no mother signed in, no baby diary

  const guard = async (action) => {
    if (busy.current) return;
    busy.current = true;
    try { await action(); } finally { busy.current = false; }
  };

  const start = () => guard(async () => {
    setMessage('');
    try {
      const { granted } = await requestRecordingPermissionsAsync();
      if (!granted) return setMessage('The microphone is off. You can turn it on in your phone settings.');
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await recorder.prepareToRecordAsync();
      uri.current = recorder.uri;
      recorder.record();
      setPhase('recording');
    } catch {
      setMessage('Could not start recording. Please try again.');
    }
  });

  const stop = () => guard(async () => {
    const length = Math.floor(recorder.getStatus().durationMillis / 1000);
    try {
      await recorder.stop();
      uri.current = recorder.uri;
      setSeconds(length);
      setPhase('choose');
    } catch {
      setMessage('The recording could not be finished. Please try again.');
      setPhase('idle');
    } finally {
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
    }
  });

  const discard = () => guard(async () => {
    if (phase === 'recording') await recorder.stop().catch(() => {});
    await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
    removeFile(recorder.uri || uri.current);
    uri.current = null;
    if (router.canGoBack()) router.back(); else router.replace('/mother/baby-diary');
  });

  const save = (kind) => guard(async () => {
    setPhase('saving');
    try {
      const keep = await saveMessage(mother.id, uri.current, kind, seconds);
      saved.current = true;
      // "Talking" only: a COPY goes for voice analysis in the background. It is never awaited, never
      // shown to her, and cannot change the saved message. Singing is never sent.
      void sendBabyCopy(sendVoice, mother.id, keep.uri, kind);
      removeFile(uri.current); // the copy in the diary folder is the keepsake
      // the only line Maya has on this screen: "I understand." when she chose Singing (waits, so it is heard)
      if (kind === 'singing') await playMaya('understand');
      router.replace('/mother/baby-diary');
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

  return (
    <Page
      footer={
        phase === 'idle' ? <PrimaryButton label="Start recording" onPress={start} />
          : phase === 'recording' ? <><PrimaryButton label="Stop" onPress={stop} />{discardLink}</>
            : phase === 'choose' ? discardLink : null
      }
    >
      <Heading
        title={phase === 'choose' ? 'How was this message?' : 'Message for baby'}
        sub={phase === 'choose' ? 'Tap one to keep it.' : 'Talk, use a baby voice, or sing. Take as long as you like.'}
      />
      {phase === 'recording' ? (
        <Text accessibilityLiveRegion="polite" accessibilityLabel={`${state.durationMillis ? Math.floor(state.durationMillis / 1000) : 0} seconds recorded`}
          style={{ fontFamily: 'Fraunces_500Medium', fontSize: 56, color: theme.ink, marginTop: 40 }}>
          {clock(Math.floor((state.durationMillis || 0) / 1000))}
        </Text>
      ) : null}
      {phase === 'choose' || phase === 'saving' ? (
        <Choices>
          <ChoiceCard label="Talking to baby" onPress={() => save('talking')} />
          <ChoiceCard label="Singing" onPress={() => save('singing')} />
        </Choices>
      ) : null}
      <View style={{ minHeight: 44, marginTop: 16 }}>
        <Text accessibilityLiveRegion="polite" style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>{message}</Text>
      </View>
    </Page>
  );
}
