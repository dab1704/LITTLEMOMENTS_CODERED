// Welcome: shown once, right after a brand-new sign-up.
// 5 intro screens, name, age, first baby, where baby is, the first voice check-in, who helps, then home.
// Name and age are required (no Skip). The tap pages have Skip and "Skip the rest". No score or result is ever shown here.
// Every page after the intro is silent except the recording screen's own line.
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';

import { saveWelcomeContext } from '../../../api';
import { useAppearance } from '../../appearance';
import { ChoiceCard, Choices, COLORS, Heading, Page, PrimaryButton, resetTo, type } from '../../components/auth';
import { ShowFirstName, useShowFirstName } from '../../components/ShowFirstName';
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
// step numbers after the intro
const NAME = 5;
const AGE = 6;
const FIRST = 7;
const WHERE = 8;
const VOICE = 9;
const HELP = 10; // days since delivery is already asked at sign-up, so it is not asked again
const TOTAL = 11;
// which recording plays when each screen opens (every other screen is silent)
const CLIP_FOR_STEP = { 0: 'welcome', 2: 'privacy', 4: 'help', [VOICE]: 'ready' };

const HOME_HELP = [
  { label: 'My partner', value: 'partner' }, { label: 'My family', value: 'family' },
  { label: 'Friends or neighbours', value: 'friends' }, { label: 'Mostly on my own', value: 'alone' },
];
const FIRST_BABY = [{ label: 'Yes', value: 'yes' }, { label: 'No', value: 'no' }];
// "Not sure" saves nothing (value null)
const BABY_WHERE = [
  { label: 'At home', value: 'home' }, { label: 'In hospital or SNCU', value: 'hospital' }, { label: 'Not sure', value: null },
];
// step -> the tap page's question, answer key and choices
const QUESTIONS = {
  [FIRST]: { title: 'Is this your first baby?', key: 'first_baby', options: FIRST_BABY, rest: true },
  [WHERE]: { title: 'Where is your baby right now?', key: 'baby_location', options: BABY_WHERE, rest: true },
  [HELP]: { title: 'Who helps you at home?', key: 'home_help', options: HOME_HELP, rest: false },
};

// same rule as profile.js: digits only, 1 to 120
const validAge = (text) => /^\d{1,3}$/.test(text) && Number(text) >= 1 && Number(text) <= 120;
// the server only ever gets a band, never her exact age
const ageBand = (n) => (n < 18 ? 'under_18' : n < 25 ? '18_24' : n < 30 ? '25_29' : n < 35 ? '30_34' : '35_plus');

