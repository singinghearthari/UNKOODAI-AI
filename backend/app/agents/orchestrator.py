"""Google ADK ParallelAgent & SequentialAgent Orchestrator for UNKOODA AI."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Awaitable, Callable
from uuid import uuid4

from google.adk.agents import BaseAgent, ParallelAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

_ADK_RUNNER = Runner

from app.agents.analytics import (
    AnalyticsOutput,
    create_analytics_agent,
    parse_analytics_output,
)
from app.agents.rx_auditor import (
    RxAuditOutput,
    create_rx_auditor_agent,
    deduplicate_alerts,
    detect_clinical_conflicts,
    parse_rx_audit_output,
    parse_schedule_slots,
)
from app.agents.vernacular import (
    VernacularOutput,
    create_vernacular_agent,
    parse_vernacular_output,
    synthesize_caregiver_and_brief,
)
from app.config import Settings, get_settings
from app.schemas import (
    CLINICAL_SAFETY_DISCLAIMER,
    BiomarkerPoint,
    DocumentSourceType,
    LanguageCode,
    MedicineItem,
    PrescriptionAuditResult,
    SafetyAlert,
)
from app.services.firestore_sync import FirestoreSyncService

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]


class PipelineTimeoutError(TimeoutError):
    """Raised when the parallel Gemini ADK pipeline exceeds its configured deadline."""


class PipelineConfigurationError(ValueError):
    """Raised when live Gemini execution is requested without valid configuration."""


class PipelineExecutionError(RuntimeError):
    """Raised when the live Gemini ADK pipeline fails or yields invalid structured output."""


class ResultSynthesizerAgent(BaseAgent):
    """Lightweight ADK synthesizer combining parallel agent state into PrescriptionAuditResult."""

    model_config = {"arbitrary_types_allowed": True}
    settings: Settings | None = None

    async def _run_async_impl(
        self,
        ctx: InvocationContext,
    ) -> AsyncGenerator[Event, None]:
        state = ctx.session.state
        vault_id = str(state.get("vault_id", "demo-family-vault"))
        patient_name = str(state.get("patient_name", "Family Member"))
        doc_type = state.get("doc_type", "PRESCRIPTION")
        preferred_lang = state.get("preferred_lang", "ta")
        active_meds = state.get("active_medications_raw") or []
        severe_allergies = state.get("severe_allergies_raw") or []
        historical_biomarkers = [
            BiomarkerPoint.model_validate(b)
            for b in (state.get("biomarker_history_raw") or [])
        ]

        strict = not (self.settings.demo_mode if self.settings else False)
        allow_fallback = bool(self.settings.demo_mode if self.settings else False)

        rx_out = parse_rx_audit_output(
            state.get("rx_audit_output"),
            active_medications=active_meds,
            severe_allergies=severe_allergies,
            strict=strict,
        )
        analytics_out = parse_analytics_output(
            state.get("analytics_output"),
            medicines=rx_out.medicines,
            historical_biomarkers=historical_biomarkers,
            extracted_biomarkers=rx_out.extracted_biomarkers,
            allow_fallback=allow_fallback,
            strict=strict,
        )
        vernacular_out = parse_vernacular_output(
            state.get("vernacular_output"),
            strict=strict,
        )

        merged_alerts = deduplicate_alerts(
            [*rx_out.alerts, *analytics_out.recall_alerts]
        )

        digest, doctor_brief_en, q_en, q_ta = synthesize_caregiver_and_brief(
            vault_id=vault_id,
            patient_name=patient_name,
            medicines=rx_out.medicines,
            alerts=merged_alerts,
            biomarker_trends=analytics_out.biomarker_trends,
            total_monthly_savings_inr=analytics_out.total_monthly_savings_inr,
            vernacular=vernacular_out,
            settings=self.settings,
        )

        audit_result = PrescriptionAuditResult(
            audit_id=f"audit-{uuid4().hex[:12]}",
            vault_id=vault_id,
            created_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            source_type=doc_type,
            preferred_lang=preferred_lang,
            medicines=rx_out.medicines,
            alerts=merged_alerts,
            generic_savings=analytics_out.generic_savings,
            total_monthly_savings_inr=analytics_out.total_monthly_savings_inr,
            biomarkers=analytics_out.biomarkers,
            biomarker_trends=analytics_out.biomarker_trends,
            caregiver_digest=digest,
            tamil_audio_url=digest.tamil_audio_url,
            english_audio_url=digest.english_audio_url,
            doctor_brief_en=doctor_brief_en,
            patient_questions_en=q_en,
            patient_questions_ta=q_ta,
            disclaimer=CLINICAL_SAFETY_DISCLAIMER,
        )

        state["final_audit_result"] = audit_result.model_dump(mode="json")
        yield Event(
            author=self.name,
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=audit_result.model_dump_json())],
            ),
            actions=EventActions(state_delta={"final_audit_result": state["final_audit_result"]}),
        )


def create_parallel_triage_agent(settings: Settings | None = None) -> ParallelAgent:
    """Compose rx_auditor, analytics, and vernacular inside a Google ADK ParallelAgent."""
    cfg = settings or get_settings()
    return ParallelAgent(
        name="unkooda_parallel_triage",
        description=(
            "Concurrently executes prescription audit, Jan Aushadhi/biomarker analytics, "
            "and bilingual Tamil/English vernacular scheduling."
        ),
        sub_agents=[
            create_rx_auditor_agent(cfg),
            create_analytics_agent(cfg),
            create_vernacular_agent(cfg),
        ],
    )


def create_orchestrator_workflow(settings: Settings | None = None) -> SequentialAgent:
    """Create the full ADK SequentialAgent: ParallelAgent -> ResultSynthesizerAgent."""
    cfg = settings or get_settings()
    return SequentialAgent(
        name="unkooda_orchestrator",
        description="Parallel medical verification followed by deterministic clinical synthesis.",
        sub_agents=[
            create_parallel_triage_agent(cfg),
            ResultSynthesizerAgent(
                name="result_synthesizer",
                description="Synthesizes parallel outputs into a validated PrescriptionAuditResult.",
                settings=cfg,
            ),
        ],
    )


async def _run_single_agent_timed(
    agent: BaseAgent,
    *,
    vault_id: str,
    initial_state: dict[str, Any],
    content: types.Content,
    progress_callback: ProgressCallback | None = None,
) -> tuple[str, dict[str, Any], int]:
    """Execute one ADK sub-agent independently and return its state delta and duration_ms."""
    agent_start = time.perf_counter()
    await _emit_progress(
        progress_callback,
        agent=agent.name,
        status="running",
        message=f"Running {agent.name}...",
    )

    session_service = InMemorySessionService()
    session_id = f"sess-{agent.name}-{uuid4().hex[:10]}"
    await session_service.create_session(
        app_name="unkooda_backend",
        user_id=vault_id,
        session_id=session_id,
        state=dict(initial_state),
    )

    runner = Runner(
        agent=agent,
        app_name="unkooda_backend",
        session_service=session_service,
    )
    local_state: dict[str, Any] = {}
    async for event in runner.run_async(
        user_id=vault_id,
        session_id=session_id,
        new_message=content,
    ):
        actions = getattr(event, "actions", None)
        state_delta = getattr(actions, "state_delta", None) if actions else None
        if isinstance(state_delta, dict):
            local_state.update(state_delta)

    session = await session_service.get_session(
        app_name="unkooda_backend",
        user_id=vault_id,
        session_id=session_id,
    )
    if session and isinstance(session.state, dict):
        for key in ("rx_audit_output", "analytics_output", "vernacular_output"):
            if key in session.state and key not in local_state:
                local_state[key] = session.state[key]

    duration_ms = max(1, int(round((time.perf_counter() - agent_start) * 1000)))
    await _emit_progress(
        progress_callback,
        agent=agent.name,
        status="completed",
        message=f"Agent '{agent.name}' verified in {duration_ms} ms.",
        duration_ms=duration_ms,
    )
    return agent.name, local_state, duration_ms


async def run_analysis_pipeline(
    *,
    file_bytes: bytes,
    mime_type: str,
    filename: str,
    vault_id: str,
    doc_type: DocumentSourceType,
    preferred_lang: LanguageCode,
    sync_service: FirestoreSyncService,
    settings: Settings | None = None,
    runner_override: Any | None = None,
    progress_callback: ProgressCallback | None = None,
    demo_mode: bool | None = None,
) -> PrescriptionAuditResult:
    """Execute the Google ADK ParallelAgent verification pipeline on an uploaded file."""
    cfg = settings or get_settings()
    cfg.export_genai_env()
    pipeline_start = time.perf_counter()
    vault_ctx = sync_service.get_vault_context(vault_id)
    profile = vault_ctx.get("profile")
    patient_name = profile.patient_name if profile else "Family Member"
    active_med_labels = vault_ctx.get("active_medication_labels") or []
    severe_allergies = vault_ctx.get("severe_allergies") or []
    biomarker_history: list[BiomarkerPoint] = vault_ctx.get("biomarker_history") or []

    use_demo = bool(cfg.demo_mode and (demo_mode if demo_mode is not None else True))
    if use_demo and runner_override is None:
        return await _run_offline_demo_fallback(
            file_bytes=file_bytes,
            filename=filename,
            vault_id=vault_id,
            patient_name=patient_name,
            doc_type=doc_type,
            preferred_lang=preferred_lang,
            active_med_labels=active_med_labels,
            severe_allergies=severe_allergies,
            biomarker_history=biomarker_history,
            sync_service=sync_service,
            settings=cfg,
            progress_callback=progress_callback,
        )

    if not cfg.has_google_api_key and runner_override is None:
        raise PipelineConfigurationError(
            "GOOGLE_API_KEY is missing in root .env and DEMO_MODE is false. "
            "Set a valid GOOGLE_API_KEY in C:\\Anti-Gravity\\UNKOODA-AI\\.env to run live analysis."
        )

    initial_state = {
        "vault_id": vault_id,
        "patient_name": patient_name,
        "doc_type": doc_type,
        "preferred_lang": preferred_lang,
        "active_medications_context": ", ".join(active_med_labels) or "None recorded",
        "allergies_context": ", ".join(severe_allergies) or "None recorded",
        "biomarker_history_context": (
            [pt.model_dump(mode="json") for pt in biomarker_history]
            if biomarker_history
            else "No prior biomarkers"
        ),
        "active_medications_raw": active_med_labels,
        "severe_allergies_raw": severe_allergies,
        "biomarker_history_raw": [pt.model_dump(mode="json") for pt in biomarker_history],
    }

    await _emit_progress(
        progress_callback,
        agent="orchestrator",
        status="started",
        message="Launching parallel ADK agents concurrently via asyncio.gather.",
    )

    content = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text=(
                    f"Analyze this {doc_type} uploaded by patient/caregiver in vault '{vault_id}' "
                    f"(filename: {filename}, preferred language: {preferred_lang})."
                )
            ),
            types.Part.from_bytes(data=file_bytes, mime_type=mime_type or "image/jpeg"),
        ],
    )

    completed_agents: set[str] = set()
    collected_state: dict[str, Any] = dict(initial_state)
    final_raw: Any | None = None
    agent_timings: dict[str, int] = {}

    use_custom_runner = runner_override is not None or Runner is not _ADK_RUNNER

    try:
        async with asyncio.timeout(cfg.pipeline_timeout_seconds):
            if not use_custom_runner:
                # True concurrent execution via asyncio.gather with independent ADK runners
                rx_agent = create_rx_auditor_agent(cfg)
                analytics_agent = create_analytics_agent(cfg)
                vernacular_agent = create_vernacular_agent(cfg)
                gathered = await asyncio.gather(
                    _run_single_agent_timed(
                        rx_agent,
                        vault_id=vault_id,
                        initial_state=initial_state,
                        content=content,
                        progress_callback=progress_callback,
                    ),
                    _run_single_agent_timed(
                        analytics_agent,
                        vault_id=vault_id,
                        initial_state=initial_state,
                        content=content,
                        progress_callback=progress_callback,
                    ),
                    _run_single_agent_timed(
                        vernacular_agent,
                        vault_id=vault_id,
                        initial_state=initial_state,
                        content=content,
                        progress_callback=progress_callback,
                    ),
                )
                for agent_name, delta, duration_ms in gathered:
                    collected_state.update(delta)
                    agent_timings[agent_name] = duration_ms
                merged_state = collected_state
            else:
                session_service = InMemorySessionService()
                session_id = f"sess-{uuid4().hex[:12]}"
                await session_service.create_session(
                    app_name="unkooda_backend",
                    user_id=vault_id,
                    session_id=session_id,
                    state=initial_state,
                )
                workflow = create_orchestrator_workflow(cfg)
                runner = runner_override or Runner(
                    agent=workflow,
                    app_name="unkooda_backend",
                    session_service=session_service,
                )
                async for event in runner.run_async(
                    user_id=vault_id,
                    session_id=session_id,
                    new_message=content,
                ):
                    author = getattr(event, "author", "") or ""
                    if author and author not in completed_agents:
                        completed_agents.add(author)
                        elapsed = max(1, int(round((time.perf_counter() - pipeline_start) * 1000)))
                        agent_timings[author] = elapsed
                        await _emit_progress(
                            progress_callback,
                            agent=author,
                            status="completed",
                            message=f"Agent '{author}' verified in {elapsed} ms.",
                            duration_ms=elapsed,
                        )
                    actions = getattr(event, "actions", None)
                    state_delta = getattr(actions, "state_delta", None) if actions else None
                    if isinstance(state_delta, dict):
                        collected_state.update(state_delta)
                        if "final_audit_result" in state_delta:
                            final_raw = state_delta["final_audit_result"]

                session = await session_service.get_session(
                    app_name="unkooda_backend",
                    user_id=vault_id,
                    session_id=session_id,
                )
                if final_raw is None and session:
                    merged_state = {**collected_state, **session.state}
                    if "final_audit_result" in merged_state:
                        final_raw = merged_state["final_audit_result"]
                else:
                    merged_state = collected_state
    except TimeoutError as exc:
        await _emit_progress(
            progress_callback,
            agent="orchestrator",
            status="error",
            message=(
                "Gemini analysis timed out. Please retry. "
                "(Gemini பகுப்பாய்வு நேரம் முடிந்தது.)"
            ),
        )
        raise PipelineTimeoutError(
            f"ADK pipeline exceeded {cfg.pipeline_timeout_seconds:.0f}s timeout."
        ) from exc
    except Exception as exc:
        logger.exception("Live Gemini ADK pipeline failed")
        await _emit_progress(
            progress_callback,
            agent="orchestrator",
            status="error",
            message=f"Gemini ADK pipeline failed: {exc}",
        )
        raise PipelineExecutionError(f"Gemini ADK pipeline failed: {exc}") from exc

    try:
        synth_start = time.perf_counter()
        if final_raw is not None:
            result = PrescriptionAuditResult.model_validate(final_raw)
        else:
            result = _synthesize_from_state(
                state=merged_state,
                vault_id=vault_id,
                patient_name=patient_name,
                doc_type=doc_type,
                preferred_lang=preferred_lang,
                active_med_labels=active_med_labels,
                severe_allergies=severe_allergies,
                biomarker_history=biomarker_history,
                settings=cfg,
            )
        synth_ms = max(1, int(round((time.perf_counter() - synth_start) * 1000)))
        agent_timings.setdefault("synthesizer", synth_ms)
        total_ms = max(1, int(round((time.perf_counter() - pipeline_start) * 1000)))
        result = result.model_copy(
            update={
                "duration_ms": result.duration_ms or total_ms,
                "agent_timings": result.agent_timings or agent_timings,
            }
        )
    except PipelineExecutionError:
        raise
    except Exception as exc:
        logger.exception("Failed to synthesize or validate live Gemini ADK output")
        await _emit_progress(
            progress_callback,
            agent="orchestrator",
            status="error",
            message=f"Invalid or incomplete Gemini output: {exc}",
        )
        raise PipelineExecutionError(f"Gemini output validation failed: {exc}") from exc

    sync_service.save_audit_result(result)
    await _emit_progress(
        progress_callback,
        agent="orchestrator",
        status="completed",
        message=f"Audit pipeline completed in {result.duration_ms} ms and persisted to vault.",
        duration_ms=result.duration_ms,
    )
    return result


def _synthesize_from_state(
    *,
    state: dict[str, Any],
    vault_id: str,
    patient_name: str,
    doc_type: DocumentSourceType,
    preferred_lang: LanguageCode,
    active_med_labels: list[str],
    severe_allergies: list[str],
    biomarker_history: list[BiomarkerPoint],
    settings: Settings,
) -> PrescriptionAuditResult:
    strict = not settings.demo_mode
    allow_fallback = settings.demo_mode
    rx_out: RxAuditOutput = parse_rx_audit_output(
        state.get("rx_audit_output"),
        active_medications=active_med_labels,
        severe_allergies=severe_allergies,
        strict=strict,
    )
    analytics_out: AnalyticsOutput = parse_analytics_output(
        state.get("analytics_output"),
        medicines=rx_out.medicines,
        historical_biomarkers=biomarker_history,
        extracted_biomarkers=rx_out.extracted_biomarkers,
        allow_fallback=allow_fallback,
        strict=strict,
    )
    vernacular_out: VernacularOutput = parse_vernacular_output(
        state.get("vernacular_output"),
        strict=strict,
    )
    merged_alerts = deduplicate_alerts([*rx_out.alerts, *analytics_out.recall_alerts])
    digest, brief_en, q_en, q_ta = synthesize_caregiver_and_brief(
        vault_id=vault_id,
        patient_name=patient_name,
        medicines=rx_out.medicines,
        alerts=merged_alerts,
        biomarker_trends=analytics_out.biomarker_trends,
        total_monthly_savings_inr=analytics_out.total_monthly_savings_inr,
        vernacular=vernacular_out,
        settings=settings,
    )
    return PrescriptionAuditResult(
        audit_id=f"audit-{uuid4().hex[:12]}",
        vault_id=vault_id,
        created_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        source_type=doc_type,
        preferred_lang=preferred_lang,
        medicines=rx_out.medicines,
        alerts=merged_alerts,
        generic_savings=analytics_out.generic_savings,
        total_monthly_savings_inr=analytics_out.total_monthly_savings_inr,
        biomarkers=analytics_out.biomarkers,
        biomarker_trends=analytics_out.biomarker_trends,
        caregiver_digest=digest,
        tamil_audio_url=digest.tamil_audio_url,
        english_audio_url=digest.english_audio_url,
        doctor_brief_en=brief_en,
        patient_questions_en=q_en,
        patient_questions_ta=q_ta,
        disclaimer=CLINICAL_SAFETY_DISCLAIMER,
    )


async def _run_offline_demo_fallback(
    *,
    file_bytes: bytes,
    filename: str,
    vault_id: str,
    patient_name: str,
    doc_type: DocumentSourceType,
    preferred_lang: LanguageCode,
    active_med_labels: list[str],
    severe_allergies: list[str],
    biomarker_history: list[BiomarkerPoint],
    sync_service: FirestoreSyncService,
    settings: Settings,
    progress_callback: ProgressCallback | None = None,
) -> PrescriptionAuditResult:
    """Deterministic fallback when GOOGLE_API_KEY is unset during local demo/tests."""
    await _emit_progress(
        progress_callback,
        agent="rx_auditor",
        status="running",
        message="Running deterministic prescription & South Indian food-drug audit.",
    )

    is_lab = doc_type == "LAB_REPORT" or "lab" in filename.lower()
    if is_lab:
        meds: list[MedicineItem] = []
        extracted_points = [
            BiomarkerPoint(
                test_name="HbA1c",
                date="2026-08-15",
                value=7.9,
                unit="%",
                reference_range="4.0 - 5.6 %",
                status="HIGH",
            ),
            BiomarkerPoint(
                test_name="HbA1c",
                date="2026-11-20",
                value=7.4,
                unit="%",
                reference_range="4.0 - 5.6 %",
                status="HIGH",
            ),
            BiomarkerPoint(
                test_name="LDL Cholesterol",
                date="2026-11-20",
                value=138.0,
                unit="mg/dL",
                reference_range="< 100 mg/dL",
                status="HIGH",
            ),
        ]
    else:
        meds = [
            MedicineItem(
                brand_name="Glycomet-GP 1",
                generic_salt="Glimepiride 1mg + Metformin 500mg",
                dosage="1 tablet",
                schedule_code="1-0-1",
                slots=parse_schedule_slots("1-0-1"),
                meal_instruction="Before Food",
                duration_days=30,
                tamil_instruction="காலை மற்றும் இரவு உணவுக்கு 15 நிமிடம் முன் 1 மாத்திரை.",
                english_instruction="Take 1 tablet before breakfast and dinner.",
            ),
            MedicineItem(
                brand_name="Orofer-XT",
                generic_salt="Ferrous Ascorbate 100mg + Folic Acid",
                dosage="1 tablet",
                schedule_code="0-1-0",
                slots=parse_schedule_slots("0-1-0"),
                meal_instruction="After Food",
                duration_days=30,
                tamil_instruction="மதிய உணவுக்கு பின் 1 மாத்திரை (காபி/பால் தவிர்க்கவும்).",
                english_instruction="Take 1 tablet after lunch; keep 2h away from coffee or milk.",
            ),
        ]
        extracted_points = []

    await _emit_progress(
        progress_callback,
        agent="rx_auditor",
        status="completed",
        message="Rx audit completed.",
    )
    await _emit_progress(
        progress_callback,
        agent="analytics_agent",
        status="running",
        message="Computing Jan Aushadhi savings and biomarker trends.",
    )

    analytics_out = parse_analytics_output(
        {},
        medicines=meds,
        historical_biomarkers=biomarker_history,
        extracted_biomarkers=extracted_points,
    )

    alerts = detect_clinical_conflicts(
        meds,
        active_medications=active_med_labels,
        severe_allergies=severe_allergies,
    )
    alerts.append(
        SafetyAlert(
            severity="INFO",
            category="EXPIRY_RECALL",
            title="Offline Demo Mode Active (GOOGLE_API_KEY not configured)",
            explanation_en=(
                f"Processed '{filename}' ({len(file_bytes)} bytes) using local deterministic "
                "guardrails. Configure GOOGLE_API_KEY in backend/.env for live Gemini ADK extraction."
            ),
            explanation_ta=(
                "தற்போது ஆஃப்லைன் டெமோ முறையில் செயல்படுகிறது. நேரடி Gemini பகுப்பாய்விற்கு "
                "GOOGLE_API_KEY அமைக்கவும்."
            ),
            affected_medicines=[],
        )
    )
    merged_alerts = deduplicate_alerts([*alerts, *analytics_out.recall_alerts])

    await _emit_progress(
        progress_callback,
        agent="analytics_agent",
        status="completed",
        message="Analytics completed.",
    )
    await _emit_progress(
        progress_callback,
        agent="vernacular_agent",
        status="running",
        message="Generating Tamil/English caregiver digest and clinical brief.",
    )

    digest, brief_en, q_en, q_ta = synthesize_caregiver_and_brief(
        vault_id=vault_id,
        patient_name=patient_name,
        medicines=meds,
        alerts=merged_alerts,
        biomarker_trends=analytics_out.biomarker_trends,
        total_monthly_savings_inr=analytics_out.total_monthly_savings_inr,
        settings=settings,
    )

    result = PrescriptionAuditResult(
        audit_id=f"audit-{uuid4().hex[:12]}",
        vault_id=vault_id,
        created_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        source_type=doc_type,
        preferred_lang=preferred_lang,
        medicines=meds,
        alerts=merged_alerts,
        generic_savings=analytics_out.generic_savings,
        total_monthly_savings_inr=analytics_out.total_monthly_savings_inr,
        biomarkers=analytics_out.biomarkers,
        biomarker_trends=analytics_out.biomarker_trends,
        caregiver_digest=digest,
        tamil_audio_url=digest.tamil_audio_url,
        english_audio_url=digest.english_audio_url,
        doctor_brief_en=brief_en,
        patient_questions_en=q_en,
        patient_questions_ta=q_ta,
        disclaimer=CLINICAL_SAFETY_DISCLAIMER,
    )
    sync_service.save_audit_result(result)
    await _emit_progress(
        progress_callback,
        agent="vernacular_agent",
        status="completed",
        message="Vernacular schedule and clinical brief ready.",
    )
    return result


async def _emit_progress(
    callback: ProgressCallback | None,
    *,
    agent: str,
    status: str,
    message: str,
    duration_ms: int | None = None,
) -> None:
    if callback is not None:
        payload: dict[str, Any] = {
            "agent": agent,
            "status": status,
            "message": message,
        }
        if duration_ms is not None:
            payload["duration_ms"] = duration_ms
        await callback(payload)
