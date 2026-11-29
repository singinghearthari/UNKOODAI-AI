<p align="left">
  <img src="web_nextjs/public/unkooda-logo.svg" alt="UNKOODA AI Logo" width="84" height="84" />
</p>

# UNKOODA AI — "With You" in Every Dose

**Unified Network for Knowledge-driven Optical Observation, Dosage & Analytics**  
*"With You" (உன்கூட) in Every Dose — Bilingual (Tamil & English) Multi-Agent Clinical & Prescription Guardian*

> Built for **Google Cloud Gen AI Academy APAC Edition 2026 — Meet the Builders (Path 02: Hall of Fame)**

---

## Problem & Community Impact

Across Tamil Nadu, India, and the wider Asia-Pacific region, elderly patients and family caregivers face three everyday medication risks at clinics and pharmacy counters:

1. **Unreadable & Jargon-Heavy Prescriptions:** Handwritten doctor notes and dosing shorthand (`1-0-1`, `BD`, `TID`, `HS`, `AC/PC`) lead to missed or mistimed doses when patients cannot decode technical English leaflets.
2. **Branded Medicine Overpricing & Recall Blind Spots:** Families routinely spend 3x–8x more on branded prescriptions without visibility into **PMBJP Jan Aushadhi** generic equivalents or **CDSCO** drug recall/NSQ safety notices.
3. **Remote Caregiving & South Indian Dietary Timing Conflicts:** Adult children living in other cities lack real-time visibility into aging parents' prescriptions and lab reports, while generic drug leaflets miss everyday South Indian dietary interactions—such as morning filter coffee/milk blocking iron or levothyroxine absorption, or excessive tender coconut water and bananas raising potassium alongside ACE inhibitors/ARBs.

**UNKOODA AI** (*Unkooda* means *"with you"* in Tamil) bridges the pharmacy counter, patient bedside, and remote family caregiver portal through a bilingual **Tamil & English** Google ADK multi-agent system.

---

## Google AI & Cloud Stack

1. **Gemini Multimodal Live API (`google-genai` Bidirectional Audio + Video Streaming):**  
   Streams live rear-camera blister-pack/prescription JPEG frames and 16 kHz PCM Tamil or English voice queries over WebSockets (`/ws/v1/live-triage`) to Gemini Live (`gemini-2.0-flash-live-001` configurable via env), identifying medicine salts, expiry dates, batch numbers, and safety conflicts with sub-second spoken responses.  
   - Code: [`backend/app/agents/live_triage.py`](backend/app/agents/live_triage.py), [`mobile_flutter/lib/screens/live_camera_screen.dart`](mobile_flutter/lib/screens/live_camera_screen.dart), [`web_nextjs/src/components/LiveTriageModal.tsx`](web_nextjs/src/components/LiveTriageModal.tsx)

2. **Google ADK Parallel Multi-Agent Pipeline + Google Search Grounding + Gemini Code Execution:**  
   Orchestrates three specialized Google ADK `LlmAgent` workers concurrently inside a `ParallelAgent` followed by a `ResultSynthesizerAgent` (`SequentialAgent` workflow) via `/api/v1/analyze` and `/api/v1/analyze/stream` (SSE):  
   - **Prescription & Interaction Auditor:** Uses Gemini Structured Outputs (`output_schema=RxAuditOutput`) plus deterministic clinical guardrails to decode `1-0-1`/`BD`/`HS` schedules, check vault allergies/drug-drug conflicts, and flag South Indian food-drug timing warnings ([`backend/app/agents/rx_auditor.py`](backend/app/agents/rx_auditor.py)).  
   - **Price & Biomarker Analytics Agent:** Uses ADK `google_search` grounding (`GoogleSearchTool`) for Jan Aushadhi pricing and CDSCO recall checks alongside Gemini `BuiltInCodeExecutor` for exact monthly INR savings and longitudinal HbA1c/LDL/TSH/CBC trend analysis ([`backend/app/agents/analytics.py`](backend/app/agents/analytics.py), [`backend/app/agents/orchestrator.py`](backend/app/agents/orchestrator.py)).

