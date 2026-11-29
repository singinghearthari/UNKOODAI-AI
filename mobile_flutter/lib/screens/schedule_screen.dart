import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/audio_reminder_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';

class ScheduleScreen extends StatelessWidget {
  const ScheduleScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final vault = context.watch<VaultSyncService>();
    final audio = context.read<AudioReminderService>();
    final lang = vault.preferredLang;
    final isTamil = lang == LanguageCode.ta;
    final medicines = vault.activeMedicines;
    final activeAudit = vault.activeAudit;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ClinicalDisclaimerBanner(language: lang),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      isTamil ? 'இன்றைய மருந்து அட்டவணை' : 'Today’s Pill Schedule',
                      style: const TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.bold,
                        color: Color(0xFF0F172A),
                      ),
                    ),
                    Text(
                      isTamil
                          ? 'எடுத்தவுடன் டிக் (✓) செய்யவும்'
                          : 'Tap checkbox once each dose is taken',
                      style: const TextStyle(
                        fontSize: 13,
                        color: Color(0xFF475569),
                      ),
                    ),
                  ],
                ),
              ),
              ElevatedButton.icon(
                onPressed: () async {
                  final summary = isTamil
                      ? (activeAudit.caregiverDigest?.summaryTa ??
                          medicines
                              .map((m) => '${m.brandName}: ${m.tamilInstruction}')
                              .join('. '))
                      : (activeAudit.caregiverDigest?.summaryEn ??
                          medicines
                              .map((m) =>
                                  '${m.brandName}: ${m.englishInstruction}')
                              .join('. '));
                  await audio.speakGuidance(
                    text: summary,
                    language: lang,
                    audioUrl: isTamil
                        ? activeAudit.tamilAudioUrl
                        : activeAudit.englishAudioUrl,
                  );
                },
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFF0F766E),
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 12,
                  ),
                ),
                icon: const Icon(Icons.volume_up),
                label: Text(
                  isTamil ? 'முழு குரல்' : 'Speak All',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),

          OutlinedButton.icon(
            onPressed: () async {
              await audio.scheduleDailyPillNotifications(
                medicines: medicines,
                language: lang,
              );
              if (context.mounted) {
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(
                      isTamil
                          ? 'தினசரி காலை, மதியம், இரவு நினைவூட்டல்கள் அமைக்கப்பட்டன.'
                          : 'Daily Morning, Afternoon & Night reminders scheduled.',
                    ),
                  ),
                );
              }
            },
            icon: const Icon(Icons.notifications_active_outlined),
            label: Text(
              isTamil
                  ? 'தினசரி நினைவூட்டல்களை அமைக்க'
                  : 'Enable Daily Dose Notifications',
            ),
          ),
          const SizedBox(height: 14),

          ...ScheduleSlot.values.map((slot) {
            final slotMeds =
                medicines.where((m) => m.slots.contains(slot)).toList();
            return _SlotScheduleCard(
              slot: slot,
              medicines: slotMeds,
              language: lang,
              vault: vault,
              audio: audio,
            );
          }),
        ],
      ),
    );
  }
}

class _SlotScheduleCard extends StatelessWidget {
  const _SlotScheduleCard({
    required this.slot,
    required this.medicines,
    required this.language,
    required this.vault,
    required this.audio,
  });

  final ScheduleSlot slot;
  final List<MedicineItem> medicines;
  final LanguageCode language;
  final VaultSyncService vault;
  final AudioReminderService audio;

  @override
  Widget build(BuildContext context) {
    final isTamil = language == LanguageCode.ta;

    late final Color cardBg;
    late final Color borderColor;
    late final IconData icon;
    late final String title;
    late final String timeHint;

    switch (slot) {
      case ScheduleSlot.morning:
        cardBg = const Color(0xFFFFFBEB);
        borderColor = const Color(0xFFFCD34D);
        icon = Icons.wb_sunny_outlined;
        title = isTamil ? 'காலை (Morning)' : 'Morning';
        timeHint = '08:00 AM';
      case ScheduleSlot.afternoon:
        cardBg = const Color(0xFFF0F9FF);
        borderColor = const Color(0xFF7DD3FC);
        icon = Icons.light_mode_outlined;
        title = isTamil ? 'மதியம் (Afternoon)' : 'Afternoon';
        timeHint = '01:00 PM';
      case ScheduleSlot.night:
        cardBg = const Color(0xFFEEF2FF);
        borderColor = const Color(0xFFA5B4FC);
        icon = Icons.nightlight_round_outlined;
        title = isTamil ? 'இரவு (Night)' : 'Night';
        timeHint = '08:00 PM';
    }

    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: cardBg,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: borderColor, width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, color: const Color(0xFF0F172A), size: 24),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  '$title · $timeHint',
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF0F172A),
                  ),
                ),
              ),
              if (medicines.isNotEmpty)
                IconButton.filledTonal(
                  onPressed: () {
                    final slotSpeech = medicines
                        .map(
                          (m) =>
                              '${m.brandName}: ${isTamil ? m.tamilInstruction : m.englishInstruction}',
                        )
                        .join('. ');
                    audio.speakGuidance(text: slotSpeech, language: language);
                  },
                  icon: const Icon(Icons.volume_up),
                  tooltip: isTamil ? 'கேட்க' : 'Speak slot',
                ),
            ],
          ),
          const SizedBox(height: 10),
          if (medicines.isEmpty)
            Text(
              isTamil ? 'இந்த வேளை மருந்து இல்லை' : 'No medicines scheduled',
              style: const TextStyle(fontSize: 14, color: Color(0xFF64748B)),
            )
          else
            ...medicines.map((med) {
              final taken = vault.isDoseTaken(slot, med);
              return Card(
                elevation: 0,
                margin: const EdgeInsets.only(bottom: 8),
                color: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: BorderSide(
                    color: taken
                        ? const Color(0xFF10B981)
                        : const Color(0xFFE2E8F0),
                  ),
                ),
                child: CheckboxListTile(
                  value: taken,
                  onChanged: (_) => vault.toggleDoseTaken(slot, med),
                  controlAffinity: ListTileControlAffinity.leading,
                  activeColor: const Color(0xFF059669),
                  contentPadding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 6,
                  ),
                  title: Text(
                    '${med.brandName} · ${med.dosage}',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      decoration: taken ? TextDecoration.lineThrough : null,
                      color: const Color(0xFF0F172A),
                    ),
                  ),
                  subtitle: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const SizedBox(height: 3),
                      Text(
                        '${med.genericSalt} • ${med.mealInstruction.value}',
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: Color(0xFF0F766E),
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        isTamil
                            ? med.tamilInstruction
                            : med.englishInstruction,
                        style: const TextStyle(
                          fontSize: 14,
                          height: 1.35,
                          color: Color(0xFF1E293B),
                        ),
                      ),
                    ],
                  ),
                  secondary: IconButton(
                    icon: const Icon(
                      Icons.record_voice_over,
                      color: Color(0xFF0F766E),
                    ),
                    onPressed: () => audio.speakGuidance(
                      text:
                          '${med.brandName}. ${isTamil ? med.tamilInstruction : med.englishInstruction}',
                      language: language,
                    ),
                  ),
                ),
              );
            }),
        ],
      ),
    );
  }
}
