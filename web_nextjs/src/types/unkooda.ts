/**
 * Canonical TypeScript shared data contracts for UNKOODA AI.
 * Mirrors backend/app/schemas.py and mobile_flutter/lib/models/unkooda_models.dart.
 */

export const CLINICAL_SAFETY_DISCLAIMER =
  "UNKOODA AI provides informational decision support only and does not replace " +
  "diagnosis, dosage verification, or advice from a licensed physician or pharmacist.";

export type ScheduleSlot = "Morning" | "Afternoon" | "Night";
export type MealInstruction = "Before Food" | "After Food" | "With Food" | "Anytime";
export type AlertSeverity = "HIGH" | "MODERATE" | "INFO";
export type AlertCategory =
  | "DRUG_DRUG"
  | "ALLERGY"
  | "SOUTH_INDIAN_DIET"
  | "EXPIRY_RECALL";
export type RecallStatus = "CLEAR" | "RECALLED" | "ADVISORY" | "UNKNOWN";
export type BiomarkerStatus = "NORMAL" | "HIGH" | "LOW";
export type TrendDirection =
  | "IMPROVING"
  | "WORSENING"
  | "STABLE"
  | "INSUFFICIENT_DATA";
export type LanguageCode = "ta" | "en";
export type DocumentSourceType =
  | "PRESCRIPTION"
  | "PHARMACY_BILL"
  | "LAB_REPORT"
  | "BLISTER_PACK";
export type MessageDirection = "CLIENT_TO_SERVER" | "SERVER_TO_CLIENT";
export type LiveTriageMessageType =
  | "VIDEO_FRAME"
  | "AUDIO_CHUNK"
  | "TEXT_QUERY"
  | "TRIAGE_RESPONSE"
  | "SAFETY_ALERT"
  | "SESSION_STATUS"
  | "ERROR";

export interface MedicineItem {
  brand_name: string;
  generic_salt: string;
  dosage: string;
  schedule_code: string;
  slots: ScheduleSlot[];
  meal_instruction: MealInstruction;
  duration_days: number;
  tamil_instruction: string;
  english_instruction: string;
}

export interface SafetyAlert {
  severity: AlertSeverity;
  category: AlertCategory;
  title: string;
  explanation_en: string;
  explanation_ta: string;
  affected_medicines: string[];
}

export interface GenericComparison {
  brand_name: string;
  generic_name: string;
  branded_monthly_inr: number;
  jan_aushadhi_monthly_inr: number;
  monthly_savings_inr: number;
  savings_percent: number;
  source_citation?: string | null;
  cdsco_recall_status: RecallStatus;
}

export interface BiomarkerPoint {
  test_name: string;
  date: string;
  value: number;
  unit: string;
  reference_range: string;
  status: BiomarkerStatus;
}

export interface BiomarkerTrend {
  test_name: string;
  unit: string;
  reference_range: string;
  points: BiomarkerPoint[];
  latest_value: number;
  delta_value: number;
  trend_direction: TrendDirection;
  anomaly_flag: boolean;
  summary_en: string;
  summary_ta: string;
}

export interface CaregiverDigest {
  digest_id: string;
  vault_id: string;
  generated_at: string;
  patient_name: string;
  summary_en: string;
  summary_ta: string;
  morning_medicines: string[];
  afternoon_medicines: string[];
  night_medicines: string[];
  high_priority_alert_count: number;
  total_monthly_savings_inr: number;
  tamil_audio_url?: string | null;
  english_audio_url?: string | null;
  ics_calendar_content?: string | null;
}

export interface DoctorBrief {
  brief_id: string;
  vault_id: string;
  generated_at: string;
  period_days: number;
  patient_summary: string;
  active_medications: MedicineItem[];
  key_alerts: SafetyAlert[];
  biomarker_trends: BiomarkerTrend[];
  brief_markdown: string;
  questions_en: string[];
  questions_ta: string[];
  ics_content?: string | null;
  disclaimer: string;
}

export interface EmergencyProfile {
  vault_id: string;
  patient_name: string;
  age: number;
  blood_group: string;
  chronic_conditions: string[];
  severe_allergies: string[];
  active_medications: string[];
  emergency_contact_name: string;
  emergency_contact_phone: string;
  preferred_language: LanguageCode;
  public_token?: string | null;
  updated_at: string;
}

export interface PrescriptionAuditResult {
  audit_id: string;
  vault_id: string;
  created_at: string;
  source_type: DocumentSourceType;
  preferred_lang: LanguageCode;
  medicines: MedicineItem[];
  alerts: SafetyAlert[];
  generic_savings: GenericComparison[];
  total_monthly_savings_inr: number;
  biomarkers: BiomarkerPoint[];
  biomarker_trends: BiomarkerTrend[];
  caregiver_digest?: CaregiverDigest | null;
  tamil_audio_url?: string | null;
  english_audio_url?: string | null;
  doctor_brief_en: string;
  patient_questions_en: string[];
  patient_questions_ta: string[];
  duration_ms?: number;
  agent_timings?: Record<string, number>;
  disclaimer: string;
}

export interface LiveTriageMessage {
  message_id: string;
  vault_id: string;
  timestamp: string;
  direction: MessageDirection;
  message_type: LiveTriageMessageType;
  type?: string | null;
  state?: string | null;
  language: LanguageCode;
  text?: string | null;
  audio_base64?: string | null;
  image_base64?: string | null;
  mime_type?: string | null;
  detected_medicine?: string | null;
  expiry_date?: string | null;
  batch_number?: string | null;
  alerts: SafetyAlert[];
  is_final: boolean;
  disclaimer?: string | null;
}
