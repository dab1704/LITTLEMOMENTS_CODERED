import { useTranslation } from 'react-i18next';

import { Screen } from '../../components/Screen';

export default function Enrol() {
  const { t } = useTranslation();
  return <Screen title={t('enrol.title')} todo={t('enrol.todo')} />;
}
