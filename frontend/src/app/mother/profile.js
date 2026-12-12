import { useState } from 'react';
import { Image, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { useLocalSearchParams, router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { launchImageLibraryAsync } from 'expo-image-picker';
import { useAppearance } from '../../appearance';
import { Action, Icon, Title } from '../../components/Moments';
import { art } from '../../components/MomentsArt';
import { Screen } from '../../components/Screen';

const characters = ['flower', 'moon', 'voice'];

export default function Profile() {
  const { t } = useTranslation();
  const { edit } = useLocalSearchParams();
  const { palette, profile, setProfile } = useAppearance();
  const [step, setStep] = useState(0);
  const [name, setName] = useState(edit ? profile?.name ?? '' : '');
  const [age, setAge] = useState(edit ? profile?.age ?? '' : '');
  const [avatar, setAvatar] = useState(edit ? profile?.avatar ?? null : null);
  const [photoError, setPhotoError] = useState(false);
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
      await setProfile({ name: name.trim(), age, avatar });
      router.replace(edit ? '/mother/home' : '/');
    } catch { setSaveError(true); } finally { setSaving(false); }
  }

  return <Screen color={palette.ground}>
    <View style={styles.top}>
      <Pressable accessibilityLabel={t('common.back')} accessibilityRole="button" style={styles.back} onPress={() => step ? setStep(step - 1) : router.back()}>
        <Icon name="back" color={palette.ink} />
      </Pressable>
      {[0, 1, 2].map(index => <View key={index} style={[styles.segment, { backgroundColor: index <= step ? palette.rose : palette.edge }]} />)}
    </View>
    <View style={styles.panel}>
      <Image source={step === 2 && avatar ? avatar.uri ? { uri: avatar.uri } : art[avatar.kind] : art[step === 0 ? 'flower' : step === 1 ? 'moon' : 'maya']}
        style={[styles.photo, avatar?.uri && step === 2 ? { borderRadius: 58 } : null]} />
    </View>
    <Title>{t(['moments.nameTitle', 'moments.ageTitle', 'moments.photoTitle'][step])}</Title>
    <Text style={{ color: palette.quiet, fontSize: 16, lineHeight: 23 }}>{t(['moments.nameBody', 'moments.ageBody', 'moments.photoBody'][step])}</Text>
    {step < 2 ? <TextInput accessibilityLabel={t(step === 0 ? 'moments.name' : 'moments.age')}
      keyboardType={step === 0 ? 'default' : 'number-pad'} value={step === 0 ? name : age}
      onChangeText={step === 0 ? setName : value => setAge(value.replace(/\D/g, ''))} maxLength={step === 0 ? 50 : 3}
      placeholder={t(step === 0 ? 'moments.name' : 'moments.age')} placeholderTextColor={palette.quiet}
      style={[styles.input, { color: palette.ink, backgroundColor: palette.paper, borderColor: palette.edge }]} /> :
      <View style={styles.avatars}>{characters.map(kind => <Pressable key={kind} accessibilityRole="button"
        accessibilityLabel={t(`moments.avatar_${kind}`)} accessibilityState={{ selected: avatar?.kind === kind }}
        onPress={() => setAvatar({ kind })} style={[styles.avatar, { backgroundColor: palette.paper, borderColor: avatar?.kind === kind ? palette.rose : palette.edge }]}>
        <Image style={styles.avatarImage} source={art[kind]} />
      </Pressable>)}</View>}
    {step === 2 ? <Action secondary icon="image" label={t('moments.pickPhoto')} onPress={choosePhoto} /> : null}
    {photoError ? <Text accessibilityRole="alert" style={{ color: palette.rose }}>{t('moments.photoError')}</Text> : null}
    {saveError ? <Text accessibilityRole="alert" style={{ color: palette.rose }}>Your profile could not be saved. Please try again.</Text> : null}
    <Action busy={saving} label={t(step < 2 ? 'common.next' : edit ? 'common.save' : 'moments.finish')} disabled={step === 0 ? !name.trim() : step === 1 && !validAge}
      onPress={() => step < 2 ? setStep(step + 1) : finish()} />
    {step === 2 && (avatar || edit) ? <Action secondary label={t('moments.noAvatar')} onPress={() => setAvatar(null)} /> : null}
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
