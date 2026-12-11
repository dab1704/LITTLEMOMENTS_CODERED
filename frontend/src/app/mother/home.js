// Mother home: links to Mayank's check-in, journal and voice note screens, and to the talk screen.
// His screens read their own session (useSession), so we hand over the login saved by the join flows.
import { useRouter } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useEffect, useState } from 'react';
import { Text } from 'react-native';

import { ChoiceCard, Choices, Heading, Page, type } from '../../components/auth';
import { useSession } from '../../session';

export default function MotherHome() {
  const router = useRouter();
  const { mother, openMother } = useSession();
  const [problem, setProblem] = useState(false);

  useEffect(() => {
    if (mother) return;
    (async () => {
      try {
        const id = await SecureStore.getItemAsync('motherId');
        const token = await SecureStore.getItemAsync('motherToken');
        if (id && token) await openMother({ id, token }, false); // false: do not save a second copy
      } catch {
        // his session code only opens on a demo server for now
        setProblem(true);
      }
    })();
  }, [mother, openMother]);

  return (
    <Page back={false}>
      <Heading title="How would you like to start?" sub="Pick one. You can come back here any time." />
      <Choices gap={14}>
        <ChoiceCard label="Check in with Maya" onPress={() => router.push('/mother/checkin')} />
        <ChoiceCard label="Write in my journal" onPress={() => router.push({ pathname: '/mother/diary', params: { entry: 'write' } })} />
        <ChoiceCard label="Record a voice note" onPress={() => router.push('/mother/diary')} />
        <ChoiceCard label="Talk (voice check-in)" onPress={() => router.push('/mother/talk')} />
      </Choices>
      {problem ? (
        <Text style={[type.sub, { color: '#9A2F1F', marginTop: 20 }]}>
          The check-in, journal and voice note need the demo server for now. Talk works on any server.
        </Text>
      ) : null}
    </Page>
  );
}
