"""Price & Biomarker Analytics Agent (Google Search Grounding + Code Execution)."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor
from google.adk.tools import google_search
from google.genai import types
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.schemas import (
    BiomarkerPoint,
    BiomarkerTrend,
    GenericComparison,
    MedicineItem,
    SafetyAlert,
    TrendDirection,
)


class AnalyticsOutput(BaseModel):
    """Structured analytics output parsed from Search Grounding & Code Execution."""

    generic_savings: list[GenericComparison] = Field(default_factory=list)
    total_monthly_savings_inr: float = Field(default=0.0, ge=0.0)
    biomarkers: list[BiomarkerPoint] = Field(default_factory=list)
    biomarker_trends: list[BiomarkerTrend] = Field(default_factory=list)
    recall_alerts: list[SafetyAlert] = Field(default_factory=list)


# Reference PMBJP / Jan Aushadhi baseline rates used ONLY when offline / ungrounded
JAN_AUSHADHI_REFERENCE_RATES: dict[str, dict[str, Any]] = {
    "metformin": {
        "generic_name": "Metformin Hydrochloride 500mg (Jan Aushadhi)",
        "branded_monthly_inr": 195.0,
        "jan_aushadhi_monthly_inr": 36.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
    "glimepiride": {
        "generic_name": "Glimepiride 1mg + Metformin 500mg (Jan Aushadhi)",
        "branded_monthly_inr": 420.0,
        "jan_aushadhi_monthly_inr": 68.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
    "telmisartan": {
        "generic_name": "Telmisartan 40mg Tablets IP (Jan Aushadhi)",
        "branded_monthly_inr": 360.0,
        "jan_aushadhi_monthly_inr": 45.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
    "atorvastatin": {
        "generic_name": "Atorvastatin 10mg Tablets IP (Jan Aushadhi)",
        "branded_monthly_inr": 285.0,
        "jan_aushadhi_monthly_inr": 28.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
    "amlodipine": {
        "generic_name": "Amlodipine 5mg Tablets IP (Jan Aushadhi)",
        "branded_monthly_inr": 180.0,
        "jan_aushadhi_monthly_inr": 21.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
    "levothyroxine": {
        "generic_name": "Levothyroxine Sodium 50mcg (Jan Aushadhi)",
        "branded_monthly_inr": 165.0,
        "jan_aushadhi_monthly_inr": 32.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
    "pantoprazole": {
        "generic_name": "Pantoprazole 40mg Gastro-resistant (Jan Aushadhi)",
        "branded_monthly_inr": 240.0,
        "jan_aushadhi_monthly_inr": 30.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
    "ferrous": {
        "generic_name": "Ferrous Ascorbate + Folic Acid (Jan Aushadhi)",
        "branded_monthly_inr": 310.0,
        "jan_aushadhi_monthly_inr": 54.0,
        "source_citation": "PMBJP Jan Aushadhi Kendra Reference Rate",
    },
}

_ANALYTICS_INSTRUCTION = """
You are the UNKOODA AI Price & Biomarker Analytics Agent.
Your tasks for the uploaded document ({doc_type?}) and vault history:
1. Use Google Search Grounding (`google_search`) to look up:
   - Indian branded MRP vs. Pradhan Mantri Bhartiya Janaushadhi Pariyojana (Jan Aushadhi / PMBJP)
     generic prices in INR for every prescribed medicine or receipt item.
   - Any active CDSCO (Central Drugs Standard Control Organisation) drug recall, NSQ (Not of Standard Quality),
     or regulatory safety advisory for the listed brands or salts.
2. Read the historical lab biomarkers from the vault:
   {biomarker_history_context?}
   Also extract any new lab biomarker readings present in the attached document (HbA1c, Fasting Glucose,
   LDL, HDL, Triglycerides, CBC/Hemoglobin, TSH, Creatinine).
3. Use Gemini Code Execution (`BuiltInCodeExecutor`) to compute:
   - Exact monthly cost per medicine (for 30 days), `monthly_savings_inr`, `savings_percent`,
     and `total_monthly_savings_inr`.
   - Multi-visit biomarker deltas and trends (flagging anomalies when values worsen or stay persistently abnormal).
