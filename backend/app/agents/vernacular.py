"""Vernacular Caregiver, Cloud TTS, .ics Calendar & Doctor Brief Agent."""

from __future__ import annotations

import base64
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from google.adk.agents import LlmAgent
from google.genai import types
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.schemas import (
    CLINICAL_SAFETY_DISCLAIMER,
    BiomarkerTrend,
    CaregiverDigest,
    DoctorBrief,
    LanguageCode,
    MedicineItem,
    SafetyAlert,
)

logger = logging.getLogger(__name__)


class VernacularOutput(BaseModel):
    """Structured bilingual caregiver summary, voice scripts, and doctor brief."""

    summary_en: str = ""
    summary_ta: str = ""
    voice_script_en: str = ""
    voice_script_ta: str = ""
    doctor_brief_en: str = ""
    patient_questions_en: list[str] = Field(default_factory=list)
    patient_questions_ta: list[str] = Field(default_factory=list)


_VERNACULAR_INSTRUCTION = """
You are the UNKOODA AI Vernacular Caregiver & Clinical Communication Agent.
Create clear, warm, jargon-free caregiver summaries and physician briefs from the
medical document ({doc_type?}) for patient {patient_name?}.

Patient Context:
- Preferred Language: {preferred_lang?}
- Active Medications: {active_medications_context?}
- Allergies: {allergies_context?}

Output Requirements (JSON matching VernacularOutput):
1. `summary_en`: Concise daily schedule and key safety summary in plain English for family caregivers.
2. `summary_ta`: Natural, respectful Tamil (தமிழ்) explanation of Morning/Afternoon/Night doses and food timing.
3. `voice_script_en`: Spoken-style English audio script (~20-30 seconds) starting with a gentle greeting
   and ending with an informational safety reminder.
4. `voice_script_ta`: Spoken-style Tamil audio script (~20-30 seconds) using everyday Tamil words
   (காலை, மதியம், இரவு, சாப்பாட்டுக்கு முன்/பின்) suitable for elderly patients.
5. `doctor_brief_en`: A structured 1-page Markdown clinical summary for the physician covering active meds,
   interaction alerts, and lab values.
6. `patient_questions_en`: Exactly 3 practical questions in English for the patient's next doctor visit.
7. `patient_questions_ta`: Exact Tamil translations of those 3 questions.
"""


def create_vernacular_agent(settings: Settings | None = None) -> LlmAgent:
    """Create a fresh ADK LlmAgent for Tamil/English schedules and clinical briefs."""
    cfg = settings or get_settings()
    return LlmAgent(
        name="vernacular_agent",
        model=cfg.gemini_text_model,
        description=(
            "Generates Morning/Afternoon/Night pill guidance in Tamil and English, "
            "voice-ready audio scripts, and a 1-page physician clinical brief."
        ),
        instruction=_VERNACULAR_INSTRUCTION,
        output_schema=VernacularOutput,
        output_key="vernacular_output",
        generate_content_config=types.GenerateContentConfig(temperature=0.2),
    )


def build_slot_buckets(
    medicines: list[MedicineItem],
) -> tuple[list[str], list[str], list[str]]:
    """Group medicines into Morning, Afternoon, and Night caregiver reminder buckets."""
    morning: list[str] = []
    afternoon: list[str] = []
    night: list[str] = []

    for med in medicines:
        entry = f"{med.brand_name} {med.dosage} ({med.meal_instruction})".strip()
        if "Morning" in med.slots:
            morning.append(entry)
        if "Afternoon" in med.slots:
            afternoon.append(entry)
        if "Night" in med.slots:
            night.append(entry)

    return morning, afternoon, night


