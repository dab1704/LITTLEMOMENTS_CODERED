import { ArtworkImage } from './ArtworkImage';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useEventListener } from 'expo';
import { VideoView, useVideoPlayer } from 'expo-video';
import { AccessibilityInfo, Animated, Image, Keyboard, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useTranslation } from 'react-i18next';
import Svg, { Defs, LinearGradient, Path, Stop } from 'react-native-svg';
import { useAppearance } from '../appearance';
import { Action, Icon } from './Moments';
import { Background, Message } from './Screen';
import { fonts, theme } from '../theme';

const grain = require('../../assets/moments/paper-grain.png');
const journalOpen = require('../../assets/moments/journal-plum-open.mp4');
const journalClose = require('../../assets/moments/journal-plum-close.mp4');
const journalPoster = require('../../assets/moments/journal-plum-poster.png');
const journalLast = require('../../assets/moments/journal-plum-last.png');
const lineHeight = 32;
const serif = fonts.display;

// the notebook page, in the app's plum and ivory
const paper = {
  light: { page: '#FBF8F3', ink: theme.ink, aside: theme.muted, line: '#CFC4C4', margin: '#C9A3B0', bottom: theme.ground2, ribbon: theme.primary },
};

function Bookmark({ color }) {
  return <View style={styles.bookmark} pointerEvents="none" accessible={false}>
    <Svg width="27" height="51" viewBox="0 0 27 51">
      <Defs><LinearGradient id="ribbonFold" x1="0%" y1="0%" x2="100%" y2="0%">
        <Stop offset="0%" stopColor="#241327" stopOpacity={.27} />
        <Stop offset="46%" stopColor="#FFFFFF" stopOpacity={.13} />
        <Stop offset="100%" stopColor="#250A2B" stopOpacity={.16} />
      </LinearGradient></Defs>
      <Path d="M4 1H26L25 47 15 42 5 49Z" fill="#39142D" opacity={.18} />
      <Path d="M2 0H25L24 46 14 40 3 47Z" fill={color} />
      <Path d="M2 0H25L24 46 14 40 3 47Z" fill="url(#ribbonFold)" />
      <Path d="M6 1 7 41M21 1 20 40" stroke="#FFE2D1" opacity={.35} strokeWidth=".65" strokeDasharray="2 2" />
    </Svg>
  </View>;
}

