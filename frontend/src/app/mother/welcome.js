// Welcome: shown once, right after a brand-new sign-up.
// 5 intro screens, the first voice check-in, then silent tap pages (name, age band, first baby, where baby is, who helps), then home.
// Skip is on every screen and has no penalty. No score or result is ever shown here.
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';

import { saveWelcomeContext } from '../../../api';
import { useAppearance } from '../../appearance';
import { ChoiceCard, Choices, COLORS, Heading, Page, PrimaryButton, resetTo, type } from '../../components/auth';
import { VoiceRecorder } from '../../components/VoiceRecorder';
import { MAYA_TEXT, playMaya, stopMaya } from '../../mayaVoice';
import { clearWelcome } from '../../onboarding';
import { useSession } from '../../session';
import { theme } from '../../theme';

const INTRO = [
  { title: 'Welcome to LittleMoments', text: [MAYA_TEXT.welcome, 'A quiet place to check in with yourself after your baby is born. It is screening support, not a diagnosis.'] },
  { title: 'Your diary', text: 'Write a little each day, in your own words. Your diary is locked with your PIN on this phone.' },
  { title: 'Voice', text: [MAYA_TEXT.privacy, 'Baby diary: your messages stay on this phone. If you were talking, a copy is analysed to notice changes in your voice, then deleted. Only numbers are kept.'] },
  { title: 'Maya and Talk', text: 'Maya is a friendly voice in the app. Open Talk and just say how you feel.' },
  { title: 'Help is close by', text: [MAYA_TEXT.help, 'The Emergency screen shows who to call, at any time. Find care helps you look for a clinic near you. LittleMoments cannot call you, so please reach out yourself when you need help.'] },
];
// which recording plays when each screen opens (the other screens are silent)
const CLIP_FOR_STEP = { 0: 'welcome', 2: 'privacy', 4: 'help', 5: 'ready' };
const VOICE = 5; // the step numbers after the intro
// "getting to know you" pages, all silent (no clip is listed for them above)
const NAME = 6;
const AGE = 7;
const FIRST = 8;
const WHERE = 9;
const HELP = 10; // days since delivery is already asked at sign-up, so it is not asked again
const TOTAL = 11;

const HOME_HELP = [
  { label: 'My partner', value: 'partner' }, { label: 'My family', value: 'family' },
  { label: 'Friends or neighbours', value: 'friends' }, { label: 'Mostly on my own', value: 'alone' },
];
// value null = "Prefer not to say": nothing is saved for that question
const AGE_BANDS = [
  { label: 'Under 18', value: 'under_18' }, { label: '18 to 24', value: '18_24' }, { label: '25 to 29', value: '25_29' },
  { label: '30 to 34', value: '30_34' }, { label: '35 or older', value: '35_plus' }, { label: 'Prefer not to say', value: null },
];
const FIRST_BABY = [{ label: 'Yes', value: 'yes' }, { label: 'No', value: 'no' }, { label: 'Prefer not to say', value: null }];
const BABY_WHERE = [
  { label: 'Home', value: 'home' }, { label: 'Still in hospital', value: 'hospital' },
  { label: 'Special care unit (SNCU)', value: 'sncu' }, { label: 'Prefer not to say', value: null },
];
// step -> the page's question, answer key and choices
const QUESTIONS = {
  [AGE]: { title: 'How old are you?', key: 'age_band', options: AGE_BANDS },
  [FIRST]: { title: 'Is this your first baby?', key: 'first_baby', options: FIRST_BABY },
  [WHERE]: { title: 'Where is your baby right now?', key: 'baby_location', options: BABY_WHERE },
  [HELP]: { title: 'Who helps you at home?', key: 'home_help', options: HOME_HELP },
};

export default function Welcome() {
  const router = useRouter();
  const { mother, refreshBanner } = useSession();
  const { profile, setProfile } = useAppearance();
  const [name, setName] = useState(profile?.name ?? ''); // prefilled if she already has a name
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const [unusable, setUnusable] = useState(0); // clips that could not be used (one retry, then move on)

  // each screen plays its own line when it opens; leaving the flow stops her
  useEffect(() => { if (CLIP_FOR_STEP[step]) void playMaya(CLIP_FOR_STEP[step]); }, [step]);
  useEffect(() => () => stopMaya(), []);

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
      description={MAYA_TEXT.ready}
      guide="Find a quiet room and speak the way you normally would. 20 to 30 seconds is plenty. This is only a first step. Nothing is decided from one recording."
      backLabel="Not now"
      unclearText="Let's try once more, somewhere quiet."
      onBack={() => { void playMaya('understand'); setStep(HELP); }} // "Not now"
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
        footer={<><PrimaryButton label="Next" onPress={() => { stopMaya(); setStep(step + 1); }} />{skip}</>}>
        <Heading title={page.title} />
        {[].concat(page.text).map((line) => <Text key={line} style={[type.body, { fontSize: 17, lineHeight: 25, color: theme.ink, marginTop: 16 }]}>{line}</Text>)}
      </Page>
    );
  }

  // move on; a null value (Prefer not to say, Skip) saves nothing for that question
  const answer = (key, value) => {
    if (key && value) setAnswers((old) => ({ ...old, [key]: value }));
    if (step === HELP) void finish(key && value ? { [key]: value } : {});
    else setStep(step + 1);
  };
  const saveName = () => {
    const clean = name.trim().slice(0, 40);
    if (clean) setProfile({ ...(profile ?? {}), name: clean }); // the same name the home screen greets her with; kept on this phone
    setStep(NAME + 1);
  };
  // Skip = this page only. Skip the rest = straight to home, keeping what she already answered.
  const footer = (
    <>
      <Pressable accessibilityRole="button" accessibilityLabel="Skip" onPress={() => (step === NAME ? setStep(AGE) : answer(null, null))} style={{ minHeight: 48, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>Skip</Text>
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel="Skip the rest" onPress={() => void finish({})} style={{ minHeight: 48, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>Skip the rest</Text>
      </Pressable>
    </>
  );

  if (step === NAME) {
    return (
      <Page key={step} back={false} progress={[step + 1, TOTAL]} footer={<><PrimaryButton label="Next" onPress={saveName} disabled={!name.trim()} />{footer}</>}>
        <Heading title="What should we call you?" sub="Just a first name is fine." />
        <TextInput
          accessibilityLabel="Your first name"
          value={name}
          onChangeText={(v) => setName(v.slice(0, 40))}
          maxLength={40}
          autoCapitalize="words"
          returnKeyType="done"
          onSubmitEditing={() => name.trim() && saveName()}
          placeholder="Your name"
          placeholderTextColor={COLORS.grey}
          style={{ marginTop: 24, minHeight: 56, borderRadius: 16, borderWidth: 1.5, borderColor: COLORS.border, backgroundColor: '#fff', paddingHorizontal: 18, fontSize: 18, color: COLORS.ink, fontFamily: 'DMSans_400Regular' }}
        />
      </Page>
    );
  }

  const q = QUESTIONS[step];
  return (
    <Page key={step} back={false} progress={[step + 1, TOTAL]} footer={footer}>
      <Heading title={q.title} sub="Just tap one. You can skip this." />
      <Choices>
        {q.options.map((o) => <ChoiceCard key={o.label} label={o.label} onPress={() => answer(q.key, o.value)} />)}
      </Choices>
    </Page>
  );
}
