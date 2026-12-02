"use client";

import { useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CalendarPlus,
  Camera,
  CheckCircle2,
  Clock,
  FileUp,
  IndianRupee,
  QrCode,
  Radio,
  ShieldAlert,
  Sparkles,
} from "lucide-react";

import {
  AgentStepper,
  type ParallelAgentLanesState,
} from "@/components/AgentStepper";
import { ClinicalErrorBoundary } from "@/components/ClinicalErrorBoundary";
import { EmergencyQrModal } from "@/components/EmergencyQrModal";
import { LiveTriageModal } from "@/components/LiveTriageModal";
import { PillScheduleCard } from "@/components/PillScheduleCard";
import { UnkoodaLogo } from "@/components/UnkoodaLogo";
import { useVault } from "@/components/VaultProvider";
import {
  ALLOWED_UPLOAD_TYPES,
  BilingualApiError,
  MAX_UPLOAD_SIZE_BYTES,
  analyzeDocumentStream,
  type AgentStatusEvent,
} from "@/lib/api";
import { downloadIcsFile, generateMedicationIcs } from "@/lib/ics";
import {
  SAMPLE_PRESETS,
  type SamplePreset,
} from "@/lib/samples";
import type {
  DocumentSourceType,
  SafetyAlert,
} from "@/types/unkooda";

const INITIAL_LANES: ParallelAgentLanesState = {
  rx_auditor: "idle",
  analytics_agent: "idle",
  vernacular_agent: "idle",
  synthesizer: "idle",
};

function AlertSeverityBadge({ severity }: { severity: SafetyAlert["severity"] }) {
  if (severity === "HIGH") {
    return (
      <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-800">
        HIGH RISK
      </span>
    );
  }
  if (severity === "MODERATE") {
    return (
      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900">
        TIMING / DIET
      </span>
    );
  }
  return (
    <span className="rounded-full bg-teal-100 px-2 py-0.5 text-[10px] font-bold text-teal-800">
      INFO
    </span>
  );
}

