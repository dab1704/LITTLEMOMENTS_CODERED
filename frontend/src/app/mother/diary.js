// Diary: only the writing page and the voice recorder. Home is mother/home.
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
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
  const inFlight = useRef(false);
  const backHome = useCallback((note = '') => router.replace(note ? { pathname: '/mother/home', params: { note } } : '/mother/home'), []);

  if (!mother) return <Redirect href="/" />;

  async function save() {
    if (inFlight.current || !draft.trim()) return;
    inFlight.current = true;
    setBusy(true);
    setState('');
    try {
      const response = await sendDiary(mother.id, draft.trim());
      setDraft('');
      notice(response);
      if (response.screen === 'emergency') {
        router.push('/mother/emergency'); // the emergency screen links on to "Find care"
      } else if (response.suggested_care?.kind === 'clinic_list') {
        router.push('/mother/find-care');
      } else {
        backHome('saved');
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

  if (page === 'write') return <PaperDiary value={draft} onChange={setDraft} busy={busy} onSave={save}
    onBack={() => backHome()} error={state === 'error'} safety={safety} onHelp={() => router.push('/mother/emergency')} />;
}
