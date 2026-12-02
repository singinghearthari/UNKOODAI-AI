import type {
  BiomarkerPoint,
  DoctorBrief,
  DocumentSourceType,
  EmergencyProfile,
  LanguageCode,
  LiveTriageMessage,
  MedicineItem,
  PrescriptionAuditResult,
} from "@/types/unkooda";

export interface AgentStatusEvent {
  agent: string;
  status: string;
  message: string;
  duration_ms?: number;
}

export interface BackendHealthResponse {
  status: string;
  service: string;
  agents: string[];
  demo_mode?: boolean;
  gemini_configured: boolean;
  gemini_model?: string;
  firestore_mode: string;
  max_upload_mb?: number;
  disclaimer: string;
}

export interface VaultStateSnapshot {
  vault_id: string;
  storage_mode: string;
  profile: EmergencyProfile | null;
  prescriptions: PrescriptionAuditResult[];
  biomarkers: BiomarkerPoint[];
  active_medications?: MedicineItem[];
  active_medication_labels?: string[];
  updated_at?: string | null;
}

export class BilingualApiError extends Error {
  constructor(
    messageEn: string,
    public readonly messageTa: string,
    public readonly statusCode?: number
  ) {
    super(messageEn);
    this.name = "BilingualApiError";
  }
}

export const MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024;
export const ALLOWED_UPLOAD_TYPES = new Set([
  "image/jpeg",
  "image/jpg",
  "image/png",
  "application/pdf",
]);

export function getApiBaseUrl(): string {
  return (
    process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "") ||
    "http://localhost:8000"
  );
}

export function getWsBaseUrl(): string {
  if (process.env.NEXT_PUBLIC_WS_BASE_URL) {
    return process.env.NEXT_PUBLIC_WS_BASE_URL.replace(/\/+$/, "");
  }
  const api = getApiBaseUrl();
  if (api.startsWith("https://")) {
    return api.replace(/^https:\/\//, "wss://");
  }
  return api.replace(/^http:\/\//, "ws://");
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new BilingualApiError(
        `Request timed out waiting for UNKOODA AI backend (${getApiBaseUrl()}).`,
        "சர்வர் பதில் அளிக்க நேரம் முடிந்தது. மீண்டும் முயற்சிக்கவும்.",
        504
      );
    }
    throw new BilingualApiError(
      `Cannot reach UNKOODA AI backend at ${getApiBaseUrl()}. Verify the FastAPI server is running.`,
      "UNKOODA AI சர்வரை இணைக்க முடியவில்லை. FastAPI சர்வர் இயங்குகிறதா எனச் சரிபார்க்கவும்."
    );
  } finally {
    clearTimeout(timer);
  }
}

function extractDetailMessage(bodyText: string): string {
  const trimmed = bodyText.trim();
  if (!trimmed) return "Server error";
  try {
    const parsed = JSON.parse(trimmed) as { detail?: unknown; message?: unknown };
    if (typeof parsed.detail === "string" && parsed.detail.trim()) {
      return parsed.detail.trim();
    }
    if (typeof parsed.message === "string" && parsed.message.trim()) {
      return parsed.message.trim();
    }
  } catch {
    // Plain-text error payload
  }
  return trimmed;
}

function mapHttpFailure(status: number, bodyText: string): BilingualApiError {
  const detail = extractDetailMessage(bodyText);
  if (status === 413) {
    return new BilingualApiError(
      "File exceeds the 10 MB upload limit.",
      "கோப்பு அளவு 10 MB-ஐ விட அதிகமாக உள்ளது.",
      413
    );
  }
  if (status === 415) {
    return new BilingualApiError(
      "Unsupported file type. Upload a valid JPEG, PNG, or PDF file.",
      "JPEG, PNG அல்லது PDF கோப்புகள் மட்டுமே ஏற்கப்படும்.",
      415
    );
  }
  if (status === 422) {
    return new BilingualApiError(
      `Validation / Configuration Error (422): ${detail}`,
      `கட்டமைப்பு அல்லது சரிபார்ப்பு பிழை (422): ${detail}`,
      422
    );
  }
  if (status === 429) {
    return new BilingualApiError(
      "Rate limit reached. Please wait a few seconds and retry.",
      "அதிகமான கோரிக்கைகள். சில வினாடிகள் கழித்து மீண்டும் முயற்சிக்கவும்.",
      429
    );
  }
  if (status === 504) {
    return new BilingualApiError(
      `Gemini analysis timed out (504): ${detail}`,
      "Gemini பகுப்பாய்வு நேரம் முடிந்தது. மீண்டும் முயற்சிக்கவும்.",
      504
    );
  }
  return new BilingualApiError(
    `Backend / Gemini API failed (${status}): ${detail}`,
    `சேவை / Gemini API பிழை (${status}): ${detail}`,
    status
  );
}

