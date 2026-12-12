// Welcome: shown once, right after a brand-new sign-up.
// 5 intro screens, the first voice check-in, then two tap questions, then home.
// Skip is on every screen and has no penalty. No score or result is ever shown here.
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { saveWelcomeContext } from '../../../api';
import { ChoiceCard, Choices, Heading, Page, PrimaryButton, resetTo, type } from '../../components/auth';
import { VoiceRecorder } from '../../components/VoiceRecorder';
import { clearWelcome } from '../../onboarding';
import { useSession } from '../../session';
import { theme } from '../../theme';

const INTRO = [
  { title: 'Welcome to LittleMoments', text: 'A quiet place to check in with yourself after your baby is born. It is screening support, not a diagnosis.' },
  { title: 'Your diary', text: 'Write a little each day, in your own words. Your diary is locked with your PIN on this phone.' },
  { title: 'Voice', text: ['Voice check-ins: your audio is deleted after it is analysed. Only numbers are kept.', 'Baby diary: your messages stay on this phone. If you were talking, a copy is analysed to notice changes in your voice, then deleted. Only numbers are kept.'] },
  { title: 'Maya and Talk', text: 'Maya is a friendly voice in the app. Open Talk and just say how you feel.' },
  { title: 'Help is close by', text: 'The Emergency screen shows who to call, at any time. Find care helps you look for a clinic near you. LittleMoments cannot call you, so please reach out yourself when you need help.' },
];
const VOICE = 5; // the step numbers after the intro
const HELP = 6;
const SLEEP = 7;
const TOTAL = 8;

const HOME_HELP = [
  { label: 'My partner', value: 'partner' }, { label: 'My family', value: 'family' },
  { label: 'Friends or neighbours', value: 'friends' }, { label: 'Mostly on my own', value: 'alone' },
];
const SLEEP_LAST_NIGHT = [
  { label: 'I slept fairly well', value: 'well' }, { label: 'I slept a little', value: 'some' },
  { label: 'I hardly slept', value: 'little' },
];

export default function Welcome() {
  const router = useRouter();
  const { mother, refreshBanner } = useSession();
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const [unusable, setUnusable] = useState(0); // clips that could not be used (one retry, then move on)

  // shown once: clear the mark as soon as she arrives
  useEffect(() => { void clearWelcome(mother?.id); }, [mother?.id]);

  const home = () => resetTo(router, '/mother/home');
  const finish = async (final) => {
    const all = { ...answers, ...final };
    // best effort: if it cannot be saved she still goes home. Context only, never a safety input.
    if (mother?.token && Object.keys(all).length) await saveWelcomeContext(mother.token, all).catch(() => {});
    home();
  };

  // first voice check-in: the same recorder as the diary voice note, with its own words
  if (step === VOICE) {
    return <VoiceRecorder
      motherId={mother?.id}
      title="Tell us about your day for about 30 seconds."
      description="Find a quiet room and speak the way you normally would. 20 to 30 seconds is plenty."
      guide="This is only a first step. Nothing is decided from one recording."
      backLabel="Not now"
      unclearText="Let's try once more, somewhere quiet."
      onBack={() => setStep(HELP)}
      onDone={refreshBanner}
      onSaved={() => setStep(HELP)}
      onUnusable={() => {
        if (unusable >= 1) setStep(HELP); // already tried twice: move on, nothing is blocked
        else setUnusable(1);
      }}
    />;
  }

  const skip = (
    <Pressable accessibilityRole="button" accessibilityLabel="Skip" onPress={home} style={{ minHeight: 48, alignItems: 'center', justifyContent: 'center' }}>
      <Text style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>Skip</Text>
    </Pressable>
  );

  if (step < INTRO.length) {
    const page = INTRO[step];
    return (
      <Page back={false} progress={[step + 1, TOTAL]}
        footer={<><PrimaryButton label="Next" onPress={() => setStep(step + 1)} />{skip}</>}>
        <Heading title={page.title} />
        {[].concat(page.text).map((line) => <Text key={line} style={[type.body, { fontSize: 17, lineHeight: 25, color: theme.ink, marginTop: 16 }]}>{line}</Text>)}
      </Page>
    );
  }

  // two tap questions that sign-up does not ask. Context only; skipping is fine.
  const isHelp = step === HELP;
  const options = isHelp ? HOME_HELP : SLEEP_LAST_NIGHT;
  const next = (value) => {
    const key = isHelp ? 'home_help' : 'sleep_last_night';
    if (isHelp) {
      setAnswers((old) => (value ? { ...old, [key]: value } : old));
      setStep(SLEEP);
    } else {
      void finish(value ? { [key]: value } : {});
    }
  };
  return (
    <Page key={step} back={false} progress={[step + 1, TOTAL]} footer={<Pressable accessibilityRole="button" accessibilityLabel="Skip" onPress={() => (isHelp ? next(null) : void finish({}))}
      style={{ minHeight: 48, alignItems: 'center', justifyContent: 'center' }}><Text style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>Skip</Text></Pressable>}>
      <Heading title={isHelp ? 'Who helps you at home?' : 'How did you sleep last night?'} sub="Just tap one. You can skip this." />
      <Choices>
        {options.map((o) => <ChoiceCard key={o.value} label={o.label} onPress={() => next(o.value)} />)}
      </Choices>
    </Page>
  );
}
