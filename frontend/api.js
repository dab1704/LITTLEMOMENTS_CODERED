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
