"""Unit tests for Settings configuration, schemas, and FirestoreSyncService."""

from __future__ import annotations

from pathlib import Path

from app.config import ROOT_ENV_PATH, Settings
from app.schemas import (
    CLINICAL_SAFETY_DISCLAIMER,
    BiomarkerPoint,
    DoctorBrief,
    EmergencyProfile,
    MedicineItem,
    PrescriptionAuditResult,
)
from app.services.firestore_sync import FirestoreSyncService


def test_settings_parses_cors_and_flags(tmp_path: Path) -> None:
    cred_file = tmp_path / "dummy-firebase-adminsdk.json"
    cred_file.write_text("{}", encoding="utf-8")

    cfg = Settings(
        _env_file=None,
        google_api_key="test-key-123",
        cors_allow_origins="http://localhost:3000, https://unkooda.example.com",
        firebase_service_account_path=str(cred_file),
    )

    assert cfg.has_google_api_key is True
    assert cfg.has_firebase_credentials is True
    assert cfg.cors_origins_list == [
        "http://localhost:3000",
        "https://unkooda.example.com",
    ]
    assert cfg.gemini_text_model
    assert cfg.gemini_live_model
    assert cfg.demo_mode is False
    assert ROOT_ENV_PATH == Path(__file__).resolve().parents[2] / ".env"


def test_settings_resolves_root_env_aliases(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "GOOGLE_API_KEY=alias-key-456",
                "GEMINI_MODEL_FAST=gemini-3.5-flash",
                "GEMINI_MODEL_LIVE=gemini-3.5-flash-live",
                "CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000",
                "DEMO_MODE=false",
            ]
        ),
        encoding="utf-8",
    )

    cfg = Settings(_env_file=str(env_file))
    assert cfg.has_google_api_key is True
    assert cfg.gemini_text_model == "gemini-3.5-flash"
    assert cfg.gemini_live_model == "gemini-3.5-flash-live"
    assert cfg.demo_mode is False
    assert cfg.cors_origins_list == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


def test_settings_validate_startup_logs_warning_when_key_missing(caplog) -> None:  # noqa: ANN001
    cfg = Settings(_env_file=None, google_api_key="")
    with caplog.at_level("WARNING"):
        ok = cfg.validate_startup()
    assert ok is False
    assert any("GOOGLE_API_KEY is missing" in rec.message for rec in caplog.records)


def test_schemas_enforce_clinical_safety_disclaimer() -> None:
    audit = PrescriptionAuditResult(
        audit_id="audit-1",
        vault_id="vault-1",
        created_at="2026-11-27T10:00:00Z",
        doctor_brief_en="Brief",
    )
    brief = DoctorBrief(
        brief_id="brief-1",
        vault_id="vault-1",
        generated_at="2026-11-27T10:00:00Z",
        patient_summary="Summary",
        brief_markdown="# Brief",
    )

    assert audit.disclaimer == CLINICAL_SAFETY_DISCLAIMER
    assert brief.disclaimer == CLINICAL_SAFETY_DISCLAIMER


def test_firestore_sync_persistent_json_roundtrip(tmp_path: Path) -> None:
    store_file = tmp_path / "vaults.json"
    cfg = Settings(
        _env_file=None,
        google_api_key="",
        firebase_service_account_path="",
        local_vault_store_path=str(store_file),
    )
    sync = FirestoreSyncService(settings=cfg)
    assert sync.is_mock_mode is True

    profile = EmergencyProfile(
        vault_id="vault-erode-test",
        patient_name="Lakshmi Narayanan",
        age=71,
        blood_group="B+",
        chronic_conditions=["Diabetes"],
        severe_allergies=["Penicillin"],
        active_medications=["Metformin 500mg"],
        emergency_contact_name="Arun",
        emergency_contact_phone="+91-90000-00001",
        preferred_language="ta",
        public_token="tok-lakshmi-1234567890",
        updated_at="2026-11-27T10:00:00Z",
    )
    saved_profile = sync.upsert_emergency_profile(profile)
    assert saved_profile.public_token == "tok-lakshmi-1234567890"

    fetched_by_token = sync.get_emergency_profile_by_token("tok-lakshmi-1234567890")
    assert fetched_by_token is not None
    assert fetched_by_token.patient_name == "Lakshmi Narayanan"

    audit = PrescriptionAuditResult(
        audit_id="audit-test-1",
        vault_id="vault-erode-test",
        created_at="2026-11-27T11:00:00Z",
        medicines=[
            MedicineItem(
                brand_name="Telma 40",
                generic_salt="Telmisartan 40mg",
                dosage="1 tablet",
                schedule_code="1-0-0",
                slots=["Morning"],
                meal_instruction="After Food",
                duration_days=30,
                tamil_instruction="காலை உணவுக்கு பின் 1 மாத்திரை.",
                english_instruction="Take 1 tablet after breakfast.",
            )
        ],
        biomarkers=[
            BiomarkerPoint(
                test_name="HbA1c",
                date="2026-11-20",
                value=7.2,
                unit="%",
                reference_range="4.0 - 5.6 %",
                status="HIGH",
            )
        ],
        doctor_brief_en="# Clinical Brief",
    )
    sync.save_audit_result(audit)
    assert store_file.is_file()

    # Re-create service pointing to the same JSON store to verify disk persistence
    reloaded = FirestoreSyncService(settings=cfg)
    snapshot = reloaded.get_vault_state("vault-erode-test")
    assert snapshot["storage_mode"] == "local_json"
    assert len(snapshot["prescriptions"]) == 1
    assert snapshot["profile"]["patient_name"] == "Lakshmi Narayanan"

    ctx = reloaded.get_vault_context("vault-erode-test")
    assert ctx["severe_allergies"] == ["Penicillin"]
    assert any(m.brand_name == "Telma 40" for m in ctx["active_medications"])
    assert len(ctx["biomarker_history"]) == 1
