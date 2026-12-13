import { useEffect, useState } from 'react';
import { Image, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { useLocalSearchParams, router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { launchImageLibraryAsync } from 'expo-image-picker';
import { useAppearance } from '../../appearance';
import { Action, Icon, Title } from '../../components/Moments';
import { art } from '../../components/MomentsArt';
import { Screen } from '../../components/Screen';
import { ShowFirstName, useShowFirstName } from '../../components/ShowFirstName';
import { useSession } from '../../session';

const characters = ['flower', 'moon', 'voice'];

export default function Profile() {
  const { t } = useTranslation();
  const { edit } = useLocalSearchParams();
  const { palette, profile, setProfile } = useAppearance();
  // not editing: skip the name and age pages if they are already saved (onboarding may have saved the name)
  const hasName = !edit && !!profile?.name?.trim();
  const hasAge = !edit && /^\d{1,3}$/.test(String(profile?.age ?? '')) && Number(profile.age) >= 1 && Number(profile.age) <= 120;
  const steps = ['name', 'age', 'photo'].filter(kind => !(kind === 'name' && hasName) && !(kind === 'age' && hasAge));
  const [step, setStep] = useState(0);
  const idx = ['name', 'age', 'photo'].indexOf(steps[Math.min(step, steps.length - 1)]); // 0 name, 1 age, 2 photo
  const last = steps.length - 1;
  const [name, setName] = useState(edit || hasName ? profile?.name ?? '' : '');
  const [age, setAge] = useState(edit || hasAge ? String(profile?.age ?? '') : '');
  const [avatar, setAvatar] = useState(edit ? profile?.avatar ?? null : null);
  const [photoError, setPhotoError] = useState(false);
  const { mother } = useSession();
  const share = useShowFirstName(mother?.token);   // OFF unless she turns it on; kept on the server for her next login
  const showsName = steps.includes('name');
  // after a fresh login this phone may not know her name: use the one the server holds
  useEffect(() => { if (share.saved) setName(old => old || share.saved); }, [share.saved]);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const validAge = (/^\d{1,3}$/.test(age) && Number(age) >= 1 && Number(age) <= 120);

  async function choosePhoto() {
    setPhotoError(false);
    try {
      const result = await launchImageLibraryAsync({ mediaTypes: ['images'], quality: .55, allowsEditing: true, aspect: [1, 1] });
      if (!result.canceled) setAvatar({ uri: result.assets[0].uri });
    } catch {
      setPhotoError(true);
    }
  }
  async function finish() {
    if (saving || !name.trim() || !validAge) return;
    setSaving(true);
    setSaveError(false);
    try {
      if (showsName) await share.save(name);          // only her first word, only if the switch is on
      await setProfile({ name: name.trim(), age, avatar });
      router.replace(edit ? '/mother/home' : '/');
    } catch { setSaveError(true); } finally { setSaving(false); }
  }

  return <Screen color={palette.ground}>
    <View style={styles.top}>
      <Pressable accessibilityLabel={t('common.back')} accessibilityRole="button" style={styles.back} onPress={() => step ? setStep(step - 1) : (router.canGoBack() ? router.back() : router.replace('/mother/home'))}>
        <Icon name="back" color={palette.ink} />
      </Pressable>
      {steps.map((_, index) => <View key={index} style={[styles.segment, { backgroundColor: index <= step ? palette.rose : palette.edge }]} />)}
    </View>
    <View style={styles.panel}>
      <Image source={idx === 2 && avatar ? avatar.uri ? { uri: avatar.uri } : art[avatar.kind] : art[idx === 0 ? 'flower' : idx === 1 ? 'moon' : 'maya']}
        style={[styles.photo, avatar?.uri && idx === 2 ? { borderRadius: 58 } : null]} />
    </View>
    <Title>{t(['moments.nameTitle', 'moments.ageTitle', 'moments.photoTitle'][idx])}</Title>
    <Text style={{ color: palette.quiet, fontSize: 16, lineHeight: 23 }}>{t(['moments.nameBody', 'moments.ageBody', 'moments.photoBody'][idx])}</Text>
    {idx < 2 ? <TextInput accessibilityLabel={t(idx === 0 ? 'moments.name' : 'moments.age')}
      keyboardType={idx === 0 ? 'default' : 'number-pad'} value={idx === 0 ? name : age}
      onChangeText={idx === 0 ? setName : value => setAge(value.replace(/\D/g, ''))} maxLength={idx === 0 ? 50 : 3}
      placeholder={t(idx === 0 ? 'moments.name' : 'moments.age')} placeholderTextColor={palette.quiet}
      style={[styles.input, { color: palette.ink, backgroundColor: palette.paper, borderColor: palette.edge }]} /> :
      <View style={styles.avatars}>{characters.map(kind => <Pressable key={kind} accessibilityRole="button"
        accessibilityLabel={t(`moments.avatar_${kind}`)} accessibilityState={{ selected: avatar?.kind === kind }}
        onPress={() => setAvatar({ kind })} style={[styles.avatar, { backgroundColor: palette.paper, borderColor: avatar?.kind === kind ? palette.rose : palette.edge }]}>
        <Image style={styles.avatarImage} source={art[kind]} />
      </Pressable>)}</View>}
    {idx === 0 && mother?.token ? <ShowFirstName on={share.on} onChange={share.setOn} ink={palette.ink} quiet={palette.quiet} accent={palette.rose} /> : null}
    {idx === 2 ? <Action secondary icon="image" label={t('moments.pickPhoto')} onPress={choosePhoto} /> : null}
    {photoError ? <Text accessibilityRole="alert" style={{ color: palette.rose }}>{t('moments.photoError')}</Text> : null}
    {saveError ? <Text accessibilityRole="alert" style={{ color: palette.rose }}>Your profile could not be saved. Please check your connection and try again. A first name can use letters only.</Text> : null}
    <Action busy={saving} label={t(step < last ? 'common.next' : edit ? 'common.save' : 'moments.finish')} disabled={idx === 0 ? !name.trim() : idx === 1 && !validAge}
      onPress={() => step < last ? setStep(step + 1) : finish()} />
    {idx === 2 && (avatar || edit) ? <Action secondary label={t('moments.noAvatar')} onPress={() => setAvatar(null)} /> : null}
  </Screen>;
}

const styles = StyleSheet.create({
  top: { flexDirection: 'row', alignItems: 'center', gap: 7 },
  back: { width: 45, height: 45, justifyContent: 'center' },
  segment: { flex: 1, height: 4, borderRadius: 3 },
  panel: { height: 225, alignItems: 'center', justifyContent: 'center' },
  photo: { width: 193, height: 193, resizeMode: 'contain' },
  input: { borderRadius: 15, minHeight: 56, borderWidth: 1, paddingHorizontal: 15, fontSize: 18 },
  avatars: { flexDirection: 'row', gap: 9 },
  avatar: { borderRadius: 24, width: 65, height: 65, borderWidth: 2, alignItems: 'center', justifyContent: 'center' },
  avatarImage: { width: 61, height: 61, resizeMode: 'contain' },
});
