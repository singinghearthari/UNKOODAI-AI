"use client";

import { AlertTriangle, RotateCcw } from "lucide-react";

export default function GlobalRouteError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="mx-auto my-12 max-w-xl rounded-2xl border border-rose-200 bg-rose-50 p-6 text-rose-950 shadow-sm">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-6 w-6 shrink-0 text-rose-600" />
        <div className="space-y-3">
          <h1 className="text-lg font-bold">
            UNKOODA AI encountered an unexpected issue
          </h1>
          <p className="text-sm text-rose-800">
            {error.message || "Unable to load this caregiver view cleanly."}
          </p>
          <button
            type="button"
            onClick={reset}
            className="inline-flex items-center gap-1.5 rounded-lg bg-rose-700 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-800"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reload Section
          </button>
        </div>
      </div>
    </div>
  );
}
