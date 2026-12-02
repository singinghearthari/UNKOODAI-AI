"""Prescription & Interaction Auditor Agent (Google ADK + Structured Outputs)."""

from __future__ import annotations

import json
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.genai import types
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.schemas import (
    BiomarkerPoint,
    MedicineItem,
    SafetyAlert,
    ScheduleSlot,
)


class RxAuditOutput(BaseModel):
    """Structured output schema enforced via Gemini response_schema."""

    medicines: list[MedicineItem] = Field(default_factory=list)
    alerts: list[SafetyAlert] = Field(default_factory=list)
    extracted_biomarkers: list[BiomarkerPoint] = Field(default_factory=list)
    raw_summary_en: str = ""


_RX_AUDITOR_INSTRUCTION = """
You are the UNKOODA AI Prescription & Clinical Safety Auditor.
Your job is to inspect the attached medical document (handwritten prescription,
pharmacy bill, blister pack, or diagnostic lab report) and extract strict structured JSON.

Patient Context from Family Vault:
- Active Medications: {active_medications_context?}
- Known Severe Allergies: {allergies_context?}
- Document Type: {doc_type?}
- Preferred Patient Language: {preferred_lang?}

Extraction & Clinical Guard Rules:
1. Decode Indian prescription shorthand accurately:
   - "1-0-1" or "BD" -> slots ["Morning", "Night"]
   - "1-0-0" or "OD" -> slots ["Morning"]
   - "0-0-1" or "HS" -> slots ["Night"]
   - "0-1-0" -> slots ["Afternoon"]
   - "1-1-1" or "TID" -> slots ["Morning", "Afternoon", "Night"]
   - "AC" -> "Before Food"; "PC" -> "After Food"
2. For each medicine, generate clear, jargon-free `tamil_instruction` (தமிழ்) and
   `english_instruction` with timing and food guidance.
3. Check Drug-Allergy conflicts against Known Severe Allergies (severity HIGH, category ALLERGY).
4. Check Drug-Drug interactions and therapeutic duplications among scanned medicines
   AND against Active Medications in the vault (category DRUG_DRUG).
5. Apply the South Indian Food-Drug Timing Guard (category SOUTH_INDIAN_DIET):
   - Iron / Ferrous supplements vs. morning filter coffee, tea, milk, or curd (space by 2 hours).
   - Levothyroxine vs. morning filter coffee / milk / idli-dosa breakfast (take empty stomach 45-60 mins prior).
   - ACE inhibitors / ARBs (Telmisartan, Enalapril, Ramipril, Losartan) vs. excessive tender coconut water,
     banana, or high-potassium salt substitutes.
   - Sulfonylureas / Metformin vs. fasting or delayed breakfast.
6. If the uploaded document is a lab report containing test values (e.g., HbA1c, LDL, TSH, CBC),
   extract every test reading into `extracted_biomarkers`.
7. Never fabricate unreadable numbers; flag low-confidence handwriting clearly in alerts.
"""


def create_rx_auditor_agent(settings: Settings | None = None) -> LlmAgent:
    """Create a fresh ADK LlmAgent configured with Gemini Structured Outputs."""
    cfg = settings or get_settings()
    return LlmAgent(
        name="rx_auditor",
        model=cfg.gemini_text_model,
        description=(
            "Extracts structured medications, decodes Indian dosage shorthand, "
            "checks drug-drug/allergy conflicts, and applies South Indian food-drug guards."
        ),
        instruction=_RX_AUDITOR_INSTRUCTION,
        output_schema=RxAuditOutput,
        output_key="rx_audit_output",
        generate_content_config=types.GenerateContentConfig(temperature=0.1),
    )


def parse_schedule_slots(
    schedule_code: str,
    existing_slots: list[ScheduleSlot] | None = None,
) -> list[ScheduleSlot]:
    """Normalize Indian dosage notation (e.g., 1-0-1, BD, HS) into ordered slots."""
    if existing_slots:
        ordered: list[ScheduleSlot] = []
        for slot in ("Morning", "Afternoon", "Night"):
            if slot in existing_slots and slot not in ordered:
                ordered.append(slot)
        if ordered:
            return ordered

    normalized = schedule_code.strip().upper()
    triple_match = re.match(r"^(\d+)\s*[-/]\s*(\d+)\s*[-/]\s*(\d+)$", normalized)
    if triple_match:
        m, a, n = (int(triple_match.group(1)), int(triple_match.group(2)), int(triple_match.group(3)))
        slots: list[ScheduleSlot] = []
        if m > 0:
            slots.append("Morning")
        if a > 0:
            slots.append("Afternoon")
        if n > 0:
            slots.append("Night")
        return slots

    code_map: dict[str, list[ScheduleSlot]] = {
        "OD": ["Morning"],
        "1-0-0": ["Morning"],
        "QD": ["Morning"],
        "BD": ["Morning", "Night"],
        "BID": ["Morning", "Night"],
        "TID": ["Morning", "Afternoon", "Night"],
        "TDS": ["Morning", "Afternoon", "Night"],
        "QID": ["Morning", "Afternoon", "Night"],
        "HS": ["Night"],
        "NOCTE": ["Night"],
    }
    for key, mapped in code_map.items():
        if re.search(rf"\b{re.escape(key)}\b", normalized):
            return list(mapped)

    return ["Morning"]


