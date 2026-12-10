import { useTranslation } from 'react-i18next';

import { Screen } from '../../components/Screen';

export default function CheckIn() {
  const { t } = useTranslation();
  return <Screen title={t('checkin.title')} todo={t('checkin.todo')} />;
}
