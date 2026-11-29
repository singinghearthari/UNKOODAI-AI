import {
  CLINICAL_SAFETY_DISCLAIMER,
  type DoctorBrief,
  type DocumentSourceType,
  type EmergencyProfile,
  type LanguageCode,
  type PrescriptionAuditResult,
} from "@/types/unkooda";
import { generateMedicationIcs } from "@/lib/ics";

export interface SamplePreset {
  id: "rx_sample_1" | "lab_sample_2";
  label: string;
  tamilLabel: string;
  description: string;
  imageUrl: string;
  docType: DocumentSourceType;
  fallbackResult: PrescriptionAuditResult;
}

export const DEFAULT_DEMO_EMERGENCY_PROFILE: EmergencyProfile = {
  vault_id: "demo-family-vault",
  patient_name: "Meenakshi Sundaram",
  age: 68,
  blood_group: "O+",
  chronic_conditions: [
    "Type 2 Diabetes Mellitus",
    "Hypertension",
    "Mild Iron-Deficiency Anemia",
  ],
  severe_allergies: ["Penicillin", "Sulfa Drugs"],
  active_medications: [
    "Glycomet-GP 1 (Glimepiride 1mg + Metformin 500mg) · 1-0-1 Before Food",
    "Telma 40 (Telmisartan 40mg) · 1-0-0 After Breakfast",
    "Orofer-XT (Ferrous Ascorbate 100mg + Folic Acid) · 0-1-0 After Lunch",
    "Atorva 10 (Atorvastatin 10mg) · 0-0-1 Bedtime",
  ],
  emergency_contact_name: "Karthik Sundaram (Son — Bengaluru)",
  emergency_contact_phone: "+91-98420-12345",
  preferred_language: "ta",
  public_token: "unkooda-demo-emergency-token",
  updated_at: "2026-11-27T09:30:00Z",
};

const RX_MEDS = [
  {
    brand_name: "Glycomet-GP 1",
    generic_salt: "Glimepiride 1mg + Metformin 500mg SR",
    dosage: "1 tablet",
    schedule_code: "1-0-1",
    slots: ["Morning", "Night"] as ("Morning" | "Afternoon" | "Night")[],
    meal_instruction: "Before Food" as const,
    duration_days: 30,
    tamil_instruction:
      "காலை மற்றும் இரவு உணவுக்கு 15 நிமிடங்களுக்கு முன் 1 மாத்திரை எடுக்கவும்.",
    english_instruction:
      "Take 1 tablet 15 minutes before breakfast and dinner.",
  },
  {
    brand_name: "Telma 40",
    generic_salt: "Telmisartan 40mg",
    dosage: "1 tablet",
    schedule_code: "1-0-0",
    slots: ["Morning"] as ("Morning" | "Afternoon" | "Night")[],
    meal_instruction: "After Food" as const,
    duration_days: 30,
    tamil_instruction: "காலை சிற்றுண்டிக்குப் பிறகு 1 மாத்திரை எடுக்கவும்.",
    english_instruction: "Take 1 tablet after breakfast for blood pressure.",
  },
  {
    brand_name: "Orofer-XT",
    generic_salt: "Ferrous Ascorbate 100mg + Folic Acid",
    dosage: "1 tablet",
    schedule_code: "0-1-0",
    slots: ["Afternoon"] as ("Morning" | "Afternoon" | "Night")[],
    meal_instruction: "After Food" as const,
    duration_days: 30,
    tamil_instruction:
      "மதிய உணவுக்குப் பிறகு 1 மாத்திரை. காபி, டீ, பாலுடன் சேர்க்க வேண்டாம்.",
    english_instruction:
      "Take 1 tablet after lunch; keep 2 hours apart from filter coffee or milk.",
  },
  {
    brand_name: "Atorva 10",
    generic_salt: "Atorvastatin 10mg",
    dosage: "1 tablet",
    schedule_code: "0-0-1",
    slots: ["Night"] as ("Morning" | "Afternoon" | "Night")[],
    meal_instruction: "After Food" as const,
    duration_days: 30,
    tamil_instruction: "இரவு தூங்குவதற்கு முன் 1 மாத்திரை எடுக்கவும்.",
    english_instruction: "Take 1 tablet at bedtime for cholesterol control.",
  },
];