4. Return ONLY a valid JSON object matching this exact schema:
   {
     "generic_savings": [
       {
         "brand_name": "...",
         "generic_name": "...",
         "branded_monthly_inr": 0.0,
         "jan_aushadhi_monthly_inr": 0.0,
         "monthly_savings_inr": 0.0,
         "savings_percent": 0.0,
         "source_citation": "...",
         "cdsco_recall_status": "CLEAR"
       }
     ],
     "total_monthly_savings_inr": 0.0,
     "biomarkers": [
       {
         "test_name": "...",
         "date": "YYYY-MM-DD",
         "value": 0.0,
         "unit": "...",
         "reference_range": "...",
         "status": "NORMAL|HIGH|LOW"
       }
     ],
     "biomarker_trends": [],
     "recall_alerts": []
   }
"""


def create_analytics_agent(settings: Settings | None = None) -> LlmAgent:
    """Create an ADK LlmAgent configured with Google Search Grounding & Code Execution."""
    cfg = settings or get_settings()
    return LlmAgent(
        name="analytics_agent",
        model=cfg.gemini_text_model,
        description=(
            "Researches Jan Aushadhi generic pricing and CDSCO recall notices via Google Search "
            "and executes exact INR savings and multi-visit lab trend math via Gemini Code Execution."
        ),
        instruction=_ANALYTICS_INSTRUCTION,
        tools=[google_search],
        code_executor=BuiltInCodeExecutor(),
        output_key="analytics_output",
        generate_content_config=types.GenerateContentConfig(temperature=0.1),
    )


def compute_generic_savings(
    comparisons: list[GenericComparison | dict[str, Any]],
) -> tuple[list[GenericComparison], float]:
    """Deterministically normalize monthly savings INR and percentage reductions."""
    normalized: list[GenericComparison] = []
    for raw in comparisons:
        item = raw if isinstance(raw, GenericComparison) else GenericComparison.model_validate(raw)
        branded = max(0.0, float(item.branded_monthly_inr))
        generic = max(0.0, float(item.jan_aushadhi_monthly_inr))
        savings_inr = round(max(0.0, branded - generic), 2)
        savings_pct = round((savings_inr / branded) * 100.0, 1) if branded > 0 else 0.0
        normalized.append(
            item.model_copy(
                update={
                    "branded_monthly_inr": round(branded, 2),
                    "jan_aushadhi_monthly_inr": round(generic, 2),
                    "monthly_savings_inr": savings_inr,
                    "savings_percent": savings_pct,
                }
            )
        )
    total = round(sum(item.monthly_savings_inr for item in normalized), 2)
    return normalized, total


def compute_biomarker_trends(points: list[BiomarkerPoint]) -> list[BiomarkerTrend]:
    """Aggregate longitudinal lab biomarker readings into multi-visit trends."""
    if not points:
        return []

    grouped: dict[str, list[BiomarkerPoint]] = defaultdict(list)
    for point in points:
        key = point.test_name.strip()
        grouped[key].append(point)

    trends: list[BiomarkerTrend] = []
    for test_name, raw_pts in grouped.items():
        # Deduplicate exact (date, value) points while preserving chronological order
        dedup_map: dict[str, BiomarkerPoint] = {}
        for pt in sorted(raw_pts, key=lambda p: p.date):
            dedup_map[f"{pt.date}|{pt.value}"] = pt
        ordered = sorted(dedup_map.values(), key=lambda p: p.date)

        latest = ordered[-1]
        if len(ordered) < 2:
            direction: TrendDirection = "INSUFFICIENT_DATA"
            delta = 0.0
            anomaly = latest.status != "NORMAL"
            summary_en = (
                f"{test_name} is {latest.value} {latest.unit} ({latest.status}) on {latest.date}. "
                "Upload a prior or follow-up lab report to track trajectory."
            )
            summary_ta = (
                f"{test_name} அளவு {latest.date} அன்று {latest.value} {latest.unit} ({latest.status}) ஆக உள்ளது. "
                "மாற்றத்தைக் கண்காணிக்க முந்தைய அல்லது அடுத்த ஆய்வக அறிக்கையைப் பதிவேற்றவும்."
            )
        else:
            prev = ordered[-2]
            delta = round(latest.value - prev.value, 2)
            direction = _classify_trend_direction(prev, latest, delta)
            persistent_abnormal = latest.status != "NORMAL" and prev.status != "NORMAL"
            anomaly = direction == "WORSENING" or (
                persistent_abnormal and direction != "IMPROVING"
            )
            delta_sign = "+" if delta > 0 else ""
            summary_en = (
                f"{test_name} moved from {prev.value} to {latest.value} {latest.unit} "
                f"({delta_sign}{delta} {latest.unit}) — {direction.replace('_', ' ').title()}."
            )
            summary_ta = (
                f"{test_name} அளவு {prev.value}-லிருந்து {latest.value} {latest.unit} ஆக மாறியுள்ளது "
                f"({delta_sign}{delta} {latest.unit})."
            )

        trends.append(
            BiomarkerTrend(
                test_name=test_name,
                unit=latest.unit,
                reference_range=latest.reference_range,
                points=ordered,
                latest_value=latest.value,
                delta_value=delta,
                trend_direction=direction,
                anomaly_flag=anomaly,
                summary_en=summary_en,
                summary_ta=summary_ta,
            )
        )

    return trends


def _classify_trend_direction(
    prev: BiomarkerPoint,
    latest: BiomarkerPoint,
    delta: float,
) -> TrendDirection:
    if abs(delta) < 1e-6:
        return "STABLE"
    if prev.status == "HIGH":
        if latest.status == "NORMAL" or delta < 0:
            return "IMPROVING"
        if delta > 0:
            return "WORSENING"
    elif prev.status == "LOW":
        if latest.status == "NORMAL" or delta > 0:
            return "IMPROVING"
        if delta < 0:
            return "WORSENING"
    else:  # prev.status == "NORMAL"
        if latest.status != "NORMAL":
            return "WORSENING"
        return "STABLE"
    return "STABLE"


def fallback_generic_comparisons(medicines: list[MedicineItem]) -> list[GenericComparison]:
    """Generate Jan Aushadhi reference price comparisons when offline or ungrounded."""
    comparisons: list[GenericComparison] = []
    for med in medicines:
        haystack = f"{med.brand_name} {med.generic_salt}".lower()
        matched_ref: dict[str, Any] | None = None
        for key, ref in JAN_AUSHADHI_REFERENCE_RATES.items():
            if key in haystack:
                matched_ref = ref
                break
        if matched_ref is None:
            comparisons.append(
                GenericComparison(
                    brand_name=med.brand_name,
                    generic_name=f"{med.generic_salt} (Jan Aushadhi Generic)",
                    branded_monthly_inr=250.0,
                    jan_aushadhi_monthly_inr=55.0,
                    monthly_savings_inr=195.0,
                    savings_percent=78.0,
                    source_citation="PMBJP Reference Estimate (Verify at Jan Aushadhi Kendra)",
                    cdsco_recall_status="CLEAR",
                )
            )
        else:
            comparisons.append(
                GenericComparison(
                    brand_name=med.brand_name,
                    generic_name=matched_ref["generic_name"],
                    branded_monthly_inr=matched_ref["branded_monthly_inr"],
                    jan_aushadhi_monthly_inr=matched_ref["jan_aushadhi_monthly_inr"],
                    monthly_savings_inr=0.0,
                    savings_percent=0.0,
                    source_citation=matched_ref["source_citation"],
                    cdsco_recall_status="CLEAR",
                )
            )
    normalized, _ = compute_generic_savings(comparisons)
    return normalized


def build_recall_alerts(comparisons: list[GenericComparison]) -> list[SafetyAlert]:
    """Create EXPIRY_RECALL SafetyAlerts for any recalled or advisory CDSCO matches."""
    alerts: list[SafetyAlert] = []
    for comp in comparisons:
        if comp.cdsco_recall_status == "RECALLED":
            alerts.append(
                SafetyAlert(
                    severity="HIGH",
                    category="EXPIRY_RECALL",
                    title=f"CDSCO Drug Recall Warning: {comp.brand_name}",
                    explanation_en=(
                        f"{comp.brand_name} ({comp.generic_name}) matches a CDSCO recall/NSQ alert. "
                        "Do not consume until your pharmacist verifies the batch number."
                    ),
                    explanation_ta=(
                        f"{comp.brand_name} ({comp.generic_name}) மருந்து CDSCO திரும்பப் பெறுதல் "
                        "எச்சரிக்கையில் உள்ளது. மருந்தாளரிடம் பேட்ச் எண்ணை உறுதிப்படுத்திய பிறகே பயன்படுத்தவும்."
                    ),
                    affected_medicines=[comp.brand_name],
                )
            )
        elif comp.cdsco_recall_status == "ADVISORY":
            alerts.append(
                SafetyAlert(
                    severity="MODERATE",
                    category="EXPIRY_RECALL",
                    title=f"CDSCO Quality Advisory: {comp.brand_name}",
                    explanation_en=(
                        f"A regulatory quality advisory was found for {comp.brand_name}. "
                        "Confirm manufacturer batch integrity with your pharmacy."
                    ),
                    explanation_ta=(
                        f"{comp.brand_name} மருந்திற்கு CDSCO தர எச்சரிக்கை உள்ளது. "
                        "மருந்தகத்தில் பேட்ச் தரத்தை உறுதிசெய்யவும்."
                    ),
                    affected_medicines=[comp.brand_name],
                )
            )
    return alerts


def parse_analytics_output(
    raw: Any,
    medicines: list[MedicineItem] | None = None,
    historical_biomarkers: list[BiomarkerPoint] | None = None,
    extracted_biomarkers: list[BiomarkerPoint] | None = None,
    *,
    allow_fallback: bool = False,
    strict: bool = False,
) -> AnalyticsOutput:
    """Parse raw ADK analytics output and compute deterministic savings & trends."""
    parsed_dict: dict[str, Any] = {}
    if isinstance(raw, AnalyticsOutput):
        parsed_dict = raw.model_dump()
    elif isinstance(raw, dict):
        parsed_dict = dict(raw)
    elif isinstance(raw, str) and raw.strip():
        parsed_dict = _extract_json_dict(raw)
        if strict and not parsed_dict:
            raise ValueError("analytics_agent returned unparseable non-JSON output.")
    elif strict:
        raise ValueError("analytics_agent produced no structured output.")

    raw_savings = parsed_dict.get("generic_savings") or []
    if not raw_savings and medicines and allow_fallback:
        generic_savings = fallback_generic_comparisons(medicines)
        total_savings = round(sum(item.monthly_savings_inr for item in generic_savings), 2)
    else:
        generic_savings, total_savings = compute_generic_savings(raw_savings)

    parsed_biomarkers = [
        BiomarkerPoint.model_validate(item)
        for item in (parsed_dict.get("biomarkers") or [])
    ]
    combined_new_points = _dedupe_biomarkers(
        [*(extracted_biomarkers or []), *parsed_biomarkers]
    )
    all_points_for_trends = _dedupe_biomarkers(
        [*(historical_biomarkers or []), *combined_new_points]
    )
    trends = compute_biomarker_trends(all_points_for_trends)

    raw_alerts = [
        SafetyAlert.model_validate(item)
        for item in (parsed_dict.get("recall_alerts") or [])
    ]
    recall_alerts = [*raw_alerts, *build_recall_alerts(generic_savings)]

    return AnalyticsOutput(
        generic_savings=generic_savings,
        total_monthly_savings_inr=total_savings,
        biomarkers=combined_new_points,
        biomarker_trends=trends,
        recall_alerts=recall_alerts,
    )


def _dedupe_biomarkers(points: list[BiomarkerPoint]) -> list[BiomarkerPoint]:
    seen: dict[str, BiomarkerPoint] = {}
    for pt in points:
        key = f"{pt.test_name.lower().strip()}|{pt.date.strip()}|{pt.value}"
        seen[key] = pt
    return sorted(seen.values(), key=lambda p: (p.date, p.test_name))


def _extract_json_dict(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidate = fence_match.group(1) if fence_match else text
    if not candidate.startswith("{"):
        brace_match = re.search(r"(\{.*\})", candidate, re.S)
        candidate = brace_match.group(1) if brace_match else "{}"
    try:
        loaded = json.loads(candidate)
        return loaded if isinstance(loaded, dict) else {}
    except json.JSONDecodeError:
        return {}
