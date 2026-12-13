// Small fetch functions for the backend. See docs/API.md.
// Every function here calls an endpoint that is BUILT, so none is marked "// PLANNED".
import { File } from 'expo-file-system';
import { Platform } from 'react-native';
import { API_URL } from './config';

const TIMEOUT_MS = 8000;

async function request(path, { method = 'GET', body, form, token } = {}) {
  const headers = {};
  if (body) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  // give up instead of waiting forever when the laptop cannot be reached
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), form ? 60000 : TIMEOUT_MS);
  try {
    const response = await fetch(API_URL + path, {
      method,
      headers,
      body: form ?? (body ? JSON.stringify(body) : undefined),
      signal: controller.signal,
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      const error = new Error(`HTTP ${response.status}`);
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  } finally {
    clearTimeout(timer);
  }
}

const id = encodeURIComponent;

export const health = () => request('/health');

// swap a link code for her token: returns { mother_id, token }
export const linkMother = (linkCode) =>
  request('/mother/link', { method: 'POST', body: { link_code: linkCode } });

// self sign-up for a mother with no nurse: returns { mother_id, token, language }
export const selfEnrol = (daysPostpartum, language) =>
  request('/mother/self-enrol', { method: 'POST', body: { days_postpartum: daysPostpartum, language } });

// the two optional welcome answers (tap choices); needs HER token
export const saveWelcomeContext = (token, answers) =>
  request('/mother/welcome-context', { method: 'POST', token, body: answers });

// clinics a mother can go to (needs HER token); district is optional
export const getClinics = (token, district) =>
  request(`/clinics${district ? `?district=${id(district)}` : ''}`, { token });

// a nurse enrols a mother (needs the STAFF token). Returns { mother_id, link_code, ... }
export const staffEnrol = (token, body) => request('/staff/enrol', { method: 'POST', body, token });

// DEMO ONLY (server needs MINDMOM_DEMO=1, otherwise 404): list demo mothers, and log in as one
export const demoAccounts = () => request('/demo/accounts');
export const demoLogin = (motherId) => request('/demo/login', { method: 'POST', body: { id: motherId } });

// token = her own session token
export const sendDiary = (motherId, text, token) =>
  request('/diary', { method: 'POST', body: { mother_id: motherId, text }, token });

// The local day's UTC boundaries are supplied by the phone; identity comes from the token.
export const getDiaryEntries = (token, start, end) =>
  request(`/diary/entries?start=${id(start)}&end=${id(end)}`, { token });

// Her own entries, newest first (text and time only): for the week strip dots and the diary history list.
export const getDiaryHistory = (token) => request('/diary/history?limit=400', { token });

export const getEpdsForm = (lang) => request(`/checkin/epds/form?lang=${id(lang)}`);

// lang = the form she saw ("en" or "kn"); motherToken = her own session token
export const submitEpds = (answers, lang, motherToken) =>
  request('/checkin/epds', { method: 'POST', body: { answers, lang }, token: motherToken });

export const getAdaptiveQuestions = (motherId, token) => request(`/checkin/adaptive/${id(motherId)}`, { token });

export const staffLogin = (name, pin) =>
  request('/staff/login', { method: 'POST', body: { name, pin } });

export const getQueue = (token) => request('/queue', { token });

export const getAlerts = (token, status = 'open') => request(`/alerts?status=${id(status)}`, { token });

export const advanceAlert = (token, alertId, to, note, outcome) =>
  request(`/alerts/${id(alertId)}/advance`, { method: 'POST', body: { to, note, outcome }, token });

// token = her own session token, or a staff token
export const getBanner = (motherId, token) => request(`/mother/${id(motherId)}/banner`, { token });

export const getDue = (motherId, token) => request(`/checkin/due/${id(motherId)}`, { token });
export const getThresholds = () => request('/config/thresholds');
export const getEscalations = token => request('/alerts/escalated', { token });
export const getOnCall = token => request('/on_call_list', { token });
export const answerAdaptive = (motherId, topic, answer, token) =>
  request(`/checkin/adaptive/${id(motherId)}/answer`, { method: 'POST', body: { topic, answer }, token });
export const acknowledgeAlert = (token, alertId) =>
  request(`/alerts/${id(alertId)}/acknowledge`, { method: 'POST', token });
export const dismissAlert = (token, alertId, reason) =>
  request(`/alerts/${id(alertId)}/dismiss`, { method: 'POST', body: { reason }, token });
export const getNotes = (token, alertId) => request(`/alerts/${id(alertId)}/notes`, { token });
export const addNote = (token, alertId, note) =>
  request(`/alerts/${id(alertId)}/notes`, { method: 'POST', body: { note }, token });

// source: 'talk' (the Talk screen, the default) or 'baby' (a copy of a "Talking to baby" message)
// listen: true ONLY from the Talk screen (the server then also turns her words into text and runs the safety gate)
// token: HER own session token (the server refuses a clip without it)
export async function sendVoice(motherId, uri, web, source = 'talk', listen = false, token) {
  const form = new FormData();
  form.append('mother_id', motherId);
  form.append('source', source);
  if (listen) form.append('listen', 'true');
  if (web || Platform.OS === 'web') {
    const blob = await (await fetch(uri)).blob();
    form.append('audio', blob, blob.type.includes('mp4') ? 'note.mp4' : 'note.webm');
  } else {
    // Expo's fetch cannot send the old { uri, name, type } part ("Unsupported FormDataPart implementation").
    // A real File object works: its bytes are read from disk. The server only needs the .m4a ending of its name.
    form.append('audio', new File(uri));
  }
  return request('/voice', { method: 'POST', form, token });
}

// Staff only: her stored voice numbers for the last 56 days (no audio, no transcript).
// what she chose to share while getting to know the app (staff token; 404 when staff may not see her)
export const getMotherContext = (token, motherId) =>
  request(`/staff/mothers/${id(motherId)}/context`, { token });

export const getVoiceTrend = (token, motherId, source = 'talk') =>
  request(`/staff/mothers/${id(motherId)}/voice-trend?source=${id(source)}`, { token });

// Her own first name, only if she chose to show it on her record (her token; null clears it).
export const getFirstName = (token) => request('/mother/first-name', { token });
export const setFirstName = (token, firstName) =>
  request('/mother/first-name', { method: 'PUT', body: { first_name: firstName }, token });

// Staff only: mothers who joined on their own (not linked to a care team), and one of them in detail.
export const getSelfJoined = (token) => request('/staff/community/mothers', { token });
export const getSelfJoinedDetail = (token, motherId) => request(`/staff/community/mothers/${id(motherId)}`, { token });
