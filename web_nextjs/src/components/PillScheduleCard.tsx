"use client";

import { useRef, useState } from "react";
import { Moon, Pause, Pill, Play, Sun, Sunrise, Volume2 } from "lucide-react";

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

const WAVE_HEIGHTS = [40, 85, 60, 100, 70, 95, 50, 80, 65, 90, 45, 75];

export function PillScheduleCard({
  medicines,
  language,
  tamilAudioUrl,
  englishAudioUrl,
  tamilSummary,
  englishSummary,
}: PillScheduleCardProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [activeAudioLang, setActiveAudioLang] = useState<LanguageCode>(language);

  const stopAllAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
  };

  const playVoiceGuidance = (targetLang: LanguageCode) => {
    if (isSpeaking && activeAudioLang === targetLang) {
      stopAllAudio();
      return;
    }

    stopAllAudio();
    setActiveAudioLang(targetLang);

    const audioUrl = targetLang === "ta" ? tamilAudioUrl : englishAudioUrl;
    if (audioUrl) {
      const audio = new Audio(audioUrl);
      audioRef.current = audio;
      setIsSpeaking(true);
      audio.onended = () => setIsSpeaking(false);
      audio.onerror = () => setIsSpeaking(false);
      void audio.play();
      return;
    }

    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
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
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-slate-900">
            {language === "ta"
              ? "தினசரி மருந்து அட்டவணை (காலை / மதியம் / இரவு)"
              : "Morning / Afternoon / Night Pill Schedule"}
          </h2>
          <p className="text-xs text-slate-500">
            Color-coded South Indian meal-aligned dosing instructions
          </p>
        </div>
      </div>

      {/* Custom Waveform Bilingual Audio Player */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-teal-200 bg-gradient-to-r from-slate-900 via-teal-950 to-slate-900 px-4 py-3 text-white">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => playVoiceGuidance(language)}
            disabled={medicines.length === 0}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-teal-500 text-slate-950 shadow-sm hover:bg-teal-400 disabled:opacity-40"
            aria-label={isSpeaking ? "Stop Audio" : "Play Voice Guide"}
          >
            {isSpeaking ? (
              <Pause className="h-4 w-4 fill-current" />
            ) : (
              <Play className="ml-0.5 h-4 w-4 fill-current" />
            )}
          </button>

          <div>
            <div className="flex items-center gap-1.5 text-xs font-bold text-teal-200">
              <Volume2 className="h-3.5 w-3.5" />
              <span>
                {isSpeaking
                  ? activeAudioLang === "ta"
                    ? "தமிழ் குரல் வழிகாட்டி இயங்குகிறது..."
                    : "Playing English Caregiver Audio..."
                  : language === "ta"
                    ? "தமிழ் & ஆங்கில குரல் வழிகாட்டி"
                    : "Tamil & English Caregiver Voice Player"}
              </span>
            </div>
            <div className="text-[11px] text-slate-300">
              {tamilAudioUrl || englishAudioUrl
                ? "Google Cloud TTS Audio Ready"
                : "Web Speech Synthesis Ready (ta-IN / en-IN)"}
            </div>
          </div>
        </div>

        {/* Equalizer Waveform Visualizer */}
        <div className="flex h-7 items-center gap-1 px-2" aria-hidden="true">
          {WAVE_HEIGHTS.map((pct, idx) => (
            <span
              key={idx}
              style={{
                height: `${isSpeaking ? pct : 28}%`,
                animationDelay: `${idx * 75}ms`,
              }}
              className={`w-1 rounded-full bg-teal-400 transition-all ${
                isSpeaking ? "waveform-bar" : "opacity-45"
              }`}
            />
          ))}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => playVoiceGuidance("ta")}
            disabled={medicines.length === 0}
            className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition-colors ${
              isSpeaking && activeAudioLang === "ta"
                ? "bg-teal-400 text-slate-950"
                : "bg-white/10 text-teal-100 hover:bg-white/20"
            }`}
          >
            தமிழ் (TA)
          </button>
          <button
            type="button"
            onClick={() => playVoiceGuidance("en")}
            disabled={medicines.length === 0}
            className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition-colors ${
              isSpeaking && activeAudioLang === "en"
                ? "bg-teal-400 text-slate-950"
                : "bg-white/10 text-teal-100 hover:bg-white/20"
            }`}
          >
            English (EN)
          </button>
        </div>
      </div>

      {medicines.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-500">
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
                    <span className="text-sm font-bold text-slate-900">
                      {language === "ta" ? meta.titleTa : meta.titleEn}
                    </span>
                  </div>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] font-bold ${meta.badgeClass}`}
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
                        className="rounded-xl border border-white/90 bg-white p-2.5 shadow-2xs"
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
