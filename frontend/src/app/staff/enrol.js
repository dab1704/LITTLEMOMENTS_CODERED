import { Redirect } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Back, Heading, Message, Screen } from '../../components/Screen';
import { useSession } from '../../session';

export default function Enrol() {
  const { t } = useTranslation();
  const { staff } = useSession();
  if (!staff) return <Redirect href="/staff/login" />;
  return <Screen>
    <Back href="/staff/queue" />
    <Heading title={t('enrol.title')} description={t('enrol.description')} />
    <Message>{t('enrol.pending')}</Message>
  </Screen>;
}
