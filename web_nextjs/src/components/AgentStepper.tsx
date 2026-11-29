"use client";

import {
  CheckCircle2,
  CircleDashed,
  FileSearch,
  Languages,
  Loader2,
  ShieldCheck,
  TrendingUp,
  AlertCircle,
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
}

const LANE_CONFIG = [
  {
    key: "rx_auditor" as const,
    title: "Rx & Safety Auditor",
    subtitle: "Structured Outputs · Food-Drug & Allergy Guard",
    icon: FileSearch,
  },
  {
    key: "analytics_agent" as const,
    title: "Price & Lab Analytics",
    subtitle: "Google Search Grounding · Code Execution",
    icon: TrendingUp,
  },
  {
    key: "vernacular_agent" as const,
    title: "Vernacular & Caregiver",
    subtitle: "Tamil/English Schedule · Cloud TTS · .ics",
    icon: Languages,
  },
];

function StatusBadge({ status }: { status: AgentLaneStatus }) {
  switch (status) {
    case "running":
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-teal-800 ring-1 ring-teal-200">
          <Loader2 className="h-3 w-3 animate-spin" />
          Running
        </span>
      );
    case "completed":
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800 ring-1 ring-emerald-200">
          <CheckCircle2 className="h-3 w-3" />
          Verified
        </span>
      );
    case "error":
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-[11px] font-semibold text-rose-800 ring-1 ring-rose-200">
          <AlertCircle className="h-3 w-3" />
          Error
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
          <CircleDashed className="h-3 w-3" />
          Standby
        </span>
      );
  }
}

export function AgentStepper({ lanes, statusNote }: AgentStepperProps) {
  return (
    <section
      aria-label="Google ADK Parallel Agent Execution"
      className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-teal-700" />
          <h2 className="text-sm font-semibold text-slate-900">
            Google ADK Parallel Verification Pipeline
          </h2>
        </div>
        <span className="text-xs font-medium text-slate-500">
          {statusNote || "3 Concurrent Sub-Agents + Synthesizer"}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {LANE_CONFIG.map((lane) => {
          const Icon = lane.icon;
          const status = lanes[lane.key];
          const activeClass =
            status === "running"
              ? "border-teal-400 bg-teal-50/40"
              : status === "completed"
                ? "border-emerald-300 bg-emerald-50/30"
                : status === "error"
                  ? "border-rose-300 bg-rose-50/40"
                  : "border-slate-200 bg-slate-50/50";

          return (
            <div
              key={lane.key}
              className={`rounded-lg border p-3 transition-colors ${activeClass}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="rounded-md bg-white p-1.5 shadow-xs ring-1 ring-slate-200">
                    <Icon className="h-4 w-4 text-teal-700" />
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-slate-900">
                      {lane.title}
                    </p>
                    <p className="text-[11px] text-slate-500">{lane.subtitle}</p>
                  </div>
                </div>
                <StatusBadge status={status} />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
