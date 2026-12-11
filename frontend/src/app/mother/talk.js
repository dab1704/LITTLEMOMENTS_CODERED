// "Talk to her": record at least 15 seconds, send it, then delete it from the phone.
import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
  useAudioRecorderState,
} from 'expo-audio';
import { File } from 'expo-file-system';
import { Link, useLocalSearchParams } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, Pressable, ScrollView, Text, View } from 'react-native';
import { useReducedMotion, useSharedValue, withTiming } from 'react-native-reanimated';

import { sendVoice } from '../../../api';
import Character from '../../components/talk/Character';
import Glow from '../../components/talk/Glow';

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

function BigButton({ label, onPress, disabled, colour }) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: !!disabled }}
      className={`w-full items-center rounded-2xl p-5 ${disabled ? 'bg-slate-300' : colour}`}
    >
      <Text className="text-xl font-bold text-white">{label}</Text>
    </Pressable>
  );
}

export default function Talk() {
  const { t } = useTranslation();
  const params = useLocalSearchParams();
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
        // TODO: the link screen should save "motherId"; until then use a fake demo id
        const motherId =
          params.motherId || (await SecureStore.getItemAsync('motherId')) || 'DEMO-PHONE';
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
    <ScrollView className="flex-1 bg-white" contentContainerClassName="items-center gap-4 p-6 pb-12">
      <Text className="rounded-full bg-amber-200 px-3 py-1 text-xs font-bold text-amber-900">
        DEMO / SYNTHETIC DATA
      </Text>
      <Text accessibilityRole="header" className="text-center text-2xl font-bold text-slate-900">
        {t('talk.question')}
      </Text>

      <View className="h-96 w-full items-center justify-center">
        <Glow level={level} reduceMotion={reduceMotion} />
        <Character level={level} listening={recording} reduceMotion={reduceMotion} />
      </View>

      {phase === 'sending' ? (
        <View className="items-center gap-2">
          <ActivityIndicator size="large" color="#0F766E" accessibilityLabel={t('talk.sending')} />
          <Text className="text-base text-slate-600">{t('talk.sending')}</Text>
        </View>
      ) : null}

      {phase === 'sent' || phase === 'unclear' ? (
        <View className="w-full items-center gap-4">
          <Text accessibilityLiveRegion="polite" className="text-center text-xl font-semibold text-teal-800">
            {t(phase === 'sent' ? 'talk.sent' : 'talk.unclear')}
          </Text>
          {phase === 'unclear' ? <BigButton label={t('talk.again')} onPress={again} colour="bg-teal-700" /> : null}
          {checkInEarly ? (
            <Link href="/mother/checkin" className="p-3 text-lg text-teal-700 underline">
              {t('talk.checkin')}
            </Link>
          ) : null}
        </View>
      ) : null}

      {phase === 'idle' || phase === 'recording' || phase === 'paused' ? (
        <View className="w-full items-center gap-3">
          <Text accessibilityLabel={t('talk.timer', { count: seconds })} className="text-4xl font-bold text-slate-900">
            {clock(seconds)}
          </Text>
          {recording ? (
            <BigButton label={t('talk.stop')} onPress={stop} colour="bg-slate-800" />
          ) : (
            <BigButton label={t(phase === 'paused' ? 'talk.continue' : 'talk.start')} onPress={start} colour="bg-teal-700" />
          )}
          <BigButton label={t('talk.send')} onPress={send} disabled={!longEnough} colour="bg-teal-700" />
          {hint ? <Text className="text-base text-slate-600">{hint}</Text> : null}
        </View>
      ) : null}

      {phase === 'failed' ? (
        <View className="w-full items-center gap-3">
          <Text accessibilityLiveRegion="polite" className="text-center text-base text-red-700">
            {t('talk.failed')}
          </Text>
          <BigButton label={t('talk.retry')} onPress={send} colour="bg-teal-700" />
        </View>
      ) : null}

      {message ? (
        <View className="items-center">
          <Text accessibilityLiveRegion="polite" className="text-center text-base text-red-700">
            {message}
          </Text>
          <Link href="/mother/diary" className="p-3 text-lg text-teal-700 underline">
            {t('talk.diary')}
          </Link>
        </View>
      ) : null}

      <Text className="text-center text-sm text-slate-500">{t('talk.footer')}</Text>
    </ScrollView>
  );
}
