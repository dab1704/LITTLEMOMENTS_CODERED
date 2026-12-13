import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { AccessibilityInfo, AppState, BackHandler, Platform, StyleSheet, Text, View } from 'react-native';
import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import { File } from 'expo-file-system';
import { useTranslation } from 'react-i18next';
import Svg, { ClipPath, Defs, G, Image as SvgImage, LinearGradient, RadialGradient, Path, Rect, Stop } from 'react-native-svg';
import { useAppearance } from '../appearance';
import { Action } from './Moments';
import { sendVoice } from '../../api';
import { SendProblem } from './SendProblem';
import { setMayaBlocked, stopMaya } from '../mayaVoice';
import { Background, Button, Message, Screen, ui } from './Screen';
import { fonts, theme } from '../theme';

const length = 45;
const defaultMinimum = 15;
const quietTrace = Array(length).fill(0.05);
const options = { ...RecordingPresets.HIGH_QUALITY, isMeteringEnabled: true };

function clock(seconds) {
  return [Math.floor(seconds / 60), seconds % 60].map(part => String(part).padStart(2, '0')).join(':');
}

function remove(uri) {
  try {
    if (Platform.OS === 'web') URL.revokeObjectURL(uri);
    else {
      const file = new File(uri);
      if (file.exists) file.delete();
    }
  } catch {
    // The OS can already have cleared a cached recording.
  }
}

const orbTextures = { light: require('../../assets/moments/orb-cloud-light.png') };

function contour(cx, cy, radius, phase, level) {
  const steps = 72;
  const points = Array.from({ length: steps + 1 }, (_, index) => {
    const angle = index / steps * Math.PI * 2;
    const ripple = 1 + (.026 + .08 * level) * Math.sin(angle * 3 - phase)
      + .021 * Math.cos(angle * 5 + phase * 1.2);
    return `${(cx + Math.cos(angle) * radius * ripple).toFixed(1)} ${(cy + Math.sin(angle) * radius * ripple).toFixed(1)}`;
  });
  return `M${points.join(' L')} Z`;
}

function waveBand(trace, width, center, reach, phase) {
  const points = trace.map((sample, index) => {
    const progress = index / (trace.length - 1);
    const undulation = .73 + .21 * Math.sin(progress * Math.PI * 4 + phase);
    return `${(progress * width).toFixed(1)} ${(center + reach * undulation * (.74 + sample * .38)).toFixed(1)}`;
  });
  return `M${points.join(' L')}`;
}