export const DEMO_RX_RESULT: PrescriptionAuditResult = {
  audit_id: "audit-sample-rx-01",
  vault_id: "demo-family-vault",
  created_at: "2026-11-27T09:15:00Z",
  source_type: "PRESCRIPTION",
  preferred_lang: "ta",
  medicines: RX_MEDS,
  alerts: [
    {
      severity: "MODERATE",
      category: "SOUTH_INDIAN_DIET",
      title: "Filter Coffee / Milk Blocks Iron Absorption",
      explanation_en:
        "Avoid taking Orofer-XT with South Indian filter coffee, tea, milk, or curd. Tannins and calcium reduce iron absorption; maintain a 2-hour gap.",
      explanation_ta:
        "Orofer-XT இரும்புச்சத்து மாத்திரையை ஃபில்டர் காபி, டீ, பால் அல்லது தயிருடன் எடுக்க வேண்டாம். குறைந்தது 2 மணி நேர இடைவெளி விடவும்.",
      affected_medicines: ["Orofer-XT"],
    },
    {
      severity: "MODERATE",
      category: "SOUTH_INDIAN_DIET",
      title: "High-Potassium Foods Caution (Tender Coconut Water & Banana)",
      explanation_en:
        "Telma 40 (Telmisartan) can raise blood potassium. Moderate daily tender coconut water (elaneer) and multiple bananas unless cleared by your doctor.",
      explanation_ta:
        "Telma 40 மாத்திரை பொட்டாசியம் அளவை உயர்த்தக்கூடும். தினசரி அதிக இளநீர் மற்றும் வாழைப்பழம் உட்கொள்வதை மருத்துவரிடம் ஆலோசிக்கவும்.",
      affected_medicines: ["Telma 40"],
    },
    {
      severity: "INFO",
      category: "DRUG_DRUG",
      title: "Sulfonylurea Meal Spacing Reminder",
      explanation_en:
        "Glycomet-GP 1 contains Glimepiride. Do not skip breakfast or dinner after taking this dose to avoid low blood sugar.",
      explanation_ta:
        "Glycomet-GP 1 மாத்திரை எடுத்துக்கொண்ட பின் காலை அல்லது இரவு உணவைத் தவிர்க்க வேண்டாம்; சர்க்கரை அளவு குறையாமல் கவனிக்கவும்.",
      affected_medicines: ["Glycomet-GP 1"],
    },
  ],
  generic_savings: [
    {
      brand_name: "Glycomet-GP 1",
      generic_name: "Glimepiride 1mg + Metformin 500mg (Jan Aushadhi)",
      branded_monthly_inr: 420,
      jan_aushadhi_monthly_inr: 68,
      monthly_savings_inr: 352,
      savings_percent: 83.8,
      source_citation: "PMBJP Jan Aushadhi Kendra Rate",
      cdsco_recall_status: "CLEAR",
    },
    {
      brand_name: "Telma 40",
      generic_name: "Telmisartan 40mg Tablets IP (Jan Aushadhi)",
      branded_monthly_inr: 360,
      jan_aushadhi_monthly_inr: 45,
      monthly_savings_inr: 315,
      savings_percent: 87.5,
      source_citation: "PMBJP Jan Aushadhi Kendra Rate",
      cdsco_recall_status: "CLEAR",
    },
    {
      brand_name: "Orofer-XT",
      generic_name: "Ferrous Ascorbate + Folic Acid (Jan Aushadhi)",
      branded_monthly_inr: 310,
      jan_aushadhi_monthly_inr: 54,
      monthly_savings_inr: 256,
      savings_percent: 82.6,
      source_citation: "PMBJP Jan Aushadhi Kendra Rate",
      cdsco_recall_status: "CLEAR",
    },
    {
      brand_name: "Atorva 10",
      generic_name: "Atorvastatin 10mg Tablets IP (Jan Aushadhi)",
      branded_monthly_inr: 285,
      jan_aushadhi_monthly_inr: 28,
      monthly_savings_inr: 257,
      savings_percent: 90.2,
      source_citation: "PMBJP Jan Aushadhi Kendra Rate",
      cdsco_recall_status: "CLEAR",
    },
  ],
  total_monthly_savings_inr: 1180,
  biomarkers: [],
  biomarker_trends: [],
  caregiver_digest: {
    digest_id: "dig-sample-rx-01",
    vault_id: "demo-family-vault",
    generated_at: "2026-11-27T09:15:00Z",
    patient_name: "Meenakshi Sundaram",
    summary_en:
      "2 morning doses (Glycomet-GP 1 before breakfast, Telma 40 after breakfast), 1 afternoon dose (Orofer-XT after lunch, 2h away from coffee/milk), and 2 night doses (Glycomet-GP 1 before dinner, Atorva 10 at bedtime). Monthly Jan Aushadhi savings: INR 1,180 (85.8%).",
    summary_ta:
      "காலை 2 மாத்திரைகள் (சாப்பாட்டுக்கு முன் Glycomet-GP 1, சாப்பாட்டுக்கு பின் Telma 40), மதியம் 1 மாத்திரை (Orofer-XT — காபி/பால் 2 மணி நேர இடைவெளி), இரவு 2 மாத்திரைகள். மாத Jan Aushadhi சேமிப்பு: ரூ.1,180 (85.8%).",
    morning_medicines: [
      "Glycomet-GP 1 1 tablet (Before Food)",
      "Telma 40 1 tablet (After Food)",
    ],
    afternoon_medicines: ["Orofer-XT 1 tablet (After Food)"],
    night_medicines: [
      "Glycomet-GP 1 1 tablet (Before Food)",
      "Atorva 10 1 tablet (After Food)",
    ],
    high_priority_alert_count: 0,
    total_monthly_savings_inr: 1180,
    tamil_audio_url: null,
    english_audio_url: null,
    ics_calendar_content: generateMedicationIcs(
      RX_MEDS,
      "Meenakshi Sundaram",
      "demo-family-vault"
    ),
  },
  tamil_audio_url: null,
  english_audio_url: null,
  doctor_brief_en:
    "# UNKOODA AI — Clinical Consultation Brief\n" +
    "**Patient:** Meenakshi Sundaram (68Y/F) | **Allergy:** Penicillin\n\n" +
    "## Scanned Regimen\n" +
    "- Glycomet-GP 1 (1-0-1 Before Food)\n" +
    "- Telma 40 (1-0-0 After Breakfast)\n" +
    "- Orofer-XT (0-1-0 After Lunch, spaced 2h from filter coffee/milk)\n" +
    "- Atorva 10 (0-0-1 Bedtime)\n\n" +
    "## Generic Optimization\n" +
    "- Estimated monthly Jan Aushadhi savings: **INR 1,180.00 (85.8% reduction)**",
  patient_questions_en: [
    "Can we switch Glycomet-GP 1, Telma 40, and Atorva 10 to PMBJP Jan Aushadhi generic equivalents?",
    "Is 2-hour spacing between afternoon Orofer-XT and evening filter coffee sufficient for iron absorption?",
    "Given Telma 40 therapy, how much tender coconut water or banana is safe weekly?",
  ],
  patient_questions_ta: [
    "Glycomet-GP 1, Telma 40 மற்றும் Atorva 10 ஆகியவற்றை Jan Aushadhi ஜெனரிக் மருந்துகளாக மாற்றலாமா?",
    "மதியம் Orofer-XT எடுத்த பிறகு மாலை ஃபில்டர் காபி குடிக்க 2 மணி நேர இடைவெளி போதுமானதா?",
    "Telma 40 மாத்திரை எடுக்கும் போது வாரத்திற்கு எவ்வளவு இளநீர் மற்றும் வாழைப்பழம் பாதுகாப்பானது?",
  ],
  disclaimer: CLINICAL_SAFETY_DISCLAIMER,
};

