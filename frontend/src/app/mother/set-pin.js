// Placeholder: the real "Set your PIN" screen comes next.
// The button only exists so the home screen can be reached until then.
import { useRouter } from 'expo-router';

import { Heading, Page, PrimaryButton } from '../../components/auth';

export default function SetPin() {
  const router = useRouter();
  return (
    <Page back={false} footer={<PrimaryButton label="Continue to home" onPress={() => router.replace('/mother/home')} />}>
      <Heading title="Coming next" sub="Set your PIN" />
    </Page>
  );
}
