import { useEffect, useRef, useState } from 'react';
import { Platform, View } from 'react-native';
import { router } from 'expo-router';
import * as LocalAuthentication from 'expo-local-authentication';
import { useTranslation } from 'react-i18next';
import { Back, Background, Button, Field, Heading, Message, Screen, ui } from '../../components/Screen';
import { storedMother, useSession } from '../../session';
import { theme } from '../../theme';

export default function Pin() {
  const { t } = useTranslation();
  const { openMother } = useSession();
  const [id, setId] = useState('');
  const [token, setToken] = useState('');
  const [saved, setSaved] = useState(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  const running = useRef(false);
  useEffect(() => { storedMother().then(setSaved).catch(() => {}); }, []);

  async function enter(useStored) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError(false);
    try {
      if (useStored && Platform.OS !== 'web') {
        const result = await LocalAuthentication.authenticateAsync({ promptMessage: t('pin.unlock') });
        if (!result.success) return;
      }
      await openMother(useStored ? saved : { id: id.trim(), token: token.trim() }, !useStored);
      router.replace('/mother/diary');
    } catch {
      setError(true);
    } finally {
      running.current = false;
      setBusy(false);
    }
  }

  return <Screen>
    <Back />
    <View style={[ui.surface, { overflow: 'hidden', padding: 23 }]}>
      <Background start={theme.softTeal} end={theme.card} radius={22} />
      <Heading title={t('pin.title')} description={t('pin.demo')} />
    </View>
    {saved ? <Button label={t('pin.unlock')} onPress={() => enter(true)} busy={busy} /> : null}
    <Field label={t('pin.motherId')} value={id} onChangeText={setId} autoCapitalize="none" editable={!busy} />
    <Field label={t('pin.sessionToken')} value={token} onChangeText={setToken} autoCapitalize="none" secureTextEntry editable={!busy} />
    {error ? <Message>{t('pin.invalid')}</Message> : null}
    <Button label={t('pin.next')} onPress={() => enter(false)} busy={busy} disabled={!id.trim() || !token.trim()} />
    <Button mode="quiet" label={t('home.staff')} onPress={() => router.push('/staff/login')} disabled={busy} />
  </Screen>;
}
