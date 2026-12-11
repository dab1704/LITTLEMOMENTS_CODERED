import { Redirect, router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { useTranslation } from 'react-i18next';
import { getDue, sendDiary } from '../../../api';
import { useAppearance } from '../../appearance';
import { DiaryHome, DiaryNavigation, WeeklyReminder } from '../../components/DiaryExperience';
import { PaperDiary } from '../../components/PaperDiary';
import { Action } from '../../components/Moments';
import { Background, Message, Screen, ui } from '../../components/Screen';
import { VoiceRecorder } from '../../components/VoiceRecorder';
import { useSession } from '../../session';

export default function Diary() {
  const { t } = useTranslation();
  const { entry } = useLocalSearchParams();
  const { palette, setProfile } = useAppearance();
  const { mother, safety, notice, bannerError, refreshBanner, lockMother, claimWeeklyReminder } = useSession();
  const [page, setPage] = useState(entry === 'write' ? 'write' : 'home');
  const [draft, setDraft] = useState('');
  const [state, setState] = useState('');
  const [weeklyReminder, setWeeklyReminder] = useState(false);
  const [earlyCheckin, setEarlyCheckin] = useState(false);
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const backHome = useCallback(() => setPage('home'), []);

  const motherId = mother?.id;

  useFocusEffect(useCallback(() => {
    if (!motherId || page !== 'home' || safety?.active || bannerError || earlyCheckin) return;
    let active = true;
    getDue(motherId).then(result => {
      if (active && result.due === true && claimWeeklyReminder(motherId)) setWeeklyReminder(true);
    }).catch(() => {});
    return () => { active = false; };
  }, [motherId, page, safety?.active, bannerError, earlyCheckin, claimWeeklyReminder]));

  if (!mother) return <Redirect href="/mother/pin" />;

  async function save() {
    if (inFlight.current || !draft.trim()) return;
    inFlight.current = true;
    setBusy(true);
    setState('');
    try {
      const response = await sendDiary(mother.id, draft.trim());
      setDraft('');
      setPage('home');
      if (response.screen === 'emergency') {
        notice(response);
        router.push('/mother/emergency');
      } else {
        setState('saved');
      }
    } catch {
      setState('error');
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  function open(next) {
    setState('');
    setPage(next);
  }

  if (page === 'voice') return <VoiceRecorder motherId={mother.id} onBack={backHome} onDone={refreshBanner}
    onSaved={(early, usable) => {
      setEarlyCheckin(early);
      setState(usable ? 'voiceSaved' : 'voiceUnclear');
      backHome();
    }} />;

  if (page === 'write') return <PaperDiary value={draft} onChange={setDraft} busy={busy} onSave={save}
    onBack={backHome} error={state === 'error'} safety={safety} onHelp={() => router.push('/mother/emergency')} />;

  return <View style={{ flex: 1, backgroundColor: palette.ground }}>
    <Background start={palette.ground} end={palette.backdrop} />
    <Screen color="transparent" footer={<DiaryNavigation openDiary={() => open('write')} />}>
      {safety?.active ? <View style={[ui.stack, { backgroundColor: palette.tint, padding: 12, borderRadius: 16 }]}>
        <Text style={{ color: palette.ink }}>{safety.message || t('emergency.reassurance')}</Text>
        <Action label={t('diary.help')} onPress={() => router.push('/mother/emergency')} />
      </View> : null}
      {bannerError ? <View style={ui.stack}>
        <Message>{t('emergency.refreshError')}</Message>
        <Action secondary label={t('common.retry')} onPress={refreshBanner} />
      </View> : null}
      {state === 'saved' || state === 'voiceSaved' ? <Message good>{t(`diary.${state}`)}</Message> : null}
      {state === 'voiceUnclear' ? <Message>{t('voice.unclear')}</Message> : null}
      {earlyCheckin ? <View style={[ui.surface, { backgroundColor: palette.paper, borderColor: palette.edge }]}>
        <Text style={{ color: palette.ink }}>{t('voice.checkinEarly')}</Text>
        <Action label={t('checkin.title')} onPress={() => { setEarlyCheckin(false); router.push('/mother/checkin'); }} />
        <Action secondary label={t('voice.checkinLater')} onPress={() => setEarlyCheckin(false)} />
      </View> : null}
      {weeklyReminder && !safety?.active && !earlyCheckin && !bannerError ? <WeeklyReminder
        onClose={() => setWeeklyReminder(false)}
        onOpen={() => { setWeeklyReminder(false); router.push('/mother/checkin'); }} /> : null}
      <DiaryHome openDiary={() => open('write')} openVoice={() => open('voice')}
        onLock={() => { lockMother(); setProfile(null); router.replace('/mother/pin'); }} />
    </Screen>
  </View>;
}
