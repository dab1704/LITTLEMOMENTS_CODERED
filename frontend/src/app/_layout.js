import '../../global.css';
import '../i18n';

import { Stack } from 'expo-router';
import { useTranslation } from 'react-i18next';

export default function Layout() {
  const { t } = useTranslation();
  // every screen shows only the neutral app name in the top bar
  return <Stack screenOptions={{ title: t('appName') }} />;
}