const LAB_POINTS = [
  {
    test_name: "HbA1c",
    date: "2026-05-15",
    value: 8.4,
    unit: "%",
    reference_range: "4.0 - 5.6 %",
    status: "HIGH" as const,
  },
  {
    test_name: "HbA1c",
    date: "2026-08-18",
    value: 7.9,
    unit: "%",
    reference_range: "4.0 - 5.6 %",
    status: "HIGH" as const,
  },
  {
    test_name: "HbA1c",
    date: "2026-11-20",
    value: 7.4,
    unit: "%",
    reference_range: "4.0 - 5.6 %",
    status: "HIGH" as const,
  },
  {
    test_name: "LDL Cholesterol",
    date: "2026-05-15",
    value: 118,
    unit: "mg/dL",
    reference_range: "< 100 mg/dL",
    status: "HIGH" as const,
  },
  {
    test_name: "LDL Cholesterol",
    date: "2026-08-18",
    value: 129,
    unit: "mg/dL",
    reference_range: "< 100 mg/dL",
    status: "HIGH" as const,
  },
  {
    test_name: "LDL Cholesterol",
    date: "2026-11-20",
    value: 142,
    unit: "mg/dL",
    reference_range: "< 100 mg/dL",
    status: "HIGH" as const,
  },
  {
    test_name: "TSH",
    date: "2026-05-15",
    value: 5.9,
    unit: "mIU/L",
    reference_range: "0.4 - 4.2 mIU/L",
    status: "HIGH" as const,
  },
  {
    test_name: "TSH",
    date: "2026-08-18",
    value: 4.8,
    unit: "mIU/L",
    reference_range: "0.4 - 4.2 mIU/L",
    status: "HIGH" as const,
  },
  {
    test_name: "TSH",
    date: "2026-11-20",
    value: 3.4,
    unit: "mIU/L",
    reference_range: "0.4 - 4.2 mIU/L",
    status: "NORMAL" as const,
  },
  {
    test_name: "Hemoglobin",
    date: "2026-05-15",
    value: 10.4,
    unit: "g/dL",
    reference_range: "12.0 - 15.5 g/dL",
    status: "LOW" as const,
  },
  {
    test_name: "Hemoglobin",
    date: "2026-08-18",
    value: 11.1,
    unit: "g/dL",
    reference_range: "12.0 - 15.5 g/dL",
    status: "LOW" as const,
  },
  {
    test_name: "Hemoglobin",
    date: "2026-11-20",
    value: 11.6,
    unit: "g/dL",
    reference_range: "12.0 - 15.5 g/dL",
    status: "LOW" as const,
  },
];

