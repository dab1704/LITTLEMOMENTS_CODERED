// Diary: only the writing page and the voice recorder. Home is mother/home.
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import * as SecureStore from 'expo-secure-store';
import { Alert } from 'react-native';
import { sendDiary } from '../../../api';
import { PaperDiary } from '../../components/PaperDiary';
import { VoiceRecorder } from '../../components/VoiceRecorder';
import { useSession } from '../../session';

export default function Diary() {
  const { entry } = useLocalSearchParams();
  const { mother, safety, notice, refreshBanner } = useSession();
  // the diary has no home of its own: with no entry asked for we go to the one home
  const page = entry === 'voice' ? 'voice' : 'write';
  const [draft, setDraft] = useState('');
  const [state, setState] = useState('');
  const [busy, setBusy] = useState(false);
  const [draftStatus, setDraftStatus] = useState('loading');
  const [closing, setClosing] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const inFlight = useRef(false);
  const writes = useRef(Promise.resolve());
  const revision = useRef(0);
  const draftKey = `diary_draft_${String(mother?.id || '').replace(/[^a-zA-Z0-9._-]/g, '_')}`;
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
    setState('');
    try {
      const response = await sendDiary(mother.id, draft.trim());
      await writes.current.catch(() => {});
      await SecureStore.deleteItemAsync(draftKey).catch(() => {});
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
    } catch {
      setState('error');
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  if (page === 'voice') return <VoiceRecorder motherId={mother.id} onBack={() => backHome()} onDone={refreshBanner}
    onSaved={(early, usable) => backHome(`${usable ? 'voiceSaved' : 'voiceUnclear'}${early ? ',early' : ''}`)} />;

  if (page === 'write') return <PaperDiary value={draft} onChange={changeDraft} busy={busy || draftStatus === 'loading'} onSave={save}
    onBack={closeDiary} closing={closing} onClosed={() => backHome(submitted ? 'saved' : '')} draftStatus={draftStatus}
    error={state === 'error'} safety={safety} onHelp={() => router.push('/mother/emergency')} />;
}
