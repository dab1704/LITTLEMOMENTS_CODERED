// Maya's recorded voice: eleven fixed clips (a real person's recordings, used with her consent).
// ONE place plays them. Only one clip plays at a time, she is silent while a recording is in
// progress, and if a clip cannot load or play the same words are spoken by the phone's voice
// (speech.js) instead. Nothing here ever throws to a screen.
// ONE VOICE AT A TIME: there is one module-level player and one spoken line. Every play call first stops and
// releases the current one (and Speech.stop()), then takes a new play token. A call that finishes loading or
// speaking late checks its token and does nothing if a newer call exists, so a late line can never start.
// The weekly check-in questions do NOT use this file: they keep the phone's text-to-speech.
import { createAudioPlayer, setAudioModeAsync } from 'expo-audio';
import { useSyncExternalStore } from 'react';

import { speak, stopSpeaking } from './speech';

// key -> the recording. A static map, because Metro must see every require().
const CLIPS = {
  open: require('../assets/maya/open.m4a'),
  accepted: require('../assets/maya/accepted.m4a'),
  unclear: require('../assets/maya/unclear.m4a'),
  short: require('../assets/maya/short.m4a'),
  failed: require('../assets/maya/failed.m4a'),
  checkin: require('../assets/maya/checkin.m4a'),
  welcome: require('../assets/maya/welcome.m4a'),
  privacy: require('../assets/maya/privacy.m4a'),
  ready: require('../assets/maya/ready.m4a'),
  help: require('../assets/maya/help.m4a'),
  understand: require('../assets/maya/understand.m4a'),
};

// The exact words of each recording. Screens show this text whenever its clip plays.
export const MAYA_TEXT = {
  open: 'Hello. Tell me how you are feeling today. Take your time.',
  accepted: 'Thank you for talking with me.',
  unclear: "I couldn't quite hear that. Could we try once more somewhere quiet?",
  short: "Let's keep going a little longer, about fifteen seconds.",
  failed: "That didn't send. Please check your connection and try again.",
  checkin: 'Would you like to do your check-in now?',
  welcome: "Welcome to LittleMoments. I'm Maya, a guide in this app.",
  privacy: 'Your recording is deleted after it is analysed. Only numbers are kept.',
  ready: "Whenever you're ready, press the button and start talking.",
  help: 'If you need help right now, tap Help.',
  understand: 'I understand.',
};

const LOAD_WAIT_MS = 4000; // a clip that has not loaded by then is spoken instead
const MAX_CLIP_MS = 30000; // nothing should ever hang

let run = 0; // every play or stop bumps this, so an older run knows to give up
let finishNow = null; // ends the clip that is playing right now
let activePlayer = null; // the ONE audio player; released before anything new starts
let playing = false;
let muted = false; // set by the "Stop Maya" button
let blocked = false; // true while a recording is in progress
const listeners = new Set();

function setPlaying(value) {
  if (playing === value) return;
  playing = value;
  listeners.forEach((listener) => listener());
}

export const isMayaPlaying = () => playing;
export const isMayaMuted = () => muted;
export const subscribeMaya = (listener) => { listeners.add(listener); return () => listeners.delete(listener); };
// for screens: const speaking = useMayaPlaying()
export const useMayaPlaying = () => useSyncExternalStore(subscribeMaya, isMayaPlaying, isMayaPlaying);

// Stop whatever is playing (a clip or the spoken fallback).
function releasePlayer() {
  const player = activePlayer;
  activePlayer = null;
  try { player?.pause?.(); } catch { /* ignore */ }
  try { player?.remove?.(); } catch { /* ignore */ }
}

export function stopMaya() {
  run += 1; // a new play token: every older call is now out of date
  releasePlayer();
  const end = finishNow;
  finishNow = null;
  try { end?.(); } catch { /* already finished */ }
  void stopSpeaking();
  setPlaying(false);
}

// The mute button. Muted: nothing plays and nothing is spoken (the screen still shows the text).
export function setMayaMuted(value) {
  muted = !!value;
  if (muted) stopMaya();
}

// While a recording is in progress (recording, paused, sending) she must be silent.
export function setMayaBlocked(value) {
  blocked = !!value;
  if (blocked) stopMaya();
}

// the same words, spoken by the phone's voice (only used when a clip cannot play)
function speakInstead(text, mine) {
  return new Promise((resolve) => {
    let timer = null;
    const end = () => { clearTimeout(timer); resolve(); };
    if (mine !== run) return end();
    // speak() checks the token again after its awaits, so a late line never starts
    speak(text, 'en-IN', { onDone: end, onStopped: end, onError: end }, () => mine === run)
      .then(() => { if (mine !== run) end(); })
      .catch(end);
    timer = setTimeout(end, 15000);
  });
}

function playOne(key, mine) {
  return new Promise((resolve) => {
    let done = false;
    let player = null;
    let subscription = null;
    let loaded = false;
    const timers = [];
    const end = () => {
      if (done) return;
      done = true;
      timers.forEach(clearTimeout);
      try { subscription?.remove?.(); } catch { /* ignore */ }
      try { player?.remove?.(); } catch { /* ignore */ }
      if (activePlayer === player) activePlayer = null;
      if (finishNow === end) finishNow = null;
      resolve();
    };
    const fallback = () => {
      if (done) return;
      try { subscription?.remove?.(); player?.remove?.(); } catch { /* ignore */ }
      if (activePlayer === player) activePlayer = null;
      player = null;
      finishNow = end;
      speakInstead(MAYA_TEXT[key], mine).then(end);
    };
    finishNow = end;
    try {
      if (mine !== run) return end(); // stopped while we were getting ready
      releasePlayer(); // never two players
      player = createAudioPlayer(CLIPS[key]);
      activePlayer = player;
      subscription = player.addListener('playbackStatusUpdate', (status) => {
        if (mine !== run) return end();
        if (status.isLoaded || status.playing) loaded = true;
        if (status.didJustFinish) end();
      });
      player.play();
      timers.push(setTimeout(() => { if (!loaded) fallback(); }, LOAD_WAIT_MS));
      timers.push(setTimeout(end, MAX_CLIP_MS));
    } catch {
      fallback();
    }
  });
}

// Play one clip, or several in order: playMaya('open'), playMaya(['accepted', 'checkin']).
// Resolves when she has finished, was stopped, or is muted or blocked. Never throws.
export async function playMaya(keys, options = {}) {
  try {
    const list = [].concat(keys).filter((key) => CLIPS[key]);
    stopMaya(); // only one at a time: starting a clip stops the previous one
    if (!list.length || muted || blocked || options.silent) return;
    const mine = run;
    setPlaying(true);
    await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false }).catch(() => {});
    for (const key of list) {
      if (mine !== run) break;
      await playOne(key, mine);
    }
    if (mine === run) setPlaying(false);
  } catch {
    setPlaying(false); // a failure is never shown to her
  }
}
