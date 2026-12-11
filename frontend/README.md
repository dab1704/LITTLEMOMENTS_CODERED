# Little Moments

React Native with Expo SDK 58, Expo Router and JavaScript.

## Run the demo on a phone

1. Start FastAPI from the repository root with `MINDMOM_DEMO=1`. Seed the fictional records using `python -m backend.seed_demo`, then run `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000`. Use a trusted private network and synthetic data.
2. Put the phone and laptop on the same Wi-Fi. Open `http://<laptop-wifi-ip>:8000/health` on the phone to check that it can reach FastAPI.
3. From `frontend/`, run `npm ci` and set `EXPO_PUBLIC_API_URL` to `http://<laptop-wifi-ip>:8000` before starting `npx expo start`. On Windows PowerShell, use `$env:EXPO_PUBLIC_API_URL = "http://<laptop-wifi-ip>:8000"`.
4. Open the app in an SDK-compatible Expo client. Use the seeded mother ID and session token or the seeded staff name and PIN shown by the backend. Use a development build to test Face ID on iOS.

The frontend enrolment and link-code screens are still pending. The Kannada UI strings are a draft. Missing translations fall back to English.

## Onboarding and appearance

Choose **Get into the app** to see the story and profile flow, or use **Demo login** to enter a seeded mother ID and session token. Name, age, and the optional picture are held in memory for the demo session. The photo picker reads a chosen picture locally. It does not upload the image.

The mother-facing welcome, home, profile, and journal support the device theme or an explicit light or dark choice. Maya’s check-in also follows the selected theme. Native Liquid Glass runs on supported iOS devices, with layered highlights and tint on other platforms.

Seven cutout objects stay mounted across the welcome story. Each object springs into the foreground for its chapter. Demo login opens the access form directly, and staff sign-in is available there.

The journal starts with a bundled portrait render and opens into a keyboard-aware ruled page. Reduce Motion skips the film, and the film also has a skip button. Voice recording displays the available microphone level as waveform bars.

Maya’s check-in distinguishes the API-scheduled ten-item questionnaire from adaptive diary prompts. **Listen to Maya** uses the device’s text-to-speech voice for the current and subsequent questions until switched off. The 2D character blinks and changes its mouth shape during playback. Question wording, answer order, attribution, and submission remain tied to the API.