export default function CaregiverHubPage() {
  const {
    vaultId,
    preferredLang,
    audits,
    activeAudit,
    setActiveAudit,
    recordAuditResult,
    emergencyProfile,
    vaultSyncError,
    vaultLoading,
  } = useVault();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [docType, setDocType] = useState<DocumentSourceType>("PRESCRIPTION");
  const [previewUrl, setPreviewUrl] = useState<string>("");
  const [previewLabel, setPreviewLabel] = useState<string>(
    "No document selected"
  );
  const [lanes, setLanes] = useState<ParallelAgentLanesState>(INITIAL_LANES);
  const [liveTimings, setLiveTimings] = useState<Record<string, number>>({});
  const [statusNote, setStatusNote] = useState<string>(
    "Ready · Upload a prescription, pharmacy bill, or lab report to run live Gemini ADK agents"
  );
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [liveModalOpen, setLiveModalOpen] = useState(false);
  const [qrModalOpen, setQrModalOpen] = useState(false);
  const [errorBanner, setErrorBanner] = useState<{
    en: string;
    ta: string;
  } | null>(null);

  const applyStatusEvent = (ev: AgentStatusEvent) => {
    const mappedStatus =
      ev.status === "completed"
        ? "completed"
        : ev.status === "error"
          ? "error"
          : "running";
    if (typeof ev.duration_ms === "number" && ev.duration_ms > 0) {
      setLiveTimings((prev) => ({
        ...prev,
        [ev.agent]: ev.duration_ms as number,
      }));
    }
    setLanes((prev) => {
      if (ev.agent === "rx_auditor") {
        return { ...prev, rx_auditor: mappedStatus };
      }
      if (ev.agent === "analytics_agent") {
        return { ...prev, analytics_agent: mappedStatus };
      }
      if (ev.agent === "vernacular_agent") {
        return { ...prev, vernacular_agent: mappedStatus };
      }
      if (ev.agent === "result_synthesizer" || ev.agent === "orchestrator") {
        return {
          ...prev,
          rx_auditor: mappedStatus,
          analytics_agent: mappedStatus,
          vernacular_agent: mappedStatus,
          synthesizer: mappedStatus,
        };
      }
      return prev;
    });
    setStatusNote(ev.message);
  };

  const runAnalysis = async (
    file: File | Blob,
    filename: string,
    targetDocType: DocumentSourceType
  ) => {
    setErrorBanner(null);
    setIsAnalyzing(true);
    setLiveTimings({});
    setLanes({
      rx_auditor: "running",
      analytics_agent: "running",
      vernacular_agent: "running",
      synthesizer: "running",
    });

    setStatusNote("Streaming to live FastAPI + Google ADK ParallelAgent...");

    try {
      const result = await analyzeDocumentStream({
        file,
        filename,
        docType: targetDocType,
        vaultId,
        lang: preferredLang,
        demoMode: false,
        onStatus: applyStatusEvent,
      });
      setLanes({
        rx_auditor: "completed",
        analytics_agent: "completed",
        vernacular_agent: "completed",
        synthesizer: "completed",
      });
      setStatusNote("Verified via live FastAPI + Google ADK Gemini pipeline");
      await recordAuditResult(result);
    } catch (err) {
      setLanes({
        ...INITIAL_LANES,
        rx_auditor: "error",
        analytics_agent: "error",
        vernacular_agent: "error",
        synthesizer: "error",
      });
      if (err instanceof BilingualApiError) {
        setErrorBanner({ en: err.message, ta: err.messageTa });
      } else {
        const message =
          err instanceof Error ? err.message : "Live Gemini pipeline failed.";
        setErrorBanner({
          en: message,
          ta: `பகுப்பாய்வு பிழை: ${message}`,
        });
      }
      setStatusNote("Live analysis failed — see diagnostic error banner below.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleFileSelected = async (file: File) => {
    setErrorBanner(null);
    if (file.size > MAX_UPLOAD_SIZE_BYTES) {
      setErrorBanner({
        en: "Selected file exceeds the 10 MB limit. Please upload a smaller image or PDF.",
        ta: "தேர்ந்தெடுக்கப்பட்ட கோப்பு 10 MB-ஐ விட அதிகமாக உள்ளது. சிறிய JPEG, PNG அல்லது PDF பதிவேற்றவும்.",
      });
      return;
    }
    const lowerName = file.name.toLowerCase();
    const validExt =
      lowerName.endsWith(".jpg") ||
      lowerName.endsWith(".jpeg") ||
      lowerName.endsWith(".png") ||
      lowerName.endsWith(".pdf");
    if (file.type && !ALLOWED_UPLOAD_TYPES.has(file.type) && !validExt) {
      setErrorBanner({
        en: "Unsupported file format. Only JPEG, PNG, and PDF files are accepted.",
        ta: "JPEG, PNG மற்றும் PDF கோப்புகள் மட்டுமே ஏற்கப்படும்.",
      });
      return;
    }

    const objectUrl = URL.createObjectURL(file);
    setPreviewUrl(objectUrl);
    setPreviewLabel(file.name);
    await runAnalysis(file, file.name, docType);
  };

  const handleRunSample = async (preset: SamplePreset) => {
    setErrorBanner(null);
    setDocType(preset.docType);
    setPreviewUrl(preset.imageUrl);
    setPreviewLabel(preset.label);
    try {
      const response = await fetch(preset.imageUrl);
      if (!response.ok) {
        throw new Error(`Failed to load sample image (${response.status})`);
      }
      const blob = await response.blob();
      await runAnalysis(
        blob,
        preset.imageUrl.split("/").pop() || "sample.png",
        preset.docType
      );
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Failed to load sample image.";
      setErrorBanner({
        en: msg,
        ta: `மாதிரி படத்தை ஏற்ற முடியவில்லை: ${msg}`,
      });
    }
  };

  const handleDownloadIcs = () => {
    if (!activeAudit) return;
    const ics =
      activeAudit.caregiver_digest?.ics_calendar_content ||
      generateMedicationIcs(
        activeAudit.medicines,
        emergencyProfile?.patient_name || "Family Member",
        vaultId
      );
    downloadIcsFile(ics, `unkooda-${vaultId}-schedule.ics`);
  };

  return (
    <ClinicalErrorBoundary sectionName="Caregiver Command Center">
      <div className="space-y-6">
        {/* Hero strip */}
        <section className="flex flex-col justify-between gap-4 rounded-2xl border border-teal-200 bg-gradient-to-r from-teal-900 via-teal-800 to-slate-900 p-5 text-white shadow-sm lg:flex-row lg:items-center">
          <div className="flex items-start gap-3.5">
            <UnkoodaLogo size={46} framed className="hidden sm:inline-flex mt-0.5" />
            <div className="space-y-1">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-semibold text-teal-100">
                <Sparkles className="h-3 w-3" />
                Bilingual Tamil &amp; English Prescription Guardian
              </div>
              <h1 className="text-xl font-bold tracking-tight sm:text-2xl">
                {preferredLang === "ta"
                  ? "உன்கூட AI — குடும்ப மருந்து பாதுகாப்பு மையம்"
                  : "Family Caregiver Command Center"}
              </h1>
              <p className="max-w-2xl text-xs text-teal-100/90 sm:text-sm">
                Scan handwritten prescriptions, pharmacy bills, or multi-visit lab
                reports. Three Google ADK agents verify dosages, South Indian
                diet conflicts, Jan Aushadhi savings, and Tamil voice schedules in
                parallel.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={() => setLiveModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-xs font-bold text-teal-950 shadow-sm hover:bg-teal-50"
            >
              <Camera className="h-4 w-4 text-teal-700" />
              Webcam Live Triage
            </button>
            <button
              type="button"
              onClick={() => setQrModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-4 py-2.5 text-xs font-bold text-white hover:bg-white/20"
            >
              <QrCode className="h-4 w-4" />
              Emergency QR Pass
            </button>
          </div>
        </section>

        {/* Split-screen workspace */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left column: Upload, 1-click samples, preview & live Firestore feed */}
          <div className="space-y-5 lg:col-span-5">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">
                  1. Upload Prescription, Bill or Lab Report
                </h2>
                <select
                  value={docType}
                  onChange={(e) =>
                    setDocType(e.target.value as DocumentSourceType)
                  }
                  aria-label="Document source type"
                  className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-800"
                >
                  <option value="PRESCRIPTION">Prescription</option>
                  <option value="PHARMACY_BILL">Pharmacy Bill</option>
                  <option value="LAB_REPORT">Lab Report</option>
                  <option value="BLISTER_PACK">Blister Pack</option>
                </select>
              </div>

              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setIsDragging(false);
                  const dropped = e.dataTransfer.files?.[0];
                  if (dropped) void handleFileSelected(dropped);
                }}
                onClick={() => fileInputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    fileInputRef.current?.click();
                  }
                }}
                className={`cursor-pointer rounded-xl border-2 border-dashed p-5 text-center transition-colors ${
                  isDragging
                    ? "border-teal-500 bg-teal-50"
                    : "border-slate-300 bg-slate-50 hover:border-teal-400 hover:bg-teal-50/30"
                }`}
              >
                <FileUp className="mx-auto mb-2 h-7 w-7 text-teal-700" />
                <p className="text-xs font-semibold text-slate-800">
                  {isAnalyzing
                    ? "Running Parallel ADK Pipeline..."
                    : "Drop Rx / Bill / Lab Image or Click to Browse"}
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Supports PNG, JPG, PDF · Syncs live to vault{" "}
                  <code>{vaultId}</code>
                </p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*,.pdf"
                  className="hidden"
                  onChange={(e) => {
                    const selected = e.target.files?.[0];
                    if (selected) void handleFileSelected(selected);
                  }}
                />
              </div>

              {/* One-click demo sample presets */}
              <div className="mt-4">
                <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                  Instant 1-Click Demo Presets (Non-PII)
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {SAMPLE_PRESETS.map((preset) => (
                    <button
                      key={preset.id}
                      type="button"
                      disabled={isAnalyzing}
                      onClick={() => void handleRunSample(preset)}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-left transition-all hover:border-teal-400 hover:bg-teal-50/40 disabled:opacity-50"
                    >
                      <div className="text-xs font-bold text-slate-900">
                        {preferredLang === "ta"
                          ? preset.tamilLabel
                          : preset.label}
                      </div>
                      <p className="mt-1 text-[11px] leading-snug text-slate-600">
                        {preset.description}
                      </p>
                    </button>
                  ))}
                </div>
              </div>

              {/* Active document preview */}
              <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="mb-2 flex items-center justify-between text-[11px] font-semibold text-slate-600">
                  <span>Document Preview</span>
                  <span className="truncate max-w-48">{previewLabel}</span>
                </div>
                <div className="relative flex h-56 w-full items-center justify-center overflow-hidden rounded-lg border border-slate-200 bg-white">
                  {previewUrl ? (
                    <Image
                      src={previewUrl}
                      alt={previewLabel}
                      fill
                      unoptimized
                      className="object-contain p-1"
                    />
                  ) : (
                    <span className="px-4 text-center text-xs text-slate-400">
                      Upload an Rx/Bill/Lab file or click a sample image above
                      to run live Gemini extraction.
                    </span>
                  )}
                </div>
              </div>
            </section>

            {/* Live Firestore Family Vault Feed */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Radio className="h-4 w-4 text-emerald-600" />
                  <h2 className="text-sm font-bold text-slate-900">
                    Live Family Vault Feed
                  </h2>
                </div>
                <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                  {audits.length} Record(s)
                </span>
              </div>

              <div className="space-y-2 max-h-64 overflow-y-auto">
                {audits.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-slate-200 p-3 text-center text-xs text-slate-500">
                    {vaultLoading
                      ? "Loading persisted vault records..."
                      : "No audits recorded yet in this vault."}
                  </p>
                ) : (
                  audits.map((item) => {
                    const selected =
                      activeAudit !== null &&
                      item.audit_id === activeAudit.audit_id;
                  return (
                    <button
                      key={item.audit_id}
                      type="button"
                      onClick={() => setActiveAudit(item)}
                      className={`w-full rounded-lg border p-3 text-left transition-colors ${
                        selected
                          ? "border-teal-400 bg-teal-50/50"
                          : "border-slate-200 bg-white hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-slate-900">
                          {item.source_type.replace("_", " ")} ·{" "}
                          {item.medicines.length > 0
                            ? `${item.medicines.length} Meds`
                            : `${item.biomarkers.length} Biomarkers`}
                        </span>
                        <span className="inline-flex items-center gap-1 text-[10px] text-slate-500">
                          <Clock className="h-3 w-3" />
                          {item.created_at.slice(0, 10)}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-1 text-[11px] text-slate-600">
                        {preferredLang === "ta"
                          ? item.caregiver_digest?.summary_ta ||
                            item.doctor_brief_en
                          : item.caregiver_digest?.summary_en ||
                            item.doctor_brief_en}
                      </p>
                    </button>
                  );
                })
                )}
              </div>
            </section>
          </div>

          {/* Right column: 3-lane ADK stepper, KPIs, Safety Alerts & Pill Schedule */}
          <div className="space-y-5 lg:col-span-7">
            <AgentStepper
              lanes={lanes}
              statusNote={statusNote}
              agentTimings={
                Object.keys(liveTimings).length > 0
                  ? liveTimings
                  : activeAudit?.agent_timings
              }
              totalDurationMs={activeAudit?.duration_ms}
              citations={
                activeAudit?.generic_savings
                  .map((s) => s.source_citation)
                  .filter((c): c is string => Boolean(c)) ?? []
              }
            />

            {(errorBanner || vaultSyncError) && (
              <div
                role="alert"
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 p-4 text-xs text-rose-950"
              >
                <div className="space-y-1">
                  <div className="font-bold">
                    {preferredLang === "ta"
                      ? (errorBanner || vaultSyncError)!.ta
                      : (errorBanner || vaultSyncError)!.en}
                  </div>
                  <div className="text-[11px] text-rose-800">
                    {preferredLang === "ta"
                      ? (errorBanner || vaultSyncError)!.en
                      : (errorBanner || vaultSyncError)!.ta}
                  </div>
                </div>
              </div>
            )}

            {!activeAudit ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
                <h3 className="text-sm font-bold text-slate-900">
                  No Live Audits Loaded Yet
                </h3>
                <p className="mx-auto mt-1.5 max-w-md text-xs text-slate-500">
                  {vaultLoading
                    ? `Checking vault '${vaultId}' for persisted audits...`
                    : `Upload a handwritten prescription, pharmacy bill, or lab report to run the 3 parallel Google ADK + Gemini agents and persist real results to vault '${vaultId}'.`}
                </p>
              </div>
            ) : (
              <>
                {/* KPI & Quick Navigation Strip */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
                    <div className="text-xs font-semibold text-emerald-800">
                      Jan Aushadhi Savings
                    </div>
                    <div className="mt-1 flex items-center gap-0.5 text-2xl font-extrabold tabular-nums text-emerald-950">
                      <IndianRupee className="h-5 w-5" />
                      {activeAudit.total_monthly_savings_inr.toLocaleString("en-IN")}
                      <span className="ml-1 text-xs font-semibold text-emerald-700">
                        /mo
                      </span>
                    </div>
                    <Link
                      href="/analytics"
                      className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-emerald-900 hover:underline"
                    >
                      Open Savings &amp; Lab Charts
                      <ArrowRight className="h-3 w-3" />
                    </Link>
                  </div>

                  <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
                    <div className="text-xs font-semibold text-amber-900">
                      Safety &amp; Diet Alerts
                    </div>
                    <div className="mt-1 text-2xl font-extrabold tabular-nums text-amber-950">
                      {activeAudit.alerts.length}
                    </div>
                    <div className="mt-2 text-xs text-amber-800">
                      Includes South Indian food-drug guardrails
                    </div>
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-white p-4">
                    <div className="text-xs font-semibold text-slate-600">
                      Caregiver Actions
                    </div>
                    <div className="mt-2 flex flex-col gap-1.5">
                      <button
                        type="button"
                        onClick={handleDownloadIcs}
                        disabled={activeAudit.medicines.length === 0}
                        className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
                      >
                        <CalendarPlus className="h-3.5 w-3.5" />
                        Export .ics Reminders
                      </button>
                      <Link
                        href="/doctor-brief"
                        className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                      >
                        1-Page Doctor Brief
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>
                  </div>
                </div>

                {/* Safety & South Indian Dietary Guard Alerts */}
                <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="mb-3 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <ShieldAlert className="h-4 w-4 text-rose-600" />
                      <h2 className="text-base font-semibold text-slate-900">
                        Clinical, Allergy &amp; South Indian Food-Drug Alerts
                      </h2>
                    </div>
                  </div>

                  {activeAudit.alerts.length === 0 ? (
                    <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-900">
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      No drug-drug, allergy, or dietary timing conflicts flagged.
                    </div>
                  ) : (
                    <div className="space-y-2.5">
                      {activeAudit.alerts.map((alert, idx) => (
                        <div
                          key={`${alert.category}-${idx}`}
                          className={`rounded-xl border p-3.5 ${
                            alert.severity === "HIGH"
                              ? "border-rose-200 bg-rose-50/70"
                              : alert.severity === "MODERATE"
                                ? "border-amber-200 bg-amber-50/70"
                                : "border-slate-200 bg-slate-50"
                          }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <AlertTriangle
                                className={`h-4 w-4 ${
                                  alert.severity === "HIGH"
                                    ? "text-rose-600"
                                    : alert.severity === "MODERATE"
                                      ? "text-amber-700"
                                      : "text-teal-700"
                                }`}
                              />
                              <h3 className="text-xs font-bold text-slate-900">
                                {alert.title}
                              </h3>
                            </div>
                            <AlertSeverityBadge severity={alert.severity} />
                          </div>
                          <p className="mt-1.5 text-xs leading-relaxed text-slate-800">
                            {preferredLang === "ta"
                              ? alert.explanation_ta
                              : alert.explanation_en}
                          </p>
                          <p className="mt-1 text-[11px] text-slate-500">
                            {preferredLang === "ta"
                              ? alert.explanation_en
                              : alert.explanation_ta}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                {/* Color-coded Morning / Afternoon / Night Pill Schedule */}
                <PillScheduleCard
                  medicines={activeAudit.medicines}
                  language={preferredLang}
                  tamilAudioUrl={activeAudit.tamil_audio_url}
                  englishAudioUrl={activeAudit.english_audio_url}
                  tamilSummary={activeAudit.caregiver_digest?.summary_ta}
                  englishSummary={activeAudit.caregiver_digest?.summary_en}
                />
              </>
            )}
          </div>
        </div>
      </div>

      <LiveTriageModal
        open={liveModalOpen}
        onClose={() => setLiveModalOpen(false)}
        vaultId={vaultId}
        language={preferredLang}
      />

      <EmergencyQrModal
        profile={emergencyProfile}
        open={qrModalOpen}
        onClose={() => setQrModalOpen(false)}
      />
    </ClinicalErrorBoundary>
  );
}
