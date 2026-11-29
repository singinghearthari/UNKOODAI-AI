"""Integration tests for FastAPI REST, SSE, and WebSocket endpoints."""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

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


def _build_test_client() -> tuple[TestClient, FirestoreSyncService]:
    cfg = Settings(
        _env_file=None,
        google_api_key="",
        firebase_service_account_path="",
        cloud_tts_enabled=False,
    )
    sync = FirestoreSyncService(settings=cfg)
    sync.seed_demo_vault("demo-family-vault")

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: cfg
    app.dependency_overrides[get_firestore_sync_service] = lambda: sync
    return TestClient(app), sync


def test_health_and_emergency_endpoints() -> None:
    client, sync = _build_test_client()
    with client:
        res = client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert "rx_auditor" in body["agents"]
        assert body["disclaimer"] == CLINICAL_SAFETY_DISCLAIMER

        # Emergency card lookup for seeded demo token
        card_res = client.get("/api/v1/emergency/unkooda-demo-emergency-token")
        assert card_res.status_code == 200
        card = EmergencyProfile.model_validate(card_res.json())
        assert card.blood_group == "O+"
        assert "Penicillin" in card.severe_allergies

        # Missing token returns 404
        missing = client.get("/api/v1/emergency/nonexistent-token")
        assert missing.status_code == 404

        # Upsert custom profile via POST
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


def test_analyze_analyze_stream_and_doctor_brief() -> None:
    client, _sync = _build_test_client()
    valid_jpeg = b"\xff\xd8\xff\xe0" + b"fake-jpeg-payload"
    valid_png = b"\x89PNG\r\n\x1a\n" + b"fake-png-payload"
    with client:
        # 1. Multipart Rx analysis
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
        assert len(audit.medicines) >= 1
        assert audit.total_monthly_savings_inr > 0
        assert audit.disclaimer == CLINICAL_SAFETY_DISCLAIMER
        assert any(a.category == "SOUTH_INDIAN_DIET" for a in audit.alerts)

        # Verify mobile/web vault sync feed endpoint immediately reflects the uploaded scan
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


def test_upload_validation_rate_limiting_and_timeout_hardening() -> None:
    from app.agents.orchestrator import PipelineTimeoutError, run_analysis_pipeline
    from app.security import SlidingWindowRateLimiter
    import asyncio

    client, _sync = _build_test_client()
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
    sync = FirestoreSyncService(settings=Settings(_env_file=None, google_api_key=""))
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


def test_websocket_live_triage_offline_and_mocked_gemini_live() -> None:
    client, _sync = _build_test_client()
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


def test_live_triage_relay_with_mocked_gemini_live_session() -> None:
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
    sync = FirestoreSyncService(settings=Settings(_env_file=None, google_api_key=""))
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
    assert any(m.message_type == "SAFETY_ALERT" for m in messages)
    alert_msg = next(m for m in messages if m.message_type == "SAFETY_ALERT")
    assert alert_msg.expiry_date == "01/2025"
    assert alert_msg.batch_number == "B1234"
    assert alert_msg.audio_base64 is not None
    assert alert_msg.disclaimer == CLINICAL_SAFETY_DISCLAIMER
