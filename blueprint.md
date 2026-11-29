# UNKOODA AI — Complete System Architecture & Build Blueprint
**Unified Network for Knowledge-driven Optical Observation, Dosage & Analytics**  
*"With You" (உன்கூட) in Every Dose*

---

## 1. Executive Vision & Problem Statement

### The Real-World Challenge
Across India and the wider Asia-Pacific region, millions of patients—especially elderly individuals managing chronic conditions—face three compounding risks every time they visit a clinic or pharmacy:
1. **Unreadable & Jargon-Heavy Prescriptions:** Handwritten doctor notes and English medical shorthand (`1-0-1`, `BD`, `SOS`, `AC/PC`) cause frequent dosing errors when patients or family caregivers cannot read technical English.
2. **Branded Medicine Overpricing & Counterfeit Risk:** Patients routinely pay $3\times$ to $8\times$ more for branded pharmaceuticals because they lack instant visibility into **Jan Aushadhi** generic equivalents, while damaged or recalled batches go unnoticed at the counter.
3. **Fragmented Care & Cultural Timing Conflicts:** Adult children working in different cities struggle to track aging parents' prescriptions and lab reports, and standard Western drug leaflets ignore everyday South Indian dietary interactions (such as morning filter coffee/milk inhibiting iron absorption or high-potassium meals interacting with blood pressure medications).

### The Solution: UNKOODA AI
**UNKOODA AI** (*Unkooda* means *"with you"* in Tamil) is a bilingual (**Tamil & English**) real-time multimodal clinical and prescription guardian spanning a **Flutter mobile app** (for patients at the pharmacy or bedside) and a **Next.js web portal** (for remote caregivers and physicians), powered by a unified **Google Agent Development Kit (ADK)** backend.

---

## 2. End-to-End System Architecture

```text
+-----------------------------------+       +-----------------------------------+
|      FLUTTER MOBILE APP           |       |     NEXT.JS CAREGIVER WEB APP     |
|  (Patient Bedside & Pharmacy)     |       |  (Family Portal & Doctor Brief)   |
|                                   |       |                                   |
| - Live Camera & Voice Triage      |       | - Live Firestore Feed & Alerts    |
| - Rx, Receipt & Lab Photo Capture |       | - Generic Savings & Lab Charts    |
| - Morning/Afternoon/Night Audio   |       | - 1-Page Clinical Brief & .ics    |
| - Offline Emergency Medical QR    |       | - One-Click Demo Sample Presets   |
+-----------------+-----------------+       +-----------------+-----------------+
                  |                                           |
                  | REST / WebSockets                         | REST / Firestore SDK
                  v                                           v
+-------------------------------------------------------------------------------+
|               UNIFIED PYTHON FASTAPI + GOOGLE ADK BACKEND                     |
|                                                                               |
|  +-----------------------------------+   +---------------------------------+  |
|  |   LIVE TRIAGE WEBSOCKET RELAY     |   |   ADK PARALLEL ORCHESTRATOR     |  |
|  |         (live_triage.py)          |   |        (orchestrator.py)        |  |
|  |                                   |   |                                 |  |
|  | - Gemini Multimodal Live API      |   |  +---------------------------+  |  |
|  | - Bidirectional Audio + Video     |   |  | Agent 1: Rx & Interaction |  |  |
|  | - Blister Pack & Expiry Scan      |   |  | Auditor (Structured JSON) |  |  |
|  | - Sub-second Tamil/English Voice  |   |  +---------------------------+  |  |
|  +-----------------------------------+   |  +---------------------------+  |  |
|                                          |  | Agent 2: Price & Lab      |  |  |
|                                          |  | Analytics (Search + Code) |  |  |
|                                          |  +---------------------------+  |  |
|                                          |  +---------------------------+  |  |
|                                          |  | Agent 3: Vernacular Audio |  |  |
|                                          |  | & Schedule (Cloud TTS)    |  |  |
|                                          |  +---------------------------+  |  |
|                                          +---------------------------------+  |
+---------------------------------------+---------------------------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
|                     FIREBASE & GOOGLE CLOUD DATA LAYER                        |
|                                                                               |
| - Firebase Authentication (Unified Patient + Caregiver Family Vault ID)       |
| - Cloud Firestore (Real-time cross-device sync + allergy & Rx history)        |
| - Google Search Grounding (Jan Aushadhi generic rates + CDSCO drug recalls)   |
| - Gemini Code Execution (Monthly savings math + multi-visit HbA1c/lipid plots)|
+-------------------------------------------------------------------------------+
```

---

