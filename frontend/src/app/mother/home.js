// Mother home: a calm 2x2 grid. Check-in, journal and voice note are Mayank's screens; Talk is the voice check-in.
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useAppearance } from '../../appearance';
import { Heading, Page, type } from '../../components/auth';
import { Icon } from '../../components/Moments';
import { useSession } from '../../session';
import { fonts, shadow, sizes, theme } from '../../theme';

const TILES = [
  { label: 'Check in with Maya', icon: 'maya', href: '/mother/checkin' },
  { label: 'Write in my journal', icon: 'book', href: { pathname: '/mother/diary', params: { entry: 'write' } } },
  { label: 'Record a voice note', icon: 'mic', href: '/mother/diary' },
  { label: 'Talk', icon: 'speaker', href: '/mother/talk' },
];

export default function MotherHome() {
  const router = useRouter();
  const { profile } = useAppearance();
  const { mother, restoreMother } = useSession();
  const [problem, setProblem] = useState(false);

  // pick up the login saved by the link-code, self sign-up or demo screens
  useEffect(() => {
    if (!mother) restoreMother().then((ok) => setProblem(!ok));
  }, [mother, restoreMother]);

  return (
    <Page back={false}>
      <Heading title={profile?.name ? `Hello, ${profile.name}` : 'Hello'} sub="Take your time. Pick whatever feels right today." />
      <View style={styles.grid}>
        {TILES.map((tile) => (
          <Pressable
            key={tile.label}
            accessibilityRole="button"
            accessibilityLabel={tile.label}
            onPress={() => router.push(tile.href)}
            style={({ pressed }) => [styles.tile, pressed && { transform: [{ scale: 0.97 }] }]}
          >
            <View style={styles.icon}>
              <Icon name={tile.icon} color={theme.primary} size={26} />
            </View>
            <Text style={styles.label}>{tile.label}</Text>
          </Pressable>
        ))}
      </View>
      {problem ? (
        <Text style={[type.sub, { color: theme.primary, fontFamily: fonts.bold, marginTop: 20 }]}>
          We could not open your account on this phone. Please sign in again from the start screen.
        </Text>
      ) : null}
    </Page>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 14, marginTop: 24 },
  tile: {
    width: '47.5%',
    minHeight: 150,
    borderRadius: sizes.radius,
    backgroundColor: theme.card,
    borderWidth: 1,
    borderColor: theme.border,
    padding: 18,
    justifyContent: 'space-between',
    ...shadow,
  },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: theme.softTeal, alignItems: 'center', justifyContent: 'center' },
  label: { fontFamily: fonts.display, fontSize: 19, lineHeight: 24, color: theme.ink },
});
