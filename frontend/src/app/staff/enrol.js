// Nurse enrols a mother: days since birth -> POST /staff/enrol -> link code (text + QR).
// We never ask for a name or phone number. The token the server returns is never shown.
import * as Clipboard from 'expo-clipboard';
import { Redirect } from 'expo-router';
import { useState } from 'react';
import { Switch, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';

import { staffEnrol } from '../../../api';
import { Back, Button, Field, Heading, Message, PlumButton, Screen } from '../../components/Screen';
import { useSession } from '../../session';
import { fonts, theme } from '../../theme';

// today minus N days, as YYYY-MM-DD (the server wants a discharge date, not in the future)
function dateDaysAgo(days) {
  const d = new Date(Date.now() - days * 86400000);
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export default function Enrol() {
  const { staff } = useSession();
  const [days, setDays] = useState('');
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null); // { link_code, mother_id }
  const [copied, setCopied] = useState(false);

  if (!staff) return <Redirect href="/staff/login" />;

  const n = Number(days);
  const valid = /^\d{1,3}$/.test(days) && n >= 0 && n <= 365;

  const create = async () => {
    if (!valid || !consent || busy) return;
    setBusy(true);
    setError('');
    try {
      // language is not a field of this endpoint, so only the date and consent are sent
      setResult(await staffEnrol(staff.token, { discharge_date: dateDaysAgo(n), consent_care_team: true }));
    } catch {
      setError('Could not create a code. Check the connection and try again.');
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    await Clipboard.setStringAsync(result.link_code);
    setCopied(true);
  };

  const another = () => {
    setResult(null);
    setDays('');
    setConsent(false);
    setCopied(false);
  };

  if (result) {
    return (
      <Screen>
        <Back href="/staff/queue" />
        <Heading title="Link code created" description="Give this code to the mother. It cannot be shown again after you leave this screen." />
        <View style={{ alignItems: 'center', gap: 16, backgroundColor: theme.card, borderRadius: 20, padding: 24, borderWidth: 1, borderColor: theme.border }}>
          <Text selectable accessibilityLabel={`Link code ${result.link_code.split('').join(' ')}`}
            style={{ fontFamily: fonts.display, fontSize: 40, letterSpacing: 6, color: theme.ink }}>
            {result.link_code}
          </Text>
          <QRCode value={result.link_code} size={180} color={theme.ink} backgroundColor={theme.card} />
        </View>
        {copied ? <Message good>Code copied.</Message> : null}
        <PlumButton label="Copy code" onPress={copy} />
        <Button themed mode="secondary" label="Enrol another" onPress={another} />
      </Screen>
    );
  }

  return (
    <Screen>
      <Back href="/staff/queue" />
      <Heading title="Enrol a mother" description="No name or phone number is needed." />
      <Field label="Days since birth (0 to 365)" value={days} onChangeText={(t) => setDays(t.replace(/\D/g, '').slice(0, 3))}
        keyboardType="number-pad" />
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <Switch value={consent} onValueChange={setConsent} trackColor={{ true: theme.accent }} accessibilityLabel="Care team consent" />
        <Text style={{ flex: 1, fontFamily: fonts.body, fontSize: 15, color: theme.ink }}>
          The mother agrees that her care team can see her check-ins.
        </Text>
      </View>
      {error ? <Message>{error}</Message> : null}
      <PlumButton label="Create link code" busy={busy} disabled={!valid || !consent} onPress={create} />
    </Screen>
  );
}
