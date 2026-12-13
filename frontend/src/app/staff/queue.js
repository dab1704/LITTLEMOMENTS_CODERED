import { Redirect, router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';
import { useTranslation } from 'react-i18next';
import { acknowledgeAlert, addNote, advanceAlert, dismissAlert, getAlerts, getEscalations, getNotes, getMotherContext, getOnCall, getQueue, getSelfJoined, getSelfJoinedDetail, getThresholds, getVoiceTrend } from '../../../api';
import { PlumButton, OutlineButton, Background, Brand, Busy, Button, Field, Message, Screen, ui } from '../../components/Screen';
import { useAppearance } from '../../appearance';
import { Glass, Icon, Title } from '../../components/Moments';
import DayCompare from '../../components/DayCompare';
import SharedByHer from '../../components/SharedByHer';
import { TalkTopicsSection, TopicChips } from '../../components/TalkTopics';
import VoiceTrend from '../../components/VoiceTrend';
import { useSession } from '../../session';
import { theme } from '../../theme';

const tones = {
  EMERGENCY: ['#FBE9E7', theme.alert], REFER: ['#F0E4E9', theme.primary], MONITOR: [theme.softTeal, '#2F5855'],
};
const path = { acknowledged: 'contacted', contacted: 'booked', booked: 'attended', attended: 'outcome' };
const outcomes = ['helped', 'referred_on', 'declined', 'lost_to_followup'];

export default function StaffQueue() {
  const { staff, setStaff } = useSession();
  return staff ? <Queue staff={staff} signOut={() => setStaff(null)} /> : <Redirect href="/staff/login" />;
}

function Priority({ level }) {
  const { t } = useTranslation();
  const [backgroundColor, color] = tones[level] || [theme.ground2, theme.muted];
  return <Text style={[styles.priority, { backgroundColor, color }]}>{t(`level.${level}`, { defaultValue: level })}</Text>;
}

function ClinicScreen({ children, refreshControl = undefined }) {
  const { palette } = useAppearance();
  return <View style={{ flex: 1, backgroundColor: palette.ground }}>
    <Background start={palette.ground} end={palette.backdrop} />
    <Screen color="transparent" refreshControl={refreshControl}>{children}</Screen>
  </View>;
}

function Queue({ staff, signOut }) {
  const { t, i18n } = useTranslation();
  const { palette } = useAppearance();
  const { token } = staff;
  const [records, setRecords] = useState(null);
  const [thresholds, setThresholds] = useState(null);
  const [openEmergency, setOpenEmergency] = useState(0);
  const [filter, setFilter] = useState('queue');
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');
  const [refreshing, setRefreshing] = useState(false);
  const [onCall, setOnCall] = useState([]);
  const revisions = useRef(0);
  const signOutRef = useRef(signOut);

  useEffect(() => { signOutRef.current = signOut; }, [signOut]);

  const handleError = useCallback(issue => {
    if (issue.status === 401) signOutRef.current();
  }, []);

  const load = useCallback(async () => {
    const version = ++revisions.current;
    const [queue, settings, notifications] = await Promise.allSettled([
      getQueue(token), getThresholds(), staff.role === 'on_call_phc' ? getOnCall(token) : Promise.resolve([]),
    ]);
    if (version !== revisions.current) return;
    if (settings.status === 'fulfilled') setThresholds(settings.value);
    if (notifications.status === 'fulfilled') setOnCall(notifications.value);
    if (queue.status === 'rejected') {
      handleError(queue.reason);
      setError(t('common.networkError'));
      return;
    }
    setOpenEmergency(queue.value.filter(alert => alert.level === 'EMERGENCY' && !alert.acknowledged_by && alert.status === 'open').length);
    setSelected(previous => previous && (queue.value.find(alert => alert.id === previous.id) ?? previous));
    try {
      const rows = filter === 'queue' ? queue.value
        : filter === 'selfjoined' ? await getSelfJoined(token)
        : filter === 'escalated' ? await getEscalations(token) : await getAlerts(token, filter);
      if (version === revisions.current) {
        setRecords(rows.map(alert => queue.value.find(candidate => candidate.id === alert.id) ?? alert));
        setError(settings.status === 'rejected' || notifications.status === 'rejected' ? t('queue.refreshWarning') : '');
      }
    } catch (issue) {
      handleError(issue);
      if (version === revisions.current) setError(t('common.networkError'));
    }
  }, [token, filter, handleError, t, staff.role]);

  useFocusEffect(useCallback(() => {
    void load();
    const timer = setInterval(() => { if (AppState.currentState === 'active') void load(); }, 20000);
    const listener = AppState.addEventListener('change', state => { if (state === 'active') void load(); });
    return () => {
      clearInterval(timer);
      listener.remove();
      revisions.current += 1;
    };
  }, [load]));

  // Sign out: clear the staff session (the existing logic) and go to the welcome screen.
  // The screen is replaced first, so the "no staff, go to login" redirect does not win.
  function leave() {
    router.replace('/');
    signOut();
  }

  async function refresh() {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }

  if (selected?.self_joined) return <SelfJoinedDetail key={selected.mother_id} row={selected} staff={staff} onBack={() => setSelected(null)} handleError={handleError} />;
  if (selected) return <Detail key={selected.id} record={selected} staff={staff}
    onUpdate={record => {
      revisions.current += 1;
      setSelected(previous => ({ ...record, why_flagged: previous.why_flagged ?? record.why_flagged }));
      void load();
    }} onBack={() => setSelected(null)} handleError={handleError} refresh={load} />;

  return <ClinicScreen refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} />}>
    <View style={styles.topBar}>
      <Pressable accessibilityRole="button" accessibilityLabel={t('common.back')} style={styles.topButton}
        onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))}>
        <Icon name="back" color={palette.ink} size={21} />
        <Text style={[styles.topLabel, { color: palette.ink }]}>{t('common.back')}</Text>
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel={t('queue.signOut')} style={styles.topButton} onPress={leave}>
        <Text style={[styles.topLabel, { color: palette.rose }]}>{t('queue.signOut')}</Text>
      </Pressable>
    </View>
    <Glass radius={30} style={styles.mast}>
      <Brand />
      <Title size={41}>{t('queue.title')}</Title>
    </Glass>
    {openEmergency > 0 ? <View style={styles.emergency}>
      <Text style={styles.emergencyKicker}>URGENT ATTENTION</Text><Text accessibilityRole="alert" style={styles.emergencyText}>{t('queue.waitingEmergency', { count: openEmergency })}</Text>
    </View> : null}
    {onCall.length > 0 ? <Text style={[ui.body, { color: palette.ink }]}>{t('queue.onCall', { count: onCall.length })}</Text> : null}
    <View style={styles.filters}>{['queue', 'selfjoined', 'escalated', 'outcome', 'dismissed'].map(value =>
      <View key={value} style={styles.filter}>
        <Button themed label={t(`queue.${value}`)} mode="secondary" selected={filter === value}
          onPress={() => { if (filter !== value) { setRecords(null); setFilter(value); } }} />
      </View>
    )}</View>
    {error ? <><Message>{error}</Message><Button themed mode="secondary" label={t('common.retry')} onPress={refresh} /></> : null}
    {!records && !error ? <Busy label={t('common.loading')} /> : null}
    {records?.length === 0 ? <Text style={[ui.small, { color: palette.quiet }]}>{t('queue.empty')}</Text> : null}
    {records?.map(record => <Glass key={record.id ?? record.mother_id} radius={25}>
      <Pressable accessibilityRole="button" style={({ pressed }) => [styles.record, pressed && { opacity: .72 }]}
        onPress={() => setSelected(record)}>
        <View style={ui.row}><Priority level={record.level} />{record.self_joined
          ? <Text style={[ui.small, { color: palette.quiet }]}>Self-joined</Text>
          : <Text style={[ui.small, { color: palette.quiet }]}>{t(`status.${record.status}`)}</Text>}</View>
        <View style={styles.recordName}>
          {record.first_name ? <View><Text style={[ui.h2, { color: palette.ink, fontSize: 24 }]}>{record.first_name}</Text><Text style={[ui.small, { color: palette.quiet }]}>{record.mother_id}</Text></View>
            : <Text style={[ui.h2, { color: palette.ink }]}>{record.mother_id}</Text>}
          <Icon name="chevron" color={palette.rose} size={17} />
        </View>
        <TopicChips topics={record.talk_topics} />
        {record.self_joined
          ? <Text style={[ui.small, { color: palette.quiet }]}>{record.latest_activity ? `Latest activity ${new Date(`${record.latest_activity}T12:00:00`).toLocaleDateString(i18n.language)}` : 'No activity yet'}</Text>
          : <Text style={[ui.small, { color: palette.quiet }]}>{new Date(record.created_at).toLocaleString(i18n.language)}</Text>}
      </Pressable>
    </Glass>)}
    {thresholds ? <View style={[ui.surface, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
      <Text style={[ui.h2, { color: palette.ink }]}>{t('queue.thresholds')}</Text>
      <Text style={[ui.small, { color: palette.quiet }]}>{t('queue.escalationValues', { minutes: thresholds.escalate_after_minutes, hours: thresholds.escalate_refer_hours })}</Text>
      <Text style={[ui.small, { color: palette.quiet }]}>{t('queue.epdsValues', { monitor: thresholds.epds_monitor, refer: thresholds.epds_refer })}</Text>
      <Text style={[ui.small, { color: palette.quiet }]}>{t('queue.voiceValues', { clips: thresholds.voice_low_clips, days: thresholds.voice_days, track: thresholds.tracking_score_monitor })}</Text>
    </View> : null}
    <View style={{ gap: 12 }}>
      <PlumButton label={t('queue.enrol')} onPress={() => router.push('/staff/enrol')} />
      <OutlineButton label={t('queue.signOut')} onPress={leave} />
    </View>
  </ClinicScreen>;
}

// A mother who joined on her own. No alert exists for her, so this is a read-only page: no buttons that act on a case.
function SelfJoinedDetail({ row, staff, onBack, handleError }) {
  const { palette } = useAppearance();
  const { t } = useTranslation();
  const { token } = staff;
  const [detail, setDetail] = useState(row);
  const [trend, setTrend] = useState(null);
  const [shared, setShared] = useState(null);
  const [source, setSource] = useState('talk');
  useEffect(() => { getSelfJoinedDetail(token, row.mother_id).then(setDetail).catch(handleError); }, [token, row.mother_id, handleError]);
  useEffect(() => { getVoiceTrend(token, row.mother_id, source).then(setTrend).catch(error => { if (error.status === 404) setTrend(null); handleError(error); }); }, [token, row.mother_id, source, handleError]);
  useEffect(() => { getMotherContext(token, row.mother_id).then(setShared).catch(error => { if (error.status === 404) setShared(null); else handleError(error); }); }, [token, row.mother_id, handleError]);
  const when = (iso) => new Date(iso).toLocaleDateString('en', { day: 'numeric', month: 'short', year: 'numeric' });
  return <ClinicScreen>
    <View style={ui.row}><Button themed mode="quiet" label={t('queue.back')} onPress={onBack} /></View>
    <Title>{detail.first_name || detail.mother_id}</Title>
    {detail.first_name ? <Text style={[ui.small, { color: palette.quiet }]}>{detail.mother_id}</Text> : null}
    <Text accessibilityRole="header" style={[ui.body, { color: palette.ink, fontWeight: '700' }]}>Self-joined, not linked to a care team</Text>
    <View style={ui.row}><Priority level={detail.level} /></View>
    <Text style={[ui.small, { color: palette.quiet }]}>Level from her last 14 days of entries. No alert is made for a self-joined mother and nobody on staff can contact her.</Text>
    <View style={[ui.surface, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
      <Text style={[ui.h2, { color: palette.ink }]}>Alerts</Text>
      {detail.alerts?.length ? detail.alerts.map(alert => <Text key={alert.id} style={[ui.body, { color: palette.ink }]}>{alert.level}, {alert.status}, {when(alert.created_at)}</Text>)
        : <Text style={[ui.small, { color: palette.quiet }]}>No alerts.</Text>}
      <Text style={[ui.h2, { color: palette.ink }]}>Questionnaire results</Text>
      {detail.questionnaires?.length ? detail.questionnaires.map((result, i) => <Text key={i} style={[ui.body, { color: palette.ink }]}>
        {when(result.created_at)}: total {result.total}, {result.level}{result.item10_points > 0 ? ', item 10 above 0' : ''}</Text>)
        : <Text style={[ui.small, { color: palette.quiet }]}>None yet.</Text>}
    </View>
    <SharedByHer context={shared} />
    <TalkTopicsSection topics={detail.talk_topics} />
    <DayCompare trend={trend} demo={String(row.mother_id).startsWith('DEMO')} />
    <VoiceTrend trend={trend} source={source} onSource={setSource} />
  </ClinicScreen>;
}

function Detail({ record, staff, onUpdate, onBack, handleError, refresh }) {
  const { palette } = useAppearance();
  const { t } = useTranslation();
  const [notes, setNotes] = useState([]);
  const [notesError, setNotesError] = useState('');
  const [trend, setTrend] = useState(null);
  const [shared, setShared] = useState(null);
  const [source, setSource] = useState('talk'); // 'talk' or 'baby': each has its own baseline
  const [issue, setIssue] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [action, setAction] = useState('');
  const [text, setText] = useState('');
  const [outcome, setOutcome] = useState(null);
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const { token, role } = staff;
  const closed = ['outcome', 'dismissed'].includes(record.status);
  const clinical = role === 'doctor' || role === 'on_call_phc';
  const next = path[record.status];
  const canDismiss = role === 'doctor' && !closed && (record.level !== 'EMERGENCY' || !!record.acknowledged_by);
  const evidence = typeof record.why_flagged === 'object' ? record.why_flagged : null;
  const mark = useCallback(() => getNotes(token, record.id)
    .then(items => {
      setNotes(items);
      setNotesError('');
    })
    .catch(error => {
      handleError(error);
      setNotesError(t('common.networkError'));
    }), [record.id, token, handleError, t]);
  useEffect(() => { void mark(); }, [mark]);
  // her stored voice numbers; a 404 (no consent, community mother) or no clips simply shows nothing
  useEffect(() => { getVoiceTrend(token, record.mother_id, source).then(setTrend).catch(error => { if (error.status === 404) setTrend(null); handleError(error); }); }, [token, record.mother_id, source, handleError]);

  // what she chose to share; a 404 (no consent, community mother) or nothing shared simply shows nothing
  useEffect(() => { getMotherContext(token, record.mother_id).then(setShared).catch(error => { if (error.status === 404) setShared(null); else handleError(error); }); }, [token, record.mother_id, handleError]);

  async function change(run) {
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setIssue('');
    setConfirmation('');
    try {
      const updated = await run();
      if (updated?.status) onUpdate(updated);
      setText('');
      setOutcome(null);
      setAction('');
      setConfirmation(t('queue.updated'));
      void mark();
    } catch (error) {
      handleError(error);
      setIssue(error.status === 409 ? t('queue.conflict') : t('common.networkError'));
      if (error.status === 409) void refresh();
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  function save() {
    const note = text.trim();
    if (!note) return;
    if (action === 'note') return change(() => addNote(token, record.id, note));
    if (action === 'dismiss') return change(() => dismissAlert(token, record.id, note));
    if (action === 'outcome' && outcome) return change(() => advanceAlert(token, record.id, 'outcome', note, outcome));
    if (action === 'next' && next) return change(() => advanceAlert(token, record.id, next, note));
  }

  const options = record.status === 'attended' ? outcomes : outcomes.slice(2);
  return <ClinicScreen>
    <View style={ui.row}><Button themed mode="quiet" label={t('queue.back')} onPress={onBack} disabled={busy} /></View>
    <Title>{record.first_name || record.mother_id}</Title>
    {record.first_name ? <Text style={[ui.small, { color: palette.quiet }]}>{record.mother_id}</Text> : null}
    <Text style={[ui.small, { color: palette.quiet }]}>{t(`status.${record.status}`)}</Text>
    <View style={ui.row}><Priority level={record.level} /></View>
    <View style={[ui.surface, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
      <Text style={[ui.h2, { color: palette.ink }]}>{t('queue.context')}</Text>
      {evidence?.statement ? <Text style={[ui.body, { color: palette.ink }]}>{evidence.statement}</Text> : null}
      {evidence?.reason || typeof record.why_flagged === 'string' ? <Text style={[ui.body, { color: palette.ink }]}>{evidence?.reason || record.why_flagged}</Text> : null}
      {record.note ? <Text style={[ui.body, { color: palette.ink }]}>{record.note}</Text> : null}
      {record.mismatch ? <Text style={[ui.body, { color: palette.ink }]}>{record.mismatch}</Text> : null}
      {typeof evidence?.tracking_score === 'number' ? <Text style={[ui.small, { color: palette.quiet }]}>{t('queue.tracking', { score: evidence.tracking_score })}</Text> : null}
      {evidence?.epds ? <Text style={[ui.small, { color: palette.quiet }]}>{t('queue.epdsScore', { score: evidence.epds.total })}{evidence.epds.provisional ? t('queue.provisional') : ''}</Text> : null}
      {record.acknowledged_by ? <Text style={[ui.small, { color: palette.quiet }]}>{t('status.acknowledged')}</Text> : null}
      {record.outcome ? <Text style={[ui.small, { color: palette.quiet }]}>{t(`outcome.${record.outcome}`)}</Text> : null}
    </View>
    <SharedByHer context={shared} />
    <TalkTopicsSection topics={shared?.talk_topics ?? record.talk_topics} />
    <DayCompare trend={trend} demo={String(record.mother_id).startsWith('DEMO')} />
    <VoiceTrend trend={trend} source={source} onSource={setSource} />
    {issue ? <Message>{issue}</Message> : null}
    {confirmation ? <Message good>{confirmation}</Message> : null}
    {action ? <View style={[ui.surface, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
      {action === 'outcome' ? <View style={ui.stack}>{options.map(value =>
        <Button themed key={value} label={t(`outcome.${value}`)} mode="secondary" selected={outcome === value} disabled={busy} onPress={() => setOutcome(value)} />
      )}</View> : null}
      <Field label={action === 'dismiss' ? t('queue.reason') : t('queue.note')} value={text} onChangeText={setText}
        multiline editable={!busy} maxLength={2000} />
      <Button themed label={t('common.save')} onPress={save} disabled={!text.trim() || (action === 'outcome' && !outcome)} busy={busy} />
      <Button themed label={t('common.cancel')} mode="quiet" disabled={busy} onPress={() => { setAction(''); setText(''); setOutcome(null); }} />
    </View> : <>
      {clinical && record.status === 'open' ? <Button themed label={t('queue.acknowledge')} busy={busy}
        onPress={() => change(() => acknowledgeAlert(token, record.id))} /> : null}
      {clinical && next && next !== 'outcome' ? <Button themed label={t(`queue.mark.${next}`)} onPress={() => setAction('next')} /> : null}
      {clinical && next ? <Button themed label={t('queue.recordOutcome')} mode={next === 'outcome' ? 'primary' : 'secondary'} onPress={() => setAction('outcome')} /> : null}
      <View style={ui.row}>
        <Button themed label={t('queue.addNote')} mode="secondary" disabled={busy} onPress={() => setAction('note')} />
        {canDismiss ? <Button themed label={t('queue.dismiss')} mode="quiet" disabled={busy} onPress={() => setAction('dismiss')} /> : null}
      </View>
    </>}
    <View style={ui.stack}>
      <Text style={[ui.h2, { color: palette.ink }]} accessibilityRole="header">{t('queue.notes')}</Text>
      {notesError ? <><Message>{notesError}</Message><Button themed label={t('common.retry')} mode="secondary" onPress={mark} /></> : null}
      {notes.map((note, index) => <View key={`${note.created_at}-${index}`} style={[ui.surface, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
        <Text style={[ui.body, { color: palette.ink }]}>{note.note}</Text>
      </View>)}
    </View>
  </ClinicScreen>;
}

const styles = StyleSheet.create({
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  filter: { flexBasis: '48%', flexGrow: 1 },
  record: { padding: 16, gap: 8 },
  recordName: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  topBar: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  topButton: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, paddingHorizontal: 4 },
  topLabel: { fontSize: 15, fontWeight: '700' },
  mast: { padding: 22, gap: 14, borderRadius: 24, overflow: 'hidden' },
  emergency: { padding: 18, gap: 10, backgroundColor: '#FFF0EF', borderRadius: 22, borderWidth: 1, borderColor: '#D7A09F', borderLeftWidth: 5, borderLeftColor: '#A12C39' },
  emergencyKicker: { fontSize: 10, letterSpacing: 1, fontWeight: '800', color: '#A12C39' },
  emergencyText: { fontSize: 16, fontWeight: '700', color: theme.alert },
  priority: { paddingVertical: 5, paddingHorizontal: 10, borderRadius: 8, overflow: 'hidden', fontSize: 12, fontWeight: '700' },
});