3. **Google Cloud Text-to-Speech + Firebase Authentication & Cloud Firestore:**  
   Synthesizes plain-language **Tamil (`ta-IN`) and Indian English (`en-IN`)** medication voice guidance via Cloud TTS (with Web Speech & `flutter_tts` fallback), generates RFC 5545 `.ics` schedules and 1-page physician clinical briefs, and synchronizes patient scans, dose checkboxes, and token-scoped **Offline Emergency Medical QR Passes** in real time under `vaults/{family_vault_id}` ([`backend/app/agents/vernacular.py`](backend/app/agents/vernacular.py), [`backend/app/services/firestore_sync.py`](backend/app/services/firestore_sync.py), [`firebase/firestore.rules`](firebase/firestore.rules), [`firebase/firestore.indexes.json`](firebase/firestore.indexes.json)).

---

## System Architecture

```mermaid
flowchart TB
    subgraph Clients["Patient & Caregiver Clients"]
        Flutter["Flutter Mobile App\n(Live Camera, Voice Triage, Rx Scan,\nSchedule Audio, Offline Emergency QR)"]
        NextJS["Next.js 16 Caregiver Portal\n(Split-Screen Hub, 3-Lane Stepper,\nSavings/Lab Charts, 1-Page Doctor Brief)"]
    end

    subgraph Backend["Python FastAPI + Google ADK Backend"]
        API["FastAPI REST, SSE & WebSocket\n(10MB/Magic Validation + Rate Limiter)"]
        LiveRelay["Live Triage Relay\n(live_triage.py)"]
        SeqOrch["ADK SequentialAgent Orchestrator\n(orchestrator.py)"]

        subgraph Parallel["ADK ParallelAgent (Concurrent Sub-Agents)"]
            RxAgent["Rx & Safety Auditor\n(rx_auditor.py · Structured JSON)"]
            AnalyticsAgent["Price & Lab Analytics\n(analytics.py · Search + Code Exec)"]
            VernacularAgent["Vernacular & Brief Agent\n(vernacular.py · Schedule + .ics)"]
        end

        Synth["ResultSynthesizerAgent\n(Merge + Guardrails + Disclaimer)"]
    end

    subgraph GoogleCloud["Google AI & Firebase Data Layer"]
        GeminiLive["Gemini Multimodal Live API\n(Audio + Video Frames)"]
        GeminiCore["Gemini 2.5 Flash\n(Structured Outputs, Google Search,\nCode Execution)"]
        CloudTTS["Google Cloud Text-to-Speech\n(ta-IN & en-IN)"]
        Firestore["Firebase Auth & Cloud Firestore\n(vaults/{family_vault_id})"]
    end

    Flutter -->|"WS /ws/v1/live-triage"| API
    Flutter -->|"POST /api/v1/analyze"| API
    NextJS -->|"POST /api/v1/analyze/stream (SSE)"| API
    Flutter <-->|"Firestore Persistence & Sync"| Firestore
    NextJS <-->|"Firestore onSnapshot / Vault Poll"| Firestore

    API --> LiveRelay
    API --> SeqOrch
    LiveRelay <-->|"Bidirectional PCM + JPEG"| GeminiLive
    SeqOrch --> Parallel
    Parallel --> Synth
    RxAgent --> GeminiCore
    AnalyticsAgent --> GeminiCore
    VernacularAgent --> GeminiCore
    Synth --> CloudTTS
    Synth --> Firestore
```

---

## Repository Structure

