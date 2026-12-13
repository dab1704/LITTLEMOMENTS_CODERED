# Deploy

A public DEMO on two Hugging Face Spaces: the API (Docker) and the web app (static).

**Cost: only the web app is free.** Creating a Docker Space needs a Hugging Face **PRO** account
(see [Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview)). Without PRO, step 3 fails
with "402 Payment Required".

**It is public.** Anyone can open it, read the backend code on the Space, and use the demo staff PINs.
Demo / synthetic data only. Never run `tools/post_demo_clips.py` against the public server: its clips come
from a real volunteer's recording.

All commands are for Windows PowerShell, run from the repository root.

## 1. Once per computer

```powershell
pip install -U huggingface_hub
hf auth login                      # paste a token with WRITE access when asked; never save it in a file
cd frontend; npm ci; cd ..
```

## 2. Names (run again in every new PowerShell window)

Use lowercase letters, numbers and hyphens, so the addresses below come out right.

```powershell
$hfUser = "YOUR-HF-USERNAME".ToLower()
$api    = "https://$hfUser-littlemoments-api.hf.space"
$web    = "https://$hfUser-littlemoments.static.hf.space"
```

## 3. Backend Space

```powershell
$out = "$env:TEMP\lm-hf-backend"
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
powershell -ExecutionPolicy Bypass -File tools\build_hf_backend.ps1 -OutDir $out

hf repos create "$hfUser/littlemoments-api" --type space --sdk docker --public --exist-ok
hf spaces variables add "$hfUser/littlemoments-api" -e "ALLOWED_ORIGINS=$web"
hf upload "$hfUser/littlemoments-api" $out . --repo-type space --delete="*"
```

The first build takes several minutes. Watch it, then check the server:

```powershell
hf spaces logs "$hfUser/littlemoments-api" --build --follow
hf spaces logs "$hfUser/littlemoments-api"      # look for "Application startup complete"
Invoke-RestMethod "$api/health"                 # status: ok
```

A line "Shruti could not be loaded" means speech-to-text is off; everything else still works.

## 4. Web app Space

```powershell
$out = "$env:TEMP\lm-hf-web"
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
powershell -ExecutionPolicy Bypass -File tools\build_hf_web.ps1 -BackendUrl $api -OutDir $out

hf repos create "$hfUser/littlemoments" --type space --sdk static --public --exist-ok
hf upload "$hfUser/littlemoments" $out . --repo-type space --delete="*"
```

## 5. Check it

Share and open the direct address `$web` (not the huggingface.co page, which shows the app in a frame
where the microphone and phone links may be blocked).

1. Hold the logo for 1.5 seconds, pick a demo mother, choose a PIN.
2. Talk: record 15 seconds or more and send.
3. Sign in, then "I'm a nurse or doctor": `Demo Nurse`, PIN `263840`.

## What is different on the web

- The intro and story videos are replaced by a plain background.
- No audio files are shipped: Maya uses the browser's own voice.
- The baby diary only says it is available in the mobile app.
- Login, PIN and drafts last until the tab is closed.
- Reloading an inner page can show "404": open the main address again.

## Limits of the demo

- The server's disk is wiped on every restart; the demo data is then seeded again.
- A free web Space stays up; the backend Space sleeps when unused, so open it a few minutes before a demo.
- Visitors may all reach the server from one proxy address, so they would share the sign-up rate limit.