def synthesize_speech_data_url(
    text: str,
    language: LanguageCode,
    settings: Settings | None = None,
    tts_client: Any | None = None,
) -> tuple[str | None, dict[str, Any]]:
    """Synthesize Tamil or Indian English MP3 data URL via Google Cloud TTS.

    Gracefully returns `(None, fallback_metadata)` when Cloud TTS is disabled or
    ADC/service-account credentials are unavailable locally, enabling browser Web Speech
    or Flutter TTS playback without breaking the pipeline.
    """
    cfg = settings or get_settings()
    bcp47 = "ta-IN" if language == "ta" else "en-IN"
    clean_text = text.strip()
    if not clean_text:
        return None, {"mode": "web_speech_fallback", "lang": bcp47, "text": ""}

    if not cfg.cloud_tts_enabled:
        return None, {
            "mode": "web_speech_fallback",
            "lang": bcp47,
            "text": clean_text,
            "reason": "cloud_tts_disabled",
        }

    try:
        from google.cloud import texttospeech

        client = tts_client or texttospeech.TextToSpeechClient()
        voice_name = "ta-IN-Standard-A" if language == "ta" else "en-IN-Standard-A"
        synthesis_input = texttospeech.SynthesisInput(text=clean_text)
        voice = texttospeech.VoiceSelectionParams(
            language_code=bcp47,
            name=voice_name,
        )
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.MP3,
            speaking_rate=0.95,
        )
        response = client.synthesize_speech(
            input=synthesis_input,
            voice=voice,
            audio_config=audio_config,
        )
        encoded = base64.b64encode(response.audio_content).decode("ascii")
        return f"data:audio/mp3;base64,{encoded}", {
            "mode": "google_cloud_tts",
            "lang": bcp47,
            "voice": voice_name,
        }
    except Exception as exc:
        logger.info("Cloud TTS unavailable (%s); using Web Speech fallback metadata.", exc)
        return None, {
            "mode": "web_speech_fallback",
            "lang": bcp47,
            "text": clean_text,
            "reason": type(exc).__name__,
        }


def build_ics_calendar(
    medicines: list[MedicineItem],
    patient_name: str,
    vault_id: str,
    start_date: datetime | None = None,
) -> str:
    """Build an RFC 5545 `.ics` calendar reminder bundle for Morning/Afternoon/Night doses."""
    base_dt = (start_date or datetime.now(timezone.utc)).astimezone(timezone.utc)
    slot_hours = {"Morning": 8, "Afternoon": 13, "Night": 20}
    slot_buckets: dict[str, list[MedicineItem]] = {
        "Morning": [],
        "Afternoon": [],
        "Night": [],
    }

    for med in medicines:
        for slot in med.slots:
            if slot in slot_buckets:
                slot_buckets[slot].append(med)

    dtstamp = base_dt.strftime("%Y%m%dT%H%M%SZ")
    next_day = (base_dt + timedelta(days=1)).date()

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//UNKOODA AI//Medication Reminder Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]

    for slot, meds in slot_buckets.items():
        if not meds:
            continue
        hour = slot_hours[slot]
        dtstart = datetime(
            next_day.year,
            next_day.month,
            next_day.day,
            hour,
            0,
            0,
            tzinfo=timezone.utc,
        )
        dtend = dtstart + timedelta(minutes=15)
        max_days = max((max(1, m.duration_days) for m in meds), default=30)
        med_lines = [
            f"- {m.brand_name} ({m.generic_salt}) {m.dosage} [{m.meal_instruction}]"
            for m in meds
        ]
        description = (
            f"Patient: {patient_name} | Vault: {vault_id}\\n"
            + "\\n".join(med_lines)
            + f"\\n\\nNote: {CLINICAL_SAFETY_DISCLAIMER}"
        )
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:unkooda-{vault_id}-{slot.lower()}-{dtstamp}@unkooda.ai",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART:{dtstart.strftime('%Y%m%dT%H%M%SZ')}",
                f"DTEND:{dtend.strftime('%Y%m%dT%H%M%SZ')}",
                f"RRULE:FREQ=DAILY;COUNT={max_days}",
                f"SUMMARY:UNKOODA AI {slot} Medicines - {patient_name}",
                f"DESCRIPTION:{description}",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def parse_vernacular_output(raw: Any, *, strict: bool = False) -> VernacularOutput:
    """Validate ADK vernacular output into a VernacularOutput model."""
    if isinstance(raw, VernacularOutput):
        return raw
    if isinstance(raw, dict):
        return VernacularOutput.model_validate(raw)
    if isinstance(raw, str) and raw.strip():
        stripped = raw.strip()
        fence = re.search(r"```(?:json)?\s*(.*?)```", stripped, re.S)
        candidate = fence.group(1).strip() if fence else stripped
        if not candidate.startswith("{"):
            brace = re.search(r"(\{.*\})", candidate, re.S)
            candidate = brace.group(1) if brace else "{}"
        try:
            return VernacularOutput.model_validate_json(candidate)
        except Exception as exc:
            if strict:
                raise ValueError(f"vernacular_agent returned invalid JSON output: {exc}") from exc
            return VernacularOutput(summary_en=stripped, doctor_brief_en=stripped)
    if strict:
        raise ValueError("vernacular_agent produced no structured output.")
    return VernacularOutput()


