// Browsers have no secure storage, so the web demo keeps the login, PIN and drafts for this TAB only:
// closing the tab forgets them. Demo data only, never real patients.
export async function getItemAsync(key) {
  return window.sessionStorage.getItem(key);
}
export async function setItemAsync(key, value) {
  window.sessionStorage.setItem(key, String(value));
}
export async function deleteItemAsync(key) {
  window.sessionStorage.removeItem(key);
}
