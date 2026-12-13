// In a browser a recording is a Blob in memory, reached through a "blob:" address.
export function deleteRecording(uri) {
  if (uri) URL.revokeObjectURL(uri);
}

export async function recordingSize(uri) {
  return (await (await fetch(uri)).blob()).size;
}
