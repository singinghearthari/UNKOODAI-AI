"""Integration tests for FastAPI REST, SSE, and WebSocket endpoints."""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google.adk.events import Event, EventActions
from pytest import MonkeyPatch

from app.agents.live_triage import LiveTriageRelay
from app.config import Settings, get_settings
from app.main import create_app
from app.schemas import (
    CLINICAL_SAFETY_DISCLAIMER,
    DoctorBrief,
    EmergencyProfile,
    LiveTriageMessage,
    PrescriptionAuditResult,
)
from app.services.firestore_sync import FirestoreSyncService, get_firestore_sync_service


def _build_test_client(
    tmp_path: Path,
    *,
    google_api_key: str = "fake-live-key",
    demo_mode: bool = False,
) -> tuple[TestClient, FirestoreSyncService]:
    cfg = Settings(
        _env_file=None,
        google_api_key=google_api_key,
        firebase_service_account_path="",
        local_vault_store_path=str(tmp_path / "vaults.json"),
        cloud_tts_enabled=False,
        demo_mode=demo_mode,
    )
    sync = FirestoreSyncService(settings=cfg)

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: cfg
    app.dependency_overrides[get_firestore_sync_service] = lambda: sync
    return TestClient(app), sync


def _mock_adk_runner_factory(doc_type: str = "PRESCRIPTION"):
    class _FakeRunner:
        def __init__(self, **_kwargs) -> None:  # noqa: ANN003
            pass

        async def run_async(self, *, user_id: str, session_id: str, new_message):  # noqa: ANN001
            is_lab = doc_type == "LAB_REPORT" or "LAB_REPORT" in str(new_message)
            rx_payload = {
                "medicines": []
                if is_lab
                else [
                    {
                        "brand_name": "Orofer-XT",
                        "generic_salt": "Ferrous Ascorbate 100mg + Folic Acid",
                        "dosage": "1 tablet",
                        "schedule_code": "0-1-0",
                        "slots": ["Afternoon"],
                        "meal_instruction": "After Food",
                        "duration_days": 30,
                        "tamil_instruction": "மதிய உணவுக்கு பின் 1 மாத்திரை.",
                        "english_instruction": "Take 1 tablet after lunch.",
                    }
                ],
                "alerts": [],
                "extracted_biomarkers": [
                    {
                        "test_name": "HbA1c",
                        "date": "2026-11-20",
                        "value": 7.4,
                        "unit": "%",
                        "reference_range": "4.0 - 5.6 %",
                        "status": "HIGH",
                    }
                ]
                if is_lab
                else [],
                "raw_summary_en": "Extracted via live ADK runner.",
            }
            analytics_payload = {
                "generic_savings": []
                if is_lab
                else [
                    {
                        "brand_name": "Orofer-XT",
                        "generic_name": "Ferrous Ascorbate + Folic Acid (Jan Aushadhi)",
                        "branded_monthly_inr": 310.0,
                        "jan_aushadhi_monthly_inr": 54.0,
                        "monthly_savings_inr": 256.0,
                        "savings_percent": 82.6,
                        "source_citation": "PMBJP Kendra Catalog",
                        "cdsco_recall_status": "CLEAR",
                    }
                ],
                "total_monthly_savings_inr": 0.0 if is_lab else 256.0,
                "biomarkers": rx_payload["extracted_biomarkers"],
                "biomarker_trends": [],
                "recall_alerts": [],
            }
            vernacular_payload = {
                "summary_en": "Caregiver summary from live Gemini.",
                "summary_ta": "நேரடி Gemini பராமரிப்பாளர் சுருக்கம்.",
                "voice_script_en": "Take medicines as directed.",
                "voice_script_ta": "மருந்துகளை நேரத்திற்கு எடுக்கவும்.",
                "doctor_brief_en": "# Brief\n- Verified via Gemini",
                "patient_questions_en": ["Q1", "Q2", "Q3"],
                "patient_questions_ta": ["கே1", "கே2", "கே3"],
            }
            yield Event(
                author="rx_auditor",
                actions=EventActions(state_delta={"rx_audit_output": rx_payload}),
            )
            yield Event(
                author="analytics_agent",
                actions=EventActions(state_delta={"analytics_output": analytics_payload}),
            )
            yield Event(
                author="vernacular_agent",
                actions=EventActions(state_delta={"vernacular_output": vernacular_payload}),
            )

    return _FakeRunner


