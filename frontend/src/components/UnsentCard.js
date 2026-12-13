// Home screen: offers to send what could not be sent earlier.
// Her own items (same id) are offered directly. After a new sign-up or a new code the id is different,
// so we ask "did you write it?" and never show the words: someone else may be holding this phone.
import { router, useFocusEffect } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useCallback, useState } from 'react';
import { Text, View } from 'react-native';

import * as api from '../../api';
import { useSession } from '../session';
import { draftKey, resendItem, unsent } from '../unsent';
import { SendProblem } from './SendProblem';
import { OutlineButton, PlumButton, ui } from './Screen';

const NAMES = { diary: 'A diary note', answer: 'A check-in answer', epds: 'Your questionnaire answers' };

export function UnsentCard() {
  const { mother, notice } = useSession();
  const [items, setItems] = useState([]);
  const [hidden, setHidden] = useState([]); // "No, not me": leave it on the phone, stop asking for now
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null); // { error, item } when it still cannot be sent
  const [sent, setSent] = useState(false);

  const load = useCallback(() => { unsent.load().then(setItems).catch(() => {}); }, []);
  useFocusEffect(load);
  if (!mother) return null;

  // remove the kept copy, and the diary screen's draft if it holds the same words
  const forget = async (item) => {
    await unsent.remove(item.kind, item.motherId);
    if (item.kind === 'diary') {
      const key = draftKey(item.motherId);
      const draft = await SecureStore.getItemAsync(key).catch(() => null);
      if (draft?.trim() === item.text) await SecureStore.deleteItemAsync(key).catch(() => {});
    }
    load();
  };

  const send = async (item) => {
    if (busy) return;
    setBusy(true);
    setSent(false);
    try {
      const response = await resendItem(api, item, mother);
      await forget(item);
      setSent(true);
      notice(response);
      if (response?.screen === 'emergency') router.push('/mother/emergency');
      else if (response?.suggested_care?.kind === 'clinic_list') router.push('/mother/find-care');
    } catch (error) {
      setProblem({ error, item });
    } finally {
      setBusy(false);
    }
  };

  return (
    <View>
      {items.filter((item) => !hidden.includes(item.kind)).map((item) => {
        const hers = item.motherId === mother.id;
        const date = new Date(item.at).toLocaleDateString('en', { day: 'numeric', month: 'short' });
        return (
          <View key={item.kind} style={[ui.surface, { marginBottom: 14 }]}>
            <Text style={ui.body}>
              {hers ? `${NAMES[item.kind]} from ${date} was not sent.`
                : `${NAMES[item.kind]} from ${date} on this phone was not sent. Did you write it?`}
            </Text>
            <PlumButton label={hers ? 'Send it now' : 'Yes, send it'} onPress={() => send(item)} busy={busy} />
            <OutlineButton label={hers ? 'Delete it' : 'No, not me'}
              onPress={() => (hers ? forget(item) : setHidden((old) => [...old, item.kind]))} />
          </View>
        );
      })}
      {sent ? <Text accessibilityLiveRegion="polite" style={[ui.body, { marginBottom: 12 }]}>Sent. Thank you.</Text> : null}
      <SendProblem visible={!!problem} error={problem?.error} kept onRetry={() => send(problem.item)} onClose={() => setProblem(null)} />
    </View>
  );
}
