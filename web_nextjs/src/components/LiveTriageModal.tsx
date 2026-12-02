"use client";

import { useEffect, useRef, useState } from "react";
import {
  Camera,
  CameraOff,
  Send,
  ShieldAlert,
  Volume2,
  X,
} from "lucide-react";

import {
  analyzeLiveFrameHttp,
  createLiveTriageSocket,
  type LiveTriageClientHandle,
} from "@/lib/api";
import type { LanguageCode, LiveTriageMessage } from "@/types/unkooda";

interface LiveTriageModalProps {
  open: boolean;
  onClose: () => void;
  vaultId: string;
  language: LanguageCode;
}

export function LiveTriageModal({
  open,
  onClose,
  vaultId,
  language,
}: LiveTriageModalProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const socketRef = useRef<LiveTriageClientHandle | null>(null);

  const [connected, setConnected] = useState(false);
  const [liveState, setLiveState] = useState<string>("connecting");
  const [wsError, setWsError] = useState("");
  const [reconnectTick, setReconnectTick] = useState(0);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [queryText, setQueryText] = useState("");
  const [httpBusy, setHttpBusy] = useState(false);
  const [messages, setMessages] = useState<LiveTriageMessage[]>([]);

  useEffect(() => {
    if (!open) return;

    const connectTimer = setTimeout(() => {
      if (socketRef.current?.socket.readyState === WebSocket.CONNECTING) {
        setWsError(
          language === "ta"
            ? "நேரடி இணைப்பு நேரம் முடிந்தது. HTTP fallback மூலம் தொடரலாம்."
            : "WebSocket connection timed out; HTTP frame fallback remains active."
        );
        socketRef.current.close();
      }
    }, 10000);

    const handle = createLiveTriageSocket({
      vaultId,
      lang: language,
      onOpen: () => {
        clearTimeout(connectTimer);
        setWsError("");
        setConnected(true);
        setLiveState("connected");
      },
      onClose: () => {
        clearTimeout(connectTimer);
        setConnected(false);
        setLiveState("reconnecting");
      },
      onError: () => {
        clearTimeout(connectTimer);
        setConnected(false);
        setLiveState("reconnecting");
        setWsError(
          language === "ta"
            ? "நேரடி WebSocket இணைப்பு துண்டிக்கப்பட்டது."
            : "Live triage WebSocket disconnected. HTTP fallback is ready or click Reconnect."
        );
      },
      onMessage: (msg) => {
        if (msg.state) {
          setLiveState(msg.state);
        }
        if (msg.message_type === "ERROR") {
          setConnected(false);
          setWsError(msg.text || "Gemini Live error.");
        }
        setMessages((prev) => [msg, ...prev].slice(0, 20));
      },
    });
    socketRef.current = handle;

    return () => {
      clearTimeout(connectTimer);
      handle.close();
      socketRef.current = null;
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      setConnected(false);
      setCameraActive(false);
    };
  }, [open, vaultId, language, reconnectTick]);

  const startWebcam = async () => {
    setCameraError("");
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: 640, height: 480 },
        audio: false,
      });
      streamRef.current = media;
      if (videoRef.current) {
        videoRef.current.srcObject = media;
      }
      setCameraActive(true);
    } catch (err) {
      setCameraError(
        err instanceof Error
          ? err.message
          : "Camera permission unavailable in this browser context."
      );
    }
  };

  const stopWebcam = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
  };

  const captureFrameBase64 = (): string => {
    if (!videoRef.current || !canvasRef.current) return "";
    const video = videoRef.current;
    const canvas = canvasRef.current;
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (!ctx) return "";
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.78);
    return dataUrl.split(",")[1] || "";
  };

  const captureAndSendFrame = async () => {
    const base64 = captureFrameBase64();
    if (!base64) return;
    if (connected && socketRef.current) {
      socketRef.current.sendVideoFrame(base64, "image/jpeg");
      return;
    }
    setHttpBusy(true);
    try {
      const msg = await analyzeLiveFrameHttp({
        vaultId,
        lang: language,
        imageBase64: base64,
        mimeType: "image/jpeg",
      });
      setMessages((prev) => [msg, ...prev].slice(0, 20));
    } catch (err) {
      setWsError(err instanceof Error ? err.message : "HTTP triage failed.");
    } finally {
      setHttpBusy(false);
    }
  };

  const handleSendQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = queryText.trim();
    if (!trimmed) return;
    setQueryText("");

    if (connected && socketRef.current) {
      socketRef.current.sendTextQuery(trimmed, language);
      return;
    }

    setHttpBusy(true);
    try {
      const imageBase64 = cameraActive ? captureFrameBase64() : undefined;
      const msg = await analyzeLiveFrameHttp({
        vaultId,
        lang: language,
        imageBase64: imageBase64 || undefined,
        text: trimmed,
      });
      setMessages((prev) => [msg, ...prev].slice(0, 20));
    } catch (err) {
      setWsError(err instanceof Error ? err.message : "HTTP triage query failed.");
    } finally {
      setHttpBusy(false);
    }
  };

  const speakResponse = (text: string, lang: LanguageCode) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.lang = lang === "ta" ? "ta-IN" : "en-IN";
    window.speechSynthesis.speak(utt);
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div className="w-full max-w-3xl rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                connected ? "bg-emerald-500" : "bg-amber-500"
              }`}
            />
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Webcam Live Optical &amp; Voice Triage
              </h2>
              <p className="text-xs text-slate-500">
                WebSocket: /ws/v1/live-triage ·{" "}
                {connected
                  ? liveState === "fallback_multimodal"
                    ? "Gemini 2.5 Flash Fallback Active"
                    : "Live AI Connected"
                  : "Standby / HTTP Fallback Ready"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {!connected && (
              <button
                type="button"
                onClick={() => {
                  setWsError("");
                  setReconnectTick((n) => n + 1);
                }}
                className="rounded-lg border border-teal-300 bg-teal-50 px-2.5 py-1 text-xs font-semibold text-teal-800 hover:bg-teal-100"
              >
                Reconnect
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {wsError && (
          <div className="mb-3 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-950">
            {wsError}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {/* Webcam pane */}
          <div className="space-y-3">
            <div className="relative flex aspect-video items-center justify-center overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`h-full w-full object-cover ${
                  cameraActive ? "block" : "hidden"
                }`}
              />
              {!cameraActive && (
                <div className="p-4 text-center text-xs text-slate-300">
                  <Camera className="mx-auto mb-2 h-8 w-8 text-teal-400" />
                  Hold a medicine blister strip or Rx sheet up to your webcam
                  after starting camera preview.
                </div>
              )}
              <canvas ref={canvasRef} className="hidden" />
            </div>

            {cameraError && (
              <p className="text-xs font-medium text-rose-600">{cameraError}</p>
            )}

            <div className="flex flex-wrap gap-2">
              {!cameraActive ? (
                <button
                  type="button"
                  onClick={() => void startWebcam()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
                >
                  <Camera className="h-3.5 w-3.5" />
                  Start Webcam
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => void captureAndSendFrame()}
                    disabled={httpBusy}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
                  >
                    <Camera className="h-3.5 w-3.5" />
                    {httpBusy ? "Inspecting..." : "Scan Frame Now"}
                  </button>
                  <button
                    type="button"
                    onClick={stopWebcam}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <CameraOff className="h-3.5 w-3.5" />
                    Stop Camera
                  </button>
                </>
              )}
            </div>

            <form onSubmit={(e) => void handleSendQuery(e)} className="flex gap-2">
              <input
                type="text"
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                placeholder={
                  language === "ta"
                    ? "எ.கா: அம்மாவுக்கு BP இருக்கு, இந்த மாத்திரை சாப்பிடலாமா?"
                    : "Ask: Is this tablet safe with BP meds or filter coffee?"
                }
                className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900"
              />
              <button
                type="submit"
                disabled={httpBusy}
                className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                {httpBusy ? "..." : "Ask"}
              </button>
            </form>
          </div>

          {/* Live response stream pane */}
          <div className="flex max-h-80 flex-col gap-2 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 p-3">
            {messages.length === 0 ? (
              <p className="my-auto text-center text-xs text-slate-500">
                Waiting for Gemini Multimodal Live telemetry...
              </p>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.message_id}
                  className={`rounded-lg border p-2.5 text-xs ${
                    msg.message_type === "SAFETY_ALERT" ||
                    msg.message_type === "ERROR"
                      ? "border-rose-300 bg-rose-50 text-rose-950"
                      : "border-slate-200 bg-white text-slate-800"
                  }`}
                >
                  <div className="mb-1 flex items-center justify-between">
                    <span className="font-bold uppercase tracking-wide text-[10px] text-teal-800">
                      {msg.message_type}
                    </span>
                    {msg.text && (
                      <button
                        type="button"
                        onClick={() => speakResponse(msg.text || "", msg.language)}
                        className="text-slate-500 hover:text-teal-700"
                        title="Speak response"
                      >
                        <Volume2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                  {msg.detected_medicine && (
                    <div className="mb-1 font-semibold text-slate-900">
                      Medicine: {msg.detected_medicine}
                    </div>
                  )}
                  {(msg.expiry_date || msg.batch_number) && (
                    <div className="mb-1 flex gap-2 text-[11px] text-slate-600">
                      {msg.expiry_date && <span>EXP: {msg.expiry_date}</span>}
                      {msg.batch_number && <span>Batch: {msg.batch_number}</span>}
                    </div>
                  )}
                  {msg.text && <p className="leading-relaxed">{msg.text}</p>}
                  {msg.alerts.length > 0 && (
                    <div className="mt-1.5 flex items-center gap-1 font-semibold text-rose-700">
                      <ShieldAlert className="h-3.5 w-3.5" />
                      {msg.alerts[0].title}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
