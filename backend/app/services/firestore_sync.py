"""Cloud Firestore persistence service with persistent local JSON store fallback."""

from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from typing import Any

from app.config import Settings, get_settings
from app.schemas import (
    BiomarkerPoint,
    EmergencyProfile,
    MedicineItem,
    PrescriptionAuditResult,
)

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_iso(ts: str) -> datetime | None:
    if not ts:
        return None
    try:
        normalized = ts.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


class FirestoreSyncService:
    """Manages family vault prescriptions, biomarkers, and emergency QR cards.

    Automatically uses Cloud Firestore via `firebase-admin` when valid
    service-account credentials exist at `FIREBASE_SERVICE_ACCOUNT_PATH`,
    and persists to a local JSON store (`backend/data/vaults.json`) otherwise.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        firestore_client: Any | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._lock = RLock()
        self._db: Any | None = firestore_client
        self._is_mock_mode: bool = firestore_client is None
        raw_store = (self._settings.local_vault_store_path or "").strip()
        self._local_store_path: Path | None = Path(raw_store) if raw_store else None

        # Local persistent vault storage used when Firestore credentials are absent
        self._vault_docs: dict[str, dict[str, Any]] = {}
        self._profiles: dict[str, EmergencyProfile] = {}
        self._emergency_cards: dict[str, EmergencyProfile] = {}
        self._prescriptions: dict[str, dict[str, PrescriptionAuditResult]] = {}
        self._biomarkers: dict[str, list[BiomarkerPoint]] = {}

        if self._db is None:
            self._try_init_firestore()
        if self._is_mock_mode:
            self._load_local_store()

    @property
    def is_mock_mode(self) -> bool:
        """Whether the service is running on the local JSON fallback store."""
        return self._is_mock_mode

    def _try_init_firestore(self) -> None:
        cred_path = self._settings.resolved_firebase_credentials_path
        if cred_path is None:
            logger.info(
                "FIREBASE_SERVICE_ACCOUNT_PATH not configured or file missing; "
                "using persistent local vault store (%s).",
                self._local_store_path or "memory-only",
            )
            self._is_mock_mode = True
            return

        try:
            import firebase_admin
            from firebase_admin import credentials, firestore

            if not firebase_admin._apps:
                cred = credentials.Certificate(str(cred_path))
                firebase_admin.initialize_app(cred)
            self._db = firestore.client()
            self._is_mock_mode = False
            logger.info("Connected to Cloud Firestore using %s", cred_path.name)
        except Exception as exc:  # pragma: no cover - defensive runtime fallback
            logger.warning(
                "Failed to initialize Firebase Admin SDK (%s); falling back to local JSON store.",
                exc,
            )
            self._db = None
            self._is_mock_mode = True

    def _load_local_store(self) -> None:
        if self._local_store_path is None or not self._local_store_path.is_file():
            return
        try:
            raw_text = self._local_store_path.read_text(encoding="utf-8")
            if not raw_text.strip():
                return
            payload = json.loads(raw_text)
        except Exception as exc:
            logger.warning("Failed to load local vault store %s (%s)", self._local_store_path, exc)
            return

        vaults = payload.get("vaults") if isinstance(payload, dict) else None
        if not isinstance(vaults, dict):
            return

        with self._lock:
            for vault_id, entry in vaults.items():
                if not isinstance(entry, dict):
                    continue
                if entry.get("updated_at"):
                    self._vault_docs[vault_id] = {"updated_at": str(entry["updated_at"])}

                raw_profile = entry.get("profile")
                if isinstance(raw_profile, dict):
                    try:
                        self._profiles[vault_id] = EmergencyProfile.model_validate(raw_profile)
                    except Exception:
                        pass

                raw_card = entry.get("emergency_card")
                if isinstance(raw_card, dict):
                    try:
                        self._emergency_cards[vault_id] = EmergencyProfile.model_validate(raw_card)
                    except Exception:
                        pass
                elif vault_id in self._profiles:
                    self._emergency_cards[vault_id] = self._profiles[vault_id]

                raw_rx = entry.get("prescriptions")
                if isinstance(raw_rx, dict):
                    vault_rx: dict[str, PrescriptionAuditResult] = {}
                    for audit_id, raw_audit in raw_rx.items():
                        try:
                            vault_rx[audit_id] = PrescriptionAuditResult.model_validate(raw_audit)
                        except Exception:
                            pass
                    if vault_rx:
                        self._prescriptions[vault_id] = vault_rx

                raw_bio = entry.get("biomarkers")
                if isinstance(raw_bio, list):
                    pts: list[BiomarkerPoint] = []
                    for raw_pt in raw_bio:
                        try:
                            pts.append(BiomarkerPoint.model_validate(raw_pt))
                        except Exception:
                            pass
                    if pts:
                        self._biomarkers[vault_id] = pts

    def _persist_local_store(self) -> None:
        if self._local_store_path is None:
            return
        all_vault_ids = (
            set(self._vault_docs.keys())
            | set(self._profiles.keys())
            | set(self._emergency_cards.keys())
            | set(self._prescriptions.keys())
            | set(self._biomarkers.keys())
        )
        vaults_payload: dict[str, Any] = {}
        for vault_id in sorted(all_vault_ids):
            profile = self._profiles.get(vault_id)
            card = self._emergency_cards.get(vault_id)
            vaults_payload[vault_id] = {
                "updated_at": self._vault_docs.get(vault_id, {}).get("updated_at") or _utc_now_iso(),
                "profile": profile.model_dump(mode="json") if profile else None,
                "emergency_card": card.model_dump(mode="json") if card else None,
                "prescriptions": {
                    aid: audit.model_dump(mode="json")
                    for aid, audit in self._prescriptions.get(vault_id, {}).items()
                },
                "biomarkers": [
                    pt.model_dump(mode="json")
                    for pt in self._biomarkers.get(vault_id, [])
                ],
            }

        self._local_store_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._local_store_path.with_suffix(f"{self._local_store_path.suffix}.tmp")
        tmp_path.write_text(
            json.dumps({"vaults": vaults_payload}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(self._local_store_path)

    def seed_demo_vault(self, vault_id: str | None = None) -> EmergencyProfile:
        """Populate a deterministic demo family vault when running locally."""
        target_vault = vault_id or self._settings.default_vault_id
        with self._lock:
            existing = self.get_emergency_profile_by_vault(target_vault)
            if existing is not None:
                return existing

            demo_profile = EmergencyProfile(
                vault_id=target_vault,
                patient_name="Meenakshi Sundaram",
                age=68,
                blood_group="O+",
                chronic_conditions=["Type 2 Diabetes Mellitus", "Hypertension"],
                severe_allergies=["Penicillin", "Sulfa Drugs"],
                active_medications=[
                    "Metformin 500mg + Glimepiride 1mg (1-0-1 Before Food)",
                    "Telmisartan 40mg (1-0-0 After Breakfast)",
                ],
                emergency_contact_name="Karthik Sundaram (Son)",
                emergency_contact_phone="+91-98420-12345",
                preferred_language="ta",
                public_token="unkooda-demo-emergency-token",
                updated_at=_utc_now_iso(),
            )
            return self.upsert_emergency_profile(demo_profile)

    def get_vault_context(self, vault_id: str) -> dict[str, Any]:
        """Load active medications, allergies, profile, and biomarker history for a vault."""
        profile = self.get_emergency_profile_by_vault(vault_id)
        recent_audits = self.get_recent_audits(vault_id, days=180)
        biomarker_history = self.get_biomarker_history(vault_id, days=365)

        active_meds: list[MedicineItem] = []
        seen_meds: set[str] = set()
        for audit in recent_audits:
            for med in audit.medicines:
                key = f"{med.brand_name.lower()}|{med.generic_salt.lower()}|{med.dosage.lower()}"
                if key not in seen_meds:
                    seen_meds.add(key)
                    active_meds.append(med)

        active_med_labels = list(profile.active_medications) if profile else []
        for med in active_meds:
            label = f"{med.brand_name} ({med.generic_salt}) {med.dosage}".strip()
            if label not in active_med_labels:
                active_med_labels.append(label)

        return {
            "vault_id": vault_id,
            "profile": profile,
            "severe_allergies": list(profile.severe_allergies) if profile else [],
            "chronic_conditions": list(profile.chronic_conditions) if profile else [],
            "active_medications": active_meds,
            "active_medication_labels": active_med_labels,
            "biomarker_history": biomarker_history,
            "recent_audits": recent_audits,
        }

    def get_vault_state(self, vault_id: str, days: int = 180) -> dict[str, Any]:
        """Return JSON-serializable persisted state for `GET /api/v1/vault/{vault_id}`."""
        profile = self.get_emergency_profile_by_vault(vault_id)
        recent_audits = self.get_recent_audits(vault_id, days=days)
        biomarker_history = self.get_biomarker_history(vault_id, days=max(days, 365))
        ctx = self.get_vault_context(vault_id)
        updated_at = (
            (profile.updated_at if profile else None)
            or (recent_audits[0].created_at if recent_audits else None)
            or self._vault_docs.get(vault_id, {}).get("updated_at")
        )
        return {
            "vault_id": vault_id,
            "storage_mode": "local_json" if self._is_mock_mode else "cloud_firestore",
            "profile": profile.model_dump(mode="json") if profile else None,
            "prescriptions": [audit.model_dump(mode="json") for audit in recent_audits],
            "biomarkers": [pt.model_dump(mode="json") for pt in biomarker_history],
            "active_medications": [med.model_dump(mode="json") for med in ctx["active_medications"]],
            "active_medication_labels": ctx["active_medication_labels"],
            "updated_at": updated_at,
        }

    def save_audit_result(self, result: PrescriptionAuditResult) -> None:
        """Persist a validated PrescriptionAuditResult and extracted biomarkers."""
        now_iso = _utc_now_iso()
        if not self._is_mock_mode and self._db is not None:
            vault_ref = self._db.collection("vaults").document(result.vault_id)
            vault_ref.set({"updated_at": now_iso}, merge=True)

            rx_ref = vault_ref.collection("prescriptions").document(result.audit_id)
            rx_ref.set(result.model_dump(mode="json"))

            for idx, point in enumerate(result.biomarkers):
                metric_id = f"{result.audit_id}_{idx}_{point.test_name.lower().replace(' ', '_')}"
                vault_ref.collection("biomarkers").document(metric_id).set(
                    point.model_dump(mode="json")
                )

            # Sync active medications onto emergency pass if present
            card_ref = vault_ref.collection("emergency_pass").document("public_card")
            card_snap = card_ref.get()
            if getattr(card_snap, "exists", False):
                existing_card = EmergencyProfile.model_validate(card_snap.to_dict())
                merged = self._merge_active_med_names(
                    existing_card.active_medications, result.medicines
                )
                updated_card = existing_card.model_copy(
                    update={"active_medications": merged, "updated_at": now_iso}
                )
                card_ref.set(updated_card.model_dump(mode="json"))
                vault_ref.collection("profile").document("current").set(
                    updated_card.model_dump(mode="json"), merge=True
                )
            return

        with self._lock:
            self._vault_docs.setdefault(result.vault_id, {})["updated_at"] = now_iso
            vault_rx = self._prescriptions.setdefault(result.vault_id, {})
            vault_rx[result.audit_id] = result

            if result.biomarkers:
                bio_list = self._biomarkers.setdefault(result.vault_id, [])
                existing_keys = {
                    (pt.test_name.lower().strip(), pt.date.strip(), pt.value)
                    for pt in bio_list
                }
                for pt in result.biomarkers:
                    key = (pt.test_name.lower().strip(), pt.date.strip(), pt.value)
                    if key not in existing_keys:
                        bio_list.append(pt)
                        existing_keys.add(key)

            if result.vault_id in self._profiles:
                profile = self._profiles[result.vault_id]
                merged = self._merge_active_med_names(
                    profile.active_medications, result.medicines
                )
                updated = profile.model_copy(
                    update={"active_medications": merged, "updated_at": now_iso}
                )
                self._profiles[result.vault_id] = updated
                self._emergency_cards[result.vault_id] = updated

            self._persist_local_store()

    def get_recent_audits(
        self,
        vault_id: str,
        days: int = 90,
    ) -> list[PrescriptionAuditResult]:
        """Return recent PrescriptionAuditResult records within the lookback window."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        if not self._is_mock_mode and self._db is not None:
            docs = (
                self._db.collection("vaults")
                .document(vault_id)
                .collection("prescriptions")
                .stream()
            )
            audits: list[PrescriptionAuditResult] = []
            for doc in docs:
                data = doc.to_dict()
                if not data:
                    continue
                audit = PrescriptionAuditResult.model_validate(data)
                created_dt = _parse_iso(audit.created_at)
                if created_dt is None or created_dt >= cutoff:
                    audits.append(audit)
            audits.sort(key=lambda item: item.created_at, reverse=True)
            return audits

        with self._lock:
            items = list(self._prescriptions.get(vault_id, {}).values())
            filtered = [
                item
                for item in items
                if (_parse_iso(item.created_at) or datetime.now(timezone.utc)) >= cutoff
            ]
            filtered.sort(key=lambda item: item.created_at, reverse=True)
            return filtered

    def get_biomarker_history(
        self,
        vault_id: str,
        days: int = 365,
    ) -> list[BiomarkerPoint]:
        """Return chronological laboratory biomarker readings for a vault."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        if not self._is_mock_mode and self._db is not None:
            docs = (
                self._db.collection("vaults")
                .document(vault_id)
                .collection("biomarkers")
                .stream()
            )
            points: list[BiomarkerPoint] = []
            for doc in docs:
                data = doc.to_dict()
                if not data:
                    continue
                pt = BiomarkerPoint.model_validate(data)
                pt_dt = _parse_iso(pt.date)
                if pt_dt is None or pt_dt >= cutoff:
                    points.append(pt)
            points.sort(key=lambda item: item.date)
            return points

        with self._lock:
            points = list(self._biomarkers.get(vault_id, []))
            filtered = [
                pt
                for pt in points
                if (_parse_iso(pt.date) or datetime.now(timezone.utc)) >= cutoff
            ]
            filtered.sort(key=lambda item: item.date)
            return filtered

    def upsert_emergency_profile(self, profile: EmergencyProfile) -> EmergencyProfile:
        """Create or update patient profile and `emergency_pass/public_card`."""
        token = profile.public_token or secrets.token_urlsafe(24)
        updated = profile.model_copy(
            update={
                "public_token": token,
                "updated_at": profile.updated_at or _utc_now_iso(),
            }
        )

        if not self._is_mock_mode and self._db is not None:
            vault_ref = self._db.collection("vaults").document(updated.vault_id)
            vault_ref.set({"updated_at": updated.updated_at}, merge=True)
            payload = updated.model_dump(mode="json")
            vault_ref.collection("profile").document("current").set(payload)
            vault_ref.collection("emergency_pass").document("public_card").set(payload)
            return updated

        with self._lock:
            self._vault_docs.setdefault(updated.vault_id, {})["updated_at"] = (
                updated.updated_at
            )
            self._profiles[updated.vault_id] = updated
            self._emergency_cards[updated.vault_id] = updated
            self._persist_local_store()
            return updated

    def get_emergency_profile_by_vault(self, vault_id: str) -> EmergencyProfile | None:
        """Fetch the vault's emergency medical profile if present."""
        if not self._is_mock_mode and self._db is not None:
            vault_ref = self._db.collection("vaults").document(vault_id)
            card_snap = vault_ref.collection("emergency_pass").document("public_card").get()
            if getattr(card_snap, "exists", False):
                return EmergencyProfile.model_validate(card_snap.to_dict())
            prof_snap = vault_ref.collection("profile").document("current").get()
            if getattr(prof_snap, "exists", False):
                return EmergencyProfile.model_validate(prof_snap.to_dict())
            return None

        with self._lock:
            return self._emergency_cards.get(vault_id) or self._profiles.get(vault_id)

    def get_emergency_profile_by_token(self, token: str) -> EmergencyProfile | None:
        """Fetch read-only emergency pass card matching a public QR token."""
        cleaned = token.strip()
        if not cleaned:
            return None

        if not self._is_mock_mode and self._db is not None:
            matches = (
                self._db.collection_group("emergency_pass")
                .where("public_token", "==", cleaned)
                .limit(1)
                .stream()
            )
            for doc in matches:
                data = doc.to_dict()
                if data:
                    return EmergencyProfile.model_validate(data)
            return None

        with self._lock:
            for profile in self._emergency_cards.values():
                if profile.public_token == cleaned:
                    return profile
            return None

    @staticmethod
    def _merge_active_med_names(
        existing: list[str],
        new_meds: list[MedicineItem],
    ) -> list[str]:
        merged = list(existing)
        existing_lower = {item.lower() for item in existing}
        for med in new_meds:
            label = f"{med.brand_name} ({med.generic_salt}) {med.dosage} {med.schedule_code}".strip()
            if label.lower() not in existing_lower and med.brand_name.lower() not in existing_lower:
                merged.append(label)
                existing_lower.add(label.lower())
        return merged


_sync_service_singleton: FirestoreSyncService | None = None


def get_firestore_sync_service() -> FirestoreSyncService:
    """Return shared FirestoreSyncService instance for FastAPI dependencies."""
    global _sync_service_singleton
    if _sync_service_singleton is None:
        _sync_service_singleton = FirestoreSyncService(get_settings())
    return _sync_service_singleton
