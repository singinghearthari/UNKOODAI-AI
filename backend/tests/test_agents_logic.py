"""Unit tests for ADK agents, clinical guardrails, savings math, TTS fallback, and orchestration."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from google.adk.agents import ParallelAgent, SequentialAgent

from app.agents.analytics import (
    compute_biomarker_trends,
    compute_generic_savings,
    create_analytics_agent,
    parse_analytics_output,
)
from app.agents.orchestrator import (
    create_orchestrator_workflow,
    create_parallel_triage_agent,
    run_analysis_pipeline,
)
from app.agents.rx_auditor import (
    create_rx_auditor_agent,
    detect_clinical_conflicts,
    parse_rx_audit_output,
    parse_schedule_slots,
)
from app.agents.vernacular import (
    build_doctor_brief_document,
    build_ics_calendar,
    build_slot_buckets,
    create_vernacular_agent,
    synthesize_speech_data_url,
)
from app.config import Settings
from app.schemas import (
    CLINICAL_SAFETY_DISCLAIMER,
    BiomarkerPoint,
    GenericComparison,
    MedicineItem,
)
from app.services.firestore_sync import FirestoreSyncService


def test_parse_schedule_slots_indian_notations() -> None:
    assert parse_schedule_slots("1-0-1") == ["Morning", "Night"]
    assert parse_schedule_slots("BD") == ["Morning", "Night"]
    assert parse_schedule_slots("1-0-0") == ["Morning"]
    assert parse_schedule_slots("OD") == ["Morning"]
    assert parse_schedule_slots("0-0-1") == ["Night"]
    assert parse_schedule_slots("HS") == ["Night"]
    assert parse_schedule_slots("0-1-0") == ["Afternoon"]
    assert parse_schedule_slots("1-1-1") == ["Morning", "Afternoon", "Night"]
    assert parse_schedule_slots("TID") == ["Morning", "Afternoon", "Night"]


def test_rx_auditor_detects_allergy_drug_drug_and_south_indian_diet() -> None:
    scanned_meds = [
        MedicineItem(
            brand_name="Orofer-XT",
            generic_salt="Ferrous Ascorbate 100mg + Folic Acid",
            dosage="1 tablet",
            schedule_code="1-0-0",
            slots=["Morning"],
            meal_instruction="After Food",
            duration_days=30,
            tamil_instruction="காலை 1 மாத்திரை.",
            english_instruction="1 tablet in morning.",
        ),
        MedicineItem(
            brand_name="Augmentin 625",
            generic_salt="Amoxicillin 500mg + Clavulanic Acid",
            dosage="1 tablet",
            schedule_code="1-0-1",
            slots=["Morning", "Night"],
            meal_instruction="After Food",
            duration_days=5,
            tamil_instruction="காலை, இரவு 1 மாத்திரை.",
            english_instruction="1 tablet twice daily.",
        ),
        MedicineItem(
            brand_name="Brufen 400",
            generic_salt="Ibuprofen 400mg",
            dosage="1 tablet",
            schedule_code="0-0-1",
            slots=["Night"],
            meal_instruction="After Food",
            duration_days=5,
            tamil_instruction="இரவு 1 மாத்திரை.",
            english_instruction="1 tablet at night.",
        ),
    ]
    existing_vault_meds = ["Telma 40 (Telmisartan 40mg)"]
    allergies = ["Penicillin"]

    alerts = detect_clinical_conflicts(
        scanned_meds,
        active_medications=existing_vault_meds,
        severe_allergies=allergies,
    )

    categories = {a.category for a in alerts}
    titles = " | ".join(a.title for a in alerts)

    assert "ALLERGY" in categories
    assert "DRUG_DRUG" in categories
    assert "SOUTH_INDIAN_DIET" in categories
    assert "Filter Coffee" in titles
    assert any(a.severity == "HIGH" for a in alerts)
    assert all(a.explanation_ta and a.explanation_en for a in alerts)


def test_analytics_savings_math_and_biomarker_trends() -> None:
    comparisons = [
        GenericComparison(
            brand_name="Glycomet-GP 1",
            generic_name="Glimepiride 1mg + Metformin 500mg",
            branded_monthly_inr=420.0,
            jan_aushadhi_monthly_inr=68.0,
            monthly_savings_inr=0.0,
            savings_percent=0.0,
        ),
        GenericComparison(
            brand_name="Telma 40",
            generic_name="Telmisartan 40mg",
            branded_monthly_inr=360.0,
            jan_aushadhi_monthly_inr=45.0,
            monthly_savings_inr=0.0,
            savings_percent=0.0,
            cdsco_recall_status="RECALLED",
        ),
    ]
    normalized, total = compute_generic_savings(comparisons)
    assert normalized[0].monthly_savings_inr == 352.0
    assert normalized[0].savings_percent == 83.8
    assert normalized[1].monthly_savings_inr == 315.0
    assert normalized[1].savings_percent == 87.5
    assert total == 667.0

    # Recall alert generation check
    parsed = parse_analytics_output({"generic_savings": [c.model_dump() for c in normalized]})
    assert any(a.category == "EXPIRY_RECALL" and a.severity == "HIGH" for a in parsed.recall_alerts)

    # Live mode must NOT fabricate Jan Aushadhi fallback savings when analytics_output is empty
    med_sample = MedicineItem(
        brand_name="Augmentin 625",
        generic_salt="Amoxicillin 500mg + Clavulanic Acid",
        dosage="1 tablet",
        schedule_code="1-0-1",
        slots=["Morning", "Night"],
        meal_instruction="After Food",
        duration_days=5,
        tamil_instruction="காலை இரவு 1 மாத்திரை.",
        english_instruction="1 tablet twice daily.",
    )
    live_empty = parse_analytics_output({}, medicines=[med_sample], allow_fallback=False)
    assert live_empty.generic_savings == []
    assert live_empty.total_monthly_savings_inr == 0.0

    with pytest.raises(ValueError, match="rx_auditor"):
        parse_rx_audit_output(None, strict=True)

    # Multi-visit biomarker trends
    points = [
        BiomarkerPoint(
            test_name="HbA1c",
            date="2026-08-01",
            value=8.1,
            unit="%",
            reference_range="4.0 - 5.6 %",
            status="HIGH",
        ),
        BiomarkerPoint(
            test_name="HbA1c",
            date="2026-11-15",
            value=7.4,
            unit="%",
            reference_range="4.0 - 5.6 %",
            status="HIGH",
        ),
        BiomarkerPoint(
            test_name="LDL Cholesterol",
            date="2026-08-01",
            value=110.0,
            unit="mg/dL",
            reference_range="< 100 mg/dL",
            status="HIGH",
        ),
        BiomarkerPoint(
            test_name="LDL Cholesterol",
            date="2026-11-15",
            value=142.0,
            unit="mg/dL",
            reference_range="< 100 mg/dL",
            status="HIGH",
        ),
    ]
    trends = compute_biomarker_trends(points)
    by_name = {t.test_name: t for t in trends}

    assert by_name["HbA1c"].trend_direction == "IMPROVING"
    assert by_name["HbA1c"].delta_value == -0.7
    assert by_name["LDL Cholesterol"].trend_direction == "WORSENING"
    assert by_name["LDL Cholesterol"].anomaly_flag is True


def test_vernacular_tts_fallback_ics_and_doctor_brief() -> None:
    med = MedicineItem(
        brand_name="Glycomet-GP 1",
        generic_salt="Glimepiride 1mg + Metformin 500mg",
        dosage="1 tablet",
        schedule_code="1-0-1",
        slots=["Morning", "Night"],
        meal_instruction="Before Food",
        duration_days=30,
        tamil_instruction="காலை மற்றும் இரவு உணவுக்கு முன் 1 மாத்திரை.",
        english_instruction="Take 1 tablet before breakfast and dinner.",
    )
    morning, afternoon, night = build_slot_buckets([med])
    assert len(morning) == 1
    assert afternoon == []
    assert len(night) == 1

    ics = build_ics_calendar([med], patient_name="Meenakshi", vault_id="vault-1")
    assert "BEGIN:VCALENDAR" in ics
    assert "BEGIN:VEVENT" in ics
    assert "RRULE:FREQ=DAILY;COUNT=30" in ics
    assert CLINICAL_SAFETY_DISCLAIMER in ics

    # Mock TTS
    mock_tts = SimpleNamespace(
        synthesize_speech=lambda **_kwargs: SimpleNamespace(audio_content=b"fake-mp3-bytes")
    )
    cfg = Settings(_env_file=None, cloud_tts_enabled=True)
    audio_url, meta = synthesize_speech_data_url("வணக்கம்", "ta", settings=cfg, tts_client=mock_tts)
    assert audio_url is not None
    assert audio_url.startswith("data:audio/mp3;base64,")
    assert meta["mode"] == "google_cloud_tts"

    # Cloud TTS graceful fallback when credentials fail
    failing_tts = SimpleNamespace(
        synthesize_speech=lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("No ADC"))
    )
    fallback_url, fallback_meta = synthesize_speech_data_url(
        "வணக்கம்", "ta", settings=cfg, tts_client=failing_tts
    )
    assert fallback_url is None
    assert fallback_meta["mode"] == "web_speech_fallback"
    assert fallback_meta["lang"] == "ta-IN"

    brief = build_doctor_brief_document(
        vault_id="vault-1",
        patient_name="Meenakshi",
        period_days=90,
        active_medications=[med],
        key_alerts=[],
        biomarker_trends=[],
        total_monthly_savings_inr=352.0,
    )
    assert len(brief.questions_en) == 3
    assert len(brief.questions_ta) == 3
    assert brief.disclaimer == CLINICAL_SAFETY_DISCLAIMER


def test_adk_agent_composition_and_mocked_parallel_orchestration(tmp_path: Path) -> None:
    from google.adk.events import Event, EventActions

    cfg = Settings(_env_file=None, google_api_key="mock-key", cloud_tts_enabled=False)
    rx_agent = create_rx_auditor_agent(cfg)
    analytics_agent = create_analytics_agent(cfg)
    vernacular_agent = create_vernacular_agent(cfg)
    parallel_agent = create_parallel_triage_agent(cfg)
    workflow = create_orchestrator_workflow(cfg)

    assert rx_agent.output_schema is not None
    assert analytics_agent.code_executor is not None
    assert len(analytics_agent.tools) == 1
    assert vernacular_agent.output_schema is not None
    assert isinstance(parallel_agent, ParallelAgent)
    assert [a.name for a in parallel_agent.sub_agents] == [
        "rx_auditor",
        "analytics_agent",
        "vernacular_agent",
    ]
    assert isinstance(workflow, SequentialAgent)

    # Mocked ADK Runner emitting ADK state_delta events for each parallel agent
    class MockParallelRunner:
        async def run_async(self, *, user_id: str, session_id: str, new_message):  # noqa: ANN001
            yield Event(
                author="rx_auditor",
                actions=EventActions(
                    state_delta={
                        "rx_audit_output": {
                            "medicines": [
                                {
                                    "brand_name": "Orofer-XT",
                                    "generic_salt": "Ferrous Ascorbate 100mg + Folic Acid",
                                    "dosage": "1 tablet",
                                    "schedule_code": "1-0-0",
                                    "slots": ["Morning"],
                                    "meal_instruction": "After Food",
                                    "duration_days": 30,
                                    "tamil_instruction": "காலை உணவுக்கு பின் 1 மாத்திரை.",
                                    "english_instruction": "Take 1 tablet after breakfast.",
                                }
                            ],
                            "alerts": [],
                            "extracted_biomarkers": [],
                            "raw_summary_en": "Iron supplement extracted.",
                        }
                    }
                ),
            )
            yield Event(
                author="analytics_agent",
                actions=EventActions(
                    state_delta={
                        "analytics_output": """```json
                        {
                          "generic_savings": [
                            {
                              "brand_name": "Orofer-XT",
                              "generic_name": "Ferrous Ascorbate + Folic Acid (Jan Aushadhi)",
                              "branded_monthly_inr": 310.0,
                              "jan_aushadhi_monthly_inr": 54.0,
                              "monthly_savings_inr": 256.0,
                              "savings_percent": 82.6,
                              "source_citation": "PMBJP Catalog",
                              "cdsco_recall_status": "CLEAR"
                            }
                          ],
                          "total_monthly_savings_inr": 256.0,
                          "biomarkers": [],
                          "biomarker_trends": [],
                          "recall_alerts": []
                        }
                        ```"""
                    }
                ),
            )
            yield Event(
                author="vernacular_agent",
                actions=EventActions(
                    state_delta={
                        "vernacular_output": {
                            "summary_en": "Take Orofer-XT after lunch, spaced from coffee.",
                            "summary_ta": "Orofer-XT மாத்திரையை உணவுக்கு பின், காபியில் இருந்து இடைவெளி விட்டு எடுக்கவும்.",
                            "voice_script_en": "Take Orofer-XT after lunch.",
                            "voice_script_ta": "மதிய உணவுக்குப் பிறகு எடுத்துக்கொள்ளுங்கள்.",
                            "doctor_brief_en": "# Brief\n- Orofer-XT",
                            "patient_questions_en": ["Q1", "Q2", "Q3"],
                            "patient_questions_ta": ["கே1", "கே2", "கே3"],
                        }
                    }
                ),
            )

    sync = FirestoreSyncService(
        settings=Settings(
            _env_file=None,
            google_api_key="",
            local_vault_store_path=str(tmp_path / "vaults.json"),
        )
    )
    progress_events: list[dict] = []

    async def capture_progress(ev: dict) -> None:
        progress_events.append(ev)

    async def execute() -> None:
        result = await run_analysis_pipeline(
            file_bytes=b"fake-image-bytes",
            mime_type="image/jpeg",
            filename="rx.jpg",
            vault_id="vault-mock-adk",
            doc_type="PRESCRIPTION",
            preferred_lang="ta",
            sync_service=sync,
            settings=cfg,
            runner_override=MockParallelRunner(),
            progress_callback=capture_progress,
        )

        assert result.vault_id == "vault-mock-adk"
        assert len(result.medicines) == 1
        assert result.total_monthly_savings_inr == 256.0
        assert any(a.category == "SOUTH_INDIAN_DIET" for a in result.alerts)
        assert result.disclaimer == CLINICAL_SAFETY_DISCLAIMER
        assert len(result.patient_questions_ta) == 3
        assert len(sync.get_recent_audits("vault-mock-adk")) == 1
        assert any(ev["agent"] == "rx_auditor" for ev in progress_events)

    asyncio.run(execute())