export async function checkBackendHealth(): Promise<BackendHealthResponse> {
  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/health`,
    { method: "GET", cache: "no-store" },
    6000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as BackendHealthResponse;
}

export async function fetchVaultState(
  vaultId: string,
  days = 180
): Promise<VaultStateSnapshot> {
  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/vault/${encodeURIComponent(vaultId)}?days=${days}`,
    { method: "GET", cache: "no-store" },
    8000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as VaultStateSnapshot;
}

export async function fetchVaultPrescriptions(
  vaultId: string,
  days = 180
): Promise<PrescriptionAuditResult[]> {
  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/vault/${encodeURIComponent(
      vaultId
    )}/prescriptions?days=${days}`,
    { method: "GET", cache: "no-store" },
    8000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as PrescriptionAuditResult[];
}

export async function analyzeDocument(params: {
  file: File | Blob;
  filename?: string;
  docType: DocumentSourceType;
  vaultId: string;
  lang: LanguageCode;
  demoMode?: boolean;
}): Promise<PrescriptionAuditResult> {
  const formData = new FormData();
  formData.append("file", params.file, params.filename ?? "upload.png");
  formData.append("doc_type", params.docType);
  formData.append("vault_id", params.vaultId);
  formData.append("lang", params.lang);
  formData.append("demo_mode", String(Boolean(params.demoMode)));

  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/analyze`,
    { method: "POST", body: formData },
    50000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as PrescriptionAuditResult;
}

export async function analyzeDocumentStream(params: {
  file: File | Blob;
  filename?: string;
  docType: DocumentSourceType;
  vaultId: string;
  lang: LanguageCode;
  demoMode?: boolean;
  onStatus?: (event: AgentStatusEvent) => void;
}): Promise<PrescriptionAuditResult> {
  const formData = new FormData();
  formData.append("file", params.file, params.filename ?? "upload.png");
  formData.append("doc_type", params.docType);
  formData.append("vault_id", params.vaultId);
  formData.append("lang", params.lang);
  formData.append("demo_mode", String(Boolean(params.demoMode)));

  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/analyze/stream`,
    { method: "POST", body: formData },
    50000
  );

  if (!res.ok || !res.body) {
    throw mapHttpFailure(res.status, await res.text());
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: PrescriptionAuditResult | null = null;

  const processBlock = (block: string) => {
    const lines = block.split(/\r?\n/);
    let eventName = "message";
    const dataLines: string[] = [];

    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }

    if (dataLines.length === 0) return;
    const rawJson = dataLines.join("\n");
    const parsed = JSON.parse(rawJson) as unknown;

    if (eventName === "agent_status") {
      params.onStatus?.(parsed as AgentStatusEvent);
    } else if (eventName === "complete") {
      finalResult = parsed as PrescriptionAuditResult;
    } else if (eventName === "error") {
      const errObj = parsed as { detail?: string; detail_ta?: string };
      throw new BilingualApiError(
        errObj.detail || "ADK streaming error",
        errObj.detail_ta || "ADK பகுப்பாய்வு பிழை."
      );
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sepIndex = buffer.indexOf("\n\n");
    while (sepIndex !== -1) {
      const block = buffer.slice(0, sepIndex).trim();
      buffer = buffer.slice(sepIndex + 2);
      if (block) {
        processBlock(block);
      }
      sepIndex = buffer.indexOf("\n\n");
    }
  }

  if (buffer.trim()) {
    processBlock(buffer.trim());
  }

  if (!finalResult) {
    throw new BilingualApiError(
      "Stream ended without a final PrescriptionAuditResult payload.",
      "பகுப்பாய்வு முடிவு பெறப்படவில்லை. மீண்டும் முயற்சிக்கவும்."
    );
  }
  return finalResult;
}

export async function fetchDoctorBrief(params: {
  vaultId: string;
  periodDays?: number;
  preferredLang?: LanguageCode;
}): Promise<DoctorBrief> {
  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/doctor-brief`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        vault_id: params.vaultId,
        period_days: params.periodDays ?? 90,
        preferred_lang: params.preferredLang ?? "ta",
      }),
    },
    15000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as DoctorBrief;
}