export const DEMO_LAB_RESULT: PrescriptionAuditResult = {
  audit_id: "audit-sample-lab-02",
  vault_id: "demo-family-vault",
  created_at: "2026-11-27T09:20:00Z",
  source_type: "LAB_REPORT",
  preferred_lang: "ta",
  medicines: [],
  alerts: [
    {
      severity: "HIGH",
      category: "DRUG_DRUG",
      title: "LDL Cholesterol Rising Despite Statin Therapy (+24 mg/dL over 6 months)",
      explanation_en:
        "LDL climbed steadily from 118 to 142 mg/dL across May–Nov 2026. Discuss bedtime Atorva 10 adherence and dosage review with the physician.",
      explanation_ta:
        "LDL கொழுப்பு 6 மாதங்களில் 118-லிருந்து 142 mg/dL ஆக உயர்ந்துள்ளது. இரவு Atorva 10 மாத்திரை அளவை மருத்துவரிடம் ஆலோசிக்கவும்.",
      affected_medicines: ["Atorva 10"],
    },
  ],
  generic_savings: [],
  total_monthly_savings_inr: 0,
  biomarkers: LAB_POINTS,
  biomarker_trends: [
    {
      test_name: "HbA1c",
      unit: "%",
      reference_range: "4.0 - 5.6 %",
      points: LAB_POINTS.filter((p) => p.test_name === "HbA1c"),
      latest_value: 7.4,
      delta_value: -0.5,
      trend_direction: "IMPROVING",
      anomaly_flag: false,
      summary_en: "HbA1c improved from 8.4% -> 7.4% over 6 months (-0.5% since Aug).",
      summary_ta: "HbA1c 6 மாதங்களில் 8.4%-லிருந்து 7.4% ஆக மேம்பட்டுள்ளது.",
    },
    {
      test_name: "LDL Cholesterol",
      unit: "mg/dL",
      reference_range: "< 100 mg/dL",
      points: LAB_POINTS.filter((p) => p.test_name === "LDL Cholesterol"),
      latest_value: 142,
      delta_value: 13,
      trend_direction: "WORSENING",
      anomaly_flag: true,
      summary_en: "LDL Cholesterol rose from 118 -> 142 mg/dL (+13 since Aug) — Worsening.",
      summary_ta: "LDL கொழுப்பு 118-லிருந்து 142 mg/dL ஆக உயர்ந்துள்ளது — கவனம் தேவை.",
    },
    {
      test_name: "TSH",
      unit: "mIU/L",
      reference_range: "0.4 - 4.2 mIU/L",
      points: LAB_POINTS.filter((p) => p.test_name === "TSH"),
      latest_value: 3.4,
      delta_value: -1.4,
      trend_direction: "IMPROVING",
      anomaly_flag: false,
      summary_en: "TSH normalized from 5.9 -> 3.4 mIU/L into reference range.",
      summary_ta: "TSH அளவு 5.9-லிருந்து 3.4 mIU/L ஆக இயல்பு நிலைக்கு வந்துள்ளது.",
    },
    {
      test_name: "Hemoglobin",
      unit: "g/dL",
      reference_range: "12.0 - 15.5 g/dL",
      points: LAB_POINTS.filter((p) => p.test_name === "Hemoglobin"),
      latest_value: 11.6,
      delta_value: 0.5,
      trend_direction: "IMPROVING",
      anomaly_flag: false,
      summary_en: "Hemoglobin improved steadily from 10.4 -> 11.6 g/dL (+0.5 since Aug).",
      summary_ta: "ஹீமோகுளோபின் 10.4-லிருந்து 11.6 g/dL ஆக உயர்ந்துள்ளது.",
    },
  ],
  caregiver_digest: {
    digest_id: "dig-sample-lab-02",
    vault_id: "demo-family-vault",
    generated_at: "2026-11-27T09:20:00Z",
    patient_name: "Meenakshi Sundaram",
    summary_en:
      "6-month diagnostic report analyzed: HbA1c improved to 7.4%, TSH normalized to 3.4 mIU/L, Hemoglobin rose to 11.6 g/dL, while LDL Cholesterol climbed to 142 mg/dL (review flagged).",
    summary_ta:
      "6 மாத ரத்தப் பரிசோதனை முடிவு: HbA1c 7.4% ஆக குறைந்துள்ளது, TSH 3.4 ஆக இயல்பானது, ஹீமோகுளோபின் 11.6 ஆக உயர்ந்துள்ளது; ஆனால் LDL கொழுப்பு 142 mg/dL ஆக அதிகரித்துள்ளது.",
    morning_medicines: [],
    afternoon_medicines: [],
    night_medicines: [],
    high_priority_alert_count: 1,
    total_monthly_savings_inr: 0,
    tamil_audio_url: null,
    english_audio_url: null,
    ics_calendar_content: null,
  },
  tamil_audio_url: null,
  english_audio_url: null,
  doctor_brief_en:
    "# UNKOODA AI — 6-Month Lab Trajectory Summary\n" +
    "- **HbA1c:** 8.4% -> 7.9% -> 7.4% (Improving)\n" +
    "- **LDL Cholesterol:** 118 -> 129 -> 142 mg/dL (Worsening anomaly)\n" +
    "- **TSH:** 5.9 -> 4.8 -> 3.4 mIU/L (Normalized)\n" +
    "- **Hemoglobin:** 10.4 -> 11.1 -> 11.6 g/dL (Improving)",
  patient_questions_en: [
    "Why has LDL cholesterol increased from 118 to 142 mg/dL despite Atorva 10?",
    "With HbA1c down to 7.4%, what is our target HbA1c for the next 3 months?",
    "Should Orofer-XT continue for another month as Hemoglobin approaches 12.0 g/dL?",
  ],
  patient_questions_ta: [
    "Atorva 10 மாத்திரை எடுத்தும் LDL கொழுப்பு 118-லிருந்து 142 mg/dL ஆக ஏன் உயர்ந்துள்ளது?",
    "HbA1c 7.4% ஆக குறைந்த நிலையில் அடுத்த 3 மாதங்களுக்கான இலக்கு என்ன?",
    "ஹீமோகுளோபின் 11.6 g/dL ஆக உள்ளதால் Orofer-XT-ஐ மேலும் ஒரு மாதம் தொடர வேண்டுமா?",
  ],
  disclaimer: CLINICAL_SAFETY_DISCLAIMER,
};

