// Self sign-up, question 1: how long ago was the baby born?
import { useRouter } from 'expo-router';
import { ChoiceCard, Choices, Heading, Page } from '../../components/auth';

// each answer becomes one number for the server (days_postpartum, roughly the middle of the range)
const OPTIONS = [
  { label: 'A few days', days: 3 },
  { label: '1 to 2 weeks', days: 10 },
  { label: '3 to 6 weeks', days: 30 },
  { label: '6 weeks to 3 months', days: 70 },
  { label: 'Longer', days: 180 },
];

export default function SelfBorn() {
  const router = useRouter();
  return (
    <Page progress={[1, 4]}>
      <Heading title="How long ago was your baby born?" sub="This helps us time your check-ins." />
      <Choices>
        {OPTIONS.map((o) => (
          <ChoiceCard
            key={o.days}
            label={o.label}
            onPress={() => router.push({ pathname: '/mother/self-language', params: { days: String(o.days) } })}
          />
        ))}
      </Choices>
    </Page>
  );
}
