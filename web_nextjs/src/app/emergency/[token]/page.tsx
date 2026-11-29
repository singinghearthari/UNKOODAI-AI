"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  PhoneCall,
  Pill,
  ShieldAlert,
  UserCheck,
} from "lucide-react";

import { ClinicalErrorBoundary } from "@/components/ClinicalErrorBoundary";
import { UnkoodaLogo } from "@/components/UnkoodaLogo";
import { fetchEmergencyCard } from "@/lib/api";
import { readLocalEmergencyProfile } from "@/lib/firebase";
import { DEFAULT_DEMO_EMERGENCY_PROFILE } from "@/lib/samples";
import type { EmergencyProfile } from "@/types/unkooda";

export default function PublicEmergencyPassPage() {
  const params = useParams<{ token: string }>();
  const token = decodeURIComponent(params.token || "unkooda-demo-emergency-token");

  const [profile, setProfile] = useState<EmergencyProfile | null>(() =>
    token === DEFAULT_DEMO_EMERGENCY_PROFILE.public_token
      ? DEFAULT_DEMO_EMERGENCY_PROFILE
      : null
  );
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(
    token !== DEFAULT_DEMO_EMERGENCY_PROFILE.public_token
  );

  useEffect(() => {
    let active = true;
    fetchEmergencyCard(token)
      .then((remote) => {
        if (active) {
          setProfile(remote);
          setError("");
          setLoading(false);
        }
      })
      .catch(() => {
        if (!active) return;
        const local = readLocalEmergencyProfile("demo-family-vault");
        if (
          local.public_token === token ||
          token === DEFAULT_DEMO_EMERGENCY_PROFILE.public_token
        ) {
          setProfile(local);
          setError("");
        } else {
          setError("No emergency pass matched this verification token.");
        }
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token]);

  return (
    <ClinicalErrorBoundary sectionName="Emergency Medical ID">
      <div className="mx-auto max-w-2xl space-y-5">
        <div className="flex items-center justify-between">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-800 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Return to Caregiver Hub
          </Link>
          <span className="rounded-full bg-rose-100 px-3 py-1 text-[11px] font-bold text-rose-800">
            READ-ONLY EMERGENCY MEDICAL PASS
          </span>
        </div>

        {loading ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 shadow-sm">
            Verifying emergency token...
          </div>
        ) : error || !profile ? (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center text-sm font-medium text-rose-900">
            {error || "Emergency profile unavailable."}
          </div>
        ) : (
          <div className="overflow-hidden rounded-2xl border-2 border-rose-300 bg-white shadow-md">
            <div className="flex flex-wrap items-center justify-between gap-4 bg-rose-700 px-6 py-5 text-white">
              <div className="flex items-center gap-3">
                <UnkoodaLogo size={46} framed />
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-rose-100">
                    UNKOODA AI · Emergency Medical ID
                  </div>
                  <h1 className="text-xl font-extrabold">
                    {profile.patient_name} ({profile.age} Years)
                  </h1>
                </div>
              </div>

              <div className="rounded-xl bg-white px-4 py-2 text-center text-rose-800 shadow-xs">
                <div className="text-[10px] font-bold uppercase">Blood Group</div>
                <div className="text-2xl font-black leading-none">
                  {profile.blood_group}
                </div>
              </div>
            </div>

            <div className="space-y-5 p-6">
              {/* Severe Allergies */}
              <div className="rounded-xl border border-rose-300 bg-rose-50 p-4">
                <div className="mb-1.5 flex items-center gap-2 text-xs font-extrabold uppercase tracking-wide text-rose-900">
                  <ShieldAlert className="h-4 w-4 text-rose-600" />
                  Severe Drug Allergies
                </div>
                <div className="flex flex-wrap gap-2">
                  {profile.severe_allergies.length > 0 ? (
                    profile.severe_allergies.map((allergy) => (
                      <span
                        key={allergy}
                        className="rounded-lg bg-rose-700 px-3 py-1 text-xs font-bold text-white"
                      >
                        {allergy}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-rose-800">
                      No severe drug allergies recorded.
                    </span>
                  )}
                </div>
              </div>

              {/* Chronic Conditions */}
              <div>
                <h2 className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <UserCheck className="h-4 w-4 text-teal-700" />
                  Chronic Medical Conditions
                </h2>
                <div className="flex flex-wrap gap-2">
                  {profile.chronic_conditions.map((cond) => (
                    <span
                      key={cond}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-semibold text-slate-800"
                    >
                      {cond}
                    </span>
                  ))}
                </div>
              </div>

              {/* Active Medications */}
              <div>
                <h2 className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <Pill className="h-4 w-4 text-teal-700" />
                  Active Medications
                </h2>
                <ul className="space-y-2">
                  {profile.active_medications.map((med) => (
                    <li
                      key={med}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-medium text-slate-900"
                    >
                      {med}
                    </li>
                  ))}
                </ul>
              </div>

              {/* Emergency ICE Contact */}
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-teal-200 bg-teal-50 p-4">
                <div>
                  <div className="text-[11px] font-bold uppercase tracking-wide text-teal-800">
                    In Case of Emergency (ICE Contact)
                  </div>
                  <div className="text-sm font-bold text-slate-900">
                    {profile.emergency_contact_name}
                  </div>
                  <div className="text-xs font-medium text-teal-900">
                    {profile.emergency_contact_phone}
                  </div>
                </div>

                <a
                  href={`tel:${profile.emergency_contact_phone}`}
                  className="inline-flex items-center gap-2 rounded-xl bg-teal-700 px-4 py-2.5 text-xs font-bold text-white hover:bg-teal-800"
                >
                  <PhoneCall className="h-4 w-4" />
                  Call ICE Contact
                </a>
              </div>
            </div>
          </div>
        )}
      </div>
    </ClinicalErrorBoundary>
  );
}
