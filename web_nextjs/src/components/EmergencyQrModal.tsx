"use client";

import Link from "next/link";
import { QRCodeSVG } from "qrcode.react";
import { ExternalLink, Phone, ShieldAlert, X } from "lucide-react";

import type { EmergencyProfile } from "@/types/unkooda";

interface EmergencyQrModalProps {
  profile: EmergencyProfile | null;
  open: boolean;
  onClose: () => void;
}

export function EmergencyQrModal({
  profile,
  open,
  onClose,
}: EmergencyQrModalProps) {
  if (!open) return null;

  if (!profile) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">
              Emergency Medical ID
            </h2>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <p className="text-xs leading-relaxed text-slate-600">
            No Emergency Medical Profile is saved in this vault yet. Save an
            emergency profile via{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5">
              POST /api/v1/emergency/profile
            </code>{" "}
            or the Flutter mobile app to generate a verifiable QR medical pass.
          </p>
        </div>
      </div>
    );
  }

  const token = profile.public_token || profile.vault_id;
  const origin =
    typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
  const verificationUrl = `${origin}/emergency/${encodeURIComponent(token)}`;

  const qrPayload = JSON.stringify({
    name: profile.patient_name,
    age: profile.age,
    blood_group: profile.blood_group,
    allergies: profile.severe_allergies,
    active_meds: profile.active_medications,
    ice: `${profile.emergency_contact_name} (${profile.emergency_contact_phone})`,
    url: verificationUrl,
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Emergency Medical ID &amp; Offline QR Pass
            </h2>
            <p className="text-xs text-slate-500">
              Token-scoped read-only emergency pass for paramedics &amp; hospitals
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex flex-col items-center gap-5 rounded-xl border border-rose-200 bg-rose-50/40 p-5 sm:flex-row">
          <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
            <QRCodeSVG
              value={qrPayload}
              size={156}
              level="M"
              fgColor="#0F172A"
              bgColor="#FFFFFF"
            />
          </div>

          <div className="flex-1 space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-sm font-bold text-slate-900">
                {profile.patient_name} ({profile.age}Y)
              </span>
              <span className="rounded-md bg-rose-700 px-2 py-0.5 text-xs font-extrabold text-white">
                Blood: {profile.blood_group}
              </span>
            </div>

            <div className="flex items-start gap-1.5 text-rose-900">
              <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-600" />
              <span>
                <strong>Severe Allergies:</strong>{" "}
                {profile.severe_allergies.join(", ") || "None recorded"}
              </span>
            </div>

            <p className="text-slate-700">
              <strong>Conditions:</strong>{" "}
              {profile.chronic_conditions.join(", ") || "None"}
            </p>

            <div className="flex items-center gap-1.5 text-slate-800">
              <Phone className="h-3.5 w-3.5 text-teal-700" />
              <span>
                <strong>ICE:</strong> {profile.emergency_contact_name} ·{" "}
                {profile.emergency_contact_phone}
              </span>
            </div>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] text-slate-500">
            Token: <code className="rounded bg-slate-100 px-1.5 py-0.5">{token}</code>
          </span>
          <Link
            href={`/emergency/${encodeURIComponent(token)}`}
            onClick={onClose}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
          >
            Open Public Emergency Card
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
