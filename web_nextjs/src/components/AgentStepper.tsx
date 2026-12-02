"use client";

import {
  AlertCircle,
  CheckCircle2,
  CircleDashed,
  Clock,
  FileSearch,
  Languages,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";

export type AgentLaneStatus = "idle" | "running" | "completed" | "error";

export interface ParallelAgentLanesState {
  rx_auditor: AgentLaneStatus;
  analytics_agent: AgentLaneStatus;
  vernacular_agent: AgentLaneStatus;
  synthesizer: AgentLaneStatus;
}

interface AgentStepperProps {
  lanes: ParallelAgentLanesState;
  statusNote?: string;
  agentTimings?: Record<string, number>;
  totalDurationMs?: number;
  citations?: string[];
}

const LANE_CONFIG = [
  {
    key: "rx_auditor" as const,
    title: "Rx & Safety Auditor",
    subtitle: "Structured Outputs · Food-Drug & Allergy Guard",
    defaultCitation: "Clinical Shorthand · South Indian Diet Guard",
    icon: FileSearch,
  },
  {
    key: "analytics_agent" as const,
    title: "Price & Lab Analytics",
    subtitle: "Google Search Grounding · Code Execution",
    defaultCitation: "PMBJP Jan Aushadhi · CDSCO Grounding",
    icon: TrendingUp,
  },
  {
    key: "vernacular_agent" as const,
    title: "Vernacular & Caregiver",
    subtitle: "Tamil/English Schedule · Cloud TTS · .ics",
    defaultCitation: "Cloud TTS (ta-IN / en-IN) · RFC 5545 .ics",
    icon: Languages,
  },
];

function CircularProgressRing({ status }: { status: AgentLaneStatus }) {
  const radius = 14;
  const circumference = 2 * Math.PI * radius;
  const strokeColor =
    status === "completed"
      ? "#059669"
      : status === "running"
        ? "#0D9488"
        : status === "error"
          ? "#E11D48"
          : "#CBD5E1";

  return (
    <div className="relative flex h-9 w-9 shrink-0 items-center justify-center">
      <svg
        className={`h-9 w-9 -rotate-90 ${status === "running" ? "animate-spin" : ""}`}
        viewBox="0 0 36 36"
      >
        <circle
          cx="18"
          cy="18"
          r={radius}
          fill="none"
          stroke="#E2E8F0"
          strokeWidth="3"
        />
        <circle
          cx="18"
          cy="18"
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={
            status === "completed" || status === "error"
              ? 0
              : status === "running"
                ? circumference * 0.45
                : circumference * 0.85
          }
        />
      </svg>
      <span className="absolute">
        {status === "completed" ? (
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
        ) : status === "error" ? (
          <AlertCircle className="h-3.5 w-3.5 text-rose-600" />
        ) : status === "running" ? (
          <span className="block h-2 w-2 rounded-full bg-teal-600" />
        ) : (
          <CircleDashed className="h-3.5 w-3.5 text-slate-400" />
        )}
      </span>
    </div>
  );
}

function StatusBadge({ status }: { status: AgentLaneStatus }) {
  switch (status) {
    case "running":
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-bold text-teal-800 ring-1 ring-teal-200">
          Running
        </span>
      );
    case "completed":
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-800 ring-1 ring-emerald-200">
          Verified
        </span>
      );
    case "error":
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[10px] font-bold text-rose-800 ring-1 ring-rose-200">
          Error
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-500">
          Standby
        </span>
      );
  }
}

export function AgentStepper({
  lanes,
  statusNote,
  agentTimings = {},
  totalDurationMs,
  citations = [],
}: AgentStepperProps) {
  return (
    <section
      aria-label="Google ADK Parallel Agent Execution"
      className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="rounded-lg bg-teal-50 p-1.5 text-teal-700">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900">
              Google ADK Parallel Telemetry Pipeline
            </h2>
            <p className="text-[11px] text-slate-500">
              {statusNote || "3 Concurrent Sub-Agents via asyncio.gather"}
            </p>
          </div>
        </div>

        {totalDurationMs !== undefined && totalDurationMs > 0 && (
          <span className="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-teal-50 px-2.5 py-1 text-[11px] font-bold tabular-nums text-teal-900">
            <Clock className="h-3 w-3 text-teal-700" />
            Total: {(totalDurationMs / 1000).toFixed(2)}s ({totalDurationMs} ms)
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {LANE_CONFIG.map((lane) => {
          const Icon = lane.icon;
          const status = lanes[lane.key];
          const durationMs = agentTimings[lane.key];
          const citationText =
            lane.key === "analytics_agent" && citations.length > 0
              ? citations.slice(0, 2).join(" · ")
              : lane.defaultCitation;

          const activeClass =
            status === "running"
              ? "border-teal-400 bg-teal-50/40"
              : status === "completed"
                ? "border-emerald-300 bg-emerald-50/30"
                : status === "error"
                  ? "border-rose-300 bg-rose-50/40"
                  : "border-slate-200 bg-slate-50/60";

          return (
            <div
              key={lane.key}
              className={`flex flex-col justify-between rounded-xl border p-3.5 transition-all ${activeClass}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-start gap-2.5">
                  <CircularProgressRing status={status} />
                  <div>
                    <div className="flex items-center gap-1.5">
                      <Icon className="h-3.5 w-3.5 text-teal-700" />
                      <p className="text-xs font-bold text-slate-900">
                        {lane.title}
                      </p>
                    </div>
                    <p className="mt-0.5 text-[11px] leading-snug text-slate-500">
                      {lane.subtitle}
                    </p>
                  </div>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-1.5 border-t border-slate-200/70 pt-2">
                <span className="max-w-44 truncate text-[10px] font-medium text-slate-500">
                  {citationText}
                </span>
                <div className="flex items-center gap-1.5">
                  {durationMs !== undefined && durationMs > 0 && (
                    <span className="rounded-md bg-slate-900 px-1.5 py-0.5 font-mono text-[10px] font-bold tabular-nums text-white">
                      {durationMs} ms
                    </span>
                  )}
                  <StatusBadge status={status} />
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