_ALLERGY_GROUPS: dict[str, tuple[str, ...]] = {
    "penicillin": ("penicillin", "amoxicillin", "ampicillin", "augmentin", "cloxacillin", "piperacillin"),
    "sulfa": ("sulfa", "sulfamethoxazole", "cotrimoxazole", "sulfasalazine", "bactrim"),
    "nsaid": ("nsaid", "ibuprofen", "diclofenac", "aceclofenac", "naproxen", "aspirin", "ketorolac"),
    "aspirin": ("aspirin", "ecosprin", "acetylsalicylic"),
    "statin": ("atorvastatin", "rosuvastatin", "simvastatin"),
}


def _med_text(med: MedicineItem | str) -> str:
    if isinstance(med, str):
        return med.lower()
    return f"{med.brand_name} {med.generic_salt}".lower()


def _med_display(med: MedicineItem | str) -> str:
    if isinstance(med, str):
        return med
    return f"{med.brand_name} ({med.generic_salt})".strip()


def detect_clinical_conflicts(
    medicines: list[MedicineItem],
    active_medications: list[MedicineItem | str] | None = None,
    severe_allergies: list[str] | None = None,
) -> list[SafetyAlert]:
    """Run deterministic clinical allergy, drug-drug, and South Indian diet guardrails."""
    alerts: list[SafetyAlert] = []
    existing = list(active_medications or [])
    allergies = [a.strip() for a in (severe_allergies or []) if a.strip()]

    # 1. Allergy cross-check
    for med in medicines:
        haystack = _med_text(med)
        for allergy in allergies:
            allergy_low = allergy.lower()
            matched = allergy_low in haystack
            if not matched:
                for root_key, aliases in _ALLERGY_GROUPS.items():
                    if root_key in allergy_low and any(alias in haystack for alias in aliases):
                        matched = True
                        break
            if matched:
                alerts.append(
                    SafetyAlert(
                        severity="HIGH",
                        category="ALLERGY",
                        title=f"Allergy Alert: {med.brand_name} vs. {allergy}",
                        explanation_en=(
                            f"{med.brand_name} ({med.generic_salt}) may trigger a documented "
                            f"'{allergy}' allergy. Verify immediately with the prescribing doctor "
                            "before dispensing or taking this medicine."
                        ),
                        explanation_ta=(
                            f"{med.brand_name} ({med.generic_salt}) மருந்து உங்களுக்கு உள்ள "
                            f"'{allergy}' ஒவ்வாமையை ஏற்படுத்தலாம். மருத்துவரின் உறுதிப்படுத்தல் "
                            "இல்லாமல் இதனை உட்கொள்ள வேண்டாம்."
                        ),
                        affected_medicines=[med.brand_name],
                    )
                )

    # 2. Drug-Drug interactions (scanned meds + active vault meds)
    combined_meds: list[tuple[str, str]] = [
        (_med_display(m), _med_text(m)) for m in [*medicines, *existing]
    ]

    has_ace_arb = [
        name
        for name, txt in combined_meds
        if any(k in txt for k in ("telmisartan", "ramipril", "enalapril", "losartan", "olmesartan", "lisinopril"))
    ]
    has_nsaid = [
        name
        for name, txt in combined_meds
        if any(k in txt for k in ("ibuprofen", "diclofenac", "aceclofenac", "naproxen", "piroxicam", "etoricoxib"))
    ]
    if has_ace_arb and has_nsaid:
        alerts.append(
            SafetyAlert(
                severity="HIGH",
                category="DRUG_DRUG",
                title="BP Medicine + Painkiller (NSAID) Kidney & BP Conflict",
                explanation_en=(
                    "Combining ACE inhibitors/ARBs with NSAID painkillers can reduce blood-pressure "
                    "control and strain kidney function. Consult your physician before combining."
                ),
                explanation_ta=(
                    "ரத்த அழுத்த மாத்திரைகளுடன் வலி நிவாரணி (NSAID) மாத்திரைகளைச் சேர்த்து "
                    "எடுப்பது சிறுநீரகத்தை பாதிக்கலாம் மற்றும் BP-ஐ உயர்த்தலாம். மருத்துவரிடம் கேட்கவும்."
                ),
                affected_medicines=list(dict.fromkeys([*has_ace_arb, *has_nsaid])),
            )
        )

    has_antiplatelet = [
        name
        for name, txt in combined_meds
        if any(k in txt for k in ("aspirin", "clopidogrel", "warfarin", "apixaban", "rivaroxaban", "ecosprin"))
    ]
    if has_antiplatelet and has_nsaid:
        alerts.append(
            SafetyAlert(
                severity="HIGH",
                category="DRUG_DRUG",
                title="Blood Thinner + NSAID Bleeding Risk",
                explanation_en=(
                    "Taking NSAIDs alongside antiplatelets or anticoagulants significantly increases "
                    "gastrointestinal bleeding risk."
                ),
                explanation_ta=(
                    "ரத்த உறைவுத் தடுப்பு மருந்துகளுடன் வலி நிவாரணி மாத்திரைகளை எடுப்பது வயிற்று "
                    "ரத்தக்கசிவு அபாயத்தை அதிகரிக்கும்."
                ),
                affected_medicines=list(dict.fromkeys([*has_antiplatelet, *has_nsaid])),
            )
        )

    # Duplicate therapeutic ingredient check between new meds and active vault meds
    new_salts = {m.generic_salt.lower().strip(): m.brand_name for m in medicines if m.generic_salt.strip()}
    for prev in existing:
        prev_txt = _med_text(prev)
        prev_name = _med_display(prev)
        for salt_key, brand in new_salts.items():
            tokens = [tok for tok in re.split(r"[\s+/()]+", salt_key) if len(tok) >= 5 and not tok[0].isdigit()]
            if tokens and all(tok in prev_txt for tok in tokens[:2]) and brand.lower() not in prev_txt:
                alerts.append(
                    SafetyAlert(
                        severity="MODERATE",
                        category="DRUG_DRUG",
                        title=f"Possible Duplicate Active Salt: {brand}",
                        explanation_en=(
                            f"Newly scanned {brand} shares active ingredients with existing vault "
                            f"medication ({prev_name}). Confirm whether this replaces or duplicates therapy."
                        ),
                        explanation_ta=(
                            f"புதிய {brand} மாத்திரையில் உள்ள மூலப்பொருள் ஏற்கனவே உள்ள ({prev_name}) "
                            "மருந்திலும் உள்ளது. இது மாற்றா அல்லது இரட்டிப்பா என மருத்துவரிடம் உறுதிசெய்யவும்."
                        ),
                        affected_medicines=[brand, prev_name],
                    )
                )

    # 3. South Indian Food-Drug Timing Guard
    for med in medicines:
        txt = _med_text(med)
        if any(k in txt for k in ("ferrous", "iron", "fumarate", "orofer", "autrin", "dexorange")):
            alerts.append(
                SafetyAlert(
                    severity="MODERATE",
                    category="SOUTH_INDIAN_DIET",
                    title="Filter Coffee / Milk Blocks Iron Absorption",
                    explanation_en=(
                        f"Avoid taking {med.brand_name} with morning South Indian filter coffee, tea, "
                        "milk, or curd. Tannins and calcium reduce iron absorption; space by at least 2 hours."
                    ),
                    explanation_ta=(
                        f"{med.brand_name} இரும்புச்சத்து மாத்திரையை காலை ஃபில்டர் காபி, டீ, பால் அல்லது "
                        "தயிருடன் சேர்த்து எடுக்க வேண்டாம். குறைந்தது 2 மணி நேர இடைவெளி விட்டு எடுத்துக்கொள்ளவும்."
                    ),
                    affected_medicines=[med.brand_name],
                )
            )

        if any(k in txt for k in ("levothyroxine", "thyronorm", "eltroxin", "thyrox")):
            alerts.append(
                SafetyAlert(
                    severity="MODERATE",
                    category="SOUTH_INDIAN_DIET",
                    title="Empty Stomach Thyroid Timing (Before Coffee & Breakfast)",
                    explanation_en=(
                        f"Take {med.brand_name} on an empty stomach with plain water 45-60 minutes "
                        "before morning filter coffee, milk, or idli/dosa breakfast."
                    ),
                    explanation_ta=(
                        f"{med.brand_name} தைராய்டு மாத்திரையை வெறும் வயிற்றில் தண்ணீருடன் எடுத்து, "
                        "45-60 நிமிடங்கள் கழித்தே காலை காபி, பால் அல்லது உணவு அருந்தவும்."
                    ),
                    affected_medicines=[med.brand_name],
                )
            )

        if any(k in txt for k in ("telmisartan", "ramipril", "enalapril", "losartan", "spironolactone")):
            alerts.append(
                SafetyAlert(
                    severity="MODERATE",
                    category="SOUTH_INDIAN_DIET",
                    title="High-Potassium Foods Caution (Tender Coconut Water & Banana)",
                    explanation_en=(
                        f"{med.brand_name} can raise blood potassium levels. Avoid excessive daily intake "
                        "of tender coconut water (elaneer), multiple bananas, or potassium salt substitutes."
                    ),
                    explanation_ta=(
                        f"{med.brand_name} மாத்திரை உடலில் பொட்டாசியம் அளவை உயர்த்தக்கூடும். "
                        "அதிக அளவு இளநீர் மற்றும் வாழைப்பழம் தொடர்ந்து எடுத்துக்கொள்வதை மருத்துவரிடம் ஆலோசிக்கவும்."
                    ),
                    affected_medicines=[med.brand_name],
                )
            )

        if any(k in txt for k in ("ciprofloxacin", "doxycycline", "tetracycline", "norfloxacin")):
            alerts.append(
                SafetyAlert(
                    severity="MODERATE",
                    category="SOUTH_INDIAN_DIET",
                    title="Curd Rice & Dairy Spacing for Antibiotic",
                    explanation_en=(
                        f"Space {med.brand_name} at least 2 hours apart from curd rice, buttermilk (mor), "
                        "milk, or calcium supplements so the antibiotic absorbs fully."
                    ),
                    explanation_ta=(
                        f"{med.brand_name} ஆன்டிபயாடிக் மாத்திரையை தயிர் சாதம், மோர் அல்லது பாலுடன் "
                        "உடனே எடுக்காமல் 2 மணி நேர இடைவெளி விட்டு எடுக்கவும்."
                    ),
                    affected_medicines=[med.brand_name],
                )
            )

    return deduplicate_alerts(alerts)