function Trace({ trace, active, reduced, width, height }) {
  const { mode } = useAppearance();
    const prefix = `orb-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;
  const [phase, setPhase] = useState(0);

  useEffect(() => {
    if (reduced || !active) return;
    const beganAt = Date.now();
    const tick = setInterval(() => setPhase((Date.now() - beganAt) / 1300), 65);
    return () => clearInterval(tick);
  }, [active, reduced]);

  const time = reduced ? 0 : phase;
  const level = active && !reduced
    ? trace.at(-1) * .36 + trace.at(-2) * .29 + trace.at(-3) * .22 + trace.at(-4) * .13
    : 0;
  const span = Math.min(width, height * .7, 690);
  const x = width / 2;
  const y = height * .49;
  const radius = span * (.24 + .18 * level);
  const shape = contour(x, y, radius, time, level);
  const texture = radius * 2.3;
  const paint = name => `url(#${prefix}-${name})`;
  const hasWave = active && !reduced;
  const waveColor = theme.primary;

  return <View style={StyleSheet.absoluteFill} accessibilityElementsHidden importantForAccessibility="no-hide-descendants" pointerEvents="none">
    <Svg width="100%" height="100%" viewBox={`0 0 ${width} ${height}`} accessible={false}>
      <Defs>
        <ClipPath id={`${prefix}-silhouette`}><Path d={shape} /></ClipPath>
        <RadialGradient id={`${prefix}-halo`} cx="50%" cy="50%" rx="50%" ry="50%">
          <Stop offset="10%" stopColor={'#8FBDB7'} stopOpacity={.64} />
          <Stop offset="52%" stopColor={'#B9D6D2'} stopOpacity={.23 + .33 * level} />
          <Stop offset="80%" stopColor={'#DCE9E6'} stopOpacity={.16 + .10 * level} />
          <Stop offset="100%" stopColor={'#DCE9E6'} stopOpacity={0} />
        </RadialGradient>
        <RadialGradient id={`${prefix}-depth`} cx="38%" cy="32%" rx="77%" ry="76%">
          <Stop offset="0%" stopColor="#FFF4F2" stopOpacity={.2} />
          <Stop offset="64%" stopColor={'#5A3447'} stopOpacity={0} />
          <Stop offset="94%" stopColor={'#7A5568'} stopOpacity={.30} />
          <Stop offset="100%" stopColor="#F4AFE4" stopOpacity={.08} />
        </RadialGradient>
        <LinearGradient id={`${prefix}-rim`} x1="12%" y1="0%" x2="83%" y2="100%">
          <Stop offset="0%" stopColor="#FFFFFF" /><Stop offset="34%" stopColor="#FFE4F8" />
          <Stop offset="66%" stopColor={'#7FB0AA'} /><Stop offset="100%" stopColor="#FFF3DB" />
        </LinearGradient>
        <LinearGradient id={`${prefix}-wave`}>
          <Stop offset="0%" stopColor={waveColor} stopOpacity={.12} />
          <Stop offset="24%" stopColor={waveColor} stopOpacity={.74} />
          <Stop offset="74%" stopColor={waveColor} stopOpacity={.8} />
          <Stop offset="100%" stopColor={waveColor} stopOpacity={.15} />
        </LinearGradient>
      </Defs>
      <Rect x={x - span * .91} y={y - span} width={span * 1.82} height={span * 2} fill={paint('halo')} />
      {hasWave && [-1, 1].map(direction => <G key={direction}>
        {[.67, .87, 1.05].map((band, index) => <Path key={band}
          d={waveBand(trace, width, y, direction * span * band * (.22 + .30 * level), time + index * .43)}
          fill="none" stroke={paint('wave')} strokeWidth={index === 1 ? 1.4 : .75}
          opacity={(.13 + .60 * level) * (1 - index * .15)} />)}
      </G>)}
      {[22, 12, 5].map((stroke, index) => <Path key={stroke} d={shape} fill="none"
        stroke={paint('rim')} strokeWidth={stroke} opacity={.07 + index * .054} />)}
      <Path d={shape} fill={'#DCE9E6'} />
      <G clipPath={paint('silhouette')}>
        <SvgImage href={orbTextures[mode]} width={texture} height={texture}
          x={x - texture / 2 + 3 * Math.sin(time * .83)} y={y - texture / 2 + 3 * Math.sin(time)}
          rotation={(3 + 8 * level) * Math.sin(time * .7)} originX={x} originY={y} />
        <Path d={shape} fill={paint('depth')} />
        <Path d={shape} fill="none" stroke={paint('rim')} strokeWidth="6" opacity={.33} />
      </G>
      <Path testID="voice-orb-contour" d={shape} fill="none" stroke={paint('rim')} strokeWidth="1.6" />
      {hasWave && trace.map((sample, index) => {
        const bar = 2 + sample * span * .22;
        const position = index / (trace.length - 1);
        const opacity = .27 + .66 * Math.sin(position * Math.PI * .78);
        return <Rect key={index} testID={index === trace.length - 1 ? 'latest-wave-bar' : undefined}
          x={4 + position * (width - 9)} y={y - bar / 2} width="2" height={bar} rx="1"
          fill={theme.primary} opacity={opacity} />;
      })}
    </Svg>
  </View>;
}

// The optional props let the welcome flow reuse this screen with its own words: title, description,
// guide, backLabel ("Not now"), unclearText, and onUnusable (called when a clip could not be used).
// Local mode (the baby diary): pass onRecorded({ uri, seconds }) and minimumSeconds={0}. The finished recording
// is handed to the caller at once. Nothing is sent from here, and the caller owns (and deletes) the file.
export function VoiceRecorder({ motherId, motherToken, onBack, onSaved, onDone, title, description, guide, backLabel, unclearText, onUnusable, onRecorded, onDiscard, minimumSeconds = defaultMinimum }) {
  const { t } = useTranslation();
  const { palette } = useAppearance();
  const recorder = useAudioRecorder(options);
  const meter = useAudioRecorderState(recorder, 65);
  const [phase, setPhase] = useState('idle');
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [clip, setClip] = useState(null);
  const [issue, setIssue] = useState('');
  const [problem, setProblem] = useState(null); // { error } when the clip could not be sent
  const [reduced, setReduced] = useState(true);
  const [trace, setTrace] = useState(quietTrace);
  const lock = useRef(false);
  const pendingClip = useRef(null);
  const recording = phase === 'recording';
  // Maya is silent from the moment she starts until the recording is finished and sent
  const noMaya = ['starting', 'recording', 'stopping', 'sending'].includes(phase);
  useEffect(() => { setMayaBlocked(noMaya); }, [noMaya]);
  useEffect(() => () => setMayaBlocked(false), []);
  const busy = ['starting', 'stopping', 'sending'].includes(phase);
  const seconds = recording ? Math.floor(meter.durationMillis / 1000) : clip?.seconds ?? 0;
  const remaining = Math.max(0, minimumSeconds - seconds);
  const canStop = recording && meter.isRecording && remaining === 0;

  useEffect(() => {
    let active = true;
    AccessibilityInfo.isReduceMotionEnabled().then(value => { if (active) setReduced(value); }).catch(() => {});
    const listener = AccessibilityInfo.addEventListener('reduceMotionChanged', setReduced);
    return () => { active = false; listener.remove(); };
  }, []);

  useEffect(() => {
    if (!recording || reduced || typeof meter.metering !== 'number') return;
    const level = Math.max(0, Math.min(1, (meter.metering + 57) / 45));
    const frame = requestAnimationFrame(() => setTrace(values => [...values.slice(1), level]));
    return () => cancelAnimationFrame(frame);
  }, [meter.metering, meter.durationMillis, recording, reduced]);

  useEffect(() => () => {
    if (pendingClip.current) remove(pendingClip.current);
  }, []);

  const stop = useCallback(async (reason) => {
    if (lock.current || !recording) return;
    const status = recorder.getStatus();
    const recordedSeconds = Math.floor(status.durationMillis / 1000);
    const longEnough = recordedSeconds >= minimumSeconds;
    if (reason === 'finish' && (!status.isRecording || !longEnough)) return;
    lock.current = true;
    setPhase('stopping');

    try {
      if (status.isRecording) await recorder.stop();
      const uri = recorder.uri;
      if (!uri) throw new Error('No recording');
      if (reason === 'cancel' || !longEnough) {
        remove(uri);
        setTrace(quietTrace);
        setPhase('idle');
        if (reason !== 'cancel') setIssue(t('voice.tooShort'));
      } else if (onRecorded) {
        await onRecorded({ uri, seconds: recordedSeconds }); // local mode: the caller keeps it NOW (before this recorder is released); no review, no upload
      } else {
        pendingClip.current = uri;
        setClip({ uri, seconds: recordedSeconds });
        setPhase('review');
      }
    } catch {
      setIssue(t('voice.interrupted'));
      setPhase('idle');
    } finally {
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
      lock.current = false;
    }
  }, [recorder, recording, t, onRecorded, minimumSeconds]);

  useEffect(() => {
    const listener = AppState.addEventListener('change', state => {
      if (state === 'background' && recording) void stop('interrupted');
    });
    const back = BackHandler.addEventListener('hardwareBackPress', () => {
      if (recording) void stop('interrupted');
      else if (!busy && !clip) onBack();
      return true;
    });
    return () => { listener.remove(); back.remove(); };
  }, [recording, stop, busy, clip, onBack]);

  async function start() {
    if (lock.current) return;
    stopMaya(); // stop any clip at once, before the recording begins
    lock.current = true;
    setPhase('starting');
    setIssue('');
    try {
      const permission = await AudioModule.requestRecordingPermissionsAsync();
      if (!permission.granted) {
        setIssue(t('voice.permission'));
        setPhase('idle');
        return;
      }
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await recorder.prepareToRecordAsync();
      if (AppState.currentState === 'background') throw new Error('App backgrounded');
      setTrace(quietTrace);
      recorder.record();
      setPhase('recording');
    } catch {
      setPhase('idle');
      setIssue(t('voice.interrupted'));
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
    } finally {
      lock.current = false;
    }
  }

  function discard() {
    if (clip) remove(clip.uri);
    pendingClip.current = null;
    (onDiscard ?? onBack)(); // Discard can have its own handler (the welcome flow makes it silent)
  }

  async function submit() {
    if (lock.current || !clip || clip.seconds < minimumSeconds) return;
    lock.current = true;
    setPhase('sending');
    setIssue('');
    try {
      const result = await sendVoice(motherId, clip.uri, Platform.OS === 'web', 'talk', false, motherToken);
      if (typeof result?.usable !== 'boolean') throw new Error('Unexpected voice response');
      remove(clip.uri);
      pendingClip.current = null;
      if (!result.usable && !result.checkin_early) {
        setClip(null);
        setTrace(quietTrace);
        setIssue(unclearText ?? t('voice.unclear'));
        setPhase('idle');
        onUnusable?.();
        return;
      }
      onSaved(result.checkin_early === true, result.usable);
      onDone?.();
    } catch (error) {
      setPhase('review');
      setIssue(t('voice.uploadError'));
      setProblem({ error });
    } finally {
      lock.current = false;
    }
  }

  const label = recording ? t('voice.recording') : phase === 'stopping'
    ? t('voice.finishing') : clip ? t('voice.ready') : title ?? t('voice.title');

  return <View style={[styles.fill, { backgroundColor: palette.ground }]} onLayout={({ nativeEvent: { layout } }) => {
    setSize(previous => previous.width === layout.width && previous.height === layout.height ? previous : layout);
  }}>
    <Background start={theme.ground} end={theme.ground2} />
    <SendProblem visible={!!problem} error={problem?.error} onRetry={submit} onClose={() => setProblem(null)} />
    {size.width > 0 && size.height > 0 ? <Trace trace={trace} active={recording} reduced={reduced}
      width={size.width} height={size.height} /> : null}
    <Screen color="transparent" centerContent footer={<View style={ui.section}>
      {recording || phase === 'stopping' ? <>
        {remaining > 0 && recording ? <Text style={[styles.hint, { color: palette.quiet }]}>
          {t('voice.stopIn', { count: remaining })}
        </Text> : null}
        <Button mode="primary" label={t('voice.stop')} onPress={() => void stop('finish')} disabled={!canStop} busy={busy} />
        <Action secondary label={t('voice.cancel')} onPress={() => void stop('cancel')} disabled={busy} />
      </>
        : clip ? <>
          <Action label={busy ? t('voice.sending') : issue ? t('common.retry') : t('voice.send')} onPress={submit} busy={busy} />
          <Action secondary icon="trash" label={t('voice.discard')} onPress={discard} disabled={busy} />
        </>
          : <>
            <Action icon="mic" label={t('voice.start')} onPress={start} busy={busy} />
            <Action secondary label={backLabel ?? t('common.backToDiary')} onPress={onBack} disabled={busy} />
          </>}
    </View>}>
      <View style={styles.composition}>
        <Text accessibilityRole="header" accessibilityLiveRegion="polite" style={[styles.title, { color: palette.ink }]}>{label}</Text>
        {phase === 'idle' && !clip ? <>
          <Text style={[styles.hint, { color: palette.quiet }]}>{description ?? t('voice.description')}</Text>
          {guide !== null ? <Text style={[styles.hint, { color: palette.quiet }]}>{guide ?? t('voice.guide')}</Text> : null}
        </> : null}
        <Text accessibilityLabel={t('voice.elapsed', { count: seconds })} style={[styles.timer, { color: palette.ink }]}>{clock(seconds)}</Text>
        <View pointerEvents="none" style={{ height: Math.min(345, size.height * .44) }} />
        {!recording && phase !== 'stopping' ? <Text style={[styles.hint, { color: palette.quiet }]}>
          {t(clip ? 'moments.voiceReadyHint' : 'moments.voiceIdleHint')}
        </Text> : null}
        {issue ? <Message>{issue}</Message> : null}
      </View>
    </Screen>
  </View>;
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  composition: { alignItems: 'center', gap: 4 },
  title: { textAlign: 'center', fontFamily: fonts.display, fontSize: 30, marginTop: 7 },
  timer: { fontFamily: fonts.display, fontSize: 44, lineHeight: 49, fontVariant: ['tabular-nums'] },
  hint: { textAlign: 'center', fontSize: 14, lineHeight: 20 },
});
