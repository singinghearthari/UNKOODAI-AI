"""Security helpers for UNKOODA AI: upload validation and sliding-window rate limiting."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import RLock

from fastapi import HTTPException, Request

ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "application/pdf",
}

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}


def detect_magic_mime(file_bytes: bytes) -> str | None:
    """Sniff file header bytes and return canonical JPEG/PNG/PDF MIME type, or None."""
    if file_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if file_bytes.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def validate_uploaded_document(
    *,
    file_bytes: bytes,
    content_type: str | None,
    filename: str | None,
    max_bytes: int = 10 * 1024 * 1024,
) -> str:
    """Validate uploaded Rx/bill/lab file size and strict JPEG/PNG/PDF signature.

    Returns the verified canonical MIME type (`image/jpeg`, `image/png`, or `application/pdf`).
    """
    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty. Please choose a valid JPEG, PNG, or PDF document.",
        )

    if len(file_bytes) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=(
                f"File exceeds {max_mb:.0f} MB limit. Please upload a smaller JPEG, PNG, or PDF file. "
                f"(கோப்பு அளவு {max_mb:.0f} MB-ஐ விட அதிகமாக உள்ளது.)"
            ),
        )

    sniffed = detect_magic_mime(file_bytes)
    if sniffed is None:
        raise HTTPException(
            status_code=415,
            detail=(
                "Unsupported file format. Only valid JPEG, PNG, or PDF files are accepted. "
                "(JPEG, PNG அல்லது PDF கோப்புகள் மட்டுமே ஏற்கப்படும்.)"
            ),
        )

    normalized_ct = (content_type or "").split(";")[0].strip().lower()
    if normalized_ct and normalized_ct not in ALLOWED_MIME_TYPES and normalized_ct != "application/octet-stream":
        raise HTTPException(
            status_code=415,
            detail=(
                f"Unsupported media type '{normalized_ct}'. Only JPEG, PNG, or PDF are allowed."
            ),
        )

    if filename:
        dot_idx = filename.rfind(".")
        if dot_idx != -1:
            ext = filename[dot_idx:].lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise HTTPException(
                    status_code=415,
                    detail=f"Unsupported file extension '{ext}'. Use .jpg, .jpeg, .png, or .pdf.",
                )

    return sniffed


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-client sliding-window rate limiter."""

    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0) -> None:
        self._max_requests = max(1, max_requests)
        self._window_seconds = max(1.0, window_seconds)
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = RLock()

    def check_or_raise(self, client_key: str) -> None:
        now = time.monotonic()
        cutoff = now - self._window_seconds

        with self._lock:
            bucket = self._buckets[client_key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()

            if len(bucket) >= self._max_requests:
                retry_after = max(1, int(self._window_seconds - (now - bucket[0])))
                raise HTTPException(
                    status_code=429,
                    detail=(
                        "Too many requests. Please wait a moment and try again. "
                        "(அதிகமான கோரிக்கைகள்; சிறிது நேரம் கழித்து முயற்சிக்கவும்.)"
                    ),
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


def extract_client_ip(request: Request) -> str:
    """Extract client identifier for rate limiting."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"
