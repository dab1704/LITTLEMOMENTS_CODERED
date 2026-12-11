// The mother's PIN. It only locks the diary on THIS phone: nothing is sent to the server.
// We keep a salted hash (never the PIN) in secure storage, and lock for 5 minutes after 5 wrong tries.
import * as Crypto from 'expo-crypto';
import * as SecureStore from 'expo-secure-store';

const SALT = 'motherPinSalt';
const HASH = 'motherPinHash';
const FAILS = 'motherPinFails';
const LOCKED_UNTIL = 'motherPinLockUntil';
export const MAX_TRIES = 5;
export const LOCK_MINUTES = 5;

const hex = (bytes) => Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
const digest = (salt, pin) => Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, `${salt}:${pin}`);

export async function hasPin() {
  return !!(await SecureStore.getItemAsync(HASH));
}

export async function setPin(pin) {
  const salt = hex(Crypto.getRandomBytes(16));
  await SecureStore.setItemAsync(SALT, salt);
  await SecureStore.setItemAsync(HASH, await digest(salt, pin));
  await SecureStore.setItemAsync(FAILS, '0');
  await SecureStore.deleteItemAsync(LOCKED_UNTIL);
}

// returns { ok } or { ok: false, locked, minutes } or { ok: false, triesLeft }
export async function checkPin(pin) {
  const until = Number(await SecureStore.getItemAsync(LOCKED_UNTIL)) || 0;
  if (until > Date.now()) return { ok: false, locked: true, minutes: Math.ceil((until - Date.now()) / 60000) };

  const salt = await SecureStore.getItemAsync(SALT);
  const stored = await SecureStore.getItemAsync(HASH);
  if (salt && stored && (await digest(salt, pin)) === stored) {
    await SecureStore.setItemAsync(FAILS, '0');
    await SecureStore.deleteItemAsync(LOCKED_UNTIL);
    return { ok: true };
  }
  const fails = (Number(await SecureStore.getItemAsync(FAILS)) || 0) + 1;
  if (fails >= MAX_TRIES) {
    await SecureStore.setItemAsync(FAILS, '0');
    await SecureStore.setItemAsync(LOCKED_UNTIL, String(Date.now() + LOCK_MINUTES * 60000));
    return { ok: false, locked: true, minutes: LOCK_MINUTES };
  }
  await SecureStore.setItemAsync(FAILS, String(fails));
  return { ok: false, triesLeft: MAX_TRIES - fails };
}

export async function clearPin() {
  for (const key of [SALT, HASH, FAILS, LOCKED_UNTIL]) await SecureStore.deleteItemAsync(key);
}