export const SAMPLE_PRESETS: SamplePreset[] = [
  {
    id: "rx_sample_1",
    label: "Sample 1: Diabetic + BP + Iron Rx",
    tamilLabel: "மாதிரி 1: சர்க்கரை + BP + இரும்பு மருந்துச்சீட்டு",
    description:
      "Triggers filter-coffee iron guard & INR 1,180/mo (85.8%) Jan Aushadhi savings",
    imageUrl: "/samples/prescription_sample.png",
    docType: "PRESCRIPTION",
    fallbackResult: DEMO_RX_RESULT,
  },
  {
    id: "lab_sample_2",
    label: "Sample 2: 6-Month Lab Report",
    tamilLabel: "மாதிரி 2: 6 மாத ரத்தப் பரிசோதனை அறிக்கை",
    description:
      "Multi-visit HbA1c, LDL cholesterol anomaly, TSH & Hemoglobin trend panel",
    imageUrl: "/samples/lab_report_sample.png",
    docType: "LAB_REPORT",
    fallbackResult: DEMO_LAB_RESULT,
  },
];

export function stampFallbackAudit(
  fallback: PrescriptionAuditResult,
  vaultId: string,
  preferredLang: LanguageCode
): PrescriptionAuditResult {
  const suffix =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID().slice(0, 8)
      : String(Date.now());
  return {
    ...fallback,
    audit_id: `${fallback.audit_id}-${suffix}`,
    vault_id: vaultId,
    created_at: new Date().toISOString(),
    preferred_lang: preferredLang,
  };
}