export function PaperDiary({ value, onChange, busy, onSave, onBack, error, safety, onHelp, closing, onClosed, draftStatus }) {
  const { t, i18n } = useTranslation();
  const { mode } = useAppearance();
  const sheet = paper[mode];
  const [viewport, setViewport] = useState(360);
  const [contentHeight, setContentHeight] = useState(0);
  const hasActiveSafety = !!safety?.active;
  const [opening, setOpening] = useState(hasActiveSafety ? 'finished' : 'checking');
  const [closeFilm, setCloseFilm] = useState(false);
  const onClosedRef = useRef(onClosed);
  onClosedRef.current = onClosed;
  useEffect(() => {
    if (!closing) return;
    let active = true;
    Keyboard.dismiss();
    AccessibilityInfo.isReduceMotionEnabled().then(reduced => {
      if (!active) return;
      if (reduced || hasActiveSafety) onClosedRef.current();
      else setCloseFilm(true);
    }).catch(() => { if (active) onClosedRef.current(); });
    return () => { active = false; };
  }, [closing, hasActiveSafety]);
  const dismiss = useCallback(() => setOpening('finished'), []);
  const showFilm = opening === 'playing' && !hasActiveSafety;
  const editorLocked = closing || (!hasActiveSafety && opening !== 'finished');
  useEffect(() => {
    let mounted = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .then(reduced => {
        if (!mounted) return;
        if (reduced || hasActiveSafety) dismiss();
        else setOpening(previous => previous === 'checking' ? 'playing' : previous);
      })
      .catch(dismiss);
    const changes = AccessibilityInfo.addEventListener('reduceMotionChanged', reduced => { if (reduced) dismiss(); });
    return () => { mounted = false; changes.remove(); };
  }, [dismiss, hasActiveSafety]);

  const date = new Intl.DateTimeFormat(i18n.language === 'kn' ? 'kn-IN' : 'en-IN', { dateStyle: 'full' }).format(new Date());
  const height = Math.max(contentHeight, 220, viewport - 82);
  const rowCount = Math.ceil(height / lineHeight);

  return <SafeAreaView style={[styles.root, { backgroundColor: sheet.page }]}>
    <View style={StyleSheet.absoluteFill} pointerEvents="none">
      <Background start={sheet.page} end={sheet.bottom} />
      <Image source={grain} resizeMode="repeat" style={[StyleSheet.absoluteFill, styles.grain]} />
      <View style={[styles.margin, { backgroundColor: sheet.margin }]} />
    </View>
    <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      aria-hidden={editorLocked} accessibilityElementsHidden={editorLocked} importantForAccessibility={editorLocked ? 'no-hide-descendants' : 'auto'} pointerEvents={editorLocked ? 'none' : 'auto'} style={styles.root}>
      <View style={styles.toolbar}>
        <Bookmark color={sheet.ribbon} />
        <Pressable accessibilityRole="button" accessibilityLabel={t('moments.today')} style={styles.toolbarButton}
          onPress={onBack} disabled={busy}>
          <Icon name="back" color={sheet.aside} size={18} />
          <Text style={[styles.toolbarText, { color: sheet.aside }]}>{t('moments.today')}</Text>
        </Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={t('diary.help')} style={styles.help} onPress={onHelp}>
          <Icon name="help" color={sheet.aside} size={22} />
        </Pressable>
      </View>
      {hasActiveSafety ? <View style={styles.safety}>
        <Message>{safety.message || t('emergency.reassurance')}</Message>
        <Action label={t('diary.help')} onPress={onHelp} />
      </View> : null}
      <ScrollView style={styles.root} keyboardDismissMode="on-drag" keyboardShouldPersistTaps="handled"
        onLayout={event => setViewport(event.nativeEvent.layout.height)}>
        <View style={styles.heading}>
          <Text accessibilityRole="header" style={[styles.title, { color: sheet.ink }]}>{t('moments.notebookHeader')}</Text>
          <Text style={[styles.date, { color: sheet.aside }]}>{date}</Text>
        </View>
        <View style={[styles.writingPage, { height }]}>
          <View style={StyleSheet.absoluteFill} pointerEvents="none" accessibilityElementsHidden>
            {Array.from({ length: rowCount }, (_, index) => <View key={index}
              style={[styles.rule, { top: (index + 1) * lineHeight - 3, backgroundColor: sheet.line }]} />)}
          </View>
          <TextInput accessibilityLabel={t('diary.noteLabel')} placeholder={t('diary.placeholder')}
            placeholderTextColor={sheet.aside} selectionColor={sheet.margin} multiline scrollEnabled={false}
            value={value} onChangeText={onChange} editable={!busy && !editorLocked}
            onContentSizeChange={event => setContentHeight(event.nativeEvent.contentSize.height)}
            textAlignVertical="top" style={[styles.writing, { color: sheet.ink, height },
              Platform.OS === 'web' && { outlineStyle: 'none', outlineWidth: 0 }]} />
        </View>
      </ScrollView>
      <View style={styles.footer}>
        {error ? <Message>{t('common.networkError')}</Message> : null}
        {draftStatus === 'error' ? <Text style={styles.draftError}>Could not save your draft on this device. Keep this screen open and try editing again.</Text> : null}
        {value.trim() && draftStatus !== 'error' ? <Text style={[styles.noteHint, { color: sheet.aside }]} accessibilityLiveRegion="polite">{draftStatus === 'saving' ? 'Saving draft…' : draftStatus === 'saved' ? 'Draft saved on this device' : ''}</Text> : null}
        {!value.trim() ? <Text style={[styles.noteHint, { color: sheet.aside }]}>{t('moments.emptyNote')}</Text> : null}
        <Action label={busy ? t('moments.sendingNote') : t('diary.send')} onPress={onSave} disabled={!value.trim() || editorLocked} busy={busy} />
      </View>
    </KeyboardAvoidingView>
    {opening === 'checking' && !hasActiveSafety ? <View style={[StyleSheet.absoluteFill, { backgroundColor: sheet.page }]} /> : null}
    {showFilm ? <JournalFilm onDone={dismiss} /> : null}
    {closeFilm ? <JournalFilm closing onDone={() => onClosedRef.current()} /> : null}
  </SafeAreaView>;
}