```text
UNKOODA-AI/
├── backend/                          # Python FastAPI + Google ADK + google-genai
│   ├── app/
│   │   ├── main.py                   # REST, SSE & WebSocket API entrypoint
│   │   ├── config.py                 # Pydantic Settings & configurable Gemini IDs
│   │   ├── schemas.py                # Canonical Pydantic v2 data contracts
│   │   ├── security.py               # 10MB/magic-byte validator & sliding-window rate limiter
│   │   ├── agents/
│   │   │   ├── orchestrator.py       # ADK ParallelAgent + ResultSynthesizerAgent workflow
│   │   │   ├── live_triage.py        # Gemini Multimodal Live WebSocket bridge
│   │   │   ├── rx_auditor.py         # Rx shorthand parser & South Indian food-drug guard
│   │   │   ├── analytics.py          # Search Grounding + Code Execution savings & trends
│   │   │   └── vernacular.py         # Tamil/English schedules, Cloud TTS, .ics & Doctor Brief
│   │   └── services/
│   │       └── firestore_sync.py     # Cloud Firestore sync with local in-memory fallback
│   ├── tests/                        # Pytest suite (unit, orchestration, API & WS tests)
│   ├── requirements.txt
│   └── .env.example
├── web_nextjs/                       # Next.js 16 (App Router) + Tailwind CSS v4 Portal
│   ├── public/samples/               # Pre-staged non-PII Rx & 6-month lab report fixtures
│   └── src/
│       ├── app/
│       │   ├── page.tsx              # Split-screen Caregiver Hub + Live/Demo toggle
│       │   ├── analytics/page.tsx    # Recharts Jan Aushadhi savings & biomarker trends
│       │   ├── doctor-brief/page.tsx # Printable 1-page physician brief & .ics export
│       │   └── emergency/[token]/    # Public read-only Emergency Medical ID card
│       ├── components/               # AgentStepper, PillScheduleCard, LiveTriageModal, QR
│       ├── lib/                      # Typed API/SSE/WS client, Firebase listeners, .ics builder
│       └── types/unkooda.ts          # TypeScript contracts mirroring schemas.py
├── mobile_flutter/                   # Flutter Android/iOS Patient Client
│   ├── lib/
│   │   ├── main.dart                 # Navigation shell + Live/Demo & TA/EN toggles
│   │   ├── models/unkooda_models.dart# Dart 3 models with fromJson/toJson parity
│   │   ├── services/                 # api_service.dart, vault_sync_service.dart, audio_reminder_service.dart
│   │   └── screens/                  # live_camera, scan_upload, schedule, emergency_qr
│   └── test/                         # Dart model & Flutter widget test suite
├── firebase/
│   ├── firestore.rules               # Vault member_uids & emergency_pass public_token rules
│   └── firestore.indexes.json        # Composite indexes for prescriptions, biomarkers & vaults
├── scripts/
│   └── dev-start.ps1                 # Windows PowerShell launcher for backend + web portal
├── LICENSE                           # MIT License
└── README.md
```

---

## Local Setup & Running

### 1. Environment Templates (No Secrets Committed)

Copy the example templates and provide your own keys locally (all `.env`, `.env.local`, and `*firebase-adminsdk*.json` files are excluded by [`.gitignore`](.gitignore)):

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item web_nextjs\.env.example web_nextjs\.env.local
```

- **`backend/.env`:** Set `GOOGLE_API_KEY=` (for live Gemini ADK & Gemini Live API). Optional: `FIREBASE_SERVICE_ACCOUNT_PATH=`, `GOOGLE_CLOUD_PROJECT=`, `GEMINI_TEXT_MODEL=gemini-2.5-flash`, `GEMINI_LIVE_MODEL=gemini-2.0-flash-live-001`. When `GOOGLE_API_KEY` or Firebase credentials are omitted, the backend gracefully runs deterministic offline demo mode and in-memory vault sync.
- **`web_nextjs/.env.local`:** Set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`, `NEXT_PUBLIC_WS_BASE_URL=ws://localhost:8000`, and optional `NEXT_PUBLIC_FIREBASE_*` client config.

### 2. Backend Setup (FastAPI + Google ADK)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Web Caregiver Portal Setup (Next.js)

```powershell
cd web_nextjs
npm install
npm run typecheck
npm run lint
npm run build
npm run dev -- --port 3000
```

Or start both backend and web portal together from the repository root on Windows:

```powershell
.\scripts\dev-start.ps1
```

Open `http://localhost:3000` in your browser. Use the **Live Gemini / Demo Mode** toggle in the header and the two one-click sample fixtures (`Sample 1: Diabetic + BP + Iron Rx` and `Sample 2: 6-Month Lab Report`) to test end-to-end.

### 4. Mobile Patient App Setup (Flutter)

```powershell
cd mobile_flutter
flutter pub get
flutter analyze
flutter test
# Run on Android emulator (pointing to host FastAPI via 10.0.2.2)
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

### 5. Firebase Security Rules & Indexes

Deploy [`firebase/firestore.rules`](firebase/firestore.rules) and [`firebase/firestore.indexes.json`](firebase/firestore.indexes.json) to your Firebase project:

```powershell
firebase deploy --only firestore:rules,firestore:indexes
```

---

## Clinical Safety Disclaimer

> **Important:** UNKOODA AI provides informational decision support only and does not replace diagnosis, dosage verification, or advice from a licensed physician or pharmacist. Always confirm medication changes, drug interactions, and generic substitutions with a qualified healthcare professional.

---

## License

Released under the [MIT License](LICENSE).
