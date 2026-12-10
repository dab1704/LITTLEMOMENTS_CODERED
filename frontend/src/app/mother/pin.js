import { useTranslation } from 'react-i18next';

import { NavButton, Screen } from '../../components/Screen';

export default function Pin() {
  const { t } = useTranslation();
  return (
    <Screen title={t('pin.title')} todo={t('pin.todo')}>
      <NavButton href="/mother/diary" label={t('pin.next')} />
    </Screen>
  );
}
