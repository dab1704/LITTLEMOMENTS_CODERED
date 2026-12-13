// Browser version of the baby diary: recordings are kept on a phone, so there is nothing to save here.
import { Redirect } from 'expo-router';

import { Heading, Page, type } from '../../components/auth';
import { useSession } from '../../session';
import { Text } from 'react-native';

export default function BabyDiary() {
  const { mother } = useSession();
  if (!mother) return <Redirect href="/" />; // the same lock as on the phone

  return (
    <Page>
      <Heading title="Baby diary" />
      <Text style={[type.sub, { marginTop: 16 }]}>Baby diary recordings are available in the mobile app.</Text>
    </Page>
  );
}
