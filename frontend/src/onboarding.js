// "Show the welcome screens once, only for a brand-new sign-up."
// self-safety.js marks the new mother; set-pin.js asks; welcome.js clears the mark.
// A mark only ever exists for an account created on this phone just now, so signing in,
// link-code mothers and the DEMO mothers never have one and go straight to home.
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

const key = (motherId) => `welcome_${String(motherId).replace(/[^A-Za-z0-9._-]/g, '_')}`;

export async function markWelcomePending(motherId) {
  if (Platform.OS !== 'web') await SecureStore.setItemAsync(key(motherId), '1').catch(() => {});
}

export async function welcomePending(motherId) {
  if (Platform.OS === 'web' || !motherId) return false;
  return (await SecureStore.getItemAsync(key(motherId)).catch(() => null)) === '1';
}

export async function clearWelcome(motherId) {
  if (Platform.OS !== 'web' && motherId) await SecureStore.deleteItemAsync(key(motherId)).catch(() => {});
}
