// No recording for the baby diary in a browser: go to the page that says so.
import { Redirect } from 'expo-router';

export default function BabyRecord() {
  return <Redirect href="/mother/baby-diary" />;
}
