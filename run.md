# UNKOODA AI — Complete Run, Test & Build Guide

This guide covers everything needed to run **UNKOODA AI** locally, connect a physical Android phone or emulator, build Android APKs / App Bundles, and run all verification suites.

---

## 1. Prerequisites

- **Python:** 3.12+ (verified on Python 3.14.3)
- **Node.js & npm:** Node 20+ (verified on Node v25.2.1 / npm 11.6.2)
- **Flutter & Dart:** Flutter 3.41+ / Dart 3.11+ with Android SDK (for mobile run & APK builds)
- **Firebase CLI** *(optional, only needed if deploying Firestore rules/indexes)*

---

## 2. Environment Setup (First-Time Only)

Copy the `.env.example` templates and add your keys locally (`.env` and `.env.local` are ignored by `.gitignore`):

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item web_nextjs\.env.example web_nextjs\.env.local
```

### `backend/.env`
- `GOOGLE_API_KEY=` — Your Gemini API key (required for live Gemini ADK & Gemini Live API; if left blank, the backend runs in deterministic offline demo mode).
- `GEMINI_TEXT_MODEL=gemini-2.5-flash`
- `GEMINI_LIVE_MODEL=gemini-2.0-flash-live-001`
- `FIREBASE_SERVICE_ACCOUNT_PATH=` *(optional)* — Path to your local `*-firebase-adminsdk-*.json` file. If omitted, an in-memory vault store is used.
- `CORS_ALLOW_ORIGINS=http://localhost:3000,http://127.0.0.1:3000`

### `web_nextjs/.env.local`
- `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`
- `NEXT_PUBLIC_WS_BASE_URL=ws://localhost:8000`
- `NEXT_PUBLIC_FIREBASE_*` *(optional)* — Firebase Web SDK keys for live Firestore `onSnapshot` sync across devices.

---

## 3. Quick Start: Run Backend + Web Portal Together

From the repository root (`C:\Anti-Gravity\UNKOODA-AI`), run:

```powershell
.\scripts\dev-start.ps1
```

This starts both servers and prints:
- **Caregiver Web Portal:** `http://localhost:3000`
- **Backend REST API:** `http://localhost:8000`
- **Backend Swagger Docs:** `http://localhost:8000/docs`
- **Backend Health Probe:** `http://localhost:8000/health`
- **Live Triage WebSocket:** `ws://localhost:8000/ws/v1/live-triage`

Press `Ctrl+C` in the terminal to stop both processes cleanly.

---

## 4. Run Each Module Individually

### A. Python FastAPI + Google ADK Backend (`backend/`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000
```

> **Note:** `--host 0.0.0.0` is important so Android emulators (`10.0.2.2`) and physical phones on your Wi-Fi LAN can reach port `8000`.

### B. Next.js Caregiver Web Portal (`web_nextjs/`)

```powershell
cd web_nextjs
npm install
npm run dev -- --port 3000
```

Open `http://localhost:3000`.  
- Use the **Live Gemini / Demo Mode** toggle in the top header.
- Click **Sample 1: Diabetic + BP + Iron Rx** or **Sample 2: 6-Month Lab Report** for instant 1-click testing.

### C. Flutter Mobile Patient App (`mobile_flutter/`)

```powershell
cd mobile_flutter
flutter pub get
```

#### Run on Android Emulator
Android emulators reach your host PC's `localhost:8000` via `10.0.2.2:8000`:

```powershell
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

#### Run on Physical Android Phone (USB Debugging)
1. Find your PC's local Wi-Fi IPv4 address:
   ```powershell
   ipconfig | findstr IPv4
   ```
   *(e.g., `192.168.1.42`)*
2. Ensure Windows Firewall allows inbound TCP on port `8000` and your phone is on the same Wi-Fi network.
3. Run:
   ```powershell
   flutter run --dart-define=API_BASE_URL=http://192.168.1.42:8000
   ```

*(Optional)* To connect Flutter to your own Firebase project, place `google-services.json` in `mobile_flutter/android/app/` (already excluded by `.gitignore`).

---

## 5. How to Build Android APK & App Bundle (`mobile_flutter/`)

All APK builds should pass `--dart-define=API_BASE_URL=...` so the installed app knows where your FastAPI backend is hosted.

### 1. Build Debug APK (Quick Testing on Any Phone)
```powershell
cd mobile_flutter
flutter build apk --debug --dart-define=API_BASE_URL=http://192.168.1.42:8000
```
**Output path:**  
`mobile_flutter\build\app\outputs\flutter-apk\app-debug.apk`

### 2. Build Release APK (Universal Single APK)
```powershell
cd mobile_flutter
flutter build apk --release --dart-define=API_BASE_URL=https://your-backend-domain.com
```
**Output path:**  
`mobile_flutter\build\app\outputs\flutter-apk\app-release.apk`

### 3. Build Split-per-ABI Release APKs (Smaller File Size)
```powershell
cd mobile_flutter
flutter build apk --release --split-per-abi --dart-define=API_BASE_URL=https://your-backend-domain.com
```
**Output paths:**  
- `mobile_flutter\build\app\outputs\flutter-apk\app-arm64-v8a-release.apk` *(most modern Android phones)*
- `mobile_flutter\build\app\outputs\flutter-apk\app-armeabi-v7a-release.apk`
- `mobile_flutter\build\app\outputs\flutter-apk\app-x86_64-release.apk`

### 4. Build Android App Bundle (`.aab` for Google Play Store)
```powershell
cd mobile_flutter
flutter build appbundle --release --dart-define=API_BASE_URL=https://your-backend-domain.com
```
**Output path:**  
`mobile_flutter\build\app\outputs\bundle\release\app-release.aab`

### Install Built APK via ADB
```powershell
adb install -r mobile_flutter\build\app\outputs\flutter-apk\app-release.apk
```

---

## 6. Deploy Firebase Rules & Indexes (Optional)

```powershell
firebase deploy --only firestore:rules,firestore:indexes
```

---

## 7. Run All Tests & Verification Suites

### Backend (`backend/`)
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Web (`web_nextjs/`)
```powershell
cd web_nextjs
npm run typecheck
npm run lint
npm run build
```

### Mobile (`mobile_flutter/`)
```powershell
cd mobile_flutter
flutter analyze
flutter test
```

---

## 8. Troubleshooting

- **Backend unreachable from physical phone:** Confirm FastAPI is running with `--host 0.0.0.0`, both devices share the same Wi-Fi, and Windows Defender Firewall allows port `8000`.
- **Offline / Demo testing without API keys:** Leave `GOOGLE_API_KEY=` blank or toggle **Demo Mode** in the Next.js header / Flutter AppBar to test all screens deterministically.
- **Upload rejected (`413` / `415`):** Uploads are capped at **10 MB** and must be valid **JPEG**, **PNG**, or **PDF** files.
