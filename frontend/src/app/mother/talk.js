// "Talk to her": record at least 15 seconds, send it, then delete it from the phone.
import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
  useAudioRecorderState,
} from 'expo-audio';
import { File } from 'expo-file-system';
import { Link, useRouter } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useReducedMotion, useSharedValue, withTiming } from 'react-native-reanimated';

import { sendVoice } from '../../../api';
import { Backdrop, BackButton } from '../../components/auth';
import { useSession } from '../../session';
import Character from '../../components/talk/Character';
import Glow from '../../components/talk/Glow';
import { fonts, sizes, theme } from '../../theme';

const MINIMUM_SECONDS = 15;
// made once, outside the screen, so the recorder is not rebuilt on every update
const OPTIONS = { ...RecordingPresets.HIGH_QUALITY, isMeteringEnabled: true }; // .m4a

function deleteFile(uri) {
  if (!uri) return;
  try {
    new File(uri).delete();
  } catch {
    // already gone
  }
}

// microphone level in decibels (about -160 silent, 0 very loud) to 0..1
const loudness = (db) => Math.min(1, Math.max(0, ((db ?? -160) + 50) / 40));

const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;

function BigButton({ label, onPress, disabled }) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: !!disabled }}
      style={[S.big, disabled && S.bigOff]}
    >
      <Text style={[S.bigText, disabled && { color: theme.muted }]}>{label}</Text>
    </Pressable>
  );
}

export default function Talk() {
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { mother } = useSession();

  // no saved login: start screen (checked before she records anything)
  useEffect(() => {
    if (!mother) SecureStore.getItemAsync('motherId').then((id) => !id && router.replace('/'));
  }, [mother, router]);
  const reduceMotion = useReducedMotion();
  const recorder = useAudioRecorder(OPTIONS);
  const recorderState = useAudioRecorderState(recorder, 80);

  // idle, recording, paused, sending, failed, sent, unclear
  const [phase, setPhase] = useState('idle');
  const [millis, setMillis] = useState(0);
  const [message, setMessage] = useState(null);
  const [checkInEarly, setCheckInEarly] = useState(false);
  const level = useSharedValue(0);
  const smoothed = useRef(0);
  const fileUri = useRef(null);
  const stopped = useRef(false); // the recording is finished and saved to the file
  const busy = useRef(false); // stops a double tap starting two actions

  const recording = phase === 'recording';
  const seconds = Math.floor(millis / 1000);
  const longEnough = seconds >= MINIMUM_SECONDS;

  // follow the timer and the voice level while recording
  useEffect(() => {
    if (recording) setMillis(recorderState.durationMillis);
    const target = recording ? loudness(recorderState.metering) : 0;
    // rise quickly, fall slowly, so the glow does not flicker
    const speed = target > smoothed.current ? 0.5 : 0.2;
    smoothed.current += (target - smoothed.current) * speed;
    level.value = withTiming(smoothed.current, { duration: 80 });
  }, [recording, recorderState, level]);

  // leaving the screen: remove any recording that was not sent
  useEffect(() => () => deleteFile(fileUri.current), []);

  const once = async (action) => {
    if (busy.current) return;
    busy.current = true;
    try {
      await action();
    } finally {
      busy.current = false;
    }
  };

  const start = () =>
    once(async () => {
      setMessage(null);
      try {
        if (phase === 'paused') {
          recorder.record(); // carry on from where she stopped
        } else {
          const { granted } = await requestRecordingPermissionsAsync();
          if (!granted) {
            setMessage(t('talk.noMic'));
            return;
          }
          await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
          await recorder.prepareToRecordAsync();
          fileUri.current = recorder.uri;
          stopped.current = false;
          setMillis(0);
          recorder.record();
        }
        setPhase('recording');
      } catch {
        setMessage(t('talk.noRecord'));
      }
    });

  const stop = () =>
    once(async () => {
      recorder.pause();
      setPhase('paused');
    });

  const send = () =>
    once(async () => {
      setPhase('sending');
      setMessage(null);
      try {
        if (!stopped.current) {
          await recorder.stop();
          stopped.current = true;
          fileUri.current = recorder.uri;
          await setAudioModeAsync({ allowsRecording: false });
        }
        // her own saved id only (no fake id): without one she goes back to the start screen
        const motherId = mother?.id || (await SecureStore.getItemAsync('motherId'));
        if (!motherId) {
          deleteFile(fileUri.current); // never keep a recording we cannot send
          fileUri.current = null;
          setPhase('idle');
          router.replace('/');
          return;
        }
        const result = await sendVoice(motherId, fileUri.current);
        deleteFile(fileUri.current); // uploaded, so the phone keeps nothing
        fileUri.current = null;
        setCheckInEarly(!!result.checkin_early);
        setPhase(result.usable ? 'sent' : 'unclear');
      } catch {
        setPhase('failed'); // keep the file so she can try again
      }
    });

  const again = () => {
    setMillis(0);
    setPhase('idle');
  };

  let hint = null;
  if (!longEnough) hint = t('talk.keepGoing', { count: MINIMUM_SECONDS - seconds });

  return (
    <View style={{ flex: 1, backgroundColor: theme.ground }}>
      <Backdrop />
      <View style={{ paddingTop: insets.top + 4, paddingHorizontal: sizes.screenPadding - 2 }}>
        <BackButton />
      </View>
      <ScrollView contentContainerStyle={S.page}>
        <Text style={S.demo}>DEMO / SYNTHETIC DATA</Text>
        <Text accessibilityRole="header" style={S.question}>
          {t('talk.question')}
        </Text>

        <View style={S.stage}>
          <Glow level={level} reduceMotion={reduceMotion} />
          <Character level={level} listening={recording} reduceMotion={reduceMotion} />
        </View>

        {phase === 'sending' ? (
          <View style={S.center}>
            <ActivityIndicator size="large" color={theme.accent} accessibilityLabel={t('talk.sending')} />
            <Text style={S.body}>{t('talk.sending')}</Text>
          </View>
        ) : null}

        {phase === 'sent' || phase === 'unclear' ? (
          <View style={S.block}>
            <Text accessibilityLiveRegion="polite" style={S.result}>
              {t(phase === 'sent' ? 'talk.sent' : 'talk.unclear')}
            </Text>
            {phase === 'unclear' ? <BigButton label={t('talk.again')} onPress={again} /> : null}
            {checkInEarly ? (
              <Link href="/mother/checkin" style={S.link}>
                {t('talk.checkin')}
              </Link>
            ) : null}
          </View>
        ) : null}

        {phase === 'idle' || phase === 'recording' || phase === 'paused' ? (
          <View style={S.block}>
            <Text accessibilityLabel={t('talk.timer', { count: seconds })} style={S.timer}>
              {clock(seconds)}
            </Text>
            {recording ? (
              <BigButton label={t('talk.stop')} onPress={stop} />
            ) : (
              <BigButton label={t(phase === 'paused' ? 'talk.continue' : 'talk.start')} onPress={start} />
            )}
            <BigButton label={t('talk.send')} onPress={send} disabled={!longEnough} />
            {hint ? <Text style={S.body}>{hint}</Text> : null}
          </View>
        ) : null}

        {phase === 'failed' ? (
          <View style={S.block}>
            <Text accessibilityLiveRegion="polite" style={S.problem}>
              {t('talk.failed')}
            </Text>
            <BigButton label={t('talk.retry')} onPress={send} />
          </View>
        ) : null}

        {message ? (
          <View style={S.center}>
            <Text accessibilityLiveRegion="polite" style={S.problem}>
              {message}
            </Text>
            <Link href="/mother/diary?entry=write" style={S.link}>
              {t('talk.diary')}
            </Link>
          </View>
        ) : null}

        <Text style={S.footer}>{t('talk.footer')}</Text>
      </ScrollView>
    </View>
  );
}

