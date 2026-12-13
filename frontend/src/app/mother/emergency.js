import { BrandMark } from '../../components/BrandMark';
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { openPhoneLink } from '../../call';
import { StyleSheet, Text, View } from 'react-native';
import { Back, Button, Heading, Message, Screen, colors, ui } from '../../components/Screen';
import { emergencyContacts, useSession } from '../../session';
import { theme } from '../../theme';

export default function Emergency() {
  const { t } = useTranslation();
  const { mother, safety, careSuggested } = useSession();
  const [callError, setCallError] = useState('');
  const contacts = safety?.helplines?.length ? safety.helplines : emergencyContacts;

  async function call(number) {
    setCallError('');
    if (!/^\+?[0-9]{3,15}$/.test(number)) return setCallError(t('emergency.callError'));
    try {
      await openPhoneLink(`tel:${number}`);
    } catch {
      setCallError(t('emergency.callError'));
    }
  }

  return <Screen color={colors.blush}>
    <Back href={mother ? '/mother/home' : '/'} />
    <View style={styles.message}>
      <Heading title={t('emergency.reassurance')} />
      <Text style={ui.body} accessibilityRole="alert">{t('emergency.helpNow')}</Text>
      {safety?.message ? <Text style={ui.small}>{safety.message}</Text> : null}
    </View>
    <View style={ui.stack}>
      {contacts.map((contact, index) => <Button key={contact.number} mode={index === 0 ? 'danger' : 'secondary'}
        label={t('emergency.call', { name: contact.name, number: contact.number })} onPress={() => call(contact.number)} />)}
      {callError ? <Message>{callError}</Message> : null}
    </View>
    <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ alignItems: 'center', marginTop: 24, opacity: .08 }}><BrandMark size={150} /></View>
    {careSuggested ? <Button mode="secondary" label={t('emergency.findCare')} onPress={() => router.push('/mother/find-care')} /> : null}
  </Screen>;
}
const styles = StyleSheet.create({
  message: { backgroundColor: theme.card, borderRadius: 20, padding: 22, gap: 13, borderWidth: 2, borderColor: theme.alert },
});
