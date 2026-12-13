// "Talk to her": record at least 15 seconds, send it, then delete it from the phone.
import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
} from 'expo-audio';
import { File } from 'expo-file-system';
import { Link, useFocusEffect, useRouter } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useReducedMotion, useSharedValue } from 'react-native-reanimated';

import { sendVoice } from '../../../api';
import { Backdrop, BackButton } from '../../components/auth';
import { useSession } from '../../session';
import { SendProblem } from '../../components/SendProblem';
import { Icon } from '../../components/Moments';
import { MayaPortrait } from '../../components/Maya';
import { emptyWave, VoiceWave } from '../../components/talk/Glow';
import { isMayaMuted, MAYA_TEXT, playMaya, setMayaBlocked, setMayaMuted, stopMaya } from '../../mayaVoice';
import { fonts, sizes, theme } from '../../theme';
import en from '../../locales/en.json';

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

// Which recorded Maya line goes with a reply. Recordings only, never text-to-speech here.
const REPLY_AUDIO = { reply_help: 'help', reply_unclear: 'unclear' };   // every other reply: 'accepted'

// What went wrong when sending, in plain words. Only a real network failure may say "connection".
const WORDS = {
  network: "Couldn't reach the server. Check your connection.",
  recording: 'Something went wrong saving your recording. Please try again.',
  server: 'The server had a problem. Please try again.',
};
function whatWentWrong(error) {
  if (error?.kind === 'recording') return 'recording';          // the recorder or the file (see finishRecording)
  if (typeof error?.status === 'number') return error.status >= 500 ? 'server' : 'recording'; // 4xx: the server could not use the file
  return 'network';                                              // fetch itself failed: no answer at all
}

