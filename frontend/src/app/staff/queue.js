import { Redirect, router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';
import { useTranslation } from 'react-i18next';
import { acknowledgeAlert, addNote, advanceAlert, dismissAlert, getAlerts, getEscalations, getNotes, getOnCall, getQueue, getThresholds } from '../../../api';
import { Background, Brand, Busy, Button, Field, Heading, Message, Screen, ui } from '../../components/Screen';
import { useSession } from '../../session';

const tones = {
  EMERGENCY: ['#FBE4EC', '#8B2040'], REFER: ['#FFEDD2', '#794718'], MONITOR: ['#DBEBFF', '#244F85'],
};
const path = { acknowledged: 'contacted', contacted: 'booked', booked: 'attended', attended: 'outcome' };
const outcomes = ['helped', 'referred_on', 'declined', 'lost_to_followup'];

export default function StaffQueue() {
  const { staff, setStaff } = useSession();
  return staff ? <Queue staff={staff} signOut={() => setStaff(null)} /> : <Redirect href="/staff/login" />;
}

function Priority({ level }) {
  const { t } = useTranslation();
  const [backgroundColor, color] = tones[level] || ['#E8E6F7', '#493A76'];
  return <Text style={[styles.priority, { backgroundColor, color }]}>{t(`level.${level}`, { defaultValue: level })}</Text>;
}

function Queue({ staff, signOut }) {
  const { t, i18n } = useTranslation();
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

  async function refresh() {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  }

  if (selected) return <Detail key={selected.id} record={selected} staff={staff}
    onUpdate={record => {
      revisions.current += 1;
      setSelected(previous => ({ ...record, why_flagged: previous.why_flagged ?? record.why_flagged }));
      void load();
    }} onBack={() => setSelected(null)} handleError={handleError} refresh={load} />;

  return <Screen color="#EEF1FC" refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} />}>
    <View style={styles.mast}>
      <Background start="#DAE0FF" end="#D9CDF2" radius={24} />
      <Brand />
      <Heading title={t('queue.title')} />
    </View>
    {openEmergency > 0 ? <View style={styles.emergency}>
      <Text accessibilityRole="alert" style={styles.emergencyText}>{t('queue.waitingEmergency', { count: openEmergency })}</Text>
    </View> : null}
    {onCall.length > 0 ? <Text style={ui.body}>{t('queue.onCall', { count: onCall.length })}</Text> : null}
    <View style={ui.row}>{['queue', 'escalated', 'outcome', 'dismissed'].map(value =>
      <Button key={value} label={t(`queue.${value}`)} mode="secondary" selected={filter === value}
        onPress={() => { if (filter !== value) { setRecords(null); setFilter(value); } }} />
    )}</View>
    {error ? <><Message>{error}</Message><Button mode="secondary" label={t('common.retry')} onPress={refresh} /></> : null}
    {!records && !error ? <Busy label={t('common.loading')} /> : null}
    {records?.length === 0 ? <Text style={ui.small}>{t('queue.empty')}</Text> : null}
    {records?.map(record => <Pressable accessibilityRole="button" key={record.id} style={ui.surface} onPress={() => setSelected(record)}>
      <View style={ui.row}><Priority level={record.level} /><Text style={ui.small}>{t(`status.${record.status}`)}</Text></View>
      <Text style={ui.h2}>{record.mother_id}</Text>
      <Text style={ui.small}>{new Date(record.created_at).toLocaleString(i18n.language)}</Text>
    </Pressable>)}
    {thresholds ? <View style={ui.surface}>
      <Text style={ui.h2}>{t('queue.thresholds')}</Text>
      <Text style={ui.small}>{t('queue.escalationValues', { minutes: thresholds.escalate_after_minutes, hours: thresholds.escalate_refer_hours })}</Text>
      <Text style={ui.small}>{t('queue.epdsValues', { monitor: thresholds.epds_monitor, refer: thresholds.epds_refer })}</Text>
      <Text style={ui.small}>{t('queue.voiceValues', { clips: thresholds.voice_low_clips, days: thresholds.voice_days, track: thresholds.tracking_score_monitor })}</Text>
    </View> : null}
    <View style={ui.row}>
      <Button mode="secondary" label={t('queue.enrol')} onPress={() => router.push('/staff/enrol')} />
      <Button mode="quiet" label={t('queue.signOut')} onPress={signOut} />
    </View>
  </Screen>;
}

