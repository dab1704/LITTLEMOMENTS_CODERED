// Small helpers for the mother's day view. Days are the phone's local calendar days, as "YYYY-MM-DD".
const pad = (n) => String(n).padStart(2, '0');

export const dayKey = (value) => { const d = new Date(value); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };

// "2026-11-03" -> a local Date, or null when it is not a real date
export function parseDay(key) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(key || '')) return null;
  const [year, month, day] = key.split('-').map(Number);
  const date = new Date(year, month - 1, day);
  return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day ? date : null;
}

export const addDays = (key, n) => { const d = parseDay(key); return dayKey(new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)); };

// "Tuesday, 3 November"
export function dayHeading(key) {
  const d = parseDay(key);
  return `${d.toLocaleDateString('en', { weekday: 'long' })}, ${d.getDate()} ${d.toLocaleDateString('en', { month: 'long' })}`;
}

// 42 -> "0:42"
export const clock = (seconds) => `${Math.floor(seconds / 60)}:${pad(seconds % 60)}`;

// What the server sent (text, voice length and check-in times only) -> what each day holds
export function summarise(history) {
  const days = {};
  const hold = (key) => (days[key] = days[key] || { notes: [], voice: [], questionnaire: false });
  for (const entry of [...history.entries].reverse()) {       // oldest first, so a day reads in order
    const day = hold(dayKey(entry.created_at));
    if (entry.voice_seconds) day.voice.push(entry.voice_seconds); else day.notes.push(entry);
  }
  for (const stamp of history.checkins || []) hold(dayKey(stamp)).questionnaire = true;
  const written = Object.keys(days).filter(key => days[key].notes.length || days[key].voice.length).sort();
  return { days, written, earliest: written[0] || null };
}
