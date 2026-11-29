import {
  CLINICAL_SAFETY_DISCLAIMER,
  type MedicineItem,
  type ScheduleSlot,
} from "@/types/unkooda";

const SLOT_HOURS: Record<ScheduleSlot, number> = {
  Morning: 8,
  Afternoon: 13,
  Night: 20,
};

function formatUtcStamp(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return (
    `${date.getUTCFullYear()}` +
    `${pad(date.getUTCMonth() + 1)}` +
    `${pad(date.getUTCDate())}T` +
    `${pad(date.getUTCHours())}` +
    `${pad(date.getUTCMinutes())}` +
    `${pad(date.getUTCSeconds())}Z`
  );
}

/**
 * Generate an RFC 5545 .ics calendar bundle for Morning / Afternoon / Night pill reminders.
 */
export function generateMedicationIcs(
  medicines: MedicineItem[],
  patientName: string,
  vaultId: string,
  startDate: Date = new Date()
): string {
  const buckets: Record<ScheduleSlot, MedicineItem[]> = {
    Morning: [],
    Afternoon: [],
    Night: [],
  };

  for (const med of medicines) {
    for (const slot of med.slots) {
      if (slot in buckets) {
        buckets[slot].push(med);
      }
    }
  }

  const dtstamp = formatUtcStamp(startDate);
  const tomorrow = new Date(startDate.getTime() + 24 * 60 * 60 * 1000);

  const lines: string[] = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//UNKOODA AI//Medication Reminder Calendar//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
  ];

  (Object.keys(buckets) as ScheduleSlot[]).forEach((slot) => {
    const meds = buckets[slot];
    if (meds.length === 0) return;

    const dtStart = new Date(
      Date.UTC(
        tomorrow.getUTCFullYear(),
        tomorrow.getUTCMonth(),
        tomorrow.getUTCDate(),
        SLOT_HOURS[slot],
        0,
        0
      )
    );
    const dtEnd = new Date(dtStart.getTime() + 15 * 60 * 1000);
    const count = Math.max(
      1,
      ...meds.map((m) => (m.duration_days > 0 ? m.duration_days : 30))
    );

    const medSummary = meds
      .map(
        (m) =>
          `- ${m.brand_name} (${m.generic_salt}) ${m.dosage} [${m.meal_instruction}]`
      )
      .join("\\n");

    const description = `Patient: ${patientName} | Vault: ${vaultId}\\n${medSummary}\\n\\nNote: ${CLINICAL_SAFETY_DISCLAIMER}`;

    lines.push(
      "BEGIN:VEVENT",
      `UID:unkooda-${vaultId}-${slot.toLowerCase()}-${dtstamp}@unkooda.ai`,
      `DTSTAMP:${dtstamp}`,
      `DTSTART:${formatUtcStamp(dtStart)}`,
      `DTEND:${formatUtcStamp(dtEnd)}`,
      `RRULE:FREQ=DAILY;COUNT=${count}`,
      `SUMMARY:UNKOODA AI ${slot} Medicines - ${patientName}`,
      `DESCRIPTION:${description}`,
      "END:VEVENT"
    );
  });

  lines.push("END:VCALENDAR");
  return `${lines.join("\r\n")}\r\n`;
}

/**
 * Trigger a browser download of an `.ics` calendar file.
 */
export function downloadIcsFile(
  icsContent: string,
  filename = "unkooda-pill-schedule.ics"
): void {
  const blob = new Blob([icsContent], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}
