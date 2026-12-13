// The background copy of a "Talking to baby" message that is sent for voice analysis.
// Only "talking" is ever sent: singing is never analysed and makes no network request.
// A failure shows her nothing and never touches the saved message. `send` is sendVoice.
export async function sendBabyCopy(send, motherId, uri, kind, token) {
  if (kind !== 'talking') return false;
  try {
    await send(motherId, uri, false, 'baby', false, token);
    return true;
  } catch {
    return false;
  }
}
