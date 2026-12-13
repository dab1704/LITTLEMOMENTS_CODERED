// "Show my first name on my record": a switch (OFF unless she turns it on) and one hook that keeps it in step with
// the server. Only her first word goes to the server, nothing else she types. Staff who review records may see it.
import { useEffect, useRef, useState } from 'react';
import { Switch, Text, View } from 'react-native';
import { getFirstName, setFirstName } from '../../api';

export const SHOW_NAME_LABEL = 'Show my first name on my record';
// exact words: do not add "your care team has been told" or anything like it
export const SHOW_NAME_HELP = 'Staff who review records may see it. This does not mean anyone has been contacted.';

// the first word of what she typed ("Meera Devi" -> "Meera")
export const firstWord = (text) => (String(text ?? '').trim().split(/\s+/)[0] || '').slice(0, 30);

// token: her mother token. Returns the switch state, the name already saved on the server, and save(typedName).
export function useShowFirstName(token) {
  const [on, setOn] = useState(false);                  // OFF by default
  const [saved, setSaved] = useState(null);             // the first name the server holds now (null = none)
  const [loaded, setLoaded] = useState(false);
  const touched = useRef(false);                        // once she moves the switch, the server value does not overwrite it
  useEffect(() => {
    let active = true;
    if (!token) return undefined;
    getFirstName(token).then(data => {
      if (!active) return;
      setSaved(data.first_name ?? null);
      if (!touched.current) setOn(!!data.first_name);
      setLoaded(true);
    }).catch(() => { if (active) setLoaded(true); });
    return () => { active = false; };
  }, [token]);

  // Make the server match the switch. Throws when it cannot (offline, or the name has characters we do not allow).
  async function save(typedName) {
    if (!token) return;
    const wanted = on ? firstWord(typedName) || null : null;
    if (wanted === saved) return;                       // nothing changed
    await setFirstName(token, wanted);
    setSaved(wanted);
  }
  return { on, setOn: (value) => { touched.current = true; setOn(value); }, saved, loaded, save };
}

export function ShowFirstName({ on, onChange, ink, quiet, accent }) {
  return <View style={{ marginTop: 18, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
    <View style={{ flex: 1 }}>
      <Text style={{ fontSize: 16, color: ink, fontFamily: 'DMSans_600SemiBold' }}>{SHOW_NAME_LABEL}</Text>
      <Text style={{ marginTop: 4, fontSize: 14, lineHeight: 20, color: quiet }}>{SHOW_NAME_HELP}</Text>
    </View>
    <Switch value={on} onValueChange={onChange} trackColor={{ true: accent }} accessibilityLabel={SHOW_NAME_LABEL} />
  </View>;
}
