// Self sign-up, question 2: language.
import { useLocalSearchParams, useRouter } from 'expo-router';
import { ChoiceCard, Choices, Heading, Page } from '../../components/auth';

export default function SelfLanguage() {
  const router = useRouter();
  const { days } = useLocalSearchParams();
  const go = (language) => router.push({ pathname: '/mother/self-story', params: { days, language } });
  return (
    <Page progress={[2, 4]}>
      <Heading title="Which language do you prefer?" sub="We will show your questions in this language." />
      <Choices>
        <ChoiceCard label="English" onPress={() => go('en')} />
        <ChoiceCard label="ಕನ್ನಡ (Kannada)" onPress={() => go('kn')} />
      </Choices>
    </Page>
  );
}
