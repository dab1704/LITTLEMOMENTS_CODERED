import { Redirect, router } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useTranslation } from 'react-i18next';
import { answerAdaptive, getAdaptiveQuestions, getDue, getEpdsForm, submitEpds } from '../../../api';
import { Title } from '../../components/Moments';
import { useAppearance } from '../../appearance';
import { Back, Busy, Button, Field, Heading, Message, PlumButton, Screen, ui } from '../../components/Screen';
import { useSession } from '../../session';
import { DiaryNavigation } from '../../components/DiaryExperience';
import { MayaBubble, MayaPortrait } from '../../components/Maya';
import { theme } from '../../theme';

export default function CheckIn() {
  const { mother } = useSession();
  return mother ? <Questions mother={mother} /> : <Redirect href="/" />;
}

function Questions({ mother }) {
  const { t, i18n } = useTranslation();
  const { palette } = useAppearance();
  const { notice, safety } = useSession();
  const [questions, setQuestions] = useState(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState('');
  const [due, setDue] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [lang, setLang] = useState(i18n.language === 'kn' ? 'kn' : 'en');
  const [mode, setMode] = useState('overview');
  const [dueError, setDueError] = useState(false);
  const [form, setForm] = useState(null);
  const [itemIndex, setItemIndex] = useState(0);
  const [answers, setAnswers] = useState({});
  const [readAloud, setReadAloud] = useState(false);
  const toggleReadAloud = () => setReadAloud(previous => !previous);
  const [resultSource, setResultSource] = useState('');
  const sending = useRef(false);
  const requestId = useRef(0);
  const question = questions?.[index];
  const item = form?.items[itemIndex];

  const load = useCallback(async () => {
    const key = ++requestId.current;
    setError('');
    setLoading(true);
    try {
      const adaptive = await getAdaptiveQuestions(mother.id);
      if (key === requestId.current) setQuestions(adaptive.questions);
    } catch {
      if (key === requestId.current) setError(t('common.networkError'));
    } finally {
      if (key === requestId.current) setLoading(false);
    }
  }, [mother.id, t]);

  useEffect(() => {
    let active = true;
    getDue(mother.id)
      .then(result => { if (active) setDue(result.due); })
      .catch(() => { if (active) setDueError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; requestId.current += 1; };
  }, [mother.id]);

  async function refreshDue() {
    setDueError(false);
    setLoading(true);
    try {
      const result = await getDue(mother.id);
      setDue(result.due);
    } catch {
      setDueError(true);
    } finally {
      setLoading(false);
    }
  }

  function openAdaptive() {
    setMode('adaptive');
    void load();
  }

  async function openForm(language) {
    const key = ++requestId.current;
    setMode('epds');
    setLang(language);
    setForm(null);
    setAnswers({});
    setItemIndex(0);
    setLoading(true);
    setError('');
    try {
      const response = await getEpdsForm(language);
      if (key === requestId.current) setForm(response);
    } catch {
      if (key === requestId.current) setError(t('checkin.formUnavailable'));
    } finally {
      if (key === requestId.current) setLoading(false);
    }
  }

  function routeSafety(response) {
    notice(response);
    if (response?.screen === 'emergency') {
      router.replace('/mother/emergency'); // the emergency screen links on to "Find care"
      return true;
    }
    if (response?.suggested_care?.kind === 'clinic_list') {
      router.replace('/mother/find-care');
      return true;
    }
    return false;
  }

  async function sendAdaptive() {
    if (!answer.trim() || sending.current || !question) return;
    sending.current = true;
    setBusy(true);
    setError('');
    try {
      const response = await answerAdaptive(mother.id, question.topic, answer.trim(), mother.token);
      if (routeSafety(response)) return;
      setIndex(previous => previous + 1);
      setAnswer('');
      getDue(mother.id).then(next => setDue(next.due)).catch(() => {});
    } catch {
      setError(t('common.networkError'));
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  async function sendForm() {
    if (!form || sending.current) return;
    const ordered = form.items.map(entry => answers[entry.number]);
    if (ordered.some(value => value === undefined)) return;
    sending.current = true;
    setBusy(true);
    setError('');
    try {
      const response = await submitEpds(ordered, form.language, mother.token);
      if (routeSafety(response)) return;
      setResultSource(response.source || form.source);
      setDue(false);
      setMode('complete');
    } catch {
      setError(t('common.networkError'));
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  function returnToQuestions() {
    requestId.current += 1;
    setLoading(false);
    setError('');
    setMode('overview');
  }

  const count = mode === 'epds' ? form?.items.length : questions?.length;
  const position = mode === 'epds' ? itemIndex + 1 : index + 1;
  const lastItem = !!form && itemIndex === form.items.length - 1;

  return <Screen key={mode === 'epds' ? `epds-${lang}-${itemIndex}` : mode === 'adaptive' ? `adaptive-${index}` : mode} color={palette.ground} contentGap={mode === 'epds' || mode === 'adaptive' ? 10 : 18} footer={busy ? null : <DiaryNavigation active="maya" />}>
    {busy ? null : mode === 'overview' ? <Back href="/mother/home" /> :
      <Pressable accessibilityRole="button" onPress={returnToQuestions} style={styles.back}>
        <Text style={{ color: palette.ink }}>{t('common.back')}</Text>
      </Pressable>}
    {safety?.active ? <Button themed label={t('diary.help')} onPress={() => router.push('/mother/emergency')} disabled={busy} /> : null}
    {mode === 'overview' ? <>
      <View style={[styles.hero, { backgroundColor: palette.tint }]}>
        <MayaPortrait style={styles.portrait} />
        <View style={styles.heroCopy}><Heading title={t('moments.mayaCheckin')} /></View>
      </View>
      <Heading title={t('moments.weeklyTitle')} description={t('moments.weeklyBody')} />
      {due ? <PlumButton label={t('moments.openWeekly')} onPress={() => openForm(lang)} disabled={loading} /> : null}
      {due === false && !dueError ? <Text style={[ui.body, { color: palette.ink }]}>{t('moments.weeklyNotDue')}</Text> : null}
      {dueError ? <><Message>{t('moments.weeklyUnavailable')}</Message><Button themed mode="secondary" label={t('common.retry')} onPress={refreshDue} /></> : null}
      <Button themed mode="secondary" label={t('moments.adaptiveEntry')} onPress={openAdaptive} disabled={loading} />
    </> : <Title size={32}>{t(mode === 'adaptive' ? 'moments.adaptiveTitle' : 'moments.weeklyTitle')}</Title>}
    {count && mode !== 'overview' && mode !== 'complete' ? <View accessibilityRole="progressbar"
      accessibilityLabel={t('checkin.progress', { current: Math.min(position, count), count })}
      accessibilityValue={{ min: 0, max: count, now: Math.min(position, count) }} style={[styles.track, { backgroundColor: palette.edge }]}>
      <View style={[styles.fill, { backgroundColor: palette.accent, width: `${Math.min(1, position / count) * 100}%` }]} />
    </View> : null}
    {count && (mode === 'adaptive' || mode === 'epds') && position <= count ? <Text style={[ui.label, { color: palette.ink }]}>{t('checkin.progress', { current: position, count })}</Text> : null}
    {loading ? <Busy label={t('common.loading')} /> : null}
    {error ? <Message>{error}</Message> : null}
    {mode === 'adaptive' && !loading ? <>
      {question ? <>
        <MayaBubble text={question.question} language="en" enabled={readAloud} onToggle={toggleReadAloud}>
        {question.direct ? <View style={ui.stack}>
          {['never', 'sometimes', 'often', 'almost_always'].map(value => <Button themed key={value}
            mode="secondary" label={t(`checkin.${value}`)} selected={answer === value} disabled={busy} onPress={() => setAnswer(value)} />)}
        </View> : <Field label={t('checkin.answer')} value={answer} multiline onChangeText={setAnswer} editable={!busy} />}
        <Button themed label={t('checkin.sendAnswer')} onPress={sendAdaptive} disabled={!answer.trim()} busy={busy} />
        </MayaBubble>
      </> : questions ? <Message good>{index ? t('checkin.answersSaved') : t('checkin.empty')}</Message> :
        <Button themed label={t('common.retry')} onPress={load} />}
    </> : null}
    {mode === 'epds' ? <>
      <View style={ui.row}>
        <Button themed label="English" mode="secondary" selected={lang === 'en'} onPress={() => lang !== 'en' && openForm('en')} disabled={busy} />
        <Button themed label="ಕನ್ನಡ (DRAFT)" mode="secondary" selected={lang === 'kn'} onPress={() => lang !== 'kn' && openForm('kn')} disabled={busy} />
      </View>
      {item ? <>
        {form.label ? <Message>{form.label}</Message> : null}
        <MayaBubble text={item.text} stem={form.stem} language={form.language} enabled={readAloud} onToggle={toggleReadAloud}>
        <View accessibilityRole="radiogroup" style={{ gap: 7 }}>
          {item.options.map((option, optionIndex) => {
            const checked = answers[item.number] === optionIndex;
            return <Pressable key={optionIndex} accessibilityRole="radio" accessibilityState={{ checked, disabled: busy }}
              disabled={busy} style={[styles.option, { backgroundColor: checked ? palette.tint : palette.paper, borderColor: checked ? palette.rose : palette.edge }]}
              onPress={() => setAnswers(previous => ({ ...previous, [item.number]: optionIndex }))}>
              <View style={[styles.ring, { borderColor: palette.rose }, checked && styles.checkedRing]} /><Text style={[ui.body, { flex: 1, color: palette.ink }]}>{option}</Text>
            </Pressable>;
          })}
        </View>
        <Button themed label={lastItem ? t('checkin.submit') : t('common.next')}
          onPress={lastItem ? sendForm : () => setItemIndex(previous => previous + 1)}
          disabled={answers[item.number] === undefined} busy={busy} />
        {itemIndex === 0 ? <Text style={[ui.small, { color: palette.quiet }]}>{form.instructions}</Text> : null}
        <Text style={[ui.small, { color: palette.quiet }]}>{form.source}</Text>
        {itemIndex > 0 ? <Button themed mode="secondary" label={t('common.back')} onPress={() => setItemIndex(previous => previous - 1)} disabled={busy} /> : null}
        </MayaBubble>
      </> : !loading ? <Button themed label={t('common.retry')} onPress={() => openForm(lang)} /> : null}
    </> : null}
    {mode === 'complete' ? <>
      <Message good>{t('checkin.completed')}</Message>
      <Text style={[ui.small, { color: palette.ink }]}>{resultSource}</Text>
      <Button themed label={t('common.backToDiary')} onPress={() => router.replace('/mother/home')} />
    </> : null}
  </Screen>;
}

const styles = StyleSheet.create({
  back: { alignSelf: 'flex-start', minHeight: 45, justifyContent: 'center', paddingRight: 18 },
  hero: { height: 192, backgroundColor: theme.softTeal, borderRadius: 20, overflow: 'hidden', justifyContent: 'flex-end' },
  portrait: { width: 190, height: 211, resizeMode: 'contain', position: 'absolute', right: 0, bottom: -19 },
  heroCopy: { width: '60%', paddingHorizontal: 15, paddingBottom: 17 },
  track: { height: 4, borderRadius: 2, overflow: 'hidden' },
  fill: { height: 4 },
  option: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 12, paddingVertical: 9, borderRadius: 15,
    borderWidth: 1 },
  ring: { height: 18, width: 18, borderWidth: 1, borderRadius: 9 },
  checkedRing: { borderWidth: 5 },
});
