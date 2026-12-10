import { useTranslation } from 'react-i18next';

import { NavButton, Screen } from '../../components/Screen';

export default function StaffLogin() {
  const { t } = useTranslation();
  return (
    <Screen title={t('login.title')} todo={t('login.todo')}>
      <NavButton href="/staff/queue" label={t('login.next')} />
    </Screen>
  );
}