function JournalFilm({ closing = false, onDone }) {
  const { t } = useTranslation();
  const [ready, setReady] = useState(false);
  const opacity = useRef(new Animated.Value(closing ? 0 : 1)).current;
  const done = useRef(false);
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;
  const player = useVideoPlayer(closing ? journalClose : journalOpen, instance => {
    instance.muted = true;
    instance.timeUpdateEventInterval = .033;
    if (Platform.OS !== 'web') instance.play();
  });
  const finish = useCallback(() => {
    if (done.current) return;
    done.current = true;
    if (closing) { onDoneRef.current(); return; }
    Animated.timing(opacity, { toValue: 0, duration: 220, useNativeDriver: Platform.OS !== 'web' }).start(({ finished }) => { if (finished) onDoneRef.current(); });
  }, [closing, opacity]);
  useEventListener(player, 'playToEnd', finish);
  useEventListener(player, 'statusChange', ({ status }) => {
    if (status === 'error') finish();
    if (Platform.OS === 'web' && status === 'readyToPlay') player.play();
  });
  useEffect(() => {
    if (closing) Animated.timing(opacity, { toValue: 1, duration: 160, useNativeDriver: Platform.OS !== 'web' }).start();
    const timeout = setTimeout(finish, 3500);
    return () => clearTimeout(timeout);
  }, [closing, finish, opacity]);
  return <Animated.View style={[styles.film, { opacity }]} accessibilityViewIsModal accessibilityLabel={closing ? 'Closing diary' : t('moments.journalOpening')}>
    <ArtworkImage source={closing ? journalLast : journalPoster} style={styles.filmView} resizeMode="cover" />
    <VideoView player={player} style={[styles.filmView, { opacity: ready ? 1 : 0 }]} nativeControls={false} playsInline
      contentFit="cover" surfaceType="textureView" onFirstFrameRender={() => setReady(true)} />
    {!closing ? <Pressable accessibilityRole="button" onPress={finish} style={styles.skip}>
      <Text style={styles.skipText}>{t('moments.skipJournalOpening')}</Text>
    </Pressable> : null}
  </Animated.View>;
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  grain: { width: '100%', height: '100%', opacity: .30 },
  margin: { position: 'absolute', left: 32, top: 59, bottom: 0, width: 1, opacity: .82 },
  toolbar: { minHeight: 49, marginLeft: 21, marginRight: 14, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  bookmark: { position: 'absolute', right: 57, top: -2 },
  toolbarButton: { flexDirection: 'row', alignItems: 'center', paddingRight: 18, gap: 5, minHeight: 44 },
  toolbarText: { fontSize: 14, fontWeight: '700' },
  help: { width: 46, height: 46, alignItems: 'center', justifyContent: 'center' },
  safety: { paddingHorizontal: 17, gap: 8 },
  heading: { paddingLeft: 46, paddingRight: 27, paddingTop: 9, paddingBottom: 13, gap: 5 },
  title: { fontFamily: serif, fontSize: 29, lineHeight: 34, letterSpacing: -.65 },
  date: { fontSize: 13, lineHeight: 19 },
  writingPage: { position: 'relative', overflow: 'hidden' },
  rule: { position: 'absolute', height: 1, left: 0, right: 0, opacity: .61 },
  writing: { fontFamily: serif, fontSize: 19, lineHeight, margin: 0, paddingLeft: 46, paddingRight: 27,
    paddingTop: 0, paddingBottom: 0, includeFontPadding: false, backgroundColor: 'transparent', borderWidth: 0 },
  footer: { paddingVertical: 10, paddingLeft: 46, paddingRight: 16, gap: 7 },
  noteHint: { fontSize: 13 },
  draftError: { fontSize: 13, color: '#9B2730' },
  film: { ...StyleSheet.absoluteFill, justifyContent: 'center', alignItems: 'center', backgroundColor: '#FBF8F3' },
  filmView: { ...StyleSheet.absoluteFill, width: '100%', height: '100%' },
  skip: { position: 'absolute', bottom: 23, right: 18, minHeight: 46, paddingHorizontal: 18, justifyContent: 'center', borderRadius: 24, backgroundColor: 'rgba(90,52,71,.92)' },
  skipText: { color: '#F6EADA', fontWeight: '700' },
});