def synthesize_caregiver_and_brief(
    *,
    vault_id: str,
    patient_name: str,
    medicines: list[MedicineItem],
    alerts: list[SafetyAlert],
    biomarker_trends: list[BiomarkerTrend],
    total_monthly_savings_inr: float,
    vernacular: VernacularOutput | None = None,
    settings: Settings | None = None,
    tts_client: Any | None = None,
) -> tuple[CaregiverDigest, str, list[str], list[str]]:
    """Build deterministic fallback-safe CaregiverDigest, audio URLs, and doctor brief text."""
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    morning, afternoon, night = build_slot_buckets(medicines)
    v = vernacular or VernacularOutput()

    summary_en = v.summary_en.strip() or (
        f"Daily schedule for {patient_name}: {len(morning)} morning, {len(afternoon)} afternoon, "
        f"and {len(night)} night dose(s). Potential Jan Aushadhi monthly savings: "
        f"INR {total_monthly_savings_inr:.0f}."
    )
    summary_ta = v.summary_ta.strip() or (
        f"{patient_name} அவர்களுக்கான தினசரி மருந்து அட்டவணை: காலை {len(morning)}, "
        f"மதியம் {len(afternoon)}, இரவு {len(night)} வேளை மருந்துகள். "
        f"மாதாந்திர Jan Aushadhi சேமிப்பு: ரூ.{total_monthly_savings_inr:.0f}."
    )

    voice_ta = v.voice_script_ta.strip() or summary_ta
    voice_en = v.voice_script_en.strip() or summary_en

    ta_audio_url, _ = synthesize_speech_data_url(
        f"{voice_ta} {CLINICAL_SAFETY_DISCLAIMER}",
        language="ta",
        settings=settings,
        tts_client=tts_client,
    )
    en_audio_url, _ = synthesize_speech_data_url(
        f"{voice_en} {CLINICAL_SAFETY_DISCLAIMER}",
        language="en",
        settings=settings,
        tts_client=tts_client,
    )
    ics_content = build_ics_calendar(medicines, patient_name=patient_name, vault_id=vault_id)

    high_alerts = sum(1 for a in alerts if a.severity == "HIGH")
    digest = CaregiverDigest(
        digest_id=f"dig-{uuid4().hex[:10]}",
        vault_id=vault_id,
        generated_at=now_iso,
        patient_name=patient_name,
        summary_en=summary_en,
        summary_ta=summary_ta,
        morning_medicines=morning,
        afternoon_medicines=afternoon,
        night_medicines=night,
        high_priority_alert_count=high_alerts,
        total_monthly_savings_inr=round(total_monthly_savings_inr, 2),
        tamil_audio_url=ta_audio_url,
        english_audio_url=en_audio_url,
        ics_calendar_content=ics_content,
    )

    questions_en = [q.strip() for q in v.patient_questions_en if q.strip()][:3]
    questions_ta = [q.strip() for q in v.patient_questions_ta if q.strip()][:3]
    if len(questions_en) < 3:
        questions_en = _default_questions_en(medicines, alerts, biomarker_trends)
    if len(questions_ta) < 3:
        questions_ta = _default_questions_ta(medicines, alerts, biomarker_trends)

    doctor_brief_en = v.doctor_brief_en.strip() or _format_doctor_brief_markdown(
        patient_name=patient_name,
        vault_id=vault_id,
        medicines=medicines,
        alerts=alerts,
        trends=biomarker_trends,
        total_monthly_savings_inr=total_monthly_savings_inr,
        questions_en=questions_en,
    )

    return digest, doctor_brief_en, questions_en, questions_ta


def build_doctor_brief_document(
    *,
    vault_id: str,
    patient_name: str,
    period_days: int,
    active_medications: list[MedicineItem],
    key_alerts: list[SafetyAlert],
    biomarker_trends: list[BiomarkerTrend],
    total_monthly_savings_inr: float = 0.0,
    questions_en: list[str] | None = None,
    questions_ta: list[str] | None = None,
) -> DoctorBrief:
    """Synthesize a standalone 1-page DoctorBrief model for `/api/v1/doctor-brief`."""
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    q_en = questions_en or _default_questions_en(active_medications, key_alerts, biomarker_trends)
    q_ta = questions_ta or _default_questions_ta(active_medications, key_alerts, biomarker_trends)
    brief_md = _format_doctor_brief_markdown(
        patient_name=patient_name,
        vault_id=vault_id,
        medicines=active_medications,
        alerts=key_alerts,
        trends=biomarker_trends,
        total_monthly_savings_inr=total_monthly_savings_inr,
        questions_en=q_en,
    )
    ics = build_ics_calendar(active_medications, patient_name=patient_name, vault_id=vault_id)
    patient_summary = (
        f"{patient_name} (Vault: {vault_id}) — {len(active_medications)} active medication(s), "
        f"{len(key_alerts)} flagged clinical/dietary alert(s), {len(biomarker_trends)} tracked biomarker(s) "
        f"over the past {period_days} days."
    )
    return DoctorBrief(
        brief_id=f"brief-{uuid4().hex[:10]}",
        vault_id=vault_id,
        generated_at=now_iso,
        period_days=period_days,
        patient_summary=patient_summary,
        active_medications=active_medications,
        key_alerts=key_alerts,
        biomarker_trends=biomarker_trends,
        brief_markdown=brief_md,
        questions_en=q_en,
        questions_ta=q_ta,
        ics_content=ics,
        disclaimer=CLINICAL_SAFETY_DISCLAIMER,
    )


