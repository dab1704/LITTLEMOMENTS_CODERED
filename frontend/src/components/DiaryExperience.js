import { useState } from 'react';
import { Animated, Image, Modal, Platform, Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { useAppearance } from '../appearance';
import { Action, Glass, Icon, Title, useOneShot } from './Moments';
import { MayaPortrait } from './Maya';
import { Background } from './Screen';
import { art } from './MomentsArt';

const tabs = [
  { icon: 'home', label: 'moments.today', href: '/mother/diary' },
  { icon: 'book', label: 'moments.diary', opensDiary: true },
  { icon: 'maya', label: 'checkin.title', href: '/mother/checkin' },
  { icon: 'help', label: 'moments.help', href: '/mother/emergency' },
];

const navigationGlass = { glass: 'rgba(255,250,253,.78)', specular: '#FFFFFF' };
const navigationInk = '#3E263E';
const navigationAccent = '#84276B';

export function DiaryNavigation({ active = 'home', openDiary }) {
  const { t } = useTranslation();
  return <Glass radius={36} style={styles.tabs} material={navigationGlass} colorScheme="light" tint={navigationGlass.glass}>
    {tabs.map(item => <Pressable key={item.icon} accessibilityRole="tab" accessibilityLabel={t(item.label)}
      accessibilityState={{ selected: active === item.icon }} onPress={() => {
        if (active === item.icon) return;
        if (item.opensDiary && openDiary) openDiary();
        else router.push(item.opensDiary ? '/mother/diary?entry=write' : item.href);
      }} style={({ pressed }) => [styles.tab, pressed && { opacity: .68 }]}>
      <Glass radius={26} style={StyleSheet.absoluteFill} material={navigationGlass} colorScheme="light"
        tint={active === item.icon ? 'rgba(255,255,255,.93)' : 'rgba(255,255,255,.22)'} />
      <View style={styles.tabLabel}>
        <Icon name={item.icon} color={active === item.icon ? navigationAccent : navigationInk} size={20} />
        <Text style={{ color: active === item.icon ? navigationAccent : navigationInk, fontSize: 11, fontWeight: '700', textAlign: 'center' }}>{t(item.label)}</Text>
      </View>
    </Pressable>)}
  </Glass>;
}

const calendarPalette = {
  light: { ink: '#172641', quiet: '#485878', dateTint: '#F1CAA8', dateInk: '#542C1E',
    glass: 'rgba(242,247,255,.77)', specular: 'rgba(255,255,255,.94)' },
  dark: { ink: '#F3F7FF', quiet: '#B6C6E4', dateTint: '#885032', dateInk: '#FFF1E5',
    glass: 'rgba(32,49,80,.80)', specular: 'rgba(213,229,255,.38)' },
};

function Dates() {
  const { mode } = useAppearance();
  const palette = calendarPalette[mode];
  const { i18n, t } = useTranslation();
  const today = new Date();
  const locale = i18n.language === 'kn' ? 'kn-IN' : 'en-IN';
  return <Glass style={styles.calendar} radius={28} material={palette}>
    <View style={styles.calendarHeading}>
      <Text style={[styles.label, { color: palette.ink }]}>{new Intl.DateTimeFormat(locale, { month: 'long', year: 'numeric' }).format(today)}</Text>
      <Text style={{ color: palette.quiet, fontSize: 13 }}>{t('moments.thisWeek')}</Text>
    </View>
    <View style={styles.dates}>
      {[-3, -2, -1, 0, 1, 2, 3].map(offset => {
        const date = new Date(today.getFullYear(), today.getMonth(), today.getDate() + offset);
        const isToday = offset === 0;
        const label = new Intl.DateTimeFormat(locale, { dateStyle: 'full' }).format(date);
        const content = <View style={styles.date} accessible accessibilityLabel={isToday ? `${t('moments.today')}, ${label}` : label}>
          <Text numberOfLines={1} style={{ fontSize: 10, color: isToday ? palette.dateInk : palette.quiet }}>
            {new Intl.DateTimeFormat(locale, { weekday: 'short' }).format(date)}
          </Text>
          <Text style={{ fontSize: 17, fontWeight: '700', color: isToday ? palette.dateInk : palette.ink }}>{date.getDate()}</Text>
        </View>;
        return isToday ? <Glass key={offset} radius={20} tint={palette.dateTint} material={palette} style={styles.dateSlot}>{content}</Glass> :
          <View key={offset} style={styles.dateSlot}>{content}</View>;
      })}
    </View>
  </Glass>;
}

function Avatar() {
  const { profile, palette } = useAppearance();
  const source = profile?.avatar?.uri ? { uri: profile.avatar.uri } : art[profile?.avatar?.kind || 'flower'];
  return <Image source={source} style={[styles.profilePhoto, { backgroundColor: palette.tint }]} />;
}

function Drawer({ open, onClose, onLock, openDiary, openVoice }) {
  const { palette, mode, setPreference } = useAppearance();
  const { t, i18n } = useTranslation();
  const progress = useOneShot(230);
  return <Modal transparent visible={open} animationType="none" onRequestClose={onClose}>
    <View style={styles.modal}>
      <Pressable style={StyleSheet.absoluteFill} onPress={onClose} accessible={false} importantForAccessibility="no" tabIndex={-1} />
      <Animated.View style={[styles.drawer, { transform: [{ translateX: progress.interpolate({ inputRange: [0, 1], outputRange: [-50, 0] }) }] }]}>
        <Glass radius={31} style={[styles.drawerPanel, { backgroundColor: palette.ground }]} accessibilityViewIsModal>
          <ScrollView contentContainerStyle={{ gap: 13 }} keyboardShouldPersistTaps="handled">
            <View style={styles.toolbar}>
              <Title size={29}>{t('moments.menu')}</Title>
              <Pressable accessibilityRole="button" accessibilityLabel={t('moments.closeMenu')} onPress={onClose} style={styles.menuButton}>
                <Icon name="close" color={palette.ink} />
              </Pressable>
            </View>
            <Action secondary icon="image" label={t('moments.editProfile')} onPress={() => { onClose(); router.push('/mother/profile?edit=1'); }} />
            <View style={[styles.appearance, { borderColor: palette.edge }]}>
              <View style={styles.themeName}>
                <Icon name={mode === 'dark' ? 'moon' : 'sun'} size={19} color={palette.ink} />
                <Text style={{ fontSize: 15, fontWeight: '700', color: palette.ink }}>{t('moments.darkMode')}</Text>
              </View>
              <Switch accessibilityLabel={t('moments.darkMode')} value={mode === 'dark'}
                trackColor={{ false: palette.edge, true: palette.rose }}
                onValueChange={value => setPreference(value ? 'dark' : 'light')} />
            </View>
            <Action secondary icon="book" label={t('diary.write')} onPress={() => { onClose(); openDiary(); }} />
            <Action secondary icon="mic" label={t('voice.start')} onPress={() => { onClose(); openVoice(); }} />
            <Action secondary icon="maya" label={t('checkin.title')} onPress={() => { onClose(); router.push('/mother/checkin'); }} />
            <Action secondary icon="help" label={t('moments.help')} onPress={() => { onClose(); router.push('/mother/emergency'); }} />
            <Action secondary label={i18n.language === 'kn' ? 'English' : 'ಕನ್ನಡ (DRAFT)'}
              onPress={() => void i18n.changeLanguage(i18n.language === 'kn' ? 'en' : 'kn')} />
            <Action secondary label={t('diary.lock')} onPress={() => { onClose(); onLock(); }} />
          </ScrollView>
        </Glass>
      </Animated.View>
    </View>
  </Modal>;
}

export function DiaryHome({ openDiary, openVoice, onLock }) {
  const { profile, palette, mode } = useAppearance();
  const { t } = useTranslation();
  const [menu, setMenu] = useState(false);
  return <>
    <View style={styles.toolbar}>
      <Glass radius={23}><Pressable style={styles.menuButton} accessibilityRole="button" accessibilityLabel={t('moments.menu')}
        onPress={() => setMenu(true)}><Icon name="menu" color={palette.ink} /></Pressable></Glass>
      <Glass radius={29} style={styles.greeting}><Avatar /><Text style={[styles.label, { color: palette.ink }]}>Little Moments</Text></Glass>
    </View>
    <View style={{ gap: 6 }}>
      <Title>{profile?.name ? t('moments.greeting', { name: profile.name }) : t('moments.homeTitle')}</Title>
      <Text style={{ color: palette.quiet, fontSize: 15 }}>{t('moments.homeBody')}</Text>
    </View>
    <Dates />
    <Glass radius={32} style={styles.diaryCard}>
      <View style={styles.diaryHero}>
        <View pointerEvents="none" style={styles.bookBackdrop}>
          <Background start={palette.tint} end={palette.backdrop} radius={80} />
        </View>
        <Image source={art.book} accessible={false} style={styles.bookArt} />
        <Title size={32} style={styles.diaryTitle}>{t('moments.journalShelf')}</Title>
      </View>
      <View style={styles.diaryActions}>
        <Action label={t('diary.write')} icon="book" onPress={openDiary} />
        <Action secondary label={t('voice.start')} icon="mic" onPress={openVoice} />
      </View>
    </Glass>
    <Pressable accessibilityRole="button" accessibilityLabel={t('moments.openWeekly')}
      onPress={() => router.push('/mother/checkin')} style={({ pressed }) => [styles.mayaCard, { borderColor: palette.specular, opacity: pressed ? .9 : 1 }]}>
      <Background start={palette.paper} end={mode === 'dark' ? '#53334F' : '#ECCCEB'} radius={27} />
      <View pointerEvents="none" style={[styles.mayaInset, { borderColor: palette.specular }]} />
      <MayaPortrait style={styles.mayaArt} />
      <View style={styles.mayaCopy}>
        <Text style={[styles.mayaSignature, { color: palette.ink }]}>{t('moments.mayaCardTitle')}</Text>
        <Text style={[styles.mayaBody, { color: palette.quiet }]}>{t('moments.mayaCardBody')}</Text>
        <View style={styles.mayaButton}>
          <Text style={[styles.mayaLink, { color: palette.rose }]}>{t('moments.openWeekly')}</Text>
          <Icon name="chevron" size={14} color={palette.rose} />
        </View>
      </View>
    </Pressable>
    {menu ? <Drawer open onClose={() => setMenu(false)} onLock={onLock} openDiary={openDiary} openVoice={openVoice} /> : null}
  </>;
}

const styles = StyleSheet.create({
  toolbar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  greeting: { flexDirection: 'row', alignItems: 'center', gap: 9, padding: 4, paddingRight: 15 },
  label: { fontSize: 14, fontWeight: '700' },
  profilePhoto: { width: 42, height: 42, borderRadius: 19 },
  menuButton: { minHeight: 46, width: 46, alignItems: 'center', justifyContent: 'center' },
  calendar: { padding: 12, gap: 10 },
  calendarHeading: { flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: 3 },
  dates: { flexDirection: 'row', gap: 2 },
  dateSlot: { flex: 1 },
  date: { alignItems: 'center', gap: 2, justifyContent: 'center', height: 48, borderRadius: 21, paddingHorizontal: 1 },
  diaryCard: { padding: 15, gap: 8, overflow: 'hidden' },
  diaryHero: { minHeight: 120, justifyContent: 'center', overflow: 'hidden' },
  diaryTitle: { width: '52%', paddingLeft: 5 },
  bookBackdrop: { position: 'absolute', right: 11, width: 146, height: 105, borderRadius: 80, transform: [{ rotate: '-17deg' }] },
  bookArt: { position: 'absolute', right: 1, top: -9, width: 160, height: 138, resizeMode: 'contain' },
  diaryActions: { gap: 8 },
  mayaCard: { minHeight: 177, borderRadius: 27, borderWidth: 1, justifyContent: 'center', overflow: 'hidden' },
  mayaInset: { position: 'absolute', top: 5, right: 5, bottom: 5, left: 5, borderRadius: 23, borderWidth: 1, opacity: .34 },
  mayaSignature: { fontFamily: Platform.select({ android: 'serif', default: 'Georgia' }), fontSize: 31, lineHeight: 33, letterSpacing: -.7 },
  mayaCopy: { width: '60%', padding: 18, gap: 7 },
  mayaArt: { position: 'absolute', right: -19, bottom: -33, width: 170, height: 198, resizeMode: 'contain' },
  mayaBody: { fontSize: 14, lineHeight: 18 },
  mayaLink: { fontWeight: '700', flexShrink: 1 },
  mayaButton: { minHeight: 38, flexDirection: 'row', gap: 5, alignItems: 'center', alignSelf: 'flex-start' },
  themeName: { flexDirection: 'row', alignItems: 'center', gap: 9 },
  tabs: { flexDirection: 'row', padding: 5, minHeight: 65 },
  tab: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 4, borderRadius: 28, paddingHorizontal: 2 },
  tabLabel: { zIndex: 1, alignItems: 'center', gap: 4 },
  modal: { flex: 1, backgroundColor: '#15071477', padding: 17, paddingTop: 64, paddingBottom: 35 },
  drawer: { width: '83%', maxWidth: 335, flex: 1 },
  drawerPanel: { padding: 17, overflow: 'hidden' },
  appearance: { borderRadius: 14, borderWidth: 1, paddingHorizontal: 13, minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
});
