// Shown whenever something of hers could not be sent. It must work with no internet:
// the words and the phone numbers are built into the app, and nothing here talks to the server.
import { useState } from 'react';
import { Modal, ScrollView, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { router } from 'expo-router';

import { openPhoneLink } from '../call';
import { emergencyContacts, useSession } from '../session';
import { theme } from '../theme';
import { needsSignIn } from '../unsent-core';
import { resetTo } from './auth';
import { Button, Message, OutlineButton, PlumButton, ui } from './Screen';

// error = what went wrong. 401/403: "Sign in again". Anything else: "Try again" (onRetry), her login stays.
// kept = true when what she wrote is safely on this phone
// title = the first words on the card; the PIN screen passes its own, since nothing is being saved there
const NOT_SAVED = "We couldn't save this right now. If you need help, call Tele MANAS 14416 or emergency 112.";

export function SendProblem({ visible, error, kept = false, title = NOT_SAVED, onRetry, onClose }) {
  const { signOutMother } = useSession();
  const signIn = needsSignIn(error);
  const [callError, setCallError] = useState('');

  async function call(number) {
    setCallError('');
    try {
      await openPhoneLink(`tel:${number}`);
    } catch {
      setCallError(`Your phone could not start the call. Please dial ${number} yourself.`);
    }
  }

  function tryAgain() {
    onClose();
    onRetry();
  }

  // forget the old login, then go to the start screen ("Sign in")
  async function signInAgain() {
    onClose();
    resetTo(router, '/');
    await signOutMother();
  }

  return (
    <Modal visible={visible} animationType="fade" onRequestClose={onClose}>
      <SafeAreaView style={{ flex: 1, backgroundColor: theme.ground }}>
        <ScrollView contentContainerStyle={{ flexGrow: 1, justifyContent: 'center', padding: 24, gap: 14 }}>
          <Text accessibilityRole="alert" style={ui.h2}>
            {title}
          </Text>
          {emergencyContacts.map((contact, index) => (
            <Button key={contact.number} mode={index === 0 ? 'danger' : 'secondary'}
              label={`Call ${contact.name} ${contact.number}`} onPress={() => call(contact.number)} />
          ))}
          {callError ? <Message>{callError}</Message> : null}
          {kept ? <Text style={ui.body}>
            What you wrote is kept on this phone. {signIn ? 'You can send it again after you sign in.' : 'You can try again now or later.'}
          </Text> : null}
          {signIn ? <PlumButton label="Sign in again" onPress={signInAgain} />
            : <PlumButton label="Try again" onPress={tryAgain} />}
          <OutlineButton label="Go back" onPress={onClose} />
        </ScrollView>
      </SafeAreaView>
    </Modal>
  );
}
