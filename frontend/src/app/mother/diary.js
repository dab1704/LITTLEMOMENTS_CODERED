// Diary: only the writing page. (Voice messages for baby live in baby-diary.js and are never sent.) Home is mother/home.
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import * as SecureStore from 'expo-secure-store';
import { Alert } from 'react-native';
import { sendDiary } from '../../../api';
import { PaperDiary } from '../../components/PaperDiary';
import { SendProblem } from '../../components/SendProblem';
import { useSession } from '../../session';
import { draftKey as draftKeyFor, unsent } from '../../unsent';

export default function Diary() {
  const { entry } = useLocalSearchParams();
  const { mother, safety, notice } = useSession();
  // the diary only has the writing page now; an old link with entry=voice also lands here
  const page = 'write';
  const [draft, setDraft] = useState('');
  const [problem, setProblem] = useState(null); // { kept, error } when a note could not be sent
  const [busy, setBusy] = useState(false);
  const [draftStatus, setDraftStatus] = useState('loading');
  const [closing, setClosing] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const inFlight = useRef(false);
  const writes = useRef(Promise.resolve());
  const revision = useRef(0);
  const draftKey = draftKeyFor(mother?.id);
  const backHome = useCallback((note = '') => router.replace(note ? { pathname: '/mother/home', params: { note } } : '/mother/home'), []);

  useEffect(() => {
    if (!mother || page !== 'write') return;
    let active = true;
    SecureStore.getItemAsync(draftKey).then(value => {
      if (active) { setDraft(value || ''); setDraftStatus(value ? 'saved' : 'ready'); }
    }).catch(() => { if (active) setDraftStatus('error'); });
    return () => { active = false; };
  }, [draftKey, mother?.id, page]);

  function changeDraft(value) {
    setDraft(value);
    const current = ++revision.current;
    setDraftStatus('saving');
    writes.current = writes.current.catch(() => {}).then(() => SecureStore.setItemAsync(draftKey, value));
    writes.current.then(() => { if (current === revision.current) setDraftStatus('saved'); })
      .catch(() => { if (current === revision.current) setDraftStatus('error'); });
  }

  async function closeDiary() {
    if (draftStatus === 'error') {
      Alert.alert('Draft not saved', 'Your draft could not be saved on this device. Keep writing or leave without saving.', [
        { text: 'Keep writing', style: 'cancel' },
        { text: 'Leave without saving', style: 'destructive', onPress: () => setClosing(true) },
      ]);
      return;
    }
    try { await writes.current; } catch {
      Alert.alert('Draft not saved', 'Please keep this screen open and try editing again.');
      return;
    }
    setClosing(true);
  }

  if (!mother) return <Redirect href="/" />;

  async function save() {
    if (inFlight.current || !draft.trim()) return;
    inFlight.current = true;
    setBusy(true);
    setProblem(null);
    try {
      const response = await sendDiary(mother.id, draft.trim(), mother.token);
      await writes.current.catch(() => {});
      await SecureStore.deleteItemAsync(draftKey).catch(() => {});
      await unsent.remove('diary', mother.id);
      setDraft('');
      notice(response);
      if (response.screen === 'emergency') {
        router.push('/mother/emergency'); // the emergency screen links on to "Find care"
      } else if (response.suggested_care?.kind === 'clinic_list') {
        router.push('/mother/find-care');
      } else {
        setSubmitted(true);
        setClosing(true);
      }
    } catch (error) {
      // her words stay in the box, and a copy is kept in case it cannot be sent now
      setProblem({ error, kept: await unsent.keep({ kind: 'diary', motherId: mother.id, text: draft.trim() }) });
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  if (page === 'write') return <>
    <PaperDiary value={draft} onChange={changeDraft} busy={busy || draftStatus === 'loading'} onSave={save}
      onBack={closeDiary} closing={closing} onClosed={() => backHome(submitted ? 'saved' : '')} draftStatus={draftStatus}
      safety={safety} onHelp={() => router.push('/mother/emergency')} />
    <SendProblem visible={!!problem} error={problem?.error} kept={problem?.kept} onRetry={save} onClose={() => setProblem(null)} />
  </>;
}
