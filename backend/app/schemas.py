"""Canonical Pydantic v2 shared data contracts for UNKOODA AI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CLINICAL_SAFETY_DISCLAIMER = (
    "UNKOODA AI provides informational decision support only and does not replace "
    "diagnosis, dosage verification, or advice from a licensed physician or pharmacist."
)

ScheduleSlot = Literal["Morning", "Afternoon", "Night"]
MealInstruction = Literal["Before Food", "After Food", "With Food", "Anytime"]
AlertSeverity = Literal["HIGH", "MODERATE", "INFO"]
AlertCategory = Literal["DRUG_DRUG", "ALLERGY", "SOUTH_INDIAN_DIET", "EXPIRY_RECALL"]
RecallStatus = Literal["CLEAR", "RECALLED", "ADVISORY", "UNKNOWN"]
BiomarkerStatus = Literal["NORMAL", "HIGH", "LOW"]
TrendDirection = Literal["IMPROVING", "WORSENING", "STABLE", "INSUFFICIENT_DATA"]
LanguageCode = Literal["ta", "en"]
DocumentSourceType = Literal["PRESCRIPTION", "PHARMACY_BILL", "LAB_REPORT", "BLISTER_PACK"]
MessageDirection = Literal["CLIENT_TO_SERVER", "SERVER_TO_CLIENT"]
LiveTriageMessageType = Literal[
    "VIDEO_FRAME",
    "AUDIO_CHUNK",
    "TEXT_QUERY",
    "TRIAGE_RESPONSE",
    "SAFETY_ALERT",
    "SESSION_STATUS",
    "ERROR",
]


class UnkoodaBaseModel(BaseModel):
    """Shared base configuration for all UNKOODA AI data contracts."""

    model_config = ConfigDict(str_strip_whitespace=True)


class MedicineItem(UnkoodaBaseModel):
    """Structured medication dosage and bilingual schedule item."""

    brand_name: str
    generic_salt: str
    dosage: str
    schedule_code: str
    slots: list[ScheduleSlot] = Field(default_factory=list)
    meal_instruction: MealInstruction
    duration_days: int = Field(ge=0)
    tamil_instruction: str
    english_instruction: str


class SafetyAlert(UnkoodaBaseModel):
    """Clinical safety, interaction, recall, or South Indian dietary warning."""

    severity: AlertSeverity
    category: AlertCategory
    title: str
    explanation_en: str
    explanation_ta: str
    affected_medicines: list[str] = Field(default_factory=list)


class GenericComparison(UnkoodaBaseModel):
    """Jan Aushadhi generic pricing comparison and CDSCO recall check."""

    brand_name: str
    generic_name: str
    branded_monthly_inr: float = Field(ge=0.0)
    jan_aushadhi_monthly_inr: float = Field(ge=0.0)
    monthly_savings_inr: float
    savings_percent: float
    source_citation: str | None = None
    cdsco_recall_status: RecallStatus = "CLEAR"


class BiomarkerPoint(UnkoodaBaseModel):
    """Single laboratory biomarker measurement from a diagnostic report."""

    test_name: str
    date: str
    value: float
    unit: str
    reference_range: str
    status: BiomarkerStatus


class BiomarkerTrend(UnkoodaBaseModel):
    """Multi-visit longitudinal trajectory and anomaly assessment for a biomarker."""

    test_name: str
    unit: str
    reference_range: str
    points: list[BiomarkerPoint] = Field(default_factory=list)
    latest_value: float
    delta_value: float
    trend_direction: TrendDirection
    anomaly_flag: bool = False
    summary_en: str
    summary_ta: str


class CaregiverDigest(UnkoodaBaseModel):
    """Bilingual daily pill schedule digest and audio/calendar export summary."""

    digest_id: str
    vault_id: str
    generated_at: str
    patient_name: str
    summary_en: str
    summary_ta: str
    morning_medicines: list[str] = Field(default_factory=list)
    afternoon_medicines: list[str] = Field(default_factory=list)
    night_medicines: list[str] = Field(default_factory=list)
    high_priority_alert_count: int = Field(default=0, ge=0)
    total_monthly_savings_inr: float = Field(default=0.0, ge=0.0)
    tamil_audio_url: str | None = None
    english_audio_url: str | None = None
    ics_calendar_content: str | None = None


class DoctorBrief(UnkoodaBaseModel):
    """One-page clinical brief and bilingual visit questions for physicians."""

    brief_id: str
    vault_id: str
    generated_at: str
    period_days: int = Field(default=90, ge=1)
    patient_summary: str
    active_medications: list[MedicineItem] = Field(default_factory=list)
    key_alerts: list[SafetyAlert] = Field(default_factory=list)
    biomarker_trends: list[BiomarkerTrend] = Field(default_factory=list)
    brief_markdown: str
    questions_en: list[str] = Field(default_factory=list)
    questions_ta: list[str] = Field(default_factory=list)
    ics_content: str | None = None
    disclaimer: str = CLINICAL_SAFETY_DISCLAIMER


class EmergencyProfile(UnkoodaBaseModel):
    """Offline-cacheable emergency medical ID card and QR payload."""

    vault_id: str
    patient_name: str
    age: int = Field(ge=0)
    blood_group: str
    chronic_conditions: list[str] = Field(default_factory=list)
    severe_allergies: list[str] = Field(default_factory=list)
    active_medications: list[str] = Field(default_factory=list)
    emergency_contact_name: str
    emergency_contact_phone: str
    preferred_language: LanguageCode = "ta"
    public_token: str | None = None
    updated_at: str


class PrescriptionAuditResult(UnkoodaBaseModel):
    """Unified output of the parallel multi-agent verification pipeline."""

    audit_id: str
    vault_id: str
    created_at: str
    source_type: DocumentSourceType = "PRESCRIPTION"
    preferred_lang: LanguageCode = "ta"
    medicines: list[MedicineItem] = Field(default_factory=list)
    alerts: list[SafetyAlert] = Field(default_factory=list)
    generic_savings: list[GenericComparison] = Field(default_factory=list)
    total_monthly_savings_inr: float = Field(default=0.0, ge=0.0)
    biomarkers: list[BiomarkerPoint] = Field(default_factory=list)
    biomarker_trends: list[BiomarkerTrend] = Field(default_factory=list)
    caregiver_digest: CaregiverDigest | None = None
    tamil_audio_url: str | None = None
    english_audio_url: str | None = None
    doctor_brief_en: str
    patient_questions_en: list[str] = Field(default_factory=list)
    patient_questions_ta: list[str] = Field(default_factory=list)
    duration_ms: int = Field(default=0, ge=0)
    agent_timings: dict[str, int] = Field(default_factory=dict)
    disclaimer: str = CLINICAL_SAFETY_DISCLAIMER


class LiveTriageMessage(UnkoodaBaseModel):
    """Bidirectional WebSocket envelope for Gemini Live optical & voice triage."""

    message_id: str
    vault_id: str
    timestamp: str
    direction: MessageDirection
    message_type: LiveTriageMessageType
    type: str | None = None
    state: str | None = None
    language: LanguageCode = "ta"
    text: str | None = None
    audio_base64: str | None = None
    image_base64: str | None = None
    mime_type: str | None = None
    detected_medicine: str | None = None
    expiry_date: str | None = None
    batch_number: str | None = None
    alerts: list[SafetyAlert] = Field(default_factory=list)
    is_final: bool = False
    disclaimer: str | None = None
