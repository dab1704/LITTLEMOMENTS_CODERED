// One place for Maya's voice (expo-speech), used by the check-in and the Talk screen.
// It picks the best English voice on the phone and never fails if there is none.
import * as Speech from 'expo-speech';

let voicesPromise = null; // asked once, then remembered
const chosen = {}; // language -> identifier (or null), so we log only once
const PREFERRED = ['en-in', 'en-gb', 'en-us']; // in this order, inside the same quality

function allVoices() {
  voicesPromise ??= Speech.getAvailableVoicesAsync().catch(() => []);
  return voicesPromise;
}

// 2 = Premium, 1 = Enhanced, 0 = ordinary. expo-speech only has Default/Enhanced,
// so "Premium" is read from the voice name or identifier (iOS puts it there).
function tier(voice) {
  if (/premium/i.test(`${voice.identifier} ${voice.name}`)) return 2;
  if (voice.quality === 'Enhanced' || /enhanced/i.test(`${voice.identifier} ${voice.name}`)) return 1;
  return 0;
}

const place = (voice) => PREFERRED.indexOf(String(voice.language || '').toLowerCase().replace('_', '-'));

// Best voice: Premium, then Enhanced, then ordinary; inside a quality en-IN, en-GB, en-US.
export function chooseVoice(voices) {
  const english = (voices || []).filter((voice) => place(voice) >= 0);
  english.sort((a, b) => tier(b) - tier(a) || place(a) - place(b));
  return english[0] || null;
}

// Options for Speech.speak: the language, the best voice if there is one, rate 0.9 and pitch 1.
export async function speechOptions(language = 'en-IN') {
  let voice = null;
  if (language.startsWith('en')) {
    voice = chooseVoice(await allVoices());
    if (chosen[language] === undefined) {
      chosen[language] = voice?.identifier ?? null;
      console.log('Maya voice:', voice ? `${voice.name} (${voice.language}, ${voice.quality})` : 'device default');
    }
  }
  return { language, rate: 0.9, pitch: 1.0, ...(voice ? { voice: voice.identifier } : {}) };
}

export const stopSpeaking = () => Speech.stop().catch(() => {});

// Say one line. Callers pass onStart / onDone / onStopped / onError if they need them.
export async function speak(text, language = 'en-IN', callbacks = {}) {
  await stopSpeaking();
  Speech.speak(text, { ...(await speechOptions(language)), ...callbacks });
}
