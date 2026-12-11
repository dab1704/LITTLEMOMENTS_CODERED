import { useRef, useState } from 'react';
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { staffLogin } from '../../../api';
import { Background, Message, Screen } from '../../components/Screen';
import { Glass, Icon, Title, VioletAction } from '../../components/Moments';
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
  const canSubmit = !!name.trim() && pin.length >= 4;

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
    <Screen color="transparent" centerContent>
      <Pressable accessibilityRole="button" accessibilityLabel={t('common.back')} style={styles.back}
        onPress={() => router.canGoBack() ? router.back() : router.replace('/mother/pin')}>
        <Icon name="back" color={palette.ink} size={21} />
        <Text style={[styles.label, { color: palette.ink }]}>{t('common.back')}</Text>
      </Pressable>
      <Glass radius={32} style={styles.heading}>
        <Background start={palette.paper} end={palette.tint} radius={32} />
        <View style={styles.brandRow}>
          <BrandMark size={24} />
          <Text style={[styles.label, { color: palette.ink }]}>Little Moments</Text>
        </View>
        <Title size={37}>{t('login.title')}</Title>
        <Text style={[styles.description, { color: palette.quiet }]}>{t('login.description')}</Text>
      </Glass>
      <Glass radius={29} style={styles.form}>
        <LoginField label={t('login.staffName')} value={name} onChangeText={setName} maxLength={80}
          autoCorrect={false} autoComplete="username" editable={!busy} />
        <LoginField label={t('login.pin')} value={pin} onChangeText={setPin} maxLength={12}
          secureTextEntry autoCapitalize="none" autoComplete="current-password" onSubmitEditing={signIn} editable={!busy} />
        {error ? <Message>{error}</Message> : null}
        <VioletAction label={t('login.next')} onPress={signIn} busy={busy} disabled={!canSubmit} />
      </Glass>
    </Screen>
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
  heading: { alignItems: 'flex-start', gap: 10, padding: 19, overflow: 'hidden' },
  brandRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  description: { fontSize: 16, lineHeight: 23 },
  form: { padding: 19, gap: 15 },
  label: { fontSize: 14, fontWeight: '700' },
  input: { minHeight: 54, borderWidth: 1, borderRadius: 15, fontSize: 17, paddingHorizontal: 13 },
});