## 3. Monorepo Directory Structure

Organized for clean separation of concerns and immediate code inspection for **Meet the Builders — Path 02 (Hall of Fame)**:

```text
unkooda-ai/
├── backend/                          # Shared Python FastAPI + Google ADK service
│   ├── app/
│   │   ├── main.py                   # REST & WebSocket API entrypoint
│   │   ├── config.py                 # Environment variables & Gemini model IDs
│   │   ├── schemas.py                # Shared Pydantic request/response models
│   │   ├── agents/
│   │   │   ├── orchestrator.py       # ADK ParallelAgent & SequentialAgent runner
│   │   │   ├── live_triage.py        # Gemini Multimodal Live API WebSocket bridge
│   │   │   ├── rx_auditor.py         # Rx OCR, dosage & South Indian food-drug guard
│   │   │   ├── analytics.py          # Search Grounding + Code Execution analytics
│   │   │   └── vernacular.py         # Tamil/English schedule, TTS audio & doctor brief
│   │   └── services/
│   │       └── firestore_sync.py     # Cloud Firestore read/write persistence
│   ├── tests/
│   │   └── test_pipeline.py          # Pytest suite for schemas & agent orchestration
│   ├── requirements.txt
│   └── .env.example
├── mobile_flutter/                   # Cross-platform Android/iOS patient client
│   ├── lib/
│   │   ├── main.dart
│   │   ├── models/                   # Dart data models mirroring schemas.py
│   │   ├── screens/
│   │   │   ├── live_camera_screen.dart    # Real-time tablet strip & Rx camera/voice
│   │   │   ├── scan_upload_screen.dart    # Prescription, receipt & lab report upload
│   │   │   ├── schedule_screen.dart       # Morning/Afternoon/Night + Tamil TTS audio
│   │   │   └── emergency_qr_screen.dart   # Offline-cached Emergency Medical ID & QR
│   │   └── services/
│   │       ├── api_client.dart
│   │       └── vault_sync_service.dart
│   └── pubspec.yaml
├── web_nextjs/                       # Next.js (App Router) + Tailwind caregiver portal
│   ├── public/
│   │   └── samples/                  # Pre-loaded sample Rx & lab images for live demo
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx                   # Split-screen Rx scanner & live agent status
│   │   │   ├── analytics/page.tsx         # Jan Aushadhi savings & lab trend charts
│   │   │   └── doctor-brief/page.tsx      # 1-page clinical brief & .ics calendar export
│   │   ├── components/
│   │   │   ├── AgentStepper.tsx
│   │   │   ├── PillScheduleCard.tsx
│   │   │   ├── SavingsChart.tsx
│   │   │   └── EmergencyQrModal.tsx
│   │   └── types/
│   │       └── unkooda.ts            # TypeScript interfaces mirroring schemas.py
│   ├── package.json
│   └── .env.example
├── firebase/
│   ├── firestore.rules               # Vault-scoped family access security rules
│   └── firestore.indexes.json
└── README.md                         # Architecture overview, setup & 3 Google AI bullets
```

---

## 4. Multi-Agent & Google AI Specifications

### 4.1 Real-Time Live Optical & Voice Triage (`live_triage.py`)
* **Model & SDK:** `google-genai` Live API (`gemini-2.0-flash-live-001` / `gemini-2.5-flash`) over bidirectional WebSockets (`/ws/v1/live-triage`).
* **Capabilities:**
  * Streams live camera frames and raw PCM audio from the Flutter mobile app (or desktop webcam).
  * Reads curved blister packs, batch numbers, and manufacturing/expiry dates in real time.
  * Answers spoken patient questions in **Tamil or English** (e.g., *"Amma-ku BP irukku, indha maathirai saapdalaama?"*) with sub-second audio responses and immediate expiry/recall warnings.

### 4.2 Parallel Multi-Agent Verification Pipeline (`orchestrator.py`)
When a user uploads a handwritten prescription, pharmacy bill, or diagnostic lab report (`POST /api/v1/analyze`), an ADK `ParallelAgent` launches three specialized sub-agents concurrently:

#### Agent 1: Prescription & Interaction Auditor (`rx_auditor.py`)
* **Google AI Tools:** Gemini 2.5 Flash + **Structured Outputs (`response_schema`)**.
* **Responsibilities:**
  * Decodes handwritten prescriptions into strict JSON: medication names, active salts, dosage frequencies (`1-0-1`, `BD`, `TID`, `SOS`), meal timing (`Before Food` / `After Food`), and course duration.
  * Cross-checks newly scanned medicines against the patient's existing active medications and allergies stored in **Cloud Firestore**.
  * **South Indian Food-Drug & Timing Guard:** Flags culturally specific conflicts (e.g., spacing iron/thyroid tablets away from morning filter coffee or milk; warning against high-potassium foods or OTC NSAIDs alongside ACE inhibitors).

