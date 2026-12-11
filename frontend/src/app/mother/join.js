// "How are you joining?": nurse code (existing screen) or on my own.
import { useRouter } from 'expo-router';

import { ChoiceCard, Choices, Heading, Page } from '../../components/auth';

export default function Join() {
  const router = useRouter();
  return (
    <Page>
      <Heading title="How are you joining?" sub="Choose the one that fits you." />
      <Choices gap={14}>
        <ChoiceCard label="My nurse gave me a code" onPress={() => router.push('/mother/link')} />
        <ChoiceCard label="I'm joining on my own" onPress={() => router.push('/mother/self-born')} />
      </Choices>
    </Page>
  );
}
