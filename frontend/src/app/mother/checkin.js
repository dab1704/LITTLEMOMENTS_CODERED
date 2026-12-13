import { Redirect, router } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useTranslation } from 'react-i18next';
import { answerAdaptive, getAdaptiveQuestions, getDue, getEpdsForm, submitEpds } from '../../../api';
import { Title } from '../../components/Moments';
import { useAppearance } from '../../appearance';
import { Back, Busy, Button, Field, Heading, Message, PlumButton, Screen, ui } from '../../components/Screen';
import { useSession } from '../../session';
import { SendProblem } from '../../components/SendProblem';
import { unsent } from '../../unsent';
import { DiaryNavigation } from '../../components/DiaryExperience';
import { MayaBubble, MayaPortrait, MayaEntrance } from '../../components/Maya';

export default function CheckIn() {
  const { mother } = useSession();
  return mother ? <Questions mother={mother} /> : <Redirect href="/" />;
}

function Questions({ mother }) {
  const { t, i18n } = useTranslation();
  const { palette: basePalette } = useAppearance();
  const palette = { ...basePalette, ground: '#FCF4F2', tint: '#F0DFEB', rose: '#68254F', accent: '#9B5888', edge: '#E4D0DB', paper: '#FFF9F8', ink: '#422137', quiet: '#76586B' };
  const { notice, safety } = useSession();
  const [questions, setQuestions] = useState(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState('');
  const [due, setDue] = useState(null);
  const [nextDate, setNextDate] = useState(null); // when her next questionnaire is due (a date only)
  const [error, setError] = useState('');
  const [problem, setProblem] = useState(null); // { what, error, kept } when something could not be sent or loaded
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [lang, setLang] = useState(i18n.language === 'kn' ? 'kn' : 'en');
  const [mode, setMode] = useState('overview');
  const [dueError, setDueError] = useState(false);
  const [form, setForm] = useState(null);
  const [itemIndex, setItemIndex] = useState(0);
  const [answers, setAnswers] = useState({});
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
      const adaptive = await getAdaptiveQuestions(mother.id, mother.token);
      if (key === requestId.current) setQuestions(adaptive.questions);
    } catch (error) {
      if (key === requestId.current) { setError(t('common.networkError')); setProblem({ what: 'questions', error }); }
    } finally {
      if (key === requestId.current) setLoading(false);
    }
  }, [mother.id, mother.token, t]);

  useEffect(() => {
    let active = true;
    getDue(mother.id, mother.token)
      .then(result => { if (active) { setDue(result.due); setNextDate(result.next_check_in ?? null); } })
      .catch(error => { if (active) { setDueError(true); setProblem({ what: 'due', error }); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; requestId.current += 1; };
  }, [mother.id, mother.token]);

  async function refreshDue() {
    setDueError(false);
    setLoading(true);
    try {
      const result = await getDue(mother.id, mother.token);
      setDue(result.due);
      setNextDate(result.next_check_in ?? null);
    } catch (error) {
      setDueError(true);
      setProblem({ what: 'due', error });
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
    } catch (error) {
      if (key === requestId.current) { setError(t('checkin.formUnavailable')); setProblem({ what: 'form', error }); }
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
      await unsent.remove('answer', mother.id);
      if (routeSafety(response)) return;
      setIndex(previous => previous + 1);
      setAnswer('');
      getDue(mother.id, mother.token).then(next => setDue(next.due)).catch(() => {});
    } catch (error) {
      setError(t('common.networkError'));
      setProblem({ what: 'answer', error, kept: await unsent.keep({ kind: 'answer', motherId: mother.id, topic: question.topic, text: answer.trim() }) });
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
      await unsent.remove('epds', mother.id);
      if (routeSafety(response)) return;
      setResultSource(response.source || form.source);
      setDue(false);
      setMode('complete');
    } catch (error) {
      setError(t('common.networkError'));
      setProblem({ what: 'epds', error, kept: await unsent.keep({ kind: 'epds', motherId: mother.id, answers: ordered, lang: form.language }) });
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  // "Try again" on the help card repeats whatever failed
  function retryFailed() {
    setError('');
    const again = { questions: load, due: refreshDue, form: () => openForm(lang), answer: sendAdaptive, epds: sendForm };
    void again[problem.what]();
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
    <SendProblem visible={!!problem} error={problem?.error} kept={problem?.kept} onRetry={retryFailed} onClose={() => setProblem(null)} />
    {safety?.active ? <Button themed label={t('diary.help')} onPress={() => router.push('/mother/emergency')} disabled={busy} /> : null}
    {mode === 'overview' ? <>
      <MayaEntrance>
        <View style={styles.welcomeScene}>
          <View style={styles.sceneHalo} />
          <View style={styles.welcomeBubble}><Text style={styles.heroEyebrow}>A MOMENT WITH MAYA</Text><Text style={styles.welcomeTitle}>How are you, really?</Text><Text style={styles.heroDescription}>Take a seat. We can go one question at a time.</Text></View>
          <MayaPortrait style={styles.welcomePortrait} />
        </View>
        <View style={styles.choices}>
          <Pressable accessibilityRole="button" accessibilityState={{ disabled: loading || !due }} disabled={loading || !due} onPress={() => openForm(lang)} style={({ pressed }) => [styles.pathCard, pressed && styles.pathPressed]}>
            <Text style={styles.pathNumber}>01  /  REFLECT</Text><Text style={styles.pathTitle}>Your questionnaire</Text><Text style={styles.pathBody}>A guided check-in about the past seven days.</Text><Text style={styles.pathAction}>{loading ? 'Checking…' : dueError ? 'Unavailable' : due ? 'Begin together  →' : nextDate ? `Next check-in: ${new Date(`${nextDate}T12:00:00`).toLocaleDateString('en', { weekday: 'short', day: 'numeric', month: 'short' })}` : 'Not due yet'}</Text>
          </Pressable>
          <Pressable accessibilityRole="button" onPress={() => router.push('/mother/talk')} style={({ pressed }) => [styles.pathCard, styles.voiceCard, pressed && styles.pathPressed]}>
            <Text style={styles.pathNumber}>02  /  EXPRESS</Text><Text style={styles.pathTitle}>Voice check-in</Text><Text style={styles.pathBody}>Record a short clip in your own words.</Text><Text style={styles.pathAction}>Use my voice  →</Text>
          </Pressable>
        </View>
        {/* kept from before: the diary prompts path, under the two cards */}
        <Button themed mode="secondary" label={t('moments.adaptiveEntry')} onPress={openAdaptive} disabled={loading} />
      </MayaEntrance>
      {dueError ? <><Message>{t('moments.weeklyUnavailable')}</Message><Button themed mode="secondary" label={t('common.retry')} onPress={refreshDue} /></> : null}
      <Text style={[ui.small, { color: palette.quiet }]}>Maya is your digital guide. She can read the questions aloud. Voice check-ins send a recording for analysis.</Text>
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
        <MayaBubble text={question.question}>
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
        <MayaBubble text={item.text} stem={form.stem}>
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
  welcomeScene: { height: 345, alignItems: 'center', justifyContent: 'flex-end' },
  sceneHalo: { position: 'absolute', width: 260, height: 230, bottom: 0, borderRadius: 130, backgroundColor: '#EEDDE9' },
  welcomeBubble: { alignSelf: 'stretch', backgroundColor: '#FFFDFC', borderWidth: 1, borderColor: '#E8D7E2', borderRadius: 24, padding: 18, gap: 7, marginBottom: 8 },
  welcomeTitle: { fontFamily: 'Fraunces_500Medium', fontSize: 29, color: '#422137' },
  welcomePortrait: { width: 205, height: 226 },
  choices: { flexDirection: 'row', gap: 10, marginTop: 14 },
  pathCard: { flex: 1, borderRadius: 23, borderWidth: 1, borderColor: '#E1C9DB', backgroundColor: '#E9CEE2', padding: 15, gap: 10 },
  voiceCard: { backgroundColor: '#F5D8CA', borderColor: '#E4BBAB' },
  pathPressed: { transform: [{ scale: .97 }], opacity: .85 },
  pathNumber: { fontSize: 10, letterSpacing: .7, fontWeight: '700', color: '#8A607B' },
  pathTitle: { fontFamily: 'Fraunces_500Medium', fontSize: 22, lineHeight: 27, color: '#422137' },
  pathBody: { fontSize: 13, lineHeight: 19, color: '#76586B' },
  pathAction: { fontWeight: '700', fontSize: 13, color: '#68254F', marginTop: 'auto', paddingTop: 8 },
  back: { alignSelf: 'flex-start', minHeight: 45, justifyContent: 'center', paddingRight: 18 },
  hero: { minHeight: 220, borderRadius: 24, overflow: 'hidden', justifyContent: 'center' },
  portrait: { width: 190, height: 208, position: 'absolute', right: -12, bottom: -4 },
  heroCopy: { width: '58%', paddingHorizontal: 18, paddingVertical: 22, gap: 8 },
  heroEyebrow: { color: '#8F5A79', fontSize: 11, fontWeight: '700', letterSpacing: 1 },
  heroDescription: { color: '#76586B', fontSize: 14, lineHeight: 20 },
  choiceCard: { backgroundColor: '#FFF9F8', borderWidth: 1, borderColor: '#E9D9E2', borderRadius: 24, padding: 18, gap: 12 },
  voiceSection: { gap: 12, backgroundColor: '#F2E5EF', borderWidth: 1, borderColor: '#E8D4E2', borderRadius: 24, padding: 18 },
  voiceTitle: { fontFamily: 'Fraunces_500Medium', color: '#422137', fontSize: 23 },
  track: { height: 4, borderRadius: 2, overflow: 'hidden' },
  fill: { height: 4 },
  option: { minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 12, paddingVertical: 9, borderRadius: 15,
    borderWidth: 1 },
  ring: { height: 18, width: 18, borderWidth: 1, borderRadius: 9 },
  checkedRing: { borderWidth: 5 },
});