#### Agent 2: Price & Biomarker Analytics Agent (`analytics.py`)
* **Google AI Tools:** Gemini 2.5 Flash + **Google Search Grounding (`GoogleSearchTool`)** + **Gemini Code Execution**.
* **Responsibilities:**
  * **Generic Price & Recall Grounding:** Queries live Indian pharmaceutical and **Jan Aushadhi** generic pricing for each prescribed salt, while checking **Central Drugs Standard Control Organisation (CDSCO)** recall alerts.
  * **Executable Savings & Lab Trend Analytics:** Uses **Gemini Code Execution** to compute exact monthly out-of-pocket savings, percentage cost reductions, and multi-visit biomarker trajectories (HbA1c, fasting glucose, lipid profile, CBC, TSH) from uploaded blood test reports—flagging anomalies where lab values remain elevated despite ongoing therapy.

#### Agent 3: Vernacular Caregiver & Schedule Agent (`vernacular.py`)
* **Google AI Tools:** Gemini 2.5 Flash + **Google Cloud Text-to-Speech (`ta-IN` & `en-IN`)**.
* **Responsibilities:**
  * Builds a color-coded **Morning / Afternoon / Night** visual pill timetable with clear meal icons.
  * Synthesizes natural, jargon-free **Tamil and English voice instructions** playable on mobile and web.
  * Generates downloadable `.ics` calendar reminder bundles for family caregivers.
  * Compiles an **"Ask My Doctor" Clinical Brief**: a clean 1-page English physician summary paired with **3 targeted questions in Tamil and English** for the patient's next hospital visit.

---

## 5. Unified Data Contracts & Firestore Schema

### Core Shared Schema (`schemas.py` / `unkooda.ts`)

```typescript
export interface MedicineItem {
  brand_name: string;
  generic_salt: string;
  dosage: string;                // e.g., "500 mg"
  schedule_code: string;         // e.g., "1-0-1"
  slots: ("Morning" | "Afternoon" | "Night")[];
  meal_instruction: "Before Food" | "After Food" | "With Food" | "Anytime";
  duration_days: number;
  tamil_instruction: string;     // Plain-language Tamil guidance
  english_instruction: string;
}

export interface InteractionAlert {
  severity: "HIGH" | "MODERATE" | "INFO";
  category: "DRUG_DRUG" | "ALLERGY" | "SOUTH_INDIAN_DIET" | "EXPIRY_RECALL";
  title: string;
  explanation_en: string;
  explanation_ta: string;
}

export interface GenericComparison {
  brand_name: string;
  generic_name: string;
  branded_monthly_inr: number;
  jan_aushadhi_monthly_inr: number;
  monthly_savings_inr: number;
  savings_percent: number;
  source_citation?: string;
}

export interface BiomarkerPoint {
  test_name: string;             // e.g., "HbA1c"
  date: string;
  value: number;
  unit: string;
  reference_range: string;
  status: "NORMAL" | "HIGH" | "LOW";
}

export interface PrescriptionAuditResult {
  audit_id: string;
  vault_id: string;
  created_at: string;
  medicines: MedicineItem[];
  alerts: InteractionAlert[];
  generic_savings: GenericComparison[];
  total_monthly_savings_inr: number;
  biomarkers: BiomarkerPoint[];
  tamil_audio_url?: string;
  english_audio_url?: string;
  doctor_brief_en: string;
  patient_questions_ta: string[];
}
```

### Cloud Firestore Hierarchy & Offline Emergency Pass
* **Collection Path:** `vaults/{family_vault_id}`
  * `profile`: Patient demographics, blood group, chronic conditions, severe drug allergies, emergency contact.
  * `prescriptions/{audit_id}`: Full `PrescriptionAuditResult` documents synced in real time via Firestore `onSnapshot`.
  * `biomarkers/{metric_id}`: Longitudinal lab test series for multi-visit trend charts.
* **Offline Emergency Medical QR Pass:**
  * Flutter persists `vaults/{family_vault_id}/profile` and active medications in local Firestore cache (`persistenceEnabled: true`).
  * Generates an offline-readable QR code encoding critical emergency payload (`Name`, `Blood Group`, `Allergies`, `Active Meds`, `Emergency Contact`) plus a read-only emergency verification link.

---

## 6. REST & WebSocket API Contract

