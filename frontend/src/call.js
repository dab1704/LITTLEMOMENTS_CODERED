// Open a "tel:" link to start a phone call. In a browser it opens in the same tab.
import { Linking, Platform } from 'react-native';

export async function openPhoneLink(url) {
  if (Platform.OS === 'web') window.location.href = url;
  else await Linking.openURL(url);
}
