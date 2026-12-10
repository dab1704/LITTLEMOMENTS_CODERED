import { useTranslation } from 'react-i18next';

import { Screen } from '../../components/Screen';

export default function Emergency() {
  const { t } = useTranslation();
  return <Screen title={t('emergency.title')} todo={t('emergency.todo')} />;
}
