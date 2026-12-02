"""Bidirectional WebSocket relay for Gemini Multimodal Live API optical & voice triage."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect
from google import genai
from google.genai import types

from app.config import Settings, get_settings
from app.schemas import (
    CLINICAL_SAFETY_DISCLAIMER,
    LanguageCode,
    LiveTriageMessage,
    SafetyAlert,
)
from app.services.firestore_sync import FirestoreSyncService

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def build_live_system_instruction(
    language: LanguageCode,
    vault_context: dict[str, Any],
) -> str:
    """Build bilingual clinical system instruction grounded in the patient's Firestore vault."""
    meds = ", ".join(vault_context.get("active_medication_labels") or []) or "None recorded"
    allergies = ", ".join(vault_context.get("severe_allergies") or []) or "None recorded"
    lang_label = "Tamil (தமிழ்)" if language == "ta" else "Indian English"

    return (
        "You are UNKOODA AI ('With You' in Every Dose), a warm bilingual clinical optical "
        "and voice assistant for patients at a pharmacy counter or bedside.\n"
        f"Primary response language: {lang_label}.\n"
        f"Patient Active Medications: {meds}.\n"
        f"Patient Known Severe Allergies: {allergies}.\n\n"
        "Instructions:\n"
        "1. When shown medicine blister packs or prescriptions via camera frames, read and state:\n"
        "   - Brand & generic salt name\n"
        "   - Expiry date (EXP) and Batch number if visible\n"
        "   - Whether it is expired or conflicts with the patient's active medications or allergies\n"
        "   - South Indian diet spacing (e.g., avoid taking iron/thyroid tablets with filter coffee or milk)\n"
        "2. Speak concisely in warm, simple language understandable by elderly patients.\n"
        "3. Never diagnose or prescribe; remind the patient to confirm changes with a licensed doctor or pharmacist."
    )


def build_live_connect_config(
    language: LanguageCode,
    vault_context: dict[str, Any],
) -> types.LiveConnectConfig:
    """Create LiveConnectConfig for Gemini Multimodal Live API."""
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO, types.Modality.TEXT],
        system_instruction=build_live_system_instruction(language, vault_context),
        temperature=0.2,
    )


def parse_live_metadata_from_text(text: str) -> tuple[str | None, str | None, str | None, list[SafetyAlert]]:
    """Extract optional medicine/expiry/batch tags and expiry warnings from model text."""
    detected_med: str | None = None
    expiry_date: str | None = None
    batch_no: str | None = None
    alerts: list[SafetyAlert] = []

    exp_match = re.search(r"(?:EXP|Expiry)[:\s]*([0-9]{2}[/-][0-9]{2,4}|[A-Za-z]{3}\s*[0-9]{2,4})", text, re.I)
    if exp_match:
        expiry_date = exp_match.group(1).strip()

    batch_match = re.search(r"(?:B\.?\s*No\.?|Batch)[:\s]*([A-Z0-9-]{4,16})", text, re.I)
    if batch_match:
        batch_no = batch_match.group(1).strip()

    if re.search(r"\bexpired\b|காலாவதி", text, re.I):
        alerts.append(
            SafetyAlert(
                severity="HIGH",
                category="EXPIRY_RECALL",
                title="Possible Expired Medication Detected",
                explanation_en="The scanned blister pack appears expired. Do not use it; request a fresh strip.",
                explanation_ta="இந்த மருந்து காலாவதியாகி இருக்கலாம். பயன்படுத்த வேண்டாம்; புதிய மருந்து அட்டை கேட்கவும்.",
                affected_medicines=[detected_med] if detected_med else [],
            )
        )

    return detected_med, expiry_date, batch_no, alerts