export async function fetchEmergencyCard(
  token: string
): Promise<EmergencyProfile> {
  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/emergency/${encodeURIComponent(token)}`,
    { method: "GET", cache: "no-store" },
    10000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as EmergencyProfile;
}

export async function upsertEmergencyProfile(
  profile: EmergencyProfile
): Promise<EmergencyProfile> {
  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/emergency/profile`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(profile),
    },
    10000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as EmergencyProfile;
}

export interface LiveTriageClientHandle {
  socket: WebSocket;
  sendVideoFrame: (base64Jpeg: string, mimeType?: string) => void;
  sendAudioChunk: (base64Pcm: string, mimeType?: string) => void;
  sendTextQuery: (text: string, lang?: LanguageCode) => void;
  close: () => void;
}

export function createLiveTriageSocket(params: {
  vaultId: string;
  lang: LanguageCode;
  onMessage: (message: LiveTriageMessage) => void;
  onOpen?: () => void;
  onError?: (err: Event) => void;
  onClose?: (ev: CloseEvent) => void;
}): LiveTriageClientHandle {
  const wsUrl = `${getWsBaseUrl()}/ws/v1/live-triage?vault_id=${encodeURIComponent(
    params.vaultId
  )}&lang=${encodeURIComponent(params.lang)}`;

  const socket = new WebSocket(wsUrl);
  let keepaliveTimer: ReturnType<typeof setInterval> | null = null;

  socket.onopen = () => {
    keepaliveTimer = setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: "ping" }));
      }
    }, 15000);
    params.onOpen?.();
  };

  socket.onmessage = (event: MessageEvent) => {
    try {
      const parsed = JSON.parse(String(event.data)) as LiveTriageMessage;
      if (parsed.type === "pong" || parsed.text === "keepalive") {
        return;
      }
      params.onMessage(parsed);
    } catch {
      // Ignore malformed non-JSON control messages
    }
  };

  socket.onerror = (ev) => {
    params.onError?.(ev);
  };

  socket.onclose = (ev) => {
    if (keepaliveTimer) clearInterval(keepaliveTimer);
    params.onClose?.(ev);
  };

  const buildEnvelope = (
    messageType: LiveTriageMessage["message_type"],
    extra: Partial<LiveTriageMessage>
  ): LiveTriageMessage => ({
    message_id: `web-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    vault_id: params.vaultId,
    timestamp: new Date().toISOString(),
    direction: "CLIENT_TO_SERVER",
    message_type: messageType,
    language: params.lang,
    alerts: [],
    is_final: false,
    ...extra,
  });

  return {
    socket,
    sendVideoFrame: (base64Jpeg: string, mimeType = "image/jpeg") => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(
          JSON.stringify(
            buildEnvelope("VIDEO_FRAME", {
              image_base64: base64Jpeg,
              mime_type: mimeType,
            })
          )
        );
      }
    },
    sendAudioChunk: (base64Pcm: string, mimeType = "audio/pcm;rate=16000") => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(
          JSON.stringify(
            buildEnvelope("AUDIO_CHUNK", {
              audio_base64: base64Pcm,
              mime_type: mimeType,
            })
          )
        );
      }
    },
    sendTextQuery: (text: string, langOverride?: LanguageCode) => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(
          JSON.stringify(
            buildEnvelope("TEXT_QUERY", {
              language: langOverride ?? params.lang,
              text,
              is_final: true,
            })
          )
        );
      }
    },
    close: () => {
      if (keepaliveTimer) clearInterval(keepaliveTimer);
      if (
        socket.readyState === WebSocket.OPEN ||
        socket.readyState === WebSocket.CONNECTING
      ) {
        socket.close();
      }
    },
  };
}

export async function analyzeLiveFrameHttp(params: {
  vaultId: string;
  lang: LanguageCode;
  imageBase64?: string;
  mimeType?: string;
  text?: string;
}): Promise<LiveTriageMessage> {
  const res = await fetchWithTimeout(
    `${getApiBaseUrl()}/api/v1/live-triage/frame`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        vault_id: params.vaultId,
        language: params.lang,
        image_base64: params.imageBase64,
        mime_type: params.mimeType ?? "image/jpeg",
        text: params.text,
      }),
    },
    25000
  );
  if (!res.ok) {
    throw mapHttpFailure(res.status, await res.text());
  }
  return (await res.json()) as LiveTriageMessage;
}
