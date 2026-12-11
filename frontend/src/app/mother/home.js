// Mother home: a calm 2x2 grid. Check-in, journal and voice note are Mayank's screens; Talk is the voice check-in.
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';

import { useAppearance } from '../../appearance';
import { Heading, Page, type } from '../../components/auth';
import { DiaryNavigation } from '../../components/DiaryExperience';
import { Icon } from '../../components/Moments';
import { OutlineButton, PlumButton } from '../../components/Screen';
import { useSession } from '../../session';
import { fonts, shadow, sizes, theme } from '../../theme';

const TILES = [
  { label: 'Check in with Maya', icon: 'maya', href: '/mother/checkin' },
  { label: 'Write in my journal', icon: 'book', href: { pathname: '/mother/diary', params: { entry: 'write' } } },
  { label: 'Record a voice note', icon: 'mic', href: { pathname: '/mother/diary', params: { entry: 'voice' } } },
  { label: 'Talk', icon: 'speaker', href: '/mother/talk' },
];

export default function MotherHome() {
  const router = useRouter();
  const { profile } = useAppearance();
  const { mother, restoreMother, lockMother, signOutMother } = useSession();
  const { note } = useLocalSearchParams(); // e.g. "saved" or "voiceSaved,early" sent back by the diary
  const [problem, setProblem] = useState(false);
  const [menu, setMenu] = useState(false);
  const leaving = useRef(false); // set when she locks or signs out, so we do not log her straight back in
  const notes = String(note || '').split(',');

  // Lock keeps her login and PIN on the phone; sign out forgets them. Both go to the start screen.
  const lock = () => { leaving.current = true; setMenu(false); lockMother(); router.replace('/'); };
  const signOut = async () => { leaving.current = true; setMenu(false); await signOutMother(); router.replace('/'); };

  // pick up the login saved by the link-code, self sign-up or demo screens
  useEffect(() => {
    if (!mother && !leaving.current) restoreMother().then((ok) => setProblem(!ok));
  }, [mother, restoreMother]);

  return (
    <Page back={false} footer={<DiaryNavigation active="home" />}>
      <View style={{ alignItems: 'flex-end' }}>
        <Pressable accessibilityRole="button" accessibilityLabel="Menu" onPress={() => setMenu(true)} style={styles.menuButton}>
          <Icon name="more" color={theme.primary} size={22} />
        </Pressable>
      </View>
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
      <Pressable
        accessibilityRole="link"
        accessibilityLabel="Find care near you"
        onPress={() => router.push('/mother/find-care')}
        style={{ minHeight: 48, justifyContent: 'center', marginTop: 16 }}
      >
        <Text style={[type.sub, { color: theme.accent, textDecorationLine: 'underline' }]}>Find care near you</Text>
      </Pressable>
      {notes.includes('saved') ? <Text style={styles.note}>Your note was saved.</Text> : null}
      {notes.includes('voiceSaved') ? <Text style={styles.note}>Your voice note was saved.</Text> : null}
      {notes.includes('voiceUnclear') ? <Text style={styles.note}>We could not hear that well. Try again somewhere quiet.</Text> : null}
      {notes.includes('early') ? (
        <Pressable accessibilityRole="button" onPress={() => router.push('/mother/checkin')} style={{ minHeight: 48, justifyContent: 'center' }}>
          <Text style={[type.sub, { color: theme.accent, textDecorationLine: 'underline' }]}>Would you like to do your check-in now?</Text>
        </Pressable>
      ) : null}
      {problem ? (
        <Text style={[type.sub, { color: theme.primary, fontFamily: fonts.bold, marginTop: 20 }]}>
          We could not open your account on this phone. Please sign in again from the start screen.
        </Text>
      ) : null}
      <Modal transparent visible={menu} animationType="fade" onRequestClose={() => setMenu(false)}>
        <Pressable style={styles.scrim} onPress={() => setMenu(false)} accessibilityRole="button" accessibilityLabel="Close menu">
          <View style={styles.sheet}>
            <PlumButton label="Lock diary" onPress={lock} />
            <OutlineButton label="Edit my profile" onPress={() => { setMenu(false); router.push('/mother/profile?edit=1'); }} />
            <OutlineButton label="Sign out" onPress={signOut} />
          </View>
        </Pressable>
      </Modal>
    </Page>
  );
}

const styles = StyleSheet.create({
  menuButton: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: theme.card, borderWidth: 1, borderColor: theme.border },
  note: { fontFamily: fonts.bold, fontSize: 15, color: theme.accent, marginTop: 16 },
  scrim: { flex: 1, backgroundColor: 'rgba(46,26,38,.55)', justifyContent: 'flex-end', padding: sizes.screenPadding },
  sheet: { backgroundColor: theme.card, borderRadius: sizes.radius, padding: 20, gap: 12, marginBottom: 24 },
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
