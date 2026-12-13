import { ArtworkImage as Image } from '../../components/ArtworkImage';
import { GlassSheen } from '../../components/Moments';
import { useFocusEffect, useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import {  Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path } from 'react-native-svg';
import { useAppearance } from '../../appearance';
import { Icon } from '../../components/Moments';
import { OutlineButton, PlumButton } from '../../components/Screen';
import { UnsentCard } from '../../components/UnsentCard';
import { getDiaryHistory } from '../../../api';
import { useSession } from '../../session';
import { fonts, shadow } from '../../theme';

const ink = '#42152F';
import { dayKey, summarise } from '../../diaryDays';
// `written` = the days she wrote something; she can go back week by week as far as her first entry
function WeekStrip({ router, written = new Set(), earliest = null }) {
  const [weekOffset, setWeekOffset] = useState(0);
  const today = new Date();
  const monday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (today.getDay() + 6) % 7 + weekOffset * 7);
  const atStart = !earliest || dayKey(monday) <= earliest;      // no earlier week has anything in it
  const atEnd = weekOffset >= 0;                                  // never past this week
  return <View><View style={styles.weekHeader}>
    <Pressable accessibilityRole="button" accessibilityLabel="Previous week" disabled={atStart} accessibilityState={{ disabled: atStart }} onPress={() => setWeekOffset(value => value - 1)} style={[styles.weekArrow, atStart && { opacity: .3 }]}><Icon name="back" color={ink} size={17} /></Pressable>
    <Text style={styles.weekCaption}>{monday.toLocaleDateString('en', { month: 'long', year: 'numeric' })}</Text>
    <Pressable accessibilityRole="button" accessibilityLabel="Next week" disabled={atEnd} accessibilityState={{ disabled: atEnd }} onPress={() => setWeekOffset(value => value + 1)} style={[styles.weekArrow, atEnd && { opacity: .3 }]}><Icon name="chevron" color={ink} size={17} /></Pressable>
  </View><View style={styles.week} accessibilityLabel={`Week of ${monday.toLocaleDateString()}`}>
    {Array.from({ length: 7 }, (_, i) => {
      const day = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i);
      const current = day.toDateString() === today.toDateString();
      const key = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`;
      return <Pressable key={key} accessibilityRole="button" onPress={() => router.push({ pathname: '/mother/journal-day', params: { date: key } })} style={[styles.day, current && styles.currentDay]} accessibilityLabel={`Open diary entries for ${day.toDateString()}${current ? ', today' : ''}`}>
        <Text style={[styles.dayName, current && styles.daySelected]}>{day.toLocaleDateString('en', { weekday: 'short' })}</Text>
        <Text style={[styles.dayNumber, current && styles.daySelected]}>{day.getDate()}</Text>
        {written.has(key) ? <View accessibilityLabel="Has a diary entry" style={[styles.entryDot, current && { backgroundColor: '#FFFFFF' }]} /> : <View style={styles.dotSpace} />}
      </Pressable>;
    })}
  </View></View>;
}
function HomeTabs({ router }) {
  const tabs = [{ name: 'home', label: 'Today', active: true }, { name: 'book', label: 'Diary', href: '/mother/diary?entry=write' }, { name: 'maya', label: 'Maya', href: '/mother/checkin' }, { name: 'help', label: 'Help', href: '/mother/emergency' }];
  return <View style={styles.nav} accessibilityRole="tablist"><GlassSheen />{tabs.map(tab => <Pressable key={tab.name} accessibilityRole="tab" accessibilityLabel={tab.label}
    accessibilityState={{ selected: !!tab.active }} onPress={() => tab.href && router.navigate(tab.href)} style={({ pressed }) => [styles.navItem, tab.active && styles.navActive, pressed && { opacity: .65 }]}>
    <Icon name={tab.name} size={23} color={tab.active ? '#A14485' : ink} /><Text style={[styles.navLabel, tab.active && { color: '#913C79' }]}>{tab.label}</Text>
  </Pressable>)}</View>;
}
export default function MotherHome() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { profile } = useAppearance();
  const { mother, restoreMother, lockMother, signOutMother } = useSession();
  const { note } = useLocalSearchParams();
  const [problem, setProblem] = useState(false);
  const [menu, setMenu] = useState(false);
  const leaving = useRef(false);
  // the days she wrote something, for the dots under the week strip (text never leaves the phone's memory here)
  const [diaryDays, setDiaryDays] = useState({ written: [], earliest: null });
  useFocusEffect(useCallback(() => {
    if (!mother?.token) return undefined;
    let active = true;
    getDiaryHistory(mother.token).then(data => { if (active) setDiaryDays(summarise(data)); }).catch(() => {});
    return () => { active = false; };
  }, [mother?.token]));
  const notes = String(note || '').split(',');
  const lock = () => { leaving.current = true; setMenu(false); lockMother(); router.replace('/'); };
  const signOut = async () => { leaving.current = true; setMenu(false); await signOutMother(); router.replace('/'); };
  useEffect(() => { if (!mother && !leaving.current) restoreMother().then(ok => setProblem(!ok)); }, [mother, restoreMother]);
  return <View style={styles.root}>
    <Image source={require('../../../assets/moments/home-light-background.png')} resizeMode="cover" style={StyleSheet.absoluteFill} pointerEvents="none" accessible={false} />
    <ScrollView removeClippedSubviews={false} showsVerticalScrollIndicator={false} contentContainerStyle={[styles.content, { paddingTop: insets.top + 12, paddingBottom: Math.max(insets.bottom, 12) + 104 }]}>
      <View style={styles.top}>
        <Pressable accessibilityRole="button" accessibilityLabel="Menu" onPress={() => setMenu(true)} style={styles.menuButton}><Icon name="menu" color={ink} size={26} /></Pressable>
        <View style={styles.brand} accessibilityLabel="LittleMoments"><Svg width="22" height="16" viewBox="0 0 22 16" accessible={false}><Path d="M11 15C5 14 2 10 1 4c5 0 9 3 10 8C12 6 16 2 22 1c-1 7-5 12-11 14Z" fill="#AA5B95" /></Svg><Text style={styles.brandText}>LittleMoments</Text></View>
        <View style={styles.menuButton} />
      </View>
      <View style={styles.greeting}><Text accessibilityRole="header" style={styles.hello}>{profile?.name ? `Hello, ${profile.name}` : 'Hello'} <Text style={styles.wave}>👋</Text></Text><Text style={styles.tagline}>A little space for you</Text></View>
      <UnsentCard />
      <WeekStrip router={router} written={new Set(diaryDays.written)} earliest={diaryDays.earliest} />
      <View style={styles.diaryCard}>
        <View style={styles.diaryHeader}><View style={styles.diaryCopy}><Text accessibilityRole="header" style={styles.diaryTitle}>Your diary</Text><View style={styles.accentLine} /><Text style={styles.diarySubtitle}>Your thoughts, in your own time.</Text></View><Image source={require('../../../assets/moments/plum-journal.png')} resizeMode="contain" style={styles.diaryImage} accessible={false} /></View>
        <Pressable accessibilityRole="button" accessibilityLabel="See all diary entries" onPress={() => router.push('/mother/diary-history')} style={({ pressed }) => [styles.historyLink, pressed && { opacity: .7 }]}><Text style={styles.historyLinkText}>See all entries  →</Text></Pressable>
        <View style={styles.diaryActions}>{[{ label: 'Write a note', icon: 'book', entry: 'write' }, { label: 'Message for baby', icon: 'mic', entry: 'baby' }].map(action => <Pressable key={action.entry} accessibilityRole="button" accessibilityLabel={action.label} onPress={() => router.push(action.entry === 'baby' ? '/mother/baby-diary' : { pathname: '/mother/diary', params: { entry: action.entry } })} style={({ pressed }) => [styles.diaryAction, pressed && { opacity: .7 }]}><Icon name={action.icon} color={ink} size={20} /><Text style={styles.diaryActionText}>{action.label}</Text></Pressable>)}</View>
      </View>
      <View style={styles.mayaCard}>
        <View pointerEvents="none" style={styles.mayaFrame}><Image source={require('../../../assets/moments/maya-seated-rest.png')} resizeMode="contain" style={styles.mayaImage} accessible={false} /></View>
        <View style={styles.mayaCopy}><Text accessibilityRole="header" style={styles.mayaTitle}>{'A moment\nwith Maya'}</Text><View style={styles.accentLine} /><Text style={styles.mayaSubtitle}>How are you feeling today?</Text><Pressable accessibilityRole="button" accessibilityLabel="Check in with Maya" onPress={() => router.push('/mother/checkin')} style={({ pressed }) => [styles.mayaButton, pressed && { opacity: .7 }]}><Text style={styles.mayaButtonText}>Check in</Text></Pressable></View>
      </View>
      {/* Talk card: whole card is one button that opens the voice check-in */}
      <Pressable accessibilityRole="button" accessibilityLabel="Talk to us. Voice check-in. Just say how you feel." onPress={() => router.push('/mother/talk')} style={({ pressed }) => [styles.diaryCard, styles.talkCard, pressed && { opacity: .7 }]}>
        <View style={styles.talkIcon}><Icon name="speaker" color={ink} size={22} /></View>
        <View style={styles.diaryCopy}><Text style={styles.talkTitle}>Talk to us</Text><Text style={styles.diarySubtitle}>Just say how you feel.</Text></View>
        <Icon name="chevron" color={ink} size={17} />
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel="Find care near you" onPress={() => router.push('/mother/find-care')} style={({ pressed }) => [styles.care, pressed && { transform: [{ scale: .97 }] }]}><Text style={styles.careText}>🏥  Find care near you  →</Text></Pressable>
      {notes.includes('saved') ? <Text style={styles.note}>Your note was saved.</Text> : null}
      {notes.includes('voiceSaved') ? <Text style={styles.note}>Your voice note was saved.</Text> : null}
      {notes.includes('voiceUnclear') ? <Text style={styles.note}>We could not hear that well. Try again somewhere quiet.</Text> : null}
      {notes.includes('early') ? <Pressable accessibilityRole="button" onPress={() => router.push('/mother/checkin')} style={styles.noticeButton}><Text style={styles.note}>Would you like to do your check-in now?</Text></Pressable> : null}
      {problem ? <Text accessibilityRole="alert" style={styles.note}>We could not open your account on this phone. Please sign in again from the start screen.</Text> : null}
    </ScrollView>
    <View style={[styles.navWrap, { bottom: Math.max(insets.bottom, 12) }]}><HomeTabs router={router} /></View>
    <Modal transparent visible={menu} animationType="fade" onRequestClose={() => setMenu(false)}><View style={styles.scrim}>
      <Pressable style={StyleSheet.absoluteFill} onPress={() => setMenu(false)} accessibilityRole="button" accessibilityLabel="Close menu" />
      <View style={styles.sheet}><PlumButton label="Lock diary" onPress={lock} /><OutlineButton label="Edit my profile" onPress={() => { setMenu(false); router.push('/mother/profile?edit=1'); }} /><OutlineButton label="Voice check-in" onPress={() => { setMenu(false); router.push('/mother/talk'); }} /><OutlineButton label="Sign out" onPress={signOut} /></View>
    </View></Modal>
  </View>;
}
const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#F9DEDE' },
  content: { paddingHorizontal: 20, maxWidth: 600, width: '100%', alignSelf: 'center' }, top: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  menuButton: { width: 44, height: 48, justifyContent: 'center' }, brand: { alignItems: 'center' }, brandText: { fontFamily: fonts.display, color: ink, fontSize: 21, letterSpacing: -.5 },
  greeting: { marginTop: 20 }, hello: { fontFamily: fonts.display, color: ink, fontSize: 36, lineHeight: 43 }, wave: { fontFamily: undefined, fontSize: 30 }, tagline: { fontFamily: fonts.display, color: '#9D5B87', fontSize: 19, lineHeight: 26, fontStyle: 'italic' },
  weekHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', marginTop: 10 }, weekArrow: { width: 40, height: 40, alignItems: 'center', justifyContent: 'center' }, weekCaption: { minWidth: 110, textAlign: 'center', fontFamily: fonts.body, color: '#814C70', fontSize: 12 },
  week: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 0, marginBottom: 20 }, day: { minHeight: 65, flex: 1, alignItems: 'center', justifyContent: 'center', gap: 4, borderRadius: 17 },
  currentDay: { backgroundColor: '#C17CB5', borderWidth: 1, borderColor: 'rgba(255,255,255,.75)', shadowColor: '#A3478C', shadowOpacity: .22, shadowRadius: 10, shadowOffset: { width: 0, height: 4 }, elevation: 3 },
  entryDot: { width: 5, height: 5, borderRadius: 3, backgroundColor: '#D18FB4' }, dotSpace: { width: 5, height: 5 },
  dayName: { fontFamily: fonts.body, fontSize: 12, color: ink }, dayNumber: { fontFamily: fonts.display, fontSize: 19, color: ink }, daySelected: { color: '#FFFFFF' },
  diaryCard: { padding: 18, borderRadius: 24, backgroundColor: 'rgba(255,247,245,.64)', borderWidth: 1, borderColor: 'rgba(255,255,255,.9)', ...shadow },
  diaryHeader: { minHeight: 128, flexDirection: 'row', alignItems: 'center' }, diaryCopy: { flex: 1 }, diaryTitle: { fontFamily: fonts.display, fontSize: 29, color: ink },
  historyLink: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' }, historyLinkText: { fontFamily: fonts.bold, fontSize: 13, color: '#913C79' },
  accentLine: { width: 30, height: 3, borderRadius: 2, backgroundColor: '#D18FB4', marginTop: 10, marginBottom: 10 }, diarySubtitle: { fontFamily: fonts.display, fontSize: 17, lineHeight: 23, color: ink }, diaryImage: { width: 130, height: 132 },
  diaryActions: { flexDirection: 'row', gap: 8, marginTop: 10 }, diaryAction: { flex: 1, minHeight: 50, paddingHorizontal: 7, borderRadius: 16, backgroundColor: 'rgba(255,255,255,.46)', borderColor: 'rgba(255,255,255,.85)', borderWidth: 1, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 6 }, diaryActionText: { flexShrink: 1, fontFamily: fonts.bold, fontSize: 12, color: ink, textAlign: 'center' },
  mayaCard: { minHeight: 208, marginTop: 14, borderRadius: 24, backgroundColor: '#EED3E9', borderWidth: 1, borderColor: 'rgba(255,255,255,.9)', overflow: 'hidden', ...shadow }, mayaFrame: { position: 'absolute', top: 12, bottom: 10, right: -8, width: '50%' }, mayaImage: { width: '100%', height: '100%' }, mayaCopy: { width: '58%', padding: 18, alignItems: 'flex-start' }, mayaTitle: { fontFamily: fonts.display, fontSize: 25, lineHeight: 30, color: ink }, mayaSubtitle: { fontFamily: fonts.display, fontSize: 16, lineHeight: 21, color: ink }, mayaButton: { marginTop: 13, minHeight: 43, minWidth: 100, paddingHorizontal: 18, borderRadius: 24, backgroundColor: '#68224F', justifyContent: 'center', alignItems: 'center' }, mayaButtonText: { fontFamily: fonts.bold, fontSize: 14, color: '#FFF8FC' },
  talkCard: { minHeight: 72, marginTop: 14, flexDirection: 'row', alignItems: 'center', gap: 14 }, talkIcon: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: '#F1D4E9' }, talkTitle: { fontFamily: fonts.display, fontSize: 22, color: ink },
  voiceShortcut: { minHeight: 62, marginTop: 12, paddingHorizontal: 16, paddingVertical: 9, borderRadius: 20, backgroundColor: 'rgba(255,249,249,.7)', borderWidth: 1, borderColor: '#FFF', flexDirection: 'row', alignItems: 'center', gap: 12 }, voiceShortcutTitle: { fontFamily: fonts.bold, fontSize: 14, color: ink }, voiceShortcutCaption: { fontFamily: fonts.body, fontSize: 12, color: '#76586B', marginTop: 2 },
  care: { alignSelf: 'center', minHeight: 48, justifyContent: 'center', marginVertical: 16, paddingHorizontal: 20, backgroundColor: '#F4C8C1', borderRadius: 25, borderWidth: 1, borderColor: '#F5BEB8' }, careText: { fontFamily: fonts.bold, fontSize: 14, color: '#943D34' },
  navWrap: { position: 'absolute', left: 0, right: 0, paddingHorizontal: 20, alignItems: 'center' }, nav: { width: '100%', maxWidth: 560, flexDirection: 'row', padding: 5, borderRadius: 30, backgroundColor: 'rgba(255,255,255,.78)', borderWidth: 1.5, borderColor: 'rgba(255,255,255,.95)', ...shadow }, navItem: { flex: 1, minHeight: 55, alignItems: 'center', justifyContent: 'center', gap: 2, borderRadius: 24 }, navActive: { backgroundColor: '#F1D4E9' }, navLabel: { fontFamily: fonts.body, fontSize: 10, color: ink },
  note: { fontFamily: fonts.bold, fontSize: 14, lineHeight: 20, color: ink, marginBottom: 12 }, noticeButton: { minHeight: 44, justifyContent: 'center' }, scrim: { flex: 1, backgroundColor: 'rgba(46,26,38,.55)', justifyContent: 'flex-end', padding: 20 }, sheet: { backgroundColor: '#FFF9F8', borderRadius: 24, padding: 20, gap: 12, marginBottom: 24 },
});
