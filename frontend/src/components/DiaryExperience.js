import { useState } from 'react';
import { Animated, Image, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { useAppearance } from '../appearance';
import { Action, Glass, GlassSheen, Icon, Title, useOneShot } from './Moments';
import { MayaPortrait } from './Maya';
import { Background } from './Screen';
import { art } from './MomentsArt';
import { fonts, shadow, theme } from '../theme';

const tabs = [
  { icon: 'home', label: 'moments.today', href: '/mother/home' },
  { icon: 'book', label: 'moments.diary', opensDiary: true },
  { icon: 'maya', label: 'checkin.title', href: '/mother/checkin' },
  { icon: 'help', label: 'moments.help', href: '/mother/emergency' },
];

// Bottom tab bar: four equal columns, a plum line icon on each, the open tab in plum.
export function DiaryNavigation({ active = 'home', openDiary }) {
  const { t } = useTranslation();
  return <View accessibilityRole="tablist" style={styles.tabs}><GlassSheen />
    {tabs.map(item => {
      const on = active === item.icon;
      const color = on ? '#913C79' : '#543047';
      return <Pressable key={item.icon} accessibilityRole="tab" accessibilityLabel={t(item.label)}
        accessibilityState={{ selected: on }} onPress={() => {
          if (on) return;
          if (item.opensDiary && openDiary) openDiary();
          else if (item.icon === 'home') { try { if (router.canDismiss?.()) router.dismissAll(); } catch {} router.replace('/mother/home'); } // Today = the one home
          else router.navigate(item.opensDiary ? '/mother/diary?entry=write' : item.href);
        }} style={({ pressed }) => [styles.tab, on && { backgroundColor: 'rgba(231,188,220,.54)', borderWidth: 1, borderColor: 'rgba(255,255,255,.9)' }, pressed && { opacity: .68 }]}>
        <Icon name={item.icon} color={color} size={22} />
        <Text numberOfLines={1} style={{ color, fontSize: 12, fontFamily: on ? fonts.bold : fonts.body, textAlign: 'center' }}>{t(item.label)}</Text>
      </Pressable>;
    })}
  </View>;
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
  mayaSignature: { fontFamily: fonts.display, fontSize: 28, lineHeight: 33 },
  mayaCopy: { width: '60%', padding: 18, gap: 7 },
  mayaArt: { position: 'absolute', right: -19, bottom: -33, width: 170, height: 198, resizeMode: 'contain' },
  mayaBody: { fontSize: 14, lineHeight: 18 },
  mayaLink: { fontWeight: '700', flexShrink: 1 },
  mayaButton: { minHeight: 38, flexDirection: 'row', gap: 5, alignItems: 'center', alignSelf: 'flex-start' },
  tabs: { flexDirection: 'row', padding: 6, gap: 4, borderRadius: 28, backgroundColor: 'rgba(255,255,255,.78)', borderWidth: 1, borderColor: 'rgba(255,255,255,.95)', ...shadow },
  tab: { flex: 1, minHeight: 56, alignItems: 'center', justifyContent: 'center', gap: 3, borderRadius: 22, paddingHorizontal: 2 },
  modal: { flex: 1, backgroundColor: 'rgba(46,26,38,.45)', padding: 17, paddingTop: 64, paddingBottom: 35 },
  drawer: { width: '83%', maxWidth: 335, flex: 1 },
  drawerPanel: { padding: 17, overflow: 'hidden' },
});