export default function Welcome() {
  const router = useRouter();
  const { mother, refreshBanner } = useSession();
  const { profile, setProfile } = useAppearance();
  const [name, setName] = useState(profile?.name ?? ''); // prefilled if she already has a name
  const [age, setAge] = useState(profile?.age ? String(profile.age) : '');
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const share = useShowFirstName(mother?.token);   // "Show my first name on my record" (OFF unless she turns it on)
  const [nameError, setNameError] = useState(false);
  useEffect(() => { if (share.saved) setName((old) => old || share.saved); }, [share.saved]); // a name the server already holds
  const [unusable, setUnusable] = useState(0); // clips that could not be used (one retry, then move on)

  // each screen plays its own line when it opens; leaving the flow stops her
  // every step change (Next, Skip, an answer, Not now) first stops the previous line; then this step's line, if it has one
  // Auto-play only while this screen is focused (never on mount: the Stack keeps earlier screens mounted).
  // Blur and unmount both stop her. ONE VOICE AT A TIME: stopMaya() runs before any new line.
  const pending = useRef(null); // a line asked for by a button ("Not now"), played once the next step has opened
  useFocusEffect(useCallback(() => {
    stopMaya();
    const key = pending.current ?? CLIP_FOR_STEP[step];
    pending.current = null;
    if (key) void playMaya(key);
    return () => stopMaya();
  }, [step]));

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
      motherToken={mother?.token}
      title="Tell us about your day for about 30 seconds."
      description={MAYA_TEXT.ready}
      guide="Find a quiet room and speak the way you normally would. 20 to 30 seconds is plenty. This is only a first step. Nothing is decided from one recording."
      backLabel="Not now"
      unclearText="Let's try once more, somewhere quiet."
      onBack={() => { pending.current = 'understand'; setStep(HELP); }} // "Not now": one of only two places 'understand' plays (the other is Singing in the baby diary)
      onDiscard={() => setStep(HELP)} // Discard a finished clip: silent, just moves on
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

  // tap pages: a null value (Not sure, Skip) saves nothing for that question
  const answer = (key, value) => {
    if (key && value) setAnswers((old) => ({ ...old, [key]: value }));
    if (step === HELP) void finish(key && value ? { [key]: value } : {});
    else setStep(step + 1);
  };
  // required pages: no Skip, no "Skip the rest"
  const saveName = async () => {
    setNameError(false);
    try { await share.save(name); setStep(AGE); } catch { setNameError(true); }    // her choice must really be saved
  };
  const saveAge = () => {
    const n = Number(age);
    // the same name and age the profile screen uses, so it does not ask again
    void setProfile({ ...(profile ?? {}), name: name.trim(), age: String(n) });
    setAnswers((old) => ({ ...old, age_band: ageBand(n) }));
    setStep(FIRST);
  };

  const inputStyle = { marginTop: 24, minHeight: 56, borderRadius: 16, borderWidth: 1.5, borderColor: COLORS.border, backgroundColor: '#fff', paddingHorizontal: 18, fontSize: 18, color: COLORS.ink, fontFamily: 'DMSans_400Regular' };
  if (step === NAME) {
    return (
      <Page key={step} back={false} progress={[step + 1, TOTAL]} footer={<PrimaryButton label="Next" onPress={saveName} disabled={!name.trim()} />}>
        <Heading title="What should we call you?" sub="Just a first name is fine." />
        <TextInput accessibilityLabel="Your first name" value={name} onChangeText={(v) => setName(v.slice(0, 60))} maxLength={60}
          autoCapitalize="words" returnKeyType="done" onSubmitEditing={() => name.trim() && saveName()}
          placeholder="Your name" placeholderTextColor={COLORS.grey} style={inputStyle} />
        <ShowFirstName on={share.on} onChange={share.setOn} ink={COLORS.ink} quiet={COLORS.grey} accent={theme.primary} />
        {nameError ? <Text accessibilityRole="alert" style={[type.sub, { color: COLORS.ink, marginTop: 12 }]}>We could not save that choice. Check your connection, use letters only for your first name, and try again.</Text> : null}
      </Page>
    );
  }
  if (step === AGE) {
    return (
      <Page key={step} back={false} progress={[step + 1, TOTAL]} footer={<PrimaryButton label="Next" onPress={saveAge} disabled={!validAge(age)} />}>
        <Heading title="How old are you?" sub="Numbers only." />
        <TextInput accessibilityLabel="Your age" value={age} onChangeText={(v) => setAge(v.replace(/\D/g, '').slice(0, 3))} maxLength={3}
          keyboardType="number-pad" returnKeyType="done" onSubmitEditing={() => validAge(age) && saveAge()}
          placeholder="Your age" placeholderTextColor={COLORS.grey} style={inputStyle} />
      </Page>
    );
  }

  // Skip = this page only. "Skip the rest" (the two tap pages only) = on to the first voice recording, keeping her answers.
  const q = QUESTIONS[step];
  const footer = (
    <>
      <Pressable accessibilityRole="button" accessibilityLabel="Skip" onPress={() => answer(null, null)} style={{ minHeight: 48, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>Skip</Text>
      </Pressable>
      {q.rest ? (
        <Pressable accessibilityRole="button" accessibilityLabel="Skip the rest" onPress={() => setStep(VOICE)} style={{ minHeight: 48, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={[type.sub, { color: theme.primary, fontFamily: 'DMSans_600SemiBold' }]}>Skip the rest</Text>
        </Pressable>
      ) : null}
    </>
  );
  return (
    <Page key={step} back={false} progress={[step + 1, TOTAL]} footer={footer}>
      <Heading title={q.title} sub="Just tap one. You can skip this." />
      <Choices>
        {q.options.map((o) => <ChoiceCard key={o.label} label={o.label} onPress={() => answer(q.key, o.value)} />)}
      </Choices>
    </Page>
  );
}