export function buildFallbackDoctorBrief(
  vaultId: string,
  audits: PrescriptionAuditResult[],
  profile: EmergencyProfile
): DoctorBrief {
  const rxAudit = audits.find((a) => a.medicines.length > 0) ?? DEMO_RX_RESULT;
  const labAudit =
    audits.find((a) => a.biomarker_trends.length > 0) ?? DEMO_LAB_RESULT;

  const meds = rxAudit.medicines;
  const alerts = [...rxAudit.alerts, ...labAudit.alerts];
  const trends = labAudit.biomarker_trends;

  return {
    brief_id: `brief-demo-${vaultId}`,
    vault_id: vaultId,
    generated_at: new Date().toISOString(),
    period_days: 90,
    patient_summary: `${profile.patient_name} (${profile.age}Y, Blood Group ${profile.blood_group}) — ${meds.length} active medication(s), ${alerts.length} clinical/dietary note(s), ${trends.length} tracked lab biomarker(s).`,
    active_medications: meds,
    key_alerts: alerts,
    biomarker_trends: trends,
    brief_markdown:
      `${rxAudit.doctor_brief_en}\n\n${labAudit.doctor_brief_en}`,
    questions_en: rxAudit.patient_questions_en,
    questions_ta: rxAudit.patient_questions_ta,
    ics_content: generateMedicationIcs(meds, profile.patient_name, vaultId),
    disclaimer: CLINICAL_SAFETY_DISCLAIMER,
  };
}
