"""Bidirectional WebSocket relay for Gemini Multimodal Live API optical & voice triage."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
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
    ) -> None:
        self._settings = settings or get_settings()
        self._sync_service = sync_service
        self._genai_client_factory = genai_client_factory or (
            lambda api_key: genai.Client(api_key=api_key)
        )

    async def handle_websocket(
        self,
        websocket: WebSocket,
        *,
        vault_id: str = "demo-family-vault",
        language: LanguageCode = "ta",
    ) -> None:
        """Accept a client WebSocket and bridge it to Gemini Live (or offline demo relay)."""
        await websocket.accept()
        vault_ctx = self._sync_service.get_vault_context(vault_id)

        await self._send_envelope(
            websocket,
            LiveTriageMessage(
                message_id=f"live-{uuid4().hex[:10]}",
                vault_id=vault_id,
                timestamp=_utc_now_iso(),
                direction="SERVER_TO_CLIENT",
                message_type="SESSION_STATUS",
                language=language,
                text=(
                    "Live triage connected."
                    if self._settings.has_google_api_key
                    else "Live triage connected in offline demo mode (set GOOGLE_API_KEY for live Gemini stream)."
                ),
                is_final=False,
                disclaimer=CLINICAL_SAFETY_DISCLAIMER,
            ),
        )

        if not self._settings.has_google_api_key:
            await self._run_offline_ws_loop(websocket, vault_id=vault_id, language=language)
            return

        client = self._genai_client_factory(self._settings.google_api_key)
        config = build_live_connect_config(language, vault_ctx)

        try:
            async with asyncio.timeout(self._settings.live_connect_timeout_seconds):
                live_cm = client.aio.live.connect(
                    model=self._settings.gemini_live_model,
                    config=config,
                )
                live_session = await live_cm.__aenter__()
        except TimeoutError:
            await self._send_envelope(
                websocket,
                LiveTriageMessage(
                    message_id=f"err-{uuid4().hex[:10]}",
                    vault_id=vault_id,
                    timestamp=_utc_now_iso(),
                    direction="SERVER_TO_CLIENT",
                    message_type="ERROR",
                    language=language,
                    text=(
                        "நேரடி Gemini இணைப்பு நேரம் முடிந்தது. மீண்டும் முயற்சிக்கவும்."
                        if language == "ta"
                        else "Gemini Live connection timed out. Please retry or inspect offline."
                    ),
                    is_final=True,
                    disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                ),
            )
            return
        except Exception as exc:
            logger.warning("Gemini Live connection failed (%s)", exc)
            await self._send_envelope(
                websocket,
                LiveTriageMessage(
                    message_id=f"err-{uuid4().hex[:10]}",
                    vault_id=vault_id,
                    timestamp=_utc_now_iso(),
                    direction="SERVER_TO_CLIENT",
                    message_type="ERROR",
                    language=language,
                    text=(
                        f"நேரடி இணைப்பு துண்டிக்கப்பட்டது ({exc})."
                        if language == "ta"
                        else f"Live triage stream unavailable ({exc})."
                    ),
                    is_final=True,
                    disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                ),
            )
            return

        try:
            client_task = asyncio.create_task(
                self._forward_client_to_gemini(
                    websocket,
                    live_session,
                    vault_id=vault_id,
                    default_lang=language,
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
                if exc and not isinstance(exc, WebSocketDisconnect):
                    raise exc
        except WebSocketDisconnect:
            logger.info("Live triage WebSocket disconnected for vault=%s", vault_id)
        except Exception as exc:
            logger.warning("Gemini Live session error (%s)", exc)
            try:
                await self._send_envelope(
                    websocket,
                    LiveTriageMessage(
                        message_id=f"err-{uuid4().hex[:10]}",
                        vault_id=vault_id,
                        timestamp=_utc_now_iso(),
                        direction="SERVER_TO_CLIENT",
                        message_type="ERROR",
                        language=language,
                        text=(
                            f"நேரடி இணைப்பு தடைபட்டது: {exc}"
                            if language == "ta"
                            else f"Live triage stream interrupted: {exc}"
                        ),
                        is_final=True,
                        disclaimer=CLINICAL_SAFETY_DISCLAIMER,
                    ),
                )
            except Exception:
                pass
        finally:
            try:
                await live_cm.__aexit__(None, None, None)
            except Exception:
                pass

    async def _forward_client_to_gemini(
        self,
        websocket: WebSocket,
        live_session: Any,
        *,
        vault_id: str,
        default_lang: LanguageCode,
    ) -> None:
        while True:
            packet = await websocket.receive()
            if packet.get("type") == "websocket.disconnect":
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

            msg = self._parse_client_payload(
                raw_text,
                vault_id=vault_id,
                default_lang=default_lang,
            )
            if msg.message_type == "VIDEO_FRAME" and msg.image_base64:
                img_bytes = base64.b64decode(msg.image_base64)
                await live_session.send_realtime_input(
                    video=types.Blob(
                        data=img_bytes,
                        mime_type=msg.mime_type or "image/jpeg",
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