| Endpoint | Method / Protocol | Purpose | Payload / Response |
| :--- | :--- | :--- | :--- |
| `/api/v1/health` | `GET` | Service & ADK readiness probe | `{ "status": "ok", "agents": ["rx_auditor", "analytics", "vernacular"] }` |
| `/api/v1/analyze` | `POST` (`multipart/form-data`) | Runs parallel ADK pipeline on Rx/receipt/lab file | Form fields: `file`, `vault_id`, `preferred_lang` (`ta` \| `en`) $\rightarrow$ `PrescriptionAuditResult` |
| `/api/v1/vault/{vault_id}/brief` | `GET` | Synthesizes longitudinal 1-page doctor brief & `.ics` file | Query: `days=90` $\rightarrow$ `{ "brief_markdown": "...", "ics_content": "..." }` |
| `/ws/v1/live-triage` | `WebSocket` | Real-time camera frame + Tamil/English voice stream | Binary PCM audio + base64 JPEG frames $\leftrightarrow$ Gemini Live audio + JSON telemetry |

---

## 7. Phased Implementation Plan

### Phase 1: Foundation & Shared Contracts
1. Initialize the `unkooda-ai` monorepo (`backend/`, `mobile_flutter/`, `web_nextjs/`, `firebase/`).
2. Define `backend/app/schemas.py`, `web_nextjs/src/types/unkooda.ts`, and `mobile_flutter/lib/models/`.
3. Configure Firebase Auth, Firestore security rules (`firebase/firestore.rules`), and `.env.example` templates across all modules.

### Phase 2: Google ADK Backend & Live Triage Relay
1. Implement `rx_auditor.py`, `analytics.py` (with `GoogleSearchTool` + Code Execution), and `vernacular.py` (with Cloud TTS).
2. Wire them inside `orchestrator.py` using Google ADK `ParallelAgent` and expose `POST /api/v1/analyze`.
3. Implement `live_triage.py` WebSocket relay using the `google-genai` Multimodal Live API.

### Phase 3: Next.js Caregiver & Analytics Web Portal
1. Build the split-screen workspace (`web_nextjs/src/app/page.tsx`) with 2 pre-staged sample fixtures (`public/samples/prescription_sample.jpg` and `lab_report_sample.jpg`) for deterministic 1-click demos.
2. Build real-time agent status badges, interactive Jan Aushadhi savings & biomarker charts (`/analytics`), Tamil/English audio player, `.ics` export, and the printable 1-page Doctor Brief (`/doctor-brief`).

### Phase 4: Flutter Mobile Patient Client
1. Build `live_camera_screen.dart` for real-time blister pack & prescription Q&A.
2. Build `scan_upload_screen.dart`, `schedule_screen.dart` (with local notifications and Tamil voice playback), and `emergency_qr_screen.dart` (offline-cached QR pass).

### Phase 5: Hall of Fame (Path 02) Packaging & 90-Second Demo
1. Write a clear `README.md` with architecture diagram, setup steps, clinical disclaimer, and the **3 Google AI tool bullets**.
2. Verify zero secrets or `.env` files exist in Git history before pushing to the public repository.
3. Record the $\le 90$-second demo video:
   * **0:00–0:15 (On Camera):** Introduce yourself from Erode, Tamil Nadu, explain what *Unkooda* (*"with you"*) means, and frame the prescription safety problem.
   * **0:15–0:45 (Mobile Live Triage):** Hold a tablet strip and handwritten prescription up to the Flutter app and ask a question in Tamil with live spoken response.
   * **0:45–0:70 (Web Dashboard Sync):** Show the Next.js caregiver dashboard updating live with parallel ADK agent results, Jan Aushadhi savings chart, lab trends, and Tamil audio schedule.
   * **0:70–0:90 (Architecture & Repo):** Highlight the Google ADK + Gemini architecture and public GitHub repository.
4. Compress the video strictly under $15\text{ MB}$ (720p H.264), upload to Google Drive with **"Anyone with the link"** enabled, post on LinkedIn with `#Meetthebuilders` and `#SolvewithAI`, and submit to **Hall of Fame Submissions**.

---

## 8. Clinical Safety & Compliance Guardrails
* **Informational Disclaimer:** All mobile screens, web views, audio outputs, and printable clinical briefs must clearly state that **UNKOODA AI** provides informational decision support and does not replace consultation with a licensed physician or pharmacist.
* **Privacy & Vault Isolation:** Firestore security rules enforce strict `request.auth.uid` membership checks on `vaults/{family_vault_id}` so family health records remain isolated.