def deduplicate_alerts(alerts: list[SafetyAlert]) -> list[SafetyAlert]:
    """Deduplicate alerts by normalized category and title while keeping highest severity."""
    severity_rank = {"HIGH": 3, "MODERATE": 2, "INFO": 1}
    by_key: dict[tuple[str, str], SafetyAlert] = {}
    for alert in alerts:
        key = (alert.category, alert.title.strip().lower())
        existing = by_key.get(key)
        if existing is None or severity_rank[alert.severity] > severity_rank[existing.severity]:
            by_key[key] = alert
    return sorted(by_key.values(), key=lambda a: -severity_rank[a.severity])


def parse_rx_audit_output(
    raw: Any,
    active_medications: list[MedicineItem | str] | None = None,
    severe_allergies: list[str] | None = None,
    *,
    strict: bool = False,
) -> RxAuditOutput:
    """Validate raw ADK output into RxAuditOutput and enforce deterministic safety guards."""
    if isinstance(raw, RxAuditOutput):
        parsed = raw
    elif isinstance(raw, str):
        if strict and not raw.strip():
            raise ValueError("rx_auditor returned empty output.")
        cleaned = _strip_markdown_fences(raw)
        if strict and cleaned == "{}" and "{" not in raw:
            raise ValueError("rx_auditor returned non-JSON text instead of RxAuditOutput.")
        parsed = RxAuditOutput.model_validate_json(cleaned)
    elif isinstance(raw, dict):
        parsed = RxAuditOutput.model_validate(raw)
    elif strict:
        raise ValueError("rx_auditor produced no structured output.")
    else:
        parsed = RxAuditOutput()

    normalized_meds = [
        med.model_copy(
            update={"slots": parse_schedule_slots(med.schedule_code, med.slots)}
        )
        for med in parsed.medicines
    ]
    deterministic_alerts = detect_clinical_conflicts(
        normalized_meds,
        active_medications=active_medications,
        severe_allergies=severe_allergies,
    )
    merged_alerts = deduplicate_alerts([*parsed.alerts, *deterministic_alerts])
    return parsed.model_copy(update={"medicines": normalized_meds, "alerts": merged_alerts})


def _strip_markdown_fences(text: str) -> str:
    stripped = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)```", stripped, re.S)
    if fence_match:
        return fence_match.group(1).strip()
    if stripped.startswith("{") or stripped.startswith("["):
        return stripped
    brace_match = re.search(r"(\{.*\})", stripped, re.S)
    if brace_match:
        return brace_match.group(1)
    return json.dumps({})
