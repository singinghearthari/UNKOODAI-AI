"use client";

import { useState } from "react";
import { Moon, Pill, Sun, Sunrise, Volume2, VolumeX } from "lucide-react";

import type {
  LanguageCode,
  MedicineItem,
  ScheduleSlot,
} from "@/types/unkooda";

interface PillScheduleCardProps {
  medicines: MedicineItem[];
  language: LanguageCode;
  tamilAudioUrl?: string | null;
  englishAudioUrl?: string | null;
  tamilSummary?: string;
  englishSummary?: string;
}

const SLOT_META: Record<
  ScheduleSlot,
  {
    titleEn: string;
    titleTa: string;
    timeHint: string;
    icon: typeof Sunrise;
    badgeClass: string;
    cardClass: string;
  }
> = {
  Morning: {
    titleEn: "Morning",
    titleTa: "காலை",
    timeHint: "08:00 AM",
    icon: Sunrise,
    badgeClass: "bg-amber-100 text-amber-900 border-amber-200",
    cardClass: "border-amber-200 bg-amber-50/40",
  },
  Afternoon: {
    titleEn: "Afternoon",
    titleTa: "மதியம்",
    timeHint: "01:00 PM",
    icon: Sun,
    badgeClass: "bg-sky-100 text-sky-900 border-sky-200",
    cardClass: "border-sky-200 bg-sky-50/40",
  },
  Night: {
    titleEn: "Night",
    titleTa: "இரவு",
    timeHint: "08:00 PM",
    icon: Moon,
    badgeClass: "bg-indigo-100 text-indigo-900 border-indigo-200",
    cardClass: "border-indigo-200 bg-indigo-50/40",
  },
};

export function PillScheduleCard({
  medicines,
  language,
  tamilAudioUrl,
  englishAudioUrl,
  tamilSummary,
  englishSummary,
}: PillScheduleCardProps) {
  const [isSpeaking, setIsSpeaking] = useState(false);

  const playVoiceGuidance = (targetLang: LanguageCode) => {
    const audioUrl = targetLang === "ta" ? tamilAudioUrl : englishAudioUrl;
    if (audioUrl) {
      const audio = new Audio(audioUrl);
      setIsSpeaking(true);
      audio.onended = () => setIsSpeaking(false);
      audio.onerror = () => setIsSpeaking(false);
      void audio.play();
      return;
    }

    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      return;
    }

    window.speechSynthesis.cancel();
    if (isSpeaking) {
      setIsSpeaking(false);
      return;
    }

    const fallbackScript =
      targetLang === "ta"
        ? tamilSummary ||
          medicines.map((m) => `${m.brand_name}: ${m.tamil_instruction}`).join(". ")
        : englishSummary ||
          medicines
            .map((m) => `${m.brand_name}: ${m.english_instruction}`)
            .join(". ");

    if (!fallbackScript.trim()) return;

    const utterance = new SpeechSynthesisUtterance(fallbackScript);
    utterance.lang = targetLang === "ta" ? "ta-IN" : "en-IN";
    utterance.rate = 0.92;
    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);
    setIsSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            {language === "ta"
              ? "தினசரி மருந்து அட்டவணை (காலை / மதியம் / இரவு)"
              : "Daily Color-Coded Pill Schedule"}
          </h3>
          <p className="text-xs text-slate-500">
            {language === "ta"
              ? "உணவு நேர வழிமுறைகளுடன் குடும்பப் பராமரிப்பு அட்டவணை"
              : "Morning, Afternoon, and Night doses with South Indian meal timing"}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => playVoiceGuidance(language)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-teal-800"
          >
            {isSpeaking ? (
              <VolumeX className="h-3.5 w-3.5" />
            ) : (
              <Volume2 className="h-3.5 w-3.5" />
            )}
            {isSpeaking
              ? language === "ta"
                ? "நிறுத்து"
                : "Stop Audio"
              : language === "ta"
                ? "தமிழில் கேட்க"
                : "Play Voice Guide"}
          </button>
        </div>
      </div>

      {medicines.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-500">
          No pill regimen extracted in this document (diagnostic lab report view).
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
          {(["Morning", "Afternoon", "Night"] as ScheduleSlot[]).map((slot) => {
            const meta = SLOT_META[slot];
            const Icon = meta.icon;
            const slotMeds = medicines.filter((m) => m.slots.includes(slot));

            return (
              <div
                key={slot}
                className={`rounded-xl border p-3.5 ${meta.cardClass}`}
              >
                <div className="mb-2.5 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Icon className="h-4 w-4 text-slate-700" />
                    <span className="text-sm font-semibold text-slate-900">
                      {language === "ta" ? meta.titleTa : meta.titleEn}
                    </span>
                  </div>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${meta.badgeClass}`}
                  >
                    {meta.timeHint}
                  </span>
                </div>

                {slotMeds.length === 0 ? (
                  <p className="text-xs italic text-slate-500">
                    {language === "ta"
                      ? "இந்த வேளை மருந்து இல்லை"
                      : "No doses scheduled"}
                  </p>
                ) : (
                  <ul className="space-y-2.5">
                    {slotMeds.map((med) => (
                      <li
                        key={`${slot}-${med.brand_name}`}
                        className="rounded-lg border border-white/80 bg-white p-2.5 shadow-2xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <Pill className="mt-0.5 h-3.5 w-3.5 shrink-0 text-teal-700" />
                            <span className="text-xs font-bold text-slate-900">
                              {med.brand_name}
                            </span>
                          </div>
                          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                            {med.dosage}
                          </span>
                        </div>
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {med.generic_salt} ·{" "}
                          <span className="font-semibold text-slate-700">
                            {med.meal_instruction}
                          </span>
                        </p>
                        <p className="mt-1.5 text-xs leading-snug text-slate-800">
                          {language === "ta"
                            ? med.tamil_instruction
                            : med.english_instruction}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
