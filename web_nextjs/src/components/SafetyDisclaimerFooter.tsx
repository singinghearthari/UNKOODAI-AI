"use client";

import { ShieldAlert } from "lucide-react";

import { UnkoodaLogo } from "@/components/UnkoodaLogo";
import { CLINICAL_SAFETY_DISCLAIMER } from "@/types/unkooda";

export function SafetyDisclaimerFooter() {
  return (
    <footer className="mt-10 border-t border-slate-200 bg-white/90 py-5 print:mt-6 print:border-slate-300">
      <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="flex items-start gap-2.5 text-xs text-slate-600">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
          <p className="leading-relaxed">
            <span className="font-semibold text-slate-800">
              Clinical Safety Notice:
            </span>{" "}
            {CLINICAL_SAFETY_DISCLAIMER}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-xs font-medium text-slate-500">
          <UnkoodaLogo size={24} framed />
          <span>UNKOODA AI · &ldquo;With You&rdquo; (உன்கூட) in Every Dose</span>
        </div>
      </div>
    </footer>
  );
}
