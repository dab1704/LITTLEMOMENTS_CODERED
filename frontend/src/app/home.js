import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Text } from 'react-native';

import { health } from '../../api';
import { NavButton, Screen } from '../components/Screen';

const STATUS = {
  checking: 'text-slate-500',
  connected: 'text-green-600',
  unreachable: 'text-red-600',
};

export default function Home() {
  const { t } = useTranslation();
  const [status, setStatus] = useState('checking');

  const check = useCallback(() => {
    setStatus('checking');
    health()
      .then(() => setStatus('connected'))
      .catch(() => setStatus('unreachable'));
  }, []);

  // check again every time this screen is shown
  useFocusEffect(check);

  return (
    <Screen title={t('home.title')}>
      <Text className={`text-lg font-semibold ${STATUS[status]}`} onPress={check}>
        {t(`home.${status}`)}
      </Text>
      <NavButton href="/mother/pin" label={t('home.mother')} />
      <NavButton href="/staff/login" label={t('home.staff')} />
    </Screen>
  );
}
