// What she wrote that could not be sent, kept on this phone until it is sent or she deletes it.
// No imports here, so it can be tested with node. `store` is SecureStore (or a fake in the test).
const KINDS = ['diary', 'answer', 'epds']; // diary note, check-in answer, questionnaire
const keyFor = (kind) => `unsent_${kind}`;

// the diary screen's own draft of a note (same key as before)
export const draftKey = (motherId) => `diary_draft_${String(motherId || '').replace(/[^a-zA-Z0-9._-]/g, '_')}`;

export function createUnsent(store) {
  const read = async (kind) => {
    try {
      return JSON.parse(await store.getItemAsync(keyFor(kind)));
    } catch {
      return null;
    }
  };
  return {
    // true = it is safely on the phone. Never throws: the help card must always be able to open.
    async keep(item) {
      try {
        await store.setItemAsync(keyFor(item.kind), JSON.stringify({ ...item, at: item.at ?? new Date().toISOString() }));
        return true;
      } catch {
        return false;
      }
    },
    async load() {
      const items = [];
      for (const kind of KINDS) {
        const item = await read(kind);
        if (item) items.push(item);
      }
      return items;
    },
    // only removes it if it was written by this mother
    async remove(kind, motherId) {
      try {
        if ((await read(kind))?.motherId === motherId) await store.deleteItemAsync(keyFor(kind));
      } catch {
        // nothing to do: it will be offered again
      }
    },
  };
}

// Only these mean her login is no good. No internet, a timeout or a server error keeps her login.
export const needsSignIn = (error) => error?.status === 401 || error?.status === 403;

// Send a kept item with the login she has NOW. `api` is the functions from api.js.
export function resendItem(api, item, mother) {
  if (item.kind === 'diary') return api.sendDiary(mother.id, item.text, mother.token);
  if (item.kind === 'answer') return api.answerAdaptive(mother.id, item.topic, item.text, mother.token);
  return api.submitEpds(item.answers, item.lang, mother.token);
}
