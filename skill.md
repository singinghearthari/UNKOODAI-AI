---
name: unkooda-ai-builder
description: Scaffolds, implements, and validates the UNKOODA AI multi-agent clinical and prescription guardian across Python Google ADK/FastAPI, Flutter mobile, Next.js web, and Firebase. Use when building features, agents, API contracts, UI screens, or Path 02 Hall of Fame repository deliverables for UNKOODA AI.
---

# UNKOODA AI Builder Skill

## Goal
Build and maintain **UNKOODA AI** (*Unified Network for Knowledge-driven Optical Observation, Dosage & Analytics* — *"With You" in Every Dose*), a bilingual (Tamil and English) real-time multimodal health and prescription guardian engineered for the **Meet the Builders (Gen AI Academy APAC Edition 2026) — Path 02 Hall of Fame** submission.

## Use This Skill When
- Scaffolding or modifying the `unkooda-ai` monorepo (`backend/`, `mobile_flutter/`, `web_nextjs/`, `firebase/`).
- Implementing Google Agent Development Kit (ADK) agents, Gemini Multimodal Live streaming, Structured Outputs, Google Search Grounding, or Code Execution pipelines.
- Wiring real-time Cloud Firestore synchronization between the Flutter patient app and the Next.js caregiver dashboard.
- Preparing or auditing `README.md`, `.env.example`, and architecture diagrams for public GitHub review.

## Do Not Use This Skill When
- Working on unrelated repositories or standalone prototypes outside UNKOODA AI.
- Performing destructive Git history rewrites or deploying unverified credentials.

## Monorepo Architecture Contract

Maintain a clean, inspectable monorepo layout so reviewers can trace the end-to-end Google AI stack:

    unkooda-ai/
    ├── backend/                     # Python FastAPI + Google ADK + google-genai
    │   ├── app/
    │   │   ├── main.py              # REST + WebSocket entrypoint
    │   │   ├── config.py            # Environment & model configuration
    │   │   ├── schemas.py           # Shared Pydantic request/response contracts
    │   │   ├── agents/
    │   │   │   ├── orchestrator.py  # ADK ParallelAgent & SequentialAgent workflows
    │   │   │   ├── live_triage.py   # Bidirectional Gemini Live API audio/video relay
    │   │   │   ├── rx_auditor.py    # Prescription OCR, dosage & food-drug interaction audit
    │   │   │   ├── analytics.py     # Search Grounding (Jan Aushadhi/CDSCO) + Code Execution
    │   │   │   └── vernacular.py    # Tamil/English pill schedule, TTS audio & clinical brief
    │   │   └── services/
    │   │       └── firestore_sync.py
    │   ├── requirements.txt
    │   └── .env.example
    ├── mobile_flutter/              # Android/iOS patient app
    │   ├── lib/
    │   │   ├── screens/
    │   │   │   ├── live_camera_screen.dart   # Real-time tablet strip & Rx camera/voice Q&A
    │   │   │   ├── scan_upload_screen.dart   # Prescription, bill & lab report capture
    │   │   │   ├── schedule_screen.dart      # Morning/Afternoon/Night schedule + Tamil audio
    │   │   │   └── emergency_qr_screen.dart  # Offline-cached Emergency Medical ID & QR pass
    │   │   └── services/
    │   └── pubspec.yaml
    ├── web_nextjs/                  # Next.js (App Router) + Tailwind CSS caregiver portal
    │   ├── src/
    │   │   ├── app/
    │   │   │   ├── page.tsx                  # Caregiver overview & live Firestore feed
    │   │   │   ├── analytics/page.tsx        # Generic savings & lab biomarker trend charts
    │   │   │   └── doctor-brief/page.tsx     # 1-page clinical brief & .ics calendar export
    │   │   └── components/
    │   ├── package.json
    │   └── .env.example
    ├── firebase/
    │   ├── firestore.rules
    │   └── firestore.indexes.json
    └── README.md

## Core Google AI & Feature Specifications

1. **Real-Time Live Optical & Voice Triage (`live_triage.py`)**
   - Stream mobile/webcam frames and Tamil or English voice queries over WebSockets to a Gemini Live-compatible model (`gemini-2.5-flash` / `gemini-2.0-flash-live-001` via `google-genai` and `google-adk`).
   - Identify medicine blister packs, expiry dates, batch numbers, and handwritten prescription instructions in real time with sub-second spoken responses.

