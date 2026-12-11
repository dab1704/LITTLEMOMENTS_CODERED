import { useTranslation } from 'react-i18next';

import { NavButton, Screen } from '../../components/Screen';

export default function Diary() {
  const { t } = useTranslation();
  return (
    <Screen title={t('diary.title')} todo={t('diary.todo')}>
      <NavButton href="/mother/talk" label={t('talk.link')} />
      <NavButton href="/mother/checkin" label={t('diary.checkin')} />
      <NavButton href="/mother/emergency" label={t('diary.help')} />
    </Screen>
  );
}
