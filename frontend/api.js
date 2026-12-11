// Small fetch functions for the backend. See docs/API.md.
// Every function here calls an endpoint that is BUILT, so none is marked "// PLANNED".
import { API_URL } from './config';

const TIMEOUT_MS = 8000;

async function request(path, { method = 'GET', body, token } = {}) {
  const headers = {};
  if (body) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  // give up instead of waiting forever when the laptop cannot be reached
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const response = await fetch(API_URL + path, {
      method,
      headers,
      body: body && JSON.stringify(body),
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

// DEMO ONLY (server needs MINDMOM_DEMO=1, otherwise 404): list demo mothers, and log in as one
export const demoAccounts = () => request('/demo/accounts');
export const demoLogin = (motherId) => request('/demo/login', { method: 'POST', body: { id: motherId } });

export const sendDiary = (motherId, text) =>
  request('/diary', { method: 'POST', body: { mother_id: motherId, text } });

export const getEpdsForm = (lang) => request(`/checkin/epds/form?lang=${id(lang)}`);

// lang = the form she saw ("en" or "kn"); motherToken = her own session token
export const submitEpds = (answers, lang, motherToken) =>
  request('/checkin/epds', { method: 'POST', body: { answers, lang }, token: motherToken });

export const getAdaptiveQuestions = (motherId) => request(`/checkin/adaptive/${id(motherId)}`);

export const staffLogin = (name, pin) =>
  request('/staff/login', { method: 'POST', body: { name, pin } });

export const getQueue = (token) => request('/queue', { token });

export const getAlerts = (token) => request('/alerts', { token });

export const advanceAlert = (token, alertId, note) =>
  request(`/alerts/${id(alertId)}/advance`, { method: 'POST', body: { note }, token });

// token = her own session token, or a staff token
export const getBanner = (motherId, token) => request(`/mother/${id(motherId)}/banner`, { token });

// Voice upload (multipart). XMLHttpRequest, because it can send a file by its uri.
export const sendVoice = (motherId, uri) =>
  new Promise((resolve, reject) => {
    const form = new FormData();
    form.append('mother_id', motherId);
    form.append('audio', { uri, name: 'clip.m4a', type: 'audio/m4a' });
    const xhr = new XMLHttpRequest();
    xhr.open('POST', API_URL + '/voice');
    xhr.timeout = 60000; // the laptop needs time to convert and measure
    xhr.onload = () => {
      if (xhr.status !== 200) return reject(new Error(`HTTP ${xhr.status}`));
      try {
        resolve(JSON.parse(xhr.responseText));
      } catch (error) {
        reject(error);
      }
    };
    xhr.onerror = xhr.ontimeout = () => reject(new Error('Cannot reach server'));
    xhr.send(form);
  });
