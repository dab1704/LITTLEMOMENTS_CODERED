import { Platform } from 'react-native';

// On a phone, set this to the laptop's Wi-Fi IPv4 address or Deb's API URL.
export const API_URL = (process.env.EXPO_PUBLIC_API_URL ||
  (Platform.OS === 'android' ? 'http://10.0.2.2:8000' : 'http://127.0.0.1:8000')).replace(/\/+$/, '');
