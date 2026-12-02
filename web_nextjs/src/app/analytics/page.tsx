"use client";

import Link from "next/link";
import { ArrowLeft, BarChart3 } from "lucide-react";

import { BiomarkerTrendChart } from "@/components/BiomarkerTrendChart";
import { ClinicalErrorBoundary } from "@/components/ClinicalErrorBoundary";
import { SavingsChart } from "@/components/SavingsChart";
import { useVault } from "@/components/VaultProvider";

export default function AnalyticsPage() {
  const { audits, activeAudit, vaultId, preferredLang, vaultSyncError } =
    useVault();

  const savingsSource =
    (activeAudit && activeAudit.generic_savings.length > 0
      ? activeAudit
      : audits.find((a) => a.generic_savings.length > 0)) ?? null;

  const trendsSource =
    (activeAudit && activeAudit.biomarker_trends.length > 0
      ? activeAudit
      : audits.find((a) => a.biomarker_trends.length > 0)) ?? null;

  return (
    <ClinicalErrorBoundary sectionName="Savings & Biomarker Analytics">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold text-teal-800">
              <BarChart3 className="h-4 w-4" />
              Google Search Grounding + Gemini Code Execution Analytics
            </div>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">
              Jan Aushadhi Savings &amp; Lab Biomarker Trends
            </h1>
            <p className="text-xs text-slate-500">
              Vault: <code>{vaultId}</code> · Showing live persisted
              prescription savings &amp; longitudinal blood panel trajectories
            </p>
          </div>

          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Caregiver Hub
          </Link>
        </div>

        {vaultSyncError && (
          <div
            role="alert"
            className="rounded-xl border border-rose-300 bg-rose-50 p-4 text-xs text-rose-950"
          >
            <div className="font-bold">
              {preferredLang === "ta" ? vaultSyncError.ta : vaultSyncError.en}
            </div>
            <div className="mt-0.5 text-[11px] text-rose-800">
              {preferredLang === "ta" ? vaultSyncError.en : vaultSyncError.ta}
            </div>
          </div>
        )}

        <SavingsChart
          comparisons={savingsSource?.generic_savings ?? []}
          totalMonthlySavingsInr={savingsSource?.total_monthly_savings_inr ?? 0}
        />

        <BiomarkerTrendChart trends={trendsSource?.biomarker_trends ?? []} />
      </div>
    </ClinicalErrorBoundary>
  );
}