2. **Parallel Multi-Agent Verification Pipeline (`orchestrator.py`)**
   - Execute three specialized sub-agents concurrently via Google ADK `ParallelAgent` when a prescription, pharmacy receipt, or lab report is submitted:
     - **Prescription & Interaction Auditor (`rx_auditor.py`):** Uses Gemini Structured Outputs (`response_schema`) to extract medicine names, dosages (`1-0-1`, `BD`, `SOS`), durations, drug-drug interactions, and South Indian food-drug timing conflicts (e.g., iron absorption vs. morning filter coffee/milk).
     - **Price & Biomarker Analytics Agent (`analytics.py`):** Uses `GoogleSearchTool` to look up Jan Aushadhi generic equivalents and CDSCO drug recall notices, and invokes Gemini Code Execution to compute monthly cost savings and plot multi-visit lab trends (HbA1c, lipid profile, CBC, thyroid).
     - **Vernacular Caregiver & Schedule Agent (`vernacular.py`):** Generates a color-coded **Morning / Afternoon / Night** pill schedule, synthesizes plain-language **Tamil and English** voice reminders via Cloud Text-to-Speech, creates downloadable `.ics` calendar reminders, and drafts a 1-page English clinical brief plus 3 bilingual questions for doctor visits.

3. **Unified Cross-Device Sync & Offline Emergency Pass (`firebase/`)**
   - Authenticate patients and caregivers via **Firebase Authentication** under a shared `vaults/{family_vault_id}` namespace in **Cloud Firestore**.
   - Sync every mobile scan in real time to the Next.js caregiver dashboard using Firestore snapshot listeners.
   - Cache active medications, blood group, and severe drug allergies locally on Flutter so the **Emergency Medical QR Pass** opens offline.

## Step-by-Step Build Instructions

1. **Define Shared Data Contracts First**
   - Create `backend/app/schemas.py` with strict Pydantic models (`PrescriptionAuditResult`, `MedicineItem`, `InteractionAlert`, `GenericComparison`, `BiomarkerTrend`, `CaregiverDigest`, `EmergencyProfile`) and mirror the exact TypeScript interfaces in `web_nextjs/src/types/unkooda.ts` and Dart models in `mobile_flutter/lib/models/`.
2. **Implement the Google ADK Backend**
   - Configure `google-adk` and `google-genai` in `backend/requirements.txt` using `GOOGLE_API_KEY` from environment variables.
   - Build `rx_auditor.py`, `analytics.py`, and `vernacular.py` as modular ADK `LlmAgent` instances composed inside a `ParallelAgent` in `orchestrator.py`.
   - Expose `/api/v1/analyze` (multipart image/PDF + language preference) and `/ws/v1/live-triage` (bidirectional audio/video stream) in `backend/app/main.py`.
3. **Build the Next.js Caregiver & Analytics Web Portal**
   - Implement a split-screen workspace with sample prescription/lab presets for instant single-click testing, real-time agent execution status badges, interactive generic savings and biomarker charts, Tamil/English audio playback, `.ics` export, and the 1-page printable doctor brief.
4. **Build the Flutter Mobile Patient Client**
   - Implement live camera preview + push-to-talk Tamil/English voice triage, one-tap prescription/receipt capture, local reminder notifications, and an offline-capable Emergency Medical QR screen.
5. **Configure Firebase Rules & Documentation**
   - Write restrictive `firebase/firestore.rules` scoping reads and writes to authenticated members of `family_vault_id`.
   - Author `README.md` with the project title **UNKOODA AI — "With You" in Every Dose**, full expansion subtitle, ASCII/Mermaid architecture diagram, setup instructions, and the 3 Google AI tool bullets required for Path 02.

## Constraints & Guardrails

- **Secrets Hygiene:** Never commit `.env`, service account JSON files, or API keys. Commit `.env.example` templates with placeholder variable names (`GOOGLE_API_KEY=`, `NEXT_PUBLIC_FIREBASE_API_KEY=`).
- **Clinical Safety Disclaimer:** Every patient-facing screen, voice response, and clinical brief must display a clear notice that UNKOODA AI provides informational decision support and does not replace licensed medical advice.
- **Google Stack Focus:** Keep all agent orchestration, grounding, code execution, and backend persistence anchored on Google AI and Google Cloud tools (`google-adk`, `google-genai`, Gemini API, Cloud Text-to-Speech, Firebase/Firestore).
- **Demo Readiness:** Include 2 realistic sample prescription and lab test fixtures in `web_nextjs/public/samples/` so the end-to-end flow runs deterministically during live review.

## Verification Checklist

- [ ] `backend`: `pytest` passes for structured extraction, parallel agent orchestration, and schema validation.
- [ ] `web_nextjs`: `npm run typecheck && npm run lint && npm run build` exits with status `0`.
- [ ] `mobile_flutter`: `flutter analyze && flutter test` exits with status `0`.
- [ ] Repository root contains `README.md`, `.env.example` files, runnable source code across all modules, and zero exposed secrets.