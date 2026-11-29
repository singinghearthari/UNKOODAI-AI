"use client";

import { useEffect, useState } from "react";
import {
  CalendarPlus,
  Check,
  Copy,
  FileText,
  Printer,
  QrCode,
  ShieldAlert,
} from "lucide-react";

import { ClinicalErrorBoundary } from "@/components/ClinicalErrorBoundary";
import { EmergencyQrModal } from "@/components/EmergencyQrModal";
import { UnkoodaLogo } from "@/components/UnkoodaLogo";
import { useVault } from "@/components/VaultProvider";
import { fetchDoctorBrief } from "@/lib/api";
import { downloadIcsFile, generateMedicationIcs } from "@/lib/ics";
import { buildFallbackDoctorBrief } from "@/lib/samples";
import type { DoctorBrief } from "@/types/unkooda";

export default function DoctorBriefPage() {
  const { vaultId, preferredLang, audits, emergencyProfile } = useVault();
  const [brief, setBrief] = useState<DoctorBrief>(() =>
    buildFallbackDoctorBrief(vaultId, audits, emergencyProfile)
  );
  const [copiedWhatsApp, setCopiedWhatsApp] = useState(false);
  const [qrOpen, setQrOpen] = useState(false);

  useEffect(() => {
    let active = true;
    fetchDoctorBrief({
      vaultId,
      periodDays: 90,
      preferredLang,
    })
      .then((remote) => {
        if (active && remote.active_medications.length > 0) {
          setBrief(remote);
        }
      })
      .catch(() => {
        if (active) {
          setBrief(buildFallbackDoctorBrief(vaultId, audits, emergencyProfile));
        }
      });
    return () => {
      active = false;
    };
  }, [vaultId, preferredLang, audits, emergencyProfile]);

  const handleDownloadIcs = () => {
    const ics =
      brief.ics_content ||
      generateMedicationIcs(
        brief.active_medications,
        emergencyProfile.patient_name,
        vaultId
      );
    downloadIcsFile(ics, `unkooda-${vaultId}-doctor-brief.ics`);
  };

  const handleCopyWhatsAppDigest = async () => {
    const medsText = brief.active_medications
      .map(
        (m) =>
          `• ${m.brand_name} (${m.dosage}) - ${m.schedule_code} [${m.meal_instruction}]`
      )
      .join("\n");
    const questionsText = brief.questions_ta
      .map((q, idx) => `${idx + 1}. ${q}`)
      .join("\n");
    const digest =
      `*UNKOODA AI — Family Caregiver Digest (${emergencyProfile.patient_name})*\n` +
      `Allergies: ${emergencyProfile.severe_allergies.join(", ") || "None"}\n\n` +
      `*Active Schedule:*\n${medsText}\n\n` +
      `*Doctor Visit Questions (தமிழ்):*\n${questionsText}\n\n` +
      `_${brief.disclaimer}_`;

    await navigator.clipboard.writeText(digest);
    setCopiedWhatsApp(true);
    setTimeout(() => setCopiedWhatsApp(false), 2500);
  };

  return (
    <ClinicalErrorBoundary sectionName="Clinical Doctor Brief">
      <div className="space-y-6">
        {/* Toolbar (hidden during print) */}
        <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold text-teal-800">
              <FileText className="h-4 w-4" />
              1-Page Physician Consultation Summary
            </div>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">
              Ask My Doctor — Clinical Brief &amp; Caregiver Export
            </h1>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Printer className="h-3.5 w-3.5" />
              Print 1-Page Brief
            </button>
            <button
              type="button"
              onClick={handleDownloadIcs}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-800"
            >
              <CalendarPlus className="h-3.5 w-3.5" />
              Download .ics Calendar
            </button>
            <button
              type="button"
              onClick={() => void handleCopyWhatsAppDigest()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-900 hover:bg-emerald-100"
            >
              {copiedWhatsApp ? (
                <Check className="h-3.5 w-3.5" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
              {copiedWhatsApp ? "Copied for WhatsApp" : "Copy WhatsApp Digest"}
            </button>
            <button
              type="button"
              onClick={() => setQrOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
            >
              <QrCode className="h-3.5 w-3.5" />
              Emergency QR Pass
            </button>
          </div>
        </div>

        {/* Printable 1-page Clinical Brief Sheet */}
        <article className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm print:border-0 print:p-0 print:shadow-none">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-4">
            <div className="flex items-start gap-3">
              <UnkoodaLogo size={44} framed />
              <div>
                <div className="text-xs font-bold uppercase tracking-wider text-teal-700">
                  UNKOODA AI · Clinical Consultation Brief ({brief.period_days}-Day Lookback)
                </div>
                <h2 className="mt-1 text-xl font-bold text-slate-900">
                  {emergencyProfile.patient_name} ({emergencyProfile.age}Y)
                </h2>
                <p className="mt-1 text-xs text-slate-600">
                  {brief.patient_summary}
                </p>
              </div>
            </div>

            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs">
              <div className="font-bold text-rose-900">
                Blood Group: {emergencyProfile.blood_group}
              </div>
              <div className="text-rose-800">
                Allergies:{" "}
                {emergencyProfile.severe_allergies.join(", ") || "None"}
              </div>
            </div>
          </div>

          {/* Active Regimen */}
          <section className="mt-5">
            <h3 className="mb-2 text-sm font-bold text-slate-900">
              1. Active Medications &amp; Meal Timing
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-semibold">Brand</th>
                    <th className="py-2 pr-3 font-semibold">Active Salt</th>
                    <th className="py-2 pr-3 font-semibold">Dose</th>
                    <th className="py-2 pr-3 font-semibold">Schedule</th>
                    <th className="py-2 font-semibold">Meal Instruction</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {brief.active_medications.map((med) => (
                    <tr key={`${med.brand_name}-${med.schedule_code}`}>
                      <td className="py-2 pr-3 font-semibold text-slate-900">
                        {med.brand_name}
                      </td>
                      <td className="py-2 pr-3 text-slate-700">
                        {med.generic_salt}
                      </td>
                      <td className="py-2 pr-3 text-slate-700">{med.dosage}</td>
                      <td className="py-2 pr-3 font-mono font-semibold text-teal-800">
                        {med.schedule_code}
                      </td>
                      <td className="py-2 text-slate-700">
                        {med.meal_instruction} ({med.duration_days}d)
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Key Alerts & Biomarker Summary */}
          <div className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-2">
            <section>
              <h3 className="mb-2 text-sm font-bold text-slate-900">
                2. Flagged Clinical &amp; Dietary Notes
              </h3>
              <ul className="space-y-2 text-xs">
                {brief.key_alerts.map((alert, idx) => (
                  <li
                    key={`${alert.title}-${idx}`}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-2.5"
                  >
                    <span className="font-bold text-slate-900">
                      [{alert.severity}] {alert.title}:
                    </span>{" "}
                    <span className="text-slate-700">
                      {alert.explanation_en}
                    </span>
                  </li>
                ))}
              </ul>
            </section>

            <section>
              <h3 className="mb-2 text-sm font-bold text-slate-900">
                3. Longitudinal Lab Biomarker Summary
              </h3>
              <ul className="space-y-2 text-xs">
                {brief.biomarker_trends.map((trend) => (
                  <li
                    key={trend.test_name}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-2.5"
                  >
                    <span className="font-bold text-slate-900">
                      {trend.test_name}:
                    </span>{" "}
                    <span className="text-slate-700">{trend.summary_en}</span>
                  </li>
                ))}
              </ul>
            </section>
          </div>

          {/* 3 Bilingual Questions */}
          <section className="mt-5 rounded-xl border border-teal-200 bg-teal-50/40 p-4">
            <h3 className="mb-2.5 text-sm font-bold text-teal-950">
              4. &ldquo;Ask My Doctor&rdquo; — 3 Bilingual Visit Questions
            </h3>
            <ol className="space-y-2.5 text-xs">
              {brief.questions_en.slice(0, 3).map((qEn, idx) => (
                <li
                  key={idx}
                  className="rounded-lg border border-white bg-white p-3 shadow-2xs"
                >
                  <div className="font-semibold text-slate-900">
                    {idx + 1}. {qEn}
                  </div>
                  {brief.questions_ta[idx] && (
                    <div className="mt-1 text-teal-800">
                      {brief.questions_ta[idx]}
                    </div>
                  )}
                </li>
              ))}
            </ol>
          </section>

          <div className="mt-5 flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-[11px] text-slate-600">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
            <span>{brief.disclaimer}</span>
          </div>
        </article>
      </div>

      <EmergencyQrModal
        profile={emergencyProfile}
        open={qrOpen}
        onClose={() => setQrOpen(false)}
      />
    </ClinicalErrorBoundary>
  );
}