def test_health_and_emergency_endpoints(tmp_path: Path) -> None:
    client, sync = _build_test_client(tmp_path)
    with client:
        res = client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["demo_mode"] is False
        assert body["firestore_mode"] == "local_json"
        assert "rx_auditor" in body["agents"]
        assert body["disclaimer"] == CLINICAL_SAFETY_DISCLAIMER

        # Vault starts genuinely empty when DEMO_MODE=false
        empty_vault = client.get("/api/v1/vault/demo-family-vault")
        assert empty_vault.status_code == 200
        assert empty_vault.json()["prescriptions"] == []
        assert empty_vault.json()["profile"] is None

        # Missing token returns 404
        missing = client.get("/api/v1/emergency/nonexistent-token")
        assert missing.status_code == 404

        # Upsert custom profile via POST and query via emergency token + vault snapshot
        custom_profile = EmergencyProfile(
            vault_id="vault-custom-99",
            patient_name="Senthil Kumar",
            age=62,
            blood_group="A+",
            chronic_conditions=["Hypertension"],
            severe_allergies=["Sulfa"],
            active_medications=["Amlodipine 5mg"],
            emergency_contact_name="Priya",
            emergency_contact_phone="+91-98765-43210",
            preferred_language="ta",
            public_token="tok-senthil-0099",
            updated_at="2026-11-27T12:00:00Z",
        )
        upsert_res = client.post(
            "/api/v1/emergency/profile",
            json=custom_profile.model_dump(mode="json"),
        )
        assert upsert_res.status_code == 200
        assert sync.get_emergency_profile_by_token("tok-senthil-0099") is not None
        card_res = client.get("/api/v1/emergency/tok-senthil-0099")
        assert card_res.status_code == 200
        assert card_res.json()["patient_name"] == "Senthil Kumar"