function Detail({ record, staff, onUpdate, onBack, handleError, refresh }) {
  const { t } = useTranslation();
  const [notes, setNotes] = useState([]);
  const [notesError, setNotesError] = useState('');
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
  return <Screen color="#F2F1FE">
    <View style={ui.row}><Button mode="quiet" label={t('queue.back')} onPress={onBack} disabled={busy} /></View>
    <Heading title={record.mother_id} description={t(`status.${record.status}`)} />
    <View style={ui.row}><Priority level={record.level} /></View>
    <View style={ui.surface}>
      <Text style={ui.h2}>{t('queue.context')}</Text>
      {evidence?.statement ? <Text style={ui.body}>{evidence.statement}</Text> : null}
      {evidence?.reason || typeof record.why_flagged === 'string' ? <Text style={ui.body}>{evidence?.reason || record.why_flagged}</Text> : null}
      {record.note ? <Text style={ui.body}>{record.note}</Text> : null}
      {record.mismatch ? <Text style={ui.body}>{record.mismatch}</Text> : null}
      {typeof evidence?.tracking_score === 'number' ? <Text style={ui.small}>{t('queue.tracking', { score: evidence.tracking_score })}</Text> : null}
      {evidence?.epds ? <Text style={ui.small}>{t('queue.epdsScore', { score: evidence.epds.total })}{evidence.epds.provisional ? t('queue.provisional') : ''}</Text> : null}
      {record.acknowledged_by ? <Text style={ui.small}>{t('status.acknowledged')}</Text> : null}
      {record.outcome ? <Text style={ui.small}>{t(`outcome.${record.outcome}`)}</Text> : null}
    </View>
    {issue ? <Message>{issue}</Message> : null}
    {confirmation ? <Message good>{confirmation}</Message> : null}
    {action ? <View style={ui.surface}>
      {action === 'outcome' ? <View style={ui.stack}>{options.map(value =>
        <Button key={value} label={t(`outcome.${value}`)} mode="secondary" selected={outcome === value} disabled={busy} onPress={() => setOutcome(value)} />
      )}</View> : null}
      <Field label={action === 'dismiss' ? t('queue.reason') : t('queue.note')} value={text} onChangeText={setText}
        multiline editable={!busy} maxLength={2000} />
      <Button label={t('common.save')} onPress={save} disabled={!text.trim() || (action === 'outcome' && !outcome)} busy={busy} />
      <Button label={t('common.cancel')} mode="quiet" disabled={busy} onPress={() => { setAction(''); setText(''); setOutcome(null); }} />
    </View> : <>
      {clinical && record.status === 'open' ? <Button label={t('queue.acknowledge')} busy={busy}
        onPress={() => change(() => acknowledgeAlert(token, record.id))} /> : null}
      {clinical && next && next !== 'outcome' ? <Button label={t(`queue.mark.${next}`)} onPress={() => setAction('next')} /> : null}
      {clinical && next ? <Button label={t('queue.recordOutcome')} mode={next === 'outcome' ? 'primary' : 'secondary'} onPress={() => setAction('outcome')} /> : null}
      <View style={ui.row}>
        <Button label={t('queue.addNote')} mode="secondary" disabled={busy} onPress={() => setAction('note')} />
        {canDismiss ? <Button label={t('queue.dismiss')} mode="quiet" disabled={busy} onPress={() => setAction('dismiss')} /> : null}
      </View>
    </>}
    <View style={ui.stack}>
      <Text style={ui.h2} accessibilityRole="header">{t('queue.notes')}</Text>
      {notesError ? <><Message>{notesError}</Message><Button label={t('common.retry')} mode="secondary" onPress={mark} /></> : null}
      {notes.map((note, index) => <View key={`${note.created_at}-${index}`} style={ui.surface}>
        <Text style={ui.body}>{note.note}</Text>
      </View>)}
    </View>
  </Screen>;
}

const styles = StyleSheet.create({
  mast: { padding: 22, gap: 14, borderRadius: 24, overflow: 'hidden' },
  emergency: { padding: 14, backgroundColor: '#FBE4EC', borderRadius: 16 },
  emergencyText: { fontSize: 16, fontWeight: '700', color: '#7F1740' },
  priority: { paddingVertical: 5, paddingHorizontal: 10, borderRadius: 8, overflow: 'hidden', fontSize: 12, fontWeight: '700' },
});