def _default_questions_en(
    medicines: list[MedicineItem],
    alerts: list[SafetyAlert],
    trends: list[BiomarkerTrend],
) -> list[str]:
    med_label = medicines[0].brand_name if medicines else "current medications"
    q1 = f"Can we continue {med_label} at the current dose, or switch to a Jan Aushadhi generic equivalent?"
    if alerts:
        q2 = f"Regarding '{alerts[0].title}', what spacing or meal adjustments do you recommend?"
    else:
        q2 = "Are there any South Indian dietary items (filter coffee, coconut water, dairy) we should space from these doses?"
    if trends:
        q3 = f"Given the latest {trends[0].test_name} value ({trends[0].latest_value} {trends[0].unit}), when should we repeat blood tests?"
    else:
        q3 = "When should we schedule the next follow-up visit and diagnostic blood panel?"
    return [q1, q2, q3]


def _default_questions_ta(
    medicines: list[MedicineItem],
    alerts: list[SafetyAlert],
    trends: list[BiomarkerTrend],
) -> list[str]:
    med_label = medicines[0].brand_name if medicines else "தற்போதைய மருந்துகள்"
    q1 = f"{med_label} மருந்தை இதே அளவில் தொடரலாமா அல்லது Jan Aushadhi ஜெனரிக் மருந்திற்கு மாற்றலாமா?"
    if alerts:
        q2 = f"'{alerts[0].title}' எச்சரிக்கை குறித்து உணவு மற்றும் மருந்து நேர இடைவெளியை எவ்வாறு பின்பற்ற வேண்டும்?"
    else:
        q2 = "காலை காபி, பால் அல்லது இளநீர் போன்ற உணவுகளுடன் மருந்துகளுக்கு இடைவெளி தேவையா?"
    if trends:
        q3 = f"சமீபத்திய {trends[0].test_name} ({trends[0].latest_value} {trends[0].unit}) அளவைப் பார்க்கும்போது அடுத்த ரத்தப் பரிசோதனை எப்போது செய்ய வேண்டும்?"
    else:
        q3 = "அடுத்த மருத்துவ ஆலோசனை மற்றும் ரத்தப் பரிசோதனை எப்போது செய்ய வேண்டும்?"
    return [q1, q2, q3]


def _format_doctor_brief_markdown(
    *,
    patient_name: str,
    vault_id: str,
    medicines: list[MedicineItem],
    alerts: list[SafetyAlert],
    trends: list[BiomarkerTrend],
    total_monthly_savings_inr: float,
    questions_en: list[str],
) -> str:
    med_rows = (
        "\n".join(
            f"- **{m.brand_name}** ({m.generic_salt}) — {m.dosage} | `{m.schedule_code}` | {m.meal_instruction} ({m.duration_days}d)"
            for m in medicines
        )
        or "- No medications parsed."
    )
    alert_rows = (
        "\n".join(f"- **[{a.severity}] {a.title}**: {a.explanation_en}" for a in alerts)
        or "- No high-risk drug or dietary conflicts detected."
    )
    trend_rows = (
        "\n".join(f"- **{t.test_name}**: {t.summary_en}" for t in trends)
        or "- No multi-visit laboratory biomarker records uploaded yet."
    )
    q_rows = "\n".join(f"{idx}. {q}" for idx, q in enumerate(questions_en, start=1))

    return (
        f"# UNKOODA AI — Clinical Consultation Brief\n"
        f"**Patient:** {patient_name} | **Family Vault:** `{vault_id}`\n\n"
        f"## Active & Scanned Medications\n{med_rows}\n\n"
        f"## Clinical, Allergy & South Indian Diet Alerts\n{alert_rows}\n\n"
        f"## Biomarker Trajectories\n{trend_rows}\n\n"
        f"## Generic Cost Optimization\n"
        f"- Estimated monthly Jan Aushadhi savings: **INR {total_monthly_savings_inr:.2f}**\n\n"
        f"## Patient Questions for Physician\n{q_rows}\n\n"
        f"---\n*{CLINICAL_SAFETY_DISCLAIMER}*\n"
    )
