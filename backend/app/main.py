"""UNKOODA AI FastAPI + Google ADK REST & WebSocket Application."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agents.analytics import compute_biomarker_trends
from app.agents.live_triage import LiveTriageRelay
from app.agents.orchestrator import (
    PipelineConfigurationError,
    PipelineExecutionError,
    PipelineTimeoutError,
    run_analysis_pipeline,
)
from app.agents.rx_auditor import deduplicate_alerts
from app.agents.vernacular import build_doctor_brief_document
from app.config import Settings, get_settings
from app.schemas import (
    CLINICAL_SAFETY_DISCLAIMER,
    DoctorBrief,
    DocumentSourceType,
    EmergencyProfile,
    LanguageCode,
    LiveTriageMessage,
    MedicineItem,
    PrescriptionAuditResult,
    SafetyAlert,
)
from app.security import (
    SlidingWindowRateLimiter,
    extract_client_ip,
    validate_uploaded_document,
)
from app.services.firestore_sync import FirestoreSyncService, get_firestore_sync_service

logger = logging.getLogger(__name__)


class DoctorBriefRequest(BaseModel):
    """Request payload for synthesizing a longitudinal 1-page physician brief."""

    vault_id: str = Field(default="demo-family-vault")
    period_days: int = Field(default=90, ge=1, le=3650)
    preferred_lang: LanguageCode = Field(default="ta")


class LiveTriageFrameRequest(BaseModel):
    """HTTP fallback request payload for single-frame/text camera triage."""

    vault_id: str = Field(default="demo-family-vault")
    language: LanguageCode = Field(default="ta")
    image_base64: str | None = None
    mime_type: str | None = "image/jpeg"
    text: str | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize settings, validate startup key, and seed demo vault only if DEMO_MODE=true."""
    settings_fn = app.dependency_overrides.get(get_settings, get_settings)
    sync_fn = app.dependency_overrides.get(
        get_firestore_sync_service, get_firestore_sync_service
    )
    settings = settings_fn()
    settings.validate_startup()
    sync_service = sync_fn()
    if settings.demo_mode and sync_service.is_mock_mode:
        sync_service.seed_demo_vault(settings.default_vault_id)
    logger.info(
        "UNKOODA AI backend started (env=%s, demo_mode=%s, gemini_key=%s, gemini_model=%s, local_json=%s)",
        settings.app_env,
        settings.demo_mode,
        settings.has_google_api_key,
        settings.gemini_text_model,
        sync_service.is_mock_mode,
    )
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    rate_limiter = SlidingWindowRateLimiter(
        max_requests=settings.rate_limit_requests_per_minute,
        window_seconds=60.0,
    )

    def get_rate_limiter() -> SlidingWindowRateLimiter:
        return rate_limiter

    def enforce_rate_limit(
        request: Request,
        limiter: SlidingWindowRateLimiter = Depends(get_rate_limiter),
    ) -> None:
        limiter.check_or_raise(extract_client_ip(request))

    app = FastAPI(
        title="UNKOODA AI Backend",
        description=(
            "Bilingual (Tamil & English) multi-agent clinical and prescription guardian "
            "powered by Google ADK, Gemini Multimodal Live API, Search Grounding, Code Execution, "
            "and Cloud Firestore."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.rate_limiter = rate_limiter
    app.state.get_rate_limiter_dep = get_rate_limiter

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    @app.get("/api/v1/health")
    async def health_check(
        cfg: Settings = Depends(get_settings),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "unkooda-ai-backend",
            "agents": ["rx_auditor", "analytics", "vernacular", "live_triage"],
            "demo_mode": cfg.demo_mode,
            "gemini_configured": cfg.has_google_api_key,
            "gemini_model": cfg.gemini_text_model,
            "gemini_live_model": cfg.gemini_live_model,
            "firestore_mode": "local_json" if sync_service.is_mock_mode else "cloud_firestore",
            "max_upload_mb": round(cfg.max_upload_size_bytes / (1024 * 1024), 1),
            "disclaimer": CLINICAL_SAFETY_DISCLAIMER,
        }

    @app.post("/api/v1/analyze", response_model=PrescriptionAuditResult)
    async def analyze_document(
        _rate_ok: None = Depends(enforce_rate_limit),
        file: UploadFile = File(...),
        doc_type: DocumentSourceType = Form("PRESCRIPTION"),
        vault_id: str = Form("demo-family-vault"),
        lang: LanguageCode = Form("ta"),
        demo_mode: bool | None = Form(None),
        cfg: Settings = Depends(get_settings),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> PrescriptionAuditResult:
        file_bytes = await file.read(cfg.max_upload_size_bytes + 1)
        verified_mime = validate_uploaded_document(
            file_bytes=file_bytes,
            content_type=file.content_type,
            filename=file.filename,
            max_bytes=cfg.max_upload_size_bytes,
        )

        try:
            return await run_analysis_pipeline(
                file_bytes=file_bytes,
                mime_type=verified_mime,
                filename=file.filename or "upload.jpg",
                vault_id=vault_id,
                doc_type=doc_type,
                preferred_lang=lang,
                sync_service=sync_service,
                settings=cfg,
                demo_mode=demo_mode,
            )
        except PipelineConfigurationError as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc
        except PipelineTimeoutError as exc:
            raise HTTPException(
                status_code=504,
                detail=f"{exc} (பகுப்பாய்வு நேரம் முடிந்தது; மீண்டும் முயற்சிக்கவும்.)",
            ) from exc
        except PipelineExecutionError as exc:
            raise HTTPException(
                status_code=500,
                detail=str(exc),
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Gemini response validation failed: {exc}",
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected error during /api/v1/analyze")
            raise HTTPException(
                status_code=500,
                detail=f"Gemini pipeline error: {exc}",
            ) from exc

    @app.post("/api/v1/analyze/stream")
    async def analyze_document_stream(
        _rate_ok: None = Depends(enforce_rate_limit),
        file: UploadFile = File(...),
        doc_type: DocumentSourceType = Form("PRESCRIPTION"),
        vault_id: str = Form("demo-family-vault"),
        lang: LanguageCode = Form("ta"),
        demo_mode: bool | None = Form(None),
        cfg: Settings = Depends(get_settings),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> StreamingResponse:
        file_bytes = await file.read(cfg.max_upload_size_bytes + 1)
        verified_mime = validate_uploaded_document(
            file_bytes=file_bytes,
            content_type=file.content_type,
            filename=file.filename,
            max_bytes=cfg.max_upload_size_bytes,
        )
        if not cfg.demo_mode and not cfg.has_google_api_key:
            raise HTTPException(
                status_code=422,
                detail=(
                    "GOOGLE_API_KEY is missing in root .env and DEMO_MODE is false. "
                    "Set a valid GOOGLE_API_KEY before running live document analysis."
                ),
            )
        filename = file.filename or "upload.jpg"

        async def event_generator() -> AsyncIterator[str]:
            queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

            async def on_progress(payload: dict[str, Any]) -> None:
                await queue.put({"event": "agent_status", "data": payload})

            async def run_job() -> None:
                try:
                    result = await run_analysis_pipeline(
                        file_bytes=file_bytes,
                        mime_type=verified_mime,
                        filename=filename,
                        vault_id=vault_id,
                        doc_type=doc_type,
                        preferred_lang=lang,
                        sync_service=sync_service,
                        settings=cfg,
                        progress_callback=on_progress,
                        demo_mode=demo_mode,
                    )
                    await queue.put(
                        {
                            "event": "complete",
                            "data": result.model_dump(mode="json"),
                        }
                    )
                except PipelineTimeoutError as exc:
                    await queue.put(
                        {
                            "event": "error",
                            "data": {
                                "detail": f"{exc}",
                                "detail_ta": "பகுப்பாய்வு நேரம் முடிந்தது; மீண்டும் முயற்சிக்கவும்.",
                            },
                        }
                    )
                except Exception as exc:
                    await queue.put(
                        {
                            "event": "error",
                            "data": {
                                "detail": str(exc),
                                "detail_ta": "ஆவணத்தை பகுப்பாய்வு செய்வதில் பிழை ஏற்பட்டது.",
                            },
                        }
                    )
                finally:
                    await queue.put(None)

            task = asyncio.create_task(run_job())
            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    event_name = item["event"]
                    serialized = json.dumps(item["data"], ensure_ascii=False)
                    yield f"event: {event_name}\ndata: {serialized}\n\n"
            finally:
                if not task.done():
                    task.cancel()

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    @app.get("/api/v1/vault/{vault_id}")
    async def get_vault_state_endpoint(
        vault_id: str,
        days: int = Query(default=180, ge=1, le=3650),
        _rate_ok: None = Depends(enforce_rate_limit),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> dict[str, Any]:
        return sync_service.get_vault_state(vault_id, days=days)

    @app.get("/api/v1/vault/{vault_id}/prescriptions", response_model=list[PrescriptionAuditResult])
    async def list_vault_prescriptions(
        vault_id: str,
        days: int = Query(default=180, ge=1, le=3650),
        _rate_ok: None = Depends(enforce_rate_limit),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> list[PrescriptionAuditResult]:
        return sync_service.get_recent_audits(vault_id, days=days)

    @app.post("/api/v1/doctor-brief", response_model=DoctorBrief)
    async def generate_doctor_brief(
        payload: DoctorBriefRequest,
        _rate_ok: None = Depends(enforce_rate_limit),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> DoctorBrief:
        return _build_brief_from_vault(
            vault_id=payload.vault_id,
            period_days=payload.period_days,
            sync_service=sync_service,
        )

    @app.get("/api/v1/vault/{vault_id}/brief", response_model=DoctorBrief)
    async def get_vault_doctor_brief(
        vault_id: str,
        days: int = Query(default=90, ge=1, le=3650),
        _rate_ok: None = Depends(enforce_rate_limit),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> DoctorBrief:
        return _build_brief_from_vault(
            vault_id=vault_id,
            period_days=days,
            sync_service=sync_service,
        )

    @app.get("/api/v1/emergency/{token}", response_model=EmergencyProfile)
    async def get_emergency_card(
        token: str,
        _rate_ok: None = Depends(enforce_rate_limit),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> EmergencyProfile:
        profile = sync_service.get_emergency_profile_by_token(token)
        if profile is None:
            raise HTTPException(
                status_code=404,
                detail="Emergency medical pass not found for the provided token.",
            )
        return profile

    @app.post("/api/v1/emergency/profile", response_model=EmergencyProfile)
    async def upsert_emergency_card(
        profile: EmergencyProfile,
        _rate_ok: None = Depends(enforce_rate_limit),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> EmergencyProfile:
        return sync_service.upsert_emergency_profile(profile)

    @app.post("/api/v1/live-triage/frame", response_model=LiveTriageMessage)
    async def live_triage_frame_http(
        payload: LiveTriageFrameRequest,
        _rate_ok: None = Depends(enforce_rate_limit),
        cfg: Settings = Depends(get_settings),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> LiveTriageMessage:
        if not cfg.has_google_api_key and not cfg.demo_mode:
            raise HTTPException(
                status_code=422,
                detail="GOOGLE_API_KEY is not configured in root .env and DEMO_MODE is false.",
            )
        img_bytes = (
            base64.b64decode(payload.image_base64)
            if payload.image_base64
            else None
        )
        relay = LiveTriageRelay(settings=cfg, sync_service=sync_service)
        try:
            return await relay.evaluate_single_frame(
                vault_id=payload.vault_id,
                language=payload.language,
                image_bytes=img_bytes,
                mime_type=payload.mime_type or "image/jpeg",
                text_query=payload.text,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("HTTP live triage frame fallback failed")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.websocket("/ws/v1/live-triage")
    async def live_triage_ws(
        websocket: WebSocket,
        vault_id: str = Query(default="demo-family-vault"),
        lang: LanguageCode = Query(default="ta"),
        cfg: Settings = Depends(get_settings),
        sync_service: FirestoreSyncService = Depends(get_firestore_sync_service),
    ) -> None:
        relay = LiveTriageRelay(
            settings=cfg,
            sync_service=sync_service,
        )
        await relay.handle_websocket(websocket, vault_id=vault_id, language=lang)

    return app


def _build_brief_from_vault(
    *,
    vault_id: str,
    period_days: int,
    sync_service: FirestoreSyncService,
) -> DoctorBrief:
    vault_ctx = sync_service.get_vault_context(vault_id)
    profile = vault_ctx.get("profile")
    patient_name = profile.patient_name if profile else "Family Member"
    recent_audits = sync_service.get_recent_audits(vault_id, days=period_days)
    biomarker_history = sync_service.get_biomarker_history(vault_id, days=period_days)

    meds: list[MedicineItem] = []
    seen_meds: set[str] = set()
    all_alerts: list[SafetyAlert] = []
    total_savings = 0.0

    for audit in recent_audits:
        for med in audit.medicines:
            key = f"{med.brand_name.lower()}|{med.dosage.lower()}"
            if key not in seen_meds:
                seen_meds.add(key)
                meds.append(med)
        all_alerts.extend(audit.alerts)
        total_savings = max(total_savings, audit.total_monthly_savings_inr)

    trends = compute_biomarker_trends(biomarker_history)
    latest_q_en = recent_audits[0].patient_questions_en if recent_audits else None
    latest_q_ta = recent_audits[0].patient_questions_ta if recent_audits else None

    return build_doctor_brief_document(
        vault_id=vault_id,
        patient_name=patient_name,
        period_days=period_days,
        active_medications=meds,
        key_alerts=deduplicate_alerts(all_alerts),
        biomarker_trends=trends,
        total_monthly_savings_inr=total_savings,
        questions_en=latest_q_en,
        questions_ta=latest_q_ta,
    )


app = create_app()