// microphone level in decibels (about -160 silent, 0 very loud) to 0..1
const loudness = (db) => Number.isFinite(db) ? Math.pow(Math.min(1, Math.max(0, (db + 52) / 40)), .8) : 0;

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
  const { mother, notice } = useSession();

  // no saved login: start screen (checked before she records anything)
  useEffect(() => {
    if (!mother) SecureStore.getItemAsync('motherId').then((id) => !id && router.replace('/'));
  }, [mother, router]);
  const reduceMotion = useReducedMotion();
  const recorder = useAudioRecorder(OPTIONS);


  // idle, recording, paused, sending, failed, sent, unclear
  const [phase, setPhase] = useState('idle');
  const [millis, setMillis] = useState(0);
  const [message, setMessage] = useState(null);
  const [problem, setProblem] = useState(null); // { error } when the clip could not be sent
  const [checkInEarly, setCheckInEarly] = useState(false);
  const [replyText, setReplyText] = useState(null); // Maya's reply card; stays until she records again or leaves
  // Maya's scripted line: fixed recordings only, no AI. keys are clip names in mayaVoice.js.
  const [line, setLine] = useState({ id: 1, keys: ['open'] });
  const [readAloud, setReadAloud] = useState(!isMayaMuted()); // she can mute Maya
  const spokenId = useRef(0); // the last line Maya has started to say, so she never repeats it
  const level = useSharedValue(0);
  const samples = useSharedValue(emptyWave());
  const fileUri = useRef(null);
  const stopped = useRef(false); // the recording is finished and saved to the file
  const busy = useRef(false); // stops a double tap starting two actions

  const recording = phase === 'recording';
  const seconds = Math.floor(millis / 1000);
  const longEnough = seconds >= MINIMUM_SECONDS;

  // Poll native metering without re-rendering the screen on each audio sample.
  useEffect(() => {
    if (!recording) { level.value = 0; samples.value = emptyWave(); return; }
    let lastSecond = -1;
    const tick = () => {
      try {
        const status = recorder.getStatus();
        const duration = status.durationMillis || 0;
        const second = Math.floor(duration / 1000);
        if (second !== lastSecond) { lastSecond = second; setMillis(duration); }
        const value = status.isRecording ? loudness(status.metering) : 0;
        level.value = value;
        samples.value = [...samples.value.slice(1), value];
        if (status.mediaServicesDidReset || (!status.isRecording && duration > 0)) {
          setPhase('paused');
        }
      } catch { level.value = 0; setPhase('paused'); }
    };
    const timer = setInterval(tick, 60);
    return () => { clearInterval(timer); level.value = 0; };
  }, [recording, recorder, level, samples]);

  useEffect(() => () => {
    void (async () => {
      try { if (fileUri.current && !stopped.current) await recorder.stop(); } catch {}
      deleteFile(fileUri.current);
    })();
  }, [recorder]);

  // Maya says her line. She stays silent while recording is in progress (recording or paused),
  // and leaving the screen or starting to record stops her at once.
  const quiet = phase === 'recording' || phase === 'paused' || phase === 'sending';
  useEffect(() => { setMayaBlocked(quiet); }, [quiet]); // blocked: nothing plays, and anything playing stops
  useEffect(() => { setMayaMuted(!readAloud); }, [readAloud]);
  const [focused, setFocused] = useState(false); // she hears Maya only while this screen is in front
  useFocusEffect(useCallback(() => { setFocused(true); return () => { setFocused(false); stopMaya(); }; }, []));
  useEffect(() => {
    if (!focused || !readAloud || quiet || !line.keys.length || spokenId.current === line.id) return;
    // 'accepted' belongs to a successful send only: never on load, Stop, Pause or Continue
    if (line.keys.includes('accepted') && phase !== 'sent') {
      console.warn('[talk] maya line blocked', 'accepted', phase);
      spokenId.current = line.id;
      return;
    }
    spokenId.current = line.id;
    line.keys.forEach((key) => console.warn('[talk] maya line', key, phase));
    void playMaya(line.keys); // two keys play in order, e.g. accepted then checkin
  }, [line, readAloud, quiet, focused, phase]);
  // a leftover 'accepted' line (text and all) is cleared the moment she is recording again
  useEffect(() => {
    if (phase !== 'sent' && line.keys.includes('accepted')) setLine((old) => ({ id: old.id, keys: [] }));
  }, [phase, line]);
  useEffect(() => () => { setMayaBlocked(false); stopMaya(); }, []); // unmount

  const say = (...keys) => setLine((old) => ({ id: old.id + 1, keys }));
  const toggleReadAloud = () => {
    if (!readAloud) spokenId.current = 0; // turning her back on: say the current line again
    setReadAloud((on) => !on);
  };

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
      setReplyText(null);
      stopMaya(); // Maya is quiet before any recording begins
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
      try {
        setMillis(recorder.getStatus().durationMillis);
        recorder.pause();
        level.value = 0;
      } catch { setMessage(t('talk.noRecord')); return; }
      setPhase('paused');
    });

  // Fully finish the recording before anything is uploaded: stop it (even when it is only paused), take the final
  // file from the recorder, and check the file is really there and not empty. Throws kind 'recording' if not.
  const finishRecording = async () => {
    if (!stopped.current) {
      try {
        await recorder.stop();                  // a paused recording is still open until it is stopped
      } catch (error) {
        console.warn('[talk] stop failed', error);   // the file check below decides whether we can still go on
      }
      stopped.current = true;
      try { await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }); } catch {}
    }
    const uri = recorder.uri || fileUri.current;
    let size = 0;
    try { size = uri ? new File(uri).size ?? 0 : 0; } catch (error) { console.warn('[talk] file check failed', error); }
    if (!(size > 0)) {
      const problem = new Error('recording file is missing or empty');
      problem.kind = 'recording';
      throw problem;
    }
    fileUri.current = uri;
  };

  const send = () =>
    once(async () => {
      if (!longEnough) return;
      setPhase('sending');
      setMessage(null);
      try {
        await finishRecording();
        // her own saved id only (no fake id): without one she goes back to the start screen
        const motherId = mother?.id || (await SecureStore.getItemAsync('motherId'));
        const token = mother?.token || (await SecureStore.getItemAsync('motherToken'));
        if (!motherId || !token) {
          deleteFile(fileUri.current); // never keep a recording we cannot send
          fileUri.current = null;
          setPhase('idle');
          setProblem({ error: { status: 401 } }); // no saved login: only signing in can fix it
          return;
        }
        const result = await sendVoice(motherId, fileUri.current, false, 'talk', true, token);
        deleteFile(fileUri.current); // uploaded, so the phone keeps nothing
        console.warn('[talk] response', { usable: result.usable, heard: result.heard, reply_key: result.reply_key }); // no text, only the key
        fileUri.current = null;
        setCheckInEarly(!!result.checkin_early);
        // her spoken words matched an emergency phrase: the same safety response the diary uses (banner + Help screen)
        if (result.screen) notice(result);
        if (result.screen === 'emergency') { setPhase('sent'); router.push('/mother/emergency'); return; }
        if (result.suggested_care?.kind === 'clinic_list') { setPhase('sent'); router.push('/mother/find-care'); return; }
        const reply = result.usable && result.heard ? await approvedReply(result.reply_key, motherId) : null;
        // the approved canned text only (never her words): what was looked up, and why the card shows or not
        console.warn('[talk] reply text', reply, { usable: result.usable, heard: result.heard, keyKnown: reply !== null, showCard: !!reply });
        if (reply) {
          // heard, with an approved reply: show it and play the matching recorded line
          setReplyText(reply);
          say(REPLY_AUDIO[result.reply_key] || 'accepted', ...(result.checkin_early ? ['checkin'] : []));
        } else if (result.usable) say('accepted', ...(result.checkin_early ? ['checkin'] : []));
        else say(result.abstain_reason === 'duration_under_15s' ? 'short' : 'unclear');
        setPhase(result.usable ? 'sent' : 'unclear');
      } catch (error) {
        console.warn('[talk] send failed', error);        // shows in the Expo terminal
        setLine((old) => ({ id: old.id, keys: [] }));      // Maya's recorded "check your connection" line is only for a network failure
        setMessage(WORDS[whatWentWrong(error)]);
        setPhase('failed'); // keep the file so she can try again
        setProblem({ error });
      }
    });

  // The approved reply for a key the server sent, or null. A key that is not in talk.replies is never shown.
  // Some replies have two versions: pick one at random, never the same one twice in a row. The last one shown is
  // remembered on this phone only (per mother); the server never learns which version she saw.
  const approvedReply = async (key, motherId) => {
    // read straight from en.json, so the phone's language setting or an i18n lookup can never swap it for another line
    const list = en.talk.replies;
    if (typeof key !== 'string' || !list || !Object.prototype.hasOwnProperty.call(list, key)) return null;
    const versions = Array.isArray(list[key]) ? list[key].filter((text) => typeof text === 'string' && text) : [];
    if (!versions.length) return null;
    if (versions.length === 1) return versions[0];
    const memory = `lastReply_${motherId}_${key}`;
    let last = -1;
    try { last = Number(await SecureStore.getItemAsync(memory)); } catch { last = -1; }
    const choices = versions.map((_, i) => i).filter((i) => i !== last);
    const pick = choices[Math.floor(Math.random() * choices.length)];
    try { await SecureStore.setItemAsync(memory, String(pick)); } catch { /* the next pick may repeat; nothing breaks */ }
    return versions[pick];
  };

  const again = () => {
    setReplyText(null);
    setLine((old) => ({ id: old.id, keys: [] })); // clear the line; nothing is said
    setMillis(0);
    setPhase('idle');
  };

  let hint = null;
  if (!longEnough) hint = t('talk.keepGoing', { count: MINIMUM_SECONDS - seconds });

  return (
    <View style={{ flex: 1, backgroundColor: theme.ground }}>
      <Backdrop />
      <SendProblem visible={!!problem} error={problem?.error} onRetry={send} onClose={() => setProblem(null)} />
      <View style={{ paddingTop: insets.top + 4, paddingHorizontal: sizes.screenPadding - 2 }}>
        <BackButton />
      </View>
      <ScrollView contentContainerStyle={S.page}>
        <Text accessibilityRole="header" style={S.question}>
          {t('talk.question')}
        </Text>
        <Text style={S.body}>{t('talk.guide')}</Text>

        <View style={S.stage}>
          <Text accessibilityLiveRegion="polite" style={S.recordingLabel}>{recording ? 'RECORDING' : phase === 'paused' ? 'PAUSED' : 'YOUR VOICE, YOUR SPACE'}</Text>
          <MayaPortrait style={S.maya} /><VoiceWave samples={samples} reduceMotion={reduceMotion} />
        </View>

        {/* Maya's reply card: right under her portrait, above the buttons, so it is seen without scrolling */}
        {replyText && (phase === 'sent' || phase === 'unclear') ? (
          <View style={S.bubble} accessibilityLiveRegion="polite">
            <Text style={S.name}>Maya</Text>
            <Text style={S.line}>{replyText}</Text>
          </View>
        ) : null}

        {/* the reply card shows the words, so the top bubble is hidden then (the recorded audio still plays) */}
        {line.keys.length && !replyText && !(line.keys.includes('accepted') && phase !== 'sent') ? (
          <View style={S.bubble}>
            <Text style={S.name}>Maya</Text>
            {line.keys.map((key) => (
              <Text key={key} accessibilityLiveRegion="polite" style={S.line}>{MAYA_TEXT[key]}</Text>
            ))}
          </View>
        ) : null}
        <Pressable accessibilityRole="button" accessibilityState={{ selected: readAloud }} onPress={toggleReadAloud} style={S.listen}>
          <Icon name={readAloud ? 'mute' : 'speaker'} size={17} color={theme.accent} />
          <Text style={S.listenText}>{t(readAloud ? 'moments.stopMaya' : 'moments.hearMaya')}</Text>
        </Pressable>

        {phase === 'sending' ? (
          <View style={S.center}>
            <ActivityIndicator size="large" color={theme.accent} accessibilityLabel={t('talk.listening')} />
            <Text accessibilityLiveRegion="polite" style={S.body}>{t('talk.listening')}</Text>
          </View>
        ) : null}

        {phase === 'sent' || phase === 'unclear' ? (
          <View style={S.block}>
            {phase === 'unclear' ? <BigButton label={t('talk.again')} onPress={again} /> : null}
            {checkInEarly ? (
              <Link href="/mother/checkin" style={S.link}>
                {t('talk.checkinLink')}
              </Link>
            ) : null}
          </View>
        ) : null}

        {phase === 'failed' ? (
          <View style={S.block}>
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
      {/* the record controls stay pinned, so Start is always on screen */}
      {phase === 'idle' || phase === 'recording' || phase === 'paused' ? (
        <View style={[S.pinned, { paddingBottom: Math.max(insets.bottom, 12) }]}>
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
    </View>
  );
}

// Styles come from theme.js (plum and teal on ivory).
const S = StyleSheet.create({
  page: { alignItems: 'center', gap: 12, padding: sizes.screenPadding, paddingBottom: 16 },
  demo: { borderRadius: 999, backgroundColor: '#FBEFC8', color: '#6B4E00', paddingHorizontal: 12, paddingVertical: 4, fontSize: 11, fontFamily: fonts.bold, overflow: 'hidden' },
  question: { textAlign: 'center', fontFamily: fonts.display, fontSize: 28, lineHeight: 34, color: theme.ink },
  recordingLabel: { color: '#875376', fontSize: 11, letterSpacing: 1.6, fontFamily: fonts.bold, marginBottom: 8 },
  stage: { minHeight: 360, width: '100%', alignItems: 'center', justifyContent: 'center' },
  maya: { width: 270, height: 300 },
  center: { alignItems: 'center', gap: 8 },
  pinned: { width: '100%', alignItems: 'center', gap: 8, paddingTop: 8, paddingHorizontal: sizes.screenPadding },
  block: { width: '100%', alignItems: 'center', gap: 12 },
  body: { fontSize: 16, color: theme.muted, textAlign: 'center' },
  bubble: { width: '100%', gap: 4, padding: 16, borderRadius: sizes.radius, borderWidth: 1, borderColor: theme.border, backgroundColor: theme.card },
  name: { fontSize: 13, fontFamily: fonts.bold, color: theme.accent },
  line: { fontSize: 19, lineHeight: 26, fontFamily: fonts.display, color: theme.ink },
  listen: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 48, paddingHorizontal: 12 },
  listenText: { fontSize: 15, fontFamily: fonts.bold, color: theme.accent },
  problem: { textAlign: 'center', fontSize: 16, fontFamily: fonts.bold, color: theme.primary },
  link: { padding: 12, fontSize: 17, color: theme.accent, textDecorationLine: 'underline' },
  timer: { fontFamily: fonts.display, fontSize: 40, color: theme.ink },
  footer: { textAlign: 'center', fontSize: 13, color: theme.muted },
  big: { width: '100%', height: sizes.button, borderRadius: sizes.pill, backgroundColor: theme.primary, alignItems: 'center', justifyContent: 'center' },
  bigOff: { backgroundColor: theme.border },
  bigText: { fontSize: 17, fontFamily: fonts.bold, color: theme.onPrimary },
});
