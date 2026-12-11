import { useRef, useState } from 'react';
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { staffLogin } from '../../../api';
import { Background, Message, Screen } from '../../components/Screen';
import { Glass, Icon, Title } from '../../components/Moments';
import { fonts, sizes, theme } from '../../theme';
import { BrandMark } from '../../components/BrandMark';
import { useAppearance } from '../../appearance';
import { useSession } from '../../session';

export default function StaffLogin() {
  const { t } = useTranslation();
  const { palette } = useAppearance();
  const { setStaff } = useSession();
  const [name, setName] = useState('');
  const [pin, setPin] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const canSubmit = !!name.trim() && pin.length === 6;

  async function signIn() {
    if (sending.current || !canSubmit) return;
    sending.current = true;
    setError('');
    setBusy(true);
    try {
      setStaff(await staffLogin(name.trim(), pin));
      router.replace('/staff/queue');
    } catch (issue) {
      const key = issue.status === 401 ? 'login.invalid' : issue.status === 429 ? 'login.locked' : 'common.networkError';
      setError(t(key));
    } finally {
      setPin('');
      setBusy(false);
      sending.current = false;
    }
  }

  return <View style={styles.screen}>
    <Background start={palette.ground} end={palette.backdrop} />
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : 'height'}>
    <Screen color="transparent" centerContent>
      <Pressable accessibilityRole="button" accessibilityLabel={t('common.back')} style={styles.back}
        onPress={() => router.canGoBack() ? router.back() : router.replace('/')}>
        <Icon name="back" color={palette.ink} size={21} />
        <Text style={[styles.label, { color: palette.ink }]}>{t('common.back')}</Text>
      </Pressable>
      <View style={styles.heading}>
        <Glass radius={30} style={styles.mark}>
          <View style={styles.markFace}><BrandMark size={34} /></View>
        </Glass>
        <Title size={40}>{t('login.title')}</Title>
        <Text style={[styles.description, { color: palette.quiet }]}>{t('login.description')}</Text>
      </View>
      <Glass radius={29} style={styles.form}>
        <LoginField label={t('login.staffName')} value={name} onChangeText={setName} maxLength={80} placeholder="Demo Nurse"
          placeholderTextColor={theme.muted}
          autoCorrect={false} autoComplete="username" editable={!busy} />
        <LoginField label={t('login.pin')} value={pin} onChangeText={(v) => setPin(v.replace(/\D/g, '').slice(0, 6))} maxLength={6}
          keyboardType="number-pad" secureTextEntry autoCapitalize="none" autoComplete="off" textContentType="none" onSubmitEditing={signIn} editable={!busy} />
        {error ? <Message>{error}</Message> : null}
        {/* full-width plum pill, white text; solid colours (no see-through opacity) so the label is always readable */}
        <Pressable accessibilityRole="button" accessibilityLabel={t('login.next')}
          accessibilityState={{ disabled: !canSubmit || busy, busy }} disabled={!canSubmit || busy} onPress={signIn}
          style={[styles.signIn, { backgroundColor: canSubmit ? theme.primary : theme.muted }]}>
          {busy ? <ActivityIndicator color={theme.onPrimary} /> : <Text style={styles.signInText}>{t('login.next')}</Text>}
        </Pressable>
      </Glass>
    </Screen>
    </KeyboardAvoidingView>
  </View>;
}

function LoginField({ label, ...props }) {
  const { palette } = useAppearance();
  return <View style={{ gap: 6 }}>
    <Text style={[styles.label, { color: palette.ink }]}>{label}</Text>
    <TextInput {...props} accessibilityLabel={label} selectionColor={palette.rose}
      style={[styles.input, { color: palette.ink, borderColor: palette.edge, backgroundColor: palette.paper }]} />
  </View>;
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  back: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, alignSelf: 'flex-start' },
  heading: { alignItems: 'flex-start', gap: 10 },
  mark: { width: 69, height: 74, alignItems: 'center', justifyContent: 'center', marginBottom: 6 },
  markFace: { zIndex: 1 },
  description: { fontSize: 16, lineHeight: 23 },
  signIn: { alignSelf: 'stretch', height: sizes.button, borderRadius: sizes.pill, alignItems: 'center', justifyContent: 'center' },
  signInText: { color: theme.onPrimary, fontSize: 17, fontFamily: fonts.bold },
  form: { padding: 19, gap: 15 },
  label: { fontSize: 14, fontWeight: '700' },
  input: { minHeight: 54, borderWidth: 1, borderRadius: 15, fontSize: 17, paddingHorizontal: 13 },
});
