# LittleMoments (app skeleton)

React Native + Expo (SDK 58), JavaScript, Expo Router, NativeWind. Screens are placeholders.

## Run it on a phone

You need: the **Expo Go** app on the phone, and the phone and laptop on the **same Wi-Fi**.
Commands are for Windows PowerShell, starting in the `mindmom` folder.

### 1. Find the laptop's IP

```powershell
ipconfig
```

Use the **IPv4 Address** under "Wireless LAN adapter Wi-Fi", for example `192.168.1.4`.
It can change when you change networks.

### 2. Put it in `frontend/config.js`

```js
export const API_URL = "http://192.168.1.4:8000";
```

Do not use `localhost`: on the phone that means the phone itself.

### 3. Start the backend (terminal 1)

```powershell
$env:MINDMOM_DEMO = "1"
.venv313\Scripts\python -m backend.seed_demo
.venv313\Scripts\python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

`--host 0.0.0.0` lets the phone reach the laptop. If Windows Firewall asks, allow **Private networks**.

**Warning:** this also lets anyone else on that Wi-Fi reach the backend. Several endpoints need no
login and the demo PINs are in the code. Use your own hotspot or home Wi-Fi, with demo data only.

Check from the phone's browser: `http://192.168.1.4:8000/health` should show `{"status":"ok"}`.

### 4. Start the app (terminal 2)

```powershell
cd frontend
npm install
npx expo start
```

Android: scan the QR code with Expo Go. iPhone: scan it with the Camera app.
The home screen should show a green **Server connected**. Tap the text to check again.

## If something fails

| Problem | Try |
|---|---|
| Red "Server not reachable" | Check the IP in `config.js`, `--host 0.0.0.0`, same Wi-Fi, firewall |
| App does not load from the QR code | `npx expo start --tunnel` (the app loads, but the backend still needs the same Wi-Fi) |
| "Incompatible SDK" in Expo Go | Update Expo Go |
| Old screens after a change | `npx expo start -c` |

## Notes

- The app name and icon are neutral on purpose. Keep mental-health words out of the name, icon,
  screen headers and permission messages.
- In Expo Go the phone shows Expo Go's own icon. Ours appears only in a built app.
- Face ID does not work in Expo Go on iPhone; it needs a development build.
- Text lives in `src/locales/`. Kannada strings are placeholders starting with `TODO`.