// Styles come from theme.js (plum and teal on ivory).
const S = StyleSheet.create({
  page: { alignItems: 'center', gap: 16, padding: sizes.screenPadding, paddingBottom: 48 },
  demo: { borderRadius: 999, backgroundColor: '#FBEFC8', color: '#6B4E00', paddingHorizontal: 12, paddingVertical: 4, fontSize: 11, fontFamily: fonts.bold, overflow: 'hidden' },
  question: { textAlign: 'center', fontFamily: fonts.display, fontSize: 28, lineHeight: 34, color: theme.ink },
  stage: { height: 384, width: '100%', alignItems: 'center', justifyContent: 'center' },
  center: { alignItems: 'center', gap: 8 },
  block: { width: '100%', alignItems: 'center', gap: 12 },
  body: { fontSize: 16, color: theme.muted, textAlign: 'center' },
  result: { textAlign: 'center', fontSize: 20, fontFamily: fonts.bold, color: theme.accent },
  problem: { textAlign: 'center', fontSize: 16, fontFamily: fonts.bold, color: theme.primary },
  link: { padding: 12, fontSize: 17, color: theme.accent, textDecorationLine: 'underline' },
  timer: { fontFamily: fonts.display, fontSize: 40, color: theme.ink },
  footer: { textAlign: 'center', fontSize: 13, color: theme.muted },
  big: { width: '100%', height: sizes.button, borderRadius: sizes.pill, backgroundColor: theme.primary, alignItems: 'center', justifyContent: 'center' },
  bigOff: { backgroundColor: theme.border },
  bigText: { fontSize: 17, fontFamily: fonts.bold, color: theme.onPrimary },
});