def test_analyze_analyze_stream_and_doctor_brief(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    import app.agents.orchestrator as orchestrator_mod

    monkeypatch.setattr(orchestrator_mod, "Runner", _mock_adk_runner_factory())
    client, _sync = _build_test_client(tmp_path)
    valid_jpeg = b"\xff\xd8\xff\xe0" + b"fake-jpeg-payload"
    valid_png = b"\x89PNG\r\n\x1a\n" + b"fake-png-payload"
    with client:
        # 1. Multipart Rx analysis via live ADK runner
        res = client.post(
            "/api/v1/analyze",
            files={"file": ("rx_sample.jpg", valid_jpeg, "image/jpeg")},
            data={
                "doc_type": "PRESCRIPTION",
                "vault_id": "demo-family-vault",
                "lang": "ta",
            },
        )
        assert res.status_code == 200
        audit = PrescriptionAuditResult.model_validate(res.json())
        assert audit.vault_id == "demo-family-vault"
        assert len(audit.medicines) == 1
        assert audit.total_monthly_savings_inr == 256.0
        assert audit.disclaimer == CLINICAL_SAFETY_DISCLAIMER
        assert any(a.category == "SOUTH_INDIAN_DIET" for a in audit.alerts)

        # Verify mobile/web vault sync endpoints immediately reflect the persisted scan
        vault_state_res = client.get("/api/v1/vault/demo-family-vault")
        assert vault_state_res.status_code == 200
        assert len(vault_state_res.json()["prescriptions"]) == 1

        vault_list_res = client.get("/api/v1/vault/demo-family-vault/prescriptions")
        assert vault_list_res.status_code == 200
        vault_audits = [
            PrescriptionAuditResult.model_validate(item)
            for item in vault_list_res.json()
        ]
        assert any(item.audit_id == audit.audit_id for item in vault_audits)

        # 2. SSE streaming analysis on lab report
        stream_res = client.post(
            "/api/v1/analyze/stream",
            files={"file": ("lab_report.png", valid_png, "image/png")},
            data={
                "doc_type": "LAB_REPORT",
                "vault_id": "demo-family-vault",
                "lang": "en",
            },
        )
        assert stream_res.status_code == 200
        text = stream_res.text
        assert "event: agent_status" in text
        assert "event: complete" in text

        # 3. Doctor brief POST + GET
        brief_res = client.post(
            "/api/v1/doctor-brief",
            json={
                "vault_id": "demo-family-vault",
                "period_days": 90,
                "preferred_lang": "ta",
            },
        )
        assert brief_res.status_code == 200
        brief = DoctorBrief.model_validate(brief_res.json())
        assert len(brief.questions_en) == 3
        assert len(brief.questions_ta) == 3
        assert brief.disclaimer == CLINICAL_SAFETY_DISCLAIMER
        assert len(brief.biomarker_trends) >= 1

        get_brief_res = client.get("/api/v1/vault/demo-family-vault/brief?days=90")
        assert get_brief_res.status_code == 200


def test_live_mode_returns_explicit_http_errors_without_mock_fallback(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    import app.agents.orchestrator as orchestrator_mod

    valid_jpeg = b"\xff\xd8\xff\xe0" + b"fake-jpeg-payload"

    # 1. Missing GOOGLE_API_KEY in live mode -> HTTP 422 JSON error (never mock fallback)
    no_key_client, _sync = _build_test_client(tmp_path, google_api_key="", demo_mode=False)
    with no_key_client:
        res_422 = no_key_client.post(
            "/api/v1/analyze",
            files={"file": ("rx.jpg", valid_jpeg, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "v1", "lang": "en"},
        )
        assert res_422.status_code == 422
        assert "GOOGLE_API_KEY" in res_422.json()["detail"]

        # Stream endpoint also fails fast with 422 when key is absent in live mode
        stream_422 = no_key_client.post(
            "/api/v1/analyze/stream",
            files={"file": ("rx.jpg", valid_jpeg, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "v1", "lang": "en"},
        )
        assert stream_422.status_code == 422

        # WebSocket rejects with ERROR message instead of offline demo loop
        with no_key_client.websocket_connect("/ws/v1/live-triage?vault_id=v1&lang=en") as ws:
            err_msg = LiveTriageMessage.model_validate_json(ws.receive_text())
            assert err_msg.message_type == "ERROR"
            assert "GOOGLE_API_KEY" in (err_msg.text or "")

    # 2. Upstream Gemini API exception -> HTTP 500 JSON error (never swallowed into mock data)
    class FailingRunner:
        def __init__(self, **_kwargs) -> None:  # noqa: ANN003
            pass

        async def run_async(self, **_kwargs):  # noqa: ANN003
            raise RuntimeError("Upstream Gemini API 404 model not found")
            if False:
                yield None

    monkeypatch.setattr(orchestrator_mod, "Runner", FailingRunner)
    live_client, _sync2 = _build_test_client(tmp_path, google_api_key="real-looking-key")
    with live_client:
        res_500 = live_client.post(
            "/api/v1/analyze",
            files={"file": ("rx.jpg", valid_jpeg, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "v1", "lang": "en"},
        )
        assert res_500.status_code == 500
        assert "Upstream Gemini API 404 model not found" in res_500.json()["detail"]


def test_upload_validation_rate_limiting_and_timeout_hardening(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    import app.agents.orchestrator as orchestrator_mod
    from app.agents.orchestrator import PipelineTimeoutError, run_analysis_pipeline
    from app.security import SlidingWindowRateLimiter

    monkeypatch.setattr(orchestrator_mod, "Runner", _mock_adk_runner_factory())
    client, _sync = _build_test_client(tmp_path)
    valid_jpeg = b"\xff\xd8\xff\xe0" + b"0" * 32

    with client:
        # 1. Invalid magic bytes / unsupported format -> 415
        bad_type = client.post(
            "/api/v1/analyze",
            files={"file": ("malware.exe", b"MZ\x90\x00not-an-image", "application/octet-stream")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "demo-family-vault", "lang": "en"},
        )
        assert bad_type.status_code == 415

        spoofed_jpg = client.post(
            "/api/v1/analyze",
            files={"file": ("fake.jpg", b"<html>not jpeg</html>", "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "demo-family-vault", "lang": "en"},
        )
        assert spoofed_jpg.status_code == 415

        # 2. Exceeding 10 MB limit -> 413
        oversized = b"\xff\xd8\xff\xe0" + (b"A" * (10 * 1024 * 1024 + 8))
        too_large = client.post(
            "/api/v1/analyze",
            files={"file": ("huge.jpg", oversized, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "demo-family-vault", "lang": "en"},
        )
        assert too_large.status_code == 413

        # 3. Rate limiting -> 429
        tight_limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0)
        client.app.dependency_overrides[client.app.state.get_rate_limiter_dep] = lambda: tight_limiter
        assert client.post(
            "/api/v1/analyze",
            files={"file": ("ok1.jpg", valid_jpeg, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "demo-family-vault", "lang": "en"},
        ).status_code == 200
        assert client.post(
            "/api/v1/analyze",
            files={"file": ("ok2.jpg", valid_jpeg, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "demo-family-vault", "lang": "en"},
        ).status_code == 200
        limited = client.post(
            "/api/v1/analyze",
            files={"file": ("ok3.jpg", valid_jpeg, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "demo-family-vault", "lang": "en"},
        )
        assert limited.status_code == 429
        assert "Retry-After" in limited.headers

    # 4. Orchestrator timeout -> PipelineTimeoutError
    class SlowRunner:
        async def run_async(self, *, user_id: str, session_id: str, new_message):  # noqa: ANN001
            await asyncio.sleep(0.5)
            if False:
                yield None

    slow_cfg = Settings(
        _env_file=None,
        google_api_key="fake-key",
        pipeline_timeout_seconds=0.05,
        cloud_tts_enabled=False,
    )
    sync = FirestoreSyncService(
        settings=Settings(
            _env_file=None,
            google_api_key="",
            local_vault_store_path=str(tmp_path / "timeout_vaults.json"),
        )
    )
    raised_timeout = False
    try:
        asyncio.run(
            run_analysis_pipeline(
                file_bytes=valid_jpeg,
                mime_type="image/jpeg",
                filename="slow.jpg",
                vault_id="demo-family-vault",
                doc_type="PRESCRIPTION",
                preferred_lang="ta",
                sync_service=sync,
                settings=slow_cfg,
                runner_override=SlowRunner(),
            )
        )
    except PipelineTimeoutError:
        raised_timeout = True
    assert raised_timeout is True


def test_websocket_live_triage_explicit_demo_and_mocked_gemini_live(tmp_path: Path) -> None:
    client, _sync = _build_test_client(tmp_path, google_api_key="", demo_mode=True)
    with client:
        with client.websocket_connect("/ws/v1/live-triage?vault_id=demo-family-vault&lang=ta") as ws:
            status_msg = LiveTriageMessage.model_validate_json(ws.receive_text())
            assert status_msg.message_type == "SESSION_STATUS"
            assert status_msg.disclaimer == CLINICAL_SAFETY_DISCLAIMER

            frame_payload = {
                "message_type": "VIDEO_FRAME",
                "image_base64": base64.b64encode(b"jpeg-frame").decode("ascii"),
                "mime_type": "image/jpeg",
                "language": "ta",
            }
            ws.send_text(json.dumps(frame_payload))
            reply = LiveTriageMessage.model_validate_json(ws.receive_text())
            assert reply.message_type == "TRIAGE_RESPONSE"
            assert reply.disclaimer == CLINICAL_SAFETY_DISCLAIMER


def test_live_triage_relay_with_mocked_gemini_live_session(tmp_path: Path) -> None:
    """Verify LiveTriageRelay bridges frames/audio to Gemini Live and streams structured responses."""
    import asyncio

    sent_inputs: list[dict] = []

    class FakeAsyncSession:
        def __init__(self) -> None:
            self._frame_received = asyncio.Event()
            self._emitted = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):  # noqa: ANN001
            return False

        async def send_realtime_input(self, **kwargs):  # noqa: ANN003
            sent_inputs.append({"kind": "realtime", **kwargs})
            self._frame_received.set()

        async def send_client_content(self, **kwargs):  # noqa: ANN003
            sent_inputs.append({"kind": "content", **kwargs})
            self._frame_received.set()

        async def receive(self):
            await self._frame_received.wait()
            if self._emitted:
                await asyncio.sleep(0.2)
                return
            self._emitted = True
            part_text = SimpleNamespace(
                text="Glycomet-GP 1 EXP: 01/2025 B.No: B1234 — Warning: expired!",
                inline_data=None,
            )
            part_audio = SimpleNamespace(
                text=None,
                inline_data=SimpleNamespace(data=b"\x00\x01", mime_type="audio/pcm;rate=24000"),
            )
            yield SimpleNamespace(
                server_content=SimpleNamespace(
                    turn_complete=True,
                    model_turn=SimpleNamespace(parts=[part_text, part_audio]),
                )
            )

    class FakeGenAiClient:
        def __init__(self) -> None:
            self.aio = SimpleNamespace(
                live=SimpleNamespace(connect=lambda **_kwargs: FakeAsyncSession())
            )

    class FakeWebSocket:
        def __init__(self) -> None:
            self.sent: list[str] = []
            self._frame_sent = False

        async def accept(self) -> None:
            return None

        async def receive(self) -> dict:
            if not self._frame_sent:
                self._frame_sent = True
                return {
                    "type": "websocket.receive",
                    "text": json.dumps(
                        {
                            "message_type": "VIDEO_FRAME",
                            "image_base64": base64.b64encode(b"jpg").decode("ascii"),
                            "mime_type": "image/jpeg",
                        }
                    ),
                }
            await asyncio.sleep(0.05)
            return {"type": "websocket.disconnect"}

        async def send_text(self, data: str) -> None:
            self.sent.append(data)

    cfg = Settings(_env_file=None, google_api_key="fake-live-key")
    sync = FirestoreSyncService(
        settings=Settings(
            _env_file=None,
            google_api_key="",
            local_vault_store_path=str(tmp_path / "live_vaults.json"),
        )
    )
    relay = LiveTriageRelay(
        settings=cfg,
        sync_service=sync,
        genai_client_factory=lambda _k: FakeGenAiClient(),
    )

    ws = FakeWebSocket()
    asyncio.run(relay.handle_websocket(ws, vault_id="demo-family-vault", language="ta"))  # type: ignore[arg-type]

    assert len(sent_inputs) == 1
    assert "video" in sent_inputs[0]
    messages = [LiveTriageMessage.model_validate_json(raw) for raw in ws.sent]
    assert messages[0].message_type == "SESSION_STATUS"
    assert messages[0].type == "status"
    assert messages[0].state == "connected"
    assert any(m.message_type == "SAFETY_ALERT" for m in messages)
    alert_msg = next(m for m in messages if m.message_type == "SAFETY_ALERT")
    assert alert_msg.expiry_date == "01/2025"
    assert alert_msg.batch_number == "B1234"
    assert alert_msg.audio_base64 is not None
    assert alert_msg.disclaimer == CLINICAL_SAFETY_DISCLAIMER


def test_live_triage_ping_pong_throttling_and_multimodal_fallback(tmp_path: Path) -> None:
    """Verify immediate handshake, ping/pong, 2fps throttling, and Gemini 2.5 Flash fallback."""

    class FailingLiveConnect:
        async def __aenter__(self):
            raise TimeoutError("Upstream Live API connect timeout")

        async def __aexit__(self, exc_type, exc, tb):  # noqa: ANN001
            return False

    generated_calls: list[str] = []

    class FakeModels:
        async def generate_content(self, *, model: str, **_kwargs):  # noqa: ANN003
            generated_calls.append(model)
            return SimpleNamespace(
                text="Orofer-XT EXP: 11/2027 B.No: A4567 — Space 2h from morning filter coffee."
            )

    class FakeGenAiClient:
        def __init__(self) -> None:
            self.aio = SimpleNamespace(
                live=SimpleNamespace(connect=lambda **_kwargs: FailingLiveConnect()),
                models=FakeModels(),
            )

    class InteractiveFakeWs:
        def __init__(self) -> None:
            self.sent: list[str] = []
            self._queue: list[dict] = [
                {"type": "websocket.receive", "text": json.dumps({"type": "ping"})},
                {
                    "type": "websocket.receive",
                    "text": json.dumps(
                        {
                            "message_type": "VIDEO_FRAME",
                            "image_base64": base64.b64encode(b"frame1").decode("ascii"),
                            "mime_type": "image/jpeg",
                        }
                    ),
                },
                {
                    "type": "websocket.receive",
                    "text": json.dumps(
                        {
                            "message_type": "VIDEO_FRAME",
                            "image_base64": base64.b64encode(b"frame2-throttled").decode("ascii"),
                            "mime_type": "image/jpeg",
                        }
                    ),
                },
                {"type": "websocket.disconnect"},
            ]

        async def accept(self) -> None:
            return None

        async def receive(self) -> dict:
            if self._queue:
                return self._queue.pop(0)
            return {"type": "websocket.disconnect"}

        async def send_text(self, data: str) -> None:
            self.sent.append(data)

    cfg = Settings(
        _env_file=None,
        google_api_key="fake-live-key",
        gemini_fallback_text_model="gemini-2.5-flash",
    )
    sync = FirestoreSyncService(
        settings=Settings(
            _env_file=None,
            google_api_key="",
            local_vault_store_path=str(tmp_path / "fallback_vaults.json"),
        )
    )
    relay = LiveTriageRelay(
        settings=cfg,
        sync_service=sync,
        genai_client_factory=lambda _k: FakeGenAiClient(),
        min_frame_interval_seconds=0.5,
    )

    ws = InteractiveFakeWs()
    asyncio.run(relay.handle_websocket(ws, vault_id="demo-family-vault", language="en"))  # type: ignore[arg-type]

    messages = [LiveTriageMessage.model_validate_json(raw) for raw in ws.sent]
    assert messages[0].type == "status"
    assert messages[0].state == "connected"
    assert messages[1].state == "fallback_multimodal"
    assert any(m.type == "pong" for m in messages)
    assert len(generated_calls) == 1  # second frame within 0.5s was gracefully throttled
    assert generated_calls[0] == "gemini-2.5-flash"
    triage_replies = [m for m in messages if m.message_type == "TRIAGE_RESPONSE"]
    assert len(triage_replies) == 1
    assert triage_replies[0].expiry_date == "11/2027"
    assert triage_replies[0].batch_number == "A4567"


def test_http_live_triage_frame_fallback_and_timings(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    import app.agents.orchestrator as orchestrator_mod

    monkeypatch.setattr(orchestrator_mod, "Runner", _mock_adk_runner_factory())
    client, _sync = _build_test_client(tmp_path)
    valid_jpeg = b"\xff\xd8\xff\xe0" + b"fake-jpeg-payload"

    with client:
        res = client.post(
            "/api/v1/analyze",
            files={"file": ("rx_timing.jpg", valid_jpeg, "image/jpeg")},
            data={"doc_type": "PRESCRIPTION", "vault_id": "demo-family-vault", "lang": "ta"},
        )
        assert res.status_code == 200
        audit = PrescriptionAuditResult.model_validate(res.json())
        assert audit.duration_ms >= 1
        assert "synthesizer" in audit.agent_timings

        async def _fake_eval(self, **_kwargs):  # noqa: ANN001, ANN003
            return LiveTriageMessage(
                message_id="fb-http-1",
                vault_id="demo-family-vault",
                timestamp="2026-12-02T15:00:00Z",
                direction="SERVER_TO_CLIENT",
                message_type="TRIAGE_RESPONSE",
                type="triage",
                state="fallback_multimodal",
                language="en",
                text="Telma 40 detected. Take after breakfast.",
                detected_medicine="Telma 40",
                is_final=True,
                disclaimer=CLINICAL_SAFETY_DISCLAIMER,
            )

        monkeypatch.setattr(LiveTriageRelay, "evaluate_single_frame", _fake_eval)
        http_res = client.post(
            "/api/v1/live-triage/frame",
            json={
                "vault_id": "demo-family-vault",
                "language": "en",
                "image_base64": base64.b64encode(valid_jpeg).decode("ascii"),
                "mime_type": "image/jpeg",
            },
        )
        assert http_res.status_code == 200
        frame_msg = LiveTriageMessage.model_validate(http_res.json())
        assert frame_msg.state == "fallback_multimodal"
        assert frame_msg.detected_medicine == "Telma 40"
