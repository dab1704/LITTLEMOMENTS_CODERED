// A finished recording on the phone. The browser version is recording-file.web.js.
import { File } from 'expo-file-system';

export function deleteRecording(uri) {
  if (!uri) return;
  try {
    const file = new File(uri);
    if (file.exists) file.delete();
  } catch {
    // already gone
  }
}

export async function recordingSize(uri) {
  return new File(uri).size ?? 0;
}
