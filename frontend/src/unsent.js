// The phone's copy of unsent text (secure storage). The logic is in unsent-core.js.
import * as SecureStore from 'expo-secure-store';

import { createUnsent } from './unsent-core';

export { draftKey, resendItem } from './unsent-core';
export const unsent = createUnsent(SecureStore);
