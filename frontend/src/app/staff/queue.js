import { useTranslation } from 'react-i18next';

import { NavButton, Screen } from '../../components/Screen';

export default function Queue() {
  const { t } = useTranslation();
  return (
    <Screen title={t('queue.title')} todo={t('queue.todo')}>
      <NavButton href="/staff/enrol" label={t('queue.enrol')} />
    </Screen>
  );
}