class LiveTriageRelay:
    """Coordinates bidirectional WebSocket audio/video streaming with Gemini Live API."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        sync_service: FirestoreSyncService,
        genai_client_factory: Callable[[str], Any] | None = None,
        min_frame_interval_seconds: float = 0.5,
        keepalive_interval_seconds: float = 20.0,
    ) -> None:
        self._settings = settings or get_settings()
        self._sync_service = sync_service
        self._genai_client_factory = genai_client_factory or (
            lambda api_key: genai.Client(api_key=api_key)
        )
        self._min_frame_interval_seconds = min_frame_interval_seconds
        self._keepalive_interval_seconds = keepalive_interval_seconds

    async def handle_websocket(
        self,
        websocket: WebSocket,
        *,
        vault_id: str = "demo-family-vault",
        language: LanguageCode = "ta",
    ) -> None:
        """Accept a client WebSocket immediately, emit handshake, and bridge to Gemini Live."""
        await websocket.accept()
        self._settings.export_genai_env()
        vault_ctx = self._sync_service.get_vault_context(vault_id)

        if not self._settings.has_google_api_key:
            if self._settings.demo_mode:
                await self._send_envelope(
                    websocket,
                    LiveTriageMessage(
                        message_id=f"live-{uuid4().hex[:10]}",
                        vault_id=vault_id,
                        timestamp=_utc_now_iso(),
                        direction="SERVER_TO_CLIENT",
                        message_type="SESSION_STATUS",
                        type="status",
                        state="connected",
                        language=language,
                        text="Live triage connected in explicit demo mode (DEMO_MODE=true).",
                        is_final=False,
                        disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                    ),
                )
                await self._run_offline_ws_loop(websocket, vault_id=vault_id, language=language)
                return

            await self._send_envelope(
                websocket,
                LiveTriageMessage(
                    message_id=f"err-{uuid4().hex[:10]}",
                    vault_id=vault_id,
                    timestamp=_utc_now_iso(),
                    direction="SERVER_TO_CLIENT",
                    message_type="ERROR",
                    type="status",
                    state="error",
                    language=language,
                    text=(
                        "GOOGLE_API_KEY root .env கோப்பில் அமைக்கப்படவில்லை (DEMO_MODE=false)."
                        if language == "ta"
                        else "GOOGLE_API_KEY is not configured in root .env and DEMO_MODE is false."
                    ),
                    is_final=True,
                    disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                ),
            )
            await websocket.close(code=1008)
            return

        # Emit immediate connection handshake before opening upstream Gemini Live session
        await self._send_envelope(
            websocket,
            LiveTriageMessage(
                message_id=f"live-{uuid4().hex[:10]}",
                vault_id=vault_id,
                timestamp=_utc_now_iso(),
                direction="SERVER_TO_CLIENT",
                message_type="SESSION_STATUS",
                type="status",
                state="connected",
                language=language,
                text="Live triage connected. Initializing Gemini Multimodal Live stream.",
                is_final=False,
                disclaimer=CLINICAL_SAFETY_DISCLAIMER,
            ),
        )

        client = self._genai_client_factory(self._settings.google_api_key)
        config = build_live_connect_config(language, vault_ctx)
        latest_frame_state: dict[str, Any] = {
            "bytes": None,
            "mime_type": "image/jpeg",
            "last_forwarded_at": 0.0,
            "client_disconnected": False,
        }

        try:
            async with asyncio.timeout(self._settings.live_connect_timeout_seconds):
                live_cm = client.aio.live.connect(
                    model=self._settings.gemini_live_model,
                    config=config,
                )
                live_session = await live_cm.__aenter__()
        except (TimeoutError, Exception) as exc:
            logger.warning(
                "Gemini Live upstream unavailable (%s); activating %s multimodal fallback.",
                exc,
                self._settings.gemini_fallback_text_model,
            )
            await self._send_status_event(
                websocket,
                vault_id=vault_id,
                language=language,
                state="fallback_multimodal",
                text=(
                    f"நேரடி Live API கிடைக்கவில்லை; {self._settings.gemini_fallback_text_model} "
                    "மல்டிமோடல் பயன்முறை இயக்கப்பட்டது."
                    if language == "ta"
                    else f"Gemini Live unavailable ({exc}); switched to fast {self._settings.gemini_fallback_text_model} multimodal fallback."
                ),
            )
            await self._run_multimodal_fallback_loop(
                websocket,
                client=client,
                vault_ctx=vault_ctx,
                vault_id=vault_id,
                language=language,
                frame_state=latest_frame_state,
            )
            return

        trigger_fallback = False
        try:
            client_task = asyncio.create_task(
                self._forward_client_to_gemini(
                    websocket,
                    live_session,
                    vault_id=vault_id,
                    default_lang=language,
                    frame_state=latest_frame_state,
                )
            )
            gemini_task = asyncio.create_task(
                self._forward_gemini_to_client(
                    websocket,
                    live_session,
                    vault_id=vault_id,
                    language=language,
                )
            )
            done, pending = await asyncio.wait(
                [client_task, gemini_task],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            for task in done:
                exc = task.exception()
                if isinstance(exc, WebSocketDisconnect):
                    latest_frame_state["client_disconnected"] = True
                    raise exc
                if exc is not None:
                    raise exc
            if not latest_frame_state["client_disconnected"] and gemini_task in done:
                trigger_fallback = True
        except WebSocketDisconnect:
            logger.info("Live triage WebSocket disconnected for vault=%s", vault_id)
            return
        except Exception as exc:
            logger.warning("Gemini Live session interrupted (%s)", exc)
            if not latest_frame_state["client_disconnected"]:
                trigger_fallback = True
        finally:
            try:
                await live_cm.__aexit__(None, None, None)
            except Exception:
                pass

        if trigger_fallback and not latest_frame_state["client_disconnected"]:
            await self._send_status_event(
                websocket,
                vault_id=vault_id,
                language=language,
                state="fallback_multimodal",
                text=(
                    f"Gemini Live இணைப்பு துண்டிக்கப்பட்டது; {self._settings.gemini_fallback_text_model} "
                    "வழியாக தொடர்கிறது."
                    if language == "ta"
                    else f"Upstream Live stream closed; switched to {self._settings.gemini_fallback_text_model} multimodal fallback."
                ),
            )
            await self._run_multimodal_fallback_loop(
                websocket,
                client=client,
                vault_ctx=vault_ctx,
                vault_id=vault_id,
                language=language,
                frame_state=latest_frame_state,
            )

    async def _send_status_event(
        self,
        websocket: WebSocket,
        *,
        vault_id: str,
        language: LanguageCode,
        state: str,
        text: str,
        msg_type_field: str = "status",
    ) -> None:
        await self._send_envelope(
            websocket,
            LiveTriageMessage(
                message_id=f"stat-{uuid4().hex[:10]}",
                vault_id=vault_id,
                timestamp=_utc_now_iso(),
                direction="SERVER_TO_CLIENT",
                message_type="SESSION_STATUS",
                type=msg_type_field,
                state=state,
                language=language,
                text=text,
                is_final=False,
                disclaimer=CLINICAL_SAFETY_DISCLAIMER,
            ),
        )

    @staticmethod
    def _is_ping_payload(raw_text: str) -> bool:
        stripped = raw_text.strip()
        if stripped.lower() == "ping":
            return True
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            return False
        if not isinstance(payload, dict):
            return False
        return (
            str(payload.get("type", "")).lower() == "ping"
            or str(payload.get("message_type", "")).upper() == "PING"
        )

    async def _forward_client_to_gemini(
        self,
        websocket: WebSocket,
        live_session: Any,
        *,
        vault_id: str,
        default_lang: LanguageCode,
        frame_state: dict[str, Any] | None = None,
    ) -> None:
        state_ref = frame_state if frame_state is not None else {
            "bytes": None,
            "mime_type": "image/jpeg",
            "last_forwarded_at": 0.0,
            "client_disconnected": False,
        }
        while True:
            try:
                packet = await asyncio.wait_for(
                    websocket.receive(),
                    timeout=self._keepalive_interval_seconds,
                )
            except TimeoutError:
                await self._send_status_event(
                    websocket,
                    vault_id=vault_id,
                    language=default_lang,
                    state="connected",
                    text="keepalive",
                )
                continue

            if packet.get("type") == "websocket.disconnect":
                state_ref["client_disconnected"] = True
                raise WebSocketDisconnect()

            if packet.get("bytes") is not None:
                pcm_bytes: bytes = packet["bytes"]
                await live_session.send_realtime_input(
                    audio=types.Blob(data=pcm_bytes, mime_type="audio/pcm;rate=16000")
                )
                continue

            raw_text = packet.get("text")
            if not raw_text:
                continue

            if self._is_ping_payload(raw_text):
                await self._send_status_event(
                    websocket,
                    vault_id=vault_id,
                    language=default_lang,
                    state="connected",
                    text="pong",
                    msg_type_field="pong",
                )
                continue

            msg = self._parse_client_payload(
                raw_text,
                vault_id=vault_id,
                default_lang=default_lang,
            )
            if msg.message_type == "VIDEO_FRAME" and msg.image_base64:
                img_bytes = base64.b64decode(msg.image_base64)
                img_mime = msg.mime_type or "image/jpeg"
                state_ref["bytes"] = img_bytes
                state_ref["mime_type"] = img_mime

                now_mono = time.monotonic()
                if now_mono - float(state_ref["last_forwarded_at"]) < self._min_frame_interval_seconds:
                    continue
                state_ref["last_forwarded_at"] = now_mono

                await live_session.send_realtime_input(
                    video=types.Blob(
                        data=img_bytes,
                        mime_type=img_mime,
                    )
                )
            elif msg.message_type == "AUDIO_CHUNK" and msg.audio_base64:
                audio_bytes = base64.b64decode(msg.audio_base64)
                await live_session.send_realtime_input(
                    audio=types.Blob(
                        data=audio_bytes,
                        mime_type=msg.mime_type or "audio/pcm;rate=16000",
                    )
                )
            elif msg.text:
                await live_session.send_client_content(
                    turns=types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=msg.text)],
                    ),
                    turn_complete=True,
                )

    async def evaluate_single_frame(
        self,
        *,
        vault_id: str,
        language: LanguageCode,
        image_bytes: bytes | None = None,
        mime_type: str = "image/jpeg",
        text_query: str | None = None,
        client: Any | None = None,
    ) -> LiveTriageMessage:
        """Run fast single-turn multimodal fallback (`gemini-2.5-flash`) for HTTP/WS fallback."""
        self._settings.export_genai_env()
        vault_ctx = self._sync_service.get_vault_context(vault_id)
        if not self._settings.has_google_api_key and client is None:
            raise ValueError(
                "GOOGLE_API_KEY is not configured in root .env and DEMO_MODE is false."
            )

        genai_client = client or self._genai_client_factory(self._settings.google_api_key)
        parts: list[Any] = []
        if image_bytes:
            parts.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/jpeg"))
        prompt = (text_query or "").strip() or (
            "Inspect this medicine strip, label, or prescription frame. "
            "Report brand/generic name, EXP expiry date, Batch number if legible, "
            "conflicts with vault medications/allergies, and brief meal/coffee timing guidance."
        )
        parts.append(types.Part.from_text(text=prompt))

        response = await genai_client.aio.models.generate_content(
            model=self._settings.gemini_fallback_text_model,
            contents=types.Content(role="user", parts=parts),
            config=types.GenerateContentConfig(
                system_instruction=build_live_system_instruction(language, vault_ctx),
                temperature=0.2,
            ),
        )
        reply_text = (getattr(response, "text", None) or "").strip()
        if not reply_text:
            raise RuntimeError("Fallback multimodal model returned empty triage response.")

        detected_med, expiry_date, batch_no, alerts = parse_live_metadata_from_text(reply_text)
        msg_type = "SAFETY_ALERT" if alerts else "TRIAGE_RESPONSE"
        return LiveTriageMessage(
            message_id=f"fb-{uuid4().hex[:10]}",
            vault_id=vault_id,
            timestamp=_utc_now_iso(),
            direction="SERVER_TO_CLIENT",
            message_type=msg_type,
            type="triage",
            state="fallback_multimodal",
            language=language,
            text=reply_text,
            detected_medicine=detected_med,
            expiry_date=expiry_date,
            batch_number=batch_no,
            alerts=alerts,
            is_final=True,
            disclaimer=CLINICAL_SAFETY_DISCLAIMER,
        )

    async def _run_multimodal_fallback_loop(
        self,
        websocket: WebSocket,
        *,
        client: Any,
        vault_ctx: dict[str, Any],  # noqa: ARG002
        vault_id: str,
        language: LanguageCode,
        frame_state: dict[str, Any],
    ) -> None:
        last_analyzed_at = 0.0
        try:
            while True:
                try:
                    packet = await asyncio.wait_for(
                        websocket.receive(),
                        timeout=self._keepalive_interval_seconds,
                    )
                except TimeoutError:
                    await self._send_status_event(
                        websocket,
                        vault_id=vault_id,
                        language=language,
                        state="fallback_multimodal",
                        text="keepalive",
                    )
                    continue

                if packet.get("type") == "websocket.disconnect":
                    break

                raw_text = packet.get("text")
                if raw_text and self._is_ping_payload(raw_text):
                    await self._send_status_event(
                        websocket,
                        vault_id=vault_id,
                        language=language,
                        state="fallback_multimodal",
                        text="pong",
                        msg_type_field="pong",
                    )
                    continue

                if packet.get("bytes") is not None:
                    continue

                if not raw_text:
                    continue

                msg = self._parse_client_payload(
                    raw_text,
                    vault_id=vault_id,
                    default_lang=language,
                )
                msg_lang = msg.language
                if msg.message_type == "VIDEO_FRAME" and msg.image_base64:
                    img_bytes = base64.b64decode(msg.image_base64)
                    frame_state["bytes"] = img_bytes
                    frame_state["mime_type"] = msg.mime_type or "image/jpeg"
                    now_mono = time.monotonic()
                    if now_mono - last_analyzed_at < max(1.0, self._min_frame_interval_seconds):
                        continue
                    last_analyzed_at = now_mono
                    try:
                        reply = await self.evaluate_single_frame(
                            vault_id=vault_id,
                            language=msg_lang,
                            image_bytes=img_bytes,
                            mime_type=frame_state["mime_type"],
                            text_query=msg.text,
                            client=client,
                        )
                    except Exception as exc:
                        reply = LiveTriageMessage(
                            message_id=f"err-{uuid4().hex[:10]}",
                            vault_id=vault_id,
                            timestamp=_utc_now_iso(),
                            direction="SERVER_TO_CLIENT",
                            message_type="ERROR",
                            type="status",
                            state="error",
                            language=msg_lang,
                            text=f"Multimodal fallback error: {exc}",
                            is_final=True,
                            disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                        )
                    await self._send_envelope(websocket, reply)
                elif msg.text:
                    try:
                        reply = await self.evaluate_single_frame(
                            vault_id=vault_id,
                            language=msg_lang,
                            image_bytes=frame_state.get("bytes"),
                            mime_type=str(frame_state.get("mime_type") or "image/jpeg"),
                            text_query=msg.text,
                            client=client,
                        )
                    except Exception as exc:
                        reply = LiveTriageMessage(
                            message_id=f"err-{uuid4().hex[:10]}",
                            vault_id=vault_id,
                            timestamp=_utc_now_iso(),
                            direction="SERVER_TO_CLIENT",
                            message_type="ERROR",
                            type="status",
                            state="error",
                            language=msg_lang,
                            text=f"Multimodal fallback query error: {exc}",
                            is_final=True,
                            disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                        )
                    await self._send_envelope(websocket, reply)
        except WebSocketDisconnect:
            logger.info("Multimodal fallback WebSocket disconnected for vault=%s", vault_id)

    async def _forward_gemini_to_client(
        self,
        websocket: WebSocket,
        live_session: Any,
        *,
        vault_id: str,
        language: LanguageCode,
    ) -> None:
        while True:
            received_any = False
            async for response in live_session.receive():
                received_any = True
                text_chunks: list[str] = []
                audio_b64: str | None = None
                mime_type: str | None = None
                is_final = False

                server_content = getattr(response, "server_content", None)
                if server_content is not None:
                    is_final = bool(getattr(server_content, "turn_complete", False))
                    model_turn = getattr(server_content, "model_turn", None)
                    parts = getattr(model_turn, "parts", None) or []
                    for part in parts:
                        part_text = getattr(part, "text", None)
                        if part_text:
                            text_chunks.append(part_text)
                        inline_data = getattr(part, "inline_data", None)
                        if inline_data and getattr(inline_data, "data", None):
                            raw_audio = inline_data.data
                            if isinstance(raw_audio, (bytes, bytearray)):
                                audio_b64 = base64.b64encode(bytes(raw_audio)).decode("ascii")
                            elif isinstance(raw_audio, str):
                                audio_b64 = raw_audio
                            mime_type = getattr(inline_data, "mime_type", None) or "audio/pcm;rate=24000"
                elif getattr(response, "text", None):
                    text_chunks.append(str(response.text))

                combined_text = " ".join(text_chunks).strip() or None
                if not combined_text and not audio_b64 and not is_final:
                    continue

                detected_med, expiry_date, batch_no, alerts = parse_live_metadata_from_text(
                    combined_text or ""
                )

                msg_type = "SAFETY_ALERT" if alerts else "TRIAGE_RESPONSE"
                await self._send_envelope(
                    websocket,
                    LiveTriageMessage(
                        message_id=f"srv-{uuid4().hex[:10]}",
                        vault_id=vault_id,
                        timestamp=_utc_now_iso(),
                        direction="SERVER_TO_CLIENT",
                        message_type=msg_type,
                        language=language,
                        text=combined_text,
                        audio_base64=audio_b64,
                        mime_type=mime_type,
                        detected_medicine=detected_med,
                        expiry_date=expiry_date,
                        batch_number=batch_no,
                        alerts=alerts,
                        is_final=is_final,
                        disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                    ),
                )
            if not received_any:
                break

    async def _run_offline_ws_loop(
        self,
        websocket: WebSocket,
        *,
        vault_id: str,
        language: LanguageCode,
    ) -> None:
        try:
            while True:
                packet = await websocket.receive()
                if packet.get("type") == "websocket.disconnect":
                    break

                if packet.get("bytes") is not None:
                    reply_text = (
                        "குரல் பதிவு பெறப்பட்டது (ஆஃப்லைன் டெமோ முறை)."
                        if language == "ta"
                        else "Audio chunk received (offline demo mode)."
                    )
                    msg_lang = language
                else:
                    raw_text = packet.get("text") or "{}"
                    incoming = self._parse_client_payload(
                        raw_text, vault_id=vault_id, default_lang=language
                    )
                    msg_lang = incoming.language
                    if incoming.message_type == "VIDEO_FRAME":
                        reply_text = (
                            "மருந்து அட்டை படம் பெறப்பட்டது. நேரடி Gemini Live பகுப்பாய்விற்கு GOOGLE_API_KEY அமைக்கவும்."
                            if msg_lang == "ta"
                            else "Blister pack frame received. Set GOOGLE_API_KEY for live Gemini optical triage."
                        )
                    else:
                        query = incoming.text or ""
                        reply_text = (
                            f"உங்கள் கேள்வி ('{query}') பெறப்பட்டது. மருத்துவ ஆலோசனைக்கு மருத்துவர்/மருந்தாளரை அணுகவும்."
                            if msg_lang == "ta"
                            else f"Received query ('{query}'). Please verify dosage with a licensed doctor or pharmacist."
                        )

                await self._send_envelope(
                    websocket,
                    LiveTriageMessage(
                        message_id=f"demo-{uuid4().hex[:10]}",
                        vault_id=vault_id,
                        timestamp=_utc_now_iso(),
                        direction="SERVER_TO_CLIENT",
                        message_type="TRIAGE_RESPONSE",
                        language=msg_lang,
                        text=reply_text,
                        is_final=True,
                        disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                    ),
                )
        except WebSocketDisconnect:
            logger.info("Offline demo live triage disconnected for vault=%s", vault_id)

    @staticmethod
    def _parse_client_payload(
        raw_text: str,
        *,
        vault_id: str,
        default_lang: LanguageCode,
    ) -> LiveTriageMessage:
        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError:
            payload = {"text": raw_text}

        if isinstance(payload, dict) and {"message_id", "direction", "message_type"}.issubset(payload.keys()):
            return LiveTriageMessage.model_validate(payload)

        msg_type = "TEXT_QUERY"
        if isinstance(payload, dict):
            if payload.get("image_base64"):
                msg_type = "VIDEO_FRAME"
            elif payload.get("audio_base64"):
                msg_type = "AUDIO_CHUNK"
            lang = payload.get("lang") or payload.get("language") or default_lang
            return LiveTriageMessage(
                message_id=f"cli-{uuid4().hex[:10]}",
                vault_id=str(payload.get("vault_id") or vault_id),
                timestamp=_utc_now_iso(),
                direction="CLIENT_TO_SERVER",
                message_type=msg_type,  # type: ignore[arg-type]
                language=lang,  # type: ignore[arg-type]
                text=payload.get("text"),
                audio_base64=payload.get("audio_base64"),
                image_base64=payload.get("image_base64"),
                mime_type=payload.get("mime_type"),
            )

        return LiveTriageMessage(
            message_id=f"cli-{uuid4().hex[:10]}",
            vault_id=vault_id,
            timestamp=_utc_now_iso(),
            direction="CLIENT_TO_SERVER",
            message_type="TEXT_QUERY",
            language=default_lang,
            text=raw_text,
        )

    @staticmethod
    async def _send_envelope(websocket: WebSocket, message: LiveTriageMessage) -> None:
        await websocket.send_text(message.model_dump_json())
