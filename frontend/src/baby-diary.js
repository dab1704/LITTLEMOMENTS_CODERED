// Baby diary storage: messages for her baby, kept on THIS phone only.
// Files live in the app's own document folder: baby-diary/<motherId>/YYYY-MM-DD-HHMM.m4a
// next to a small index.json that remembers "Talking" or "Singing" and the length.
// Nothing here uses the network, and audio is never put in the repo.
import { Directory, File, Paths } from 'expo-file-system';

const safe = (id) => String(id).replace(/[^A-Za-z0-9._-]/g, '_');

function folder(motherId) {
  const dir = new Directory(Paths.document, 'baby-diary', safe(motherId));
  dir.create({ intermediates: true, idempotent: true });
  return dir;
}

async function readIndex(dir) {
  try {
    const file = new File(dir, 'index.json');
    return file.exists ? JSON.parse(await file.text()) : {};
  } catch {
    return {}; // a damaged index only loses the labels, never the recordings
  }
}

async function writeIndex(dir, index) {
  const file = new File(dir, 'index.json');
  if (!file.exists) file.create();
  await file.write(JSON.stringify(index));
}

const two = (n) => String(n).padStart(2, '0');

// Copy a finished recording into the diary. kind is 'talking' or 'singing'. Returns { name, uri } of the saved copy.
export async function saveMessage(motherId, sourceUri, kind, seconds) {
  const dir = folder(motherId);
  const now = new Date();
  const stamp = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}-${two(now.getHours())}${two(now.getMinutes())}`;
  let name = `${stamp}.m4a`;
  for (let n = 2; new File(dir, name).exists; n += 1) name = `${stamp}-${n}.m4a`; // two in one minute
  await new File(sourceUri).copy(new File(dir, name));
  const index = await readIndex(dir);
  index[name] = { kind: kind === 'singing' ? 'singing' : 'talking', seconds: Math.round(seconds) };
  await writeIndex(dir, index);
  return { name, uri: new File(dir, name).uri };
}

// Newest first: [{ name, uri, kind, seconds, when }]
export async function listMessages(motherId) {
  const dir = folder(motherId);
  const index = await readIndex(dir);
  return dir
    .list()
    .filter((item) => item instanceof File && item.name.endsWith('.m4a'))
    .map((file) => {
      const [y, mo, d, hm] = file.name.replace('.m4a', '').split('-');
      return {
        name: file.name, uri: file.uri, kind: index[file.name]?.kind ?? 'talking',
        seconds: index[file.name]?.seconds ?? 0,
        when: new Date(Number(y), Number(mo) - 1, Number(d), Number(String(hm).slice(0, 2)), Number(String(hm).slice(2, 4))),
      };
    })
    .sort((a, b) => (a.name < b.name ? 1 : -1));
}

// Change the label of a saved message ('talking' or 'singing').
export async function setKind(motherId, name, kind) {
  const dir = folder(motherId);
  const index = await readIndex(dir);
  if (index[name]) index[name].kind = kind === 'singing' ? 'singing' : 'talking';
  await writeIndex(dir, index);
}

export async function deleteMessage(motherId, name) {
  const dir = folder(motherId);
  const file = new File(dir, name);
  if (file.exists) file.delete();
  const index = await readIndex(dir);
  delete index[name];
  await writeIndex(dir, index);
}
