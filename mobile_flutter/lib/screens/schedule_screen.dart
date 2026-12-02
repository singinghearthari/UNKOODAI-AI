import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/audio_reminder_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';
import 'package:unkooda_ai/theme/app_theme.dart';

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

    var totalDoses = 0;
    var takenDoses = 0;
    for (final slot in ScheduleSlot.values) {
      for (final med in medicines.where((m) => m.slots.contains(slot))) {
        totalDoses += 1;
        if (vault.isDoseTaken(slot, med)) {
          takenDoses += 1;
        }
      }
    }
    final adherenceProgress =
        totalDoses > 0 ? (takenDoses / totalDoses).clamp(0.0, 1.0) : 0.0;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ClinicalDisclaimerBanner(language: lang),
          const SizedBox(height: 12),

          // Daily Adherence Progress Ring Card
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [UnkoodaColors.deepSlate, Color(0xFF134E4A)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(18),
            ),
            child: Row(
              children: [
                SizedBox(
                  width: 68,
                  height: 68,
                  child: Stack(
                    alignment: Alignment.center,
                    children: [
                      CircularProgressIndicator(
                        value: adherenceProgress,
                        strokeWidth: 7,
                        backgroundColor: Colors.white.withValues(alpha: 0.16),
                        valueColor: const AlwaysStoppedAnimation<Color>(
                          Color(0xFF2DD4BF),
                        ),
                      ),
                      Text(
                        '${(adherenceProgress * 100).round()}%',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 15,
                          fontWeight: FontWeight.w900,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        isTamil
                            ? 'இன்றைய மருந்து அட்டவணை'
                            : 'Today’s Pill Schedule',
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.w800,
                          color: Colors.white,
                        ),
                      ),
                      const SizedBox(height: 3),
                      Text(
                        isTamil
                            ? '$takenDoses / $totalDoses மருந்துகள் எடுக்கப்பட்டன · டிக் (✓) செய்யவும்'
                            : '$takenDoses of $totalDoses doses taken today · Tap to mark taken',
                        style: const TextStyle(
                          fontSize: 12.5,
                          color: Color(0xFFCCFBF1),
                          fontWeight: FontWeight.w500,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),

          // Sleek Tamil/English Audio Control Bar + Notification Button
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: UnkoodaColors.slate200),
            ),
            child: Row(
              children: [
                Expanded(
                  child: ElevatedButton.icon(
                    onPressed: medicines.isEmpty
                        ? null
                        : () async {
                            HapticFeedback.lightImpact();
                            final summary = isTamil
                                ? (activeAudit?.caregiverDigest?.summaryTa ??
                                    medicines
                                        .map((m) =>
                                            '${m.brandName}: ${m.tamilInstruction}')
                                        .join('. '))
                                : (activeAudit?.caregiverDigest?.summaryEn ??
                                    medicines
                                        .map((m) =>
                                            '${m.brandName}: ${m.englishInstruction}')
                                        .join('. '));
                            await audio.speakGuidance(
                              text: summary,
                              language: lang,
                              audioUrl: isTamil
                                  ? activeAudit?.tamilAudioUrl
                                  : activeAudit?.englishAudioUrl,
                            );
                          },
                    icon: const Icon(Icons.volume_up, size: 18),
                    label: Text(
                      isTamil ? 'முழு குரல்' : 'Speak All',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: medicines.isEmpty
                        ? null
                        : () async {
                            HapticFeedback.selectionClick();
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
                    icon: const Icon(
                      Icons.notifications_active_outlined,
                      size: 18,
                    ),
                    label: Text(
                      isTamil ? 'நினைவூட்டல்' : 'Reminders',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                  ),
                ),
              ],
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

  IconData _pillIconFor(MedicineItem med) {
    final lower = '${med.dosage} ${med.brandName}'.toLowerCase();
    if (lower.contains('ml') || lower.contains('syrup') || lower.contains('drop')) {
      return Icons.medication_liquid;
    }
    if (lower.contains('inj') || lower.contains('insulin') || lower.contains('pen')) {
      return Icons.vaccines;
    }
    return Icons.medication;
  }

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
        cardBg = const Color(0xFFF0FDFA);
        borderColor = UnkoodaColors.mintBorder;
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
        border: Border.all(color: borderColor, width: 1.4),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, color: UnkoodaColors.deepSlate, size: 22),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  '$title · $timeHint',
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: UnkoodaColors.deepSlate,
                  ),
                ),
              ),
              if (medicines.isNotEmpty)
                IconButton.filledTonal(
                  onPressed: () {
                    HapticFeedback.lightImpact();
                    final slotSpeech = medicines
                        .map(
                          (m) =>
                              '${m.brandName}: ${isTamil ? m.tamilInstruction : m.englishInstruction}',
                        )
                        .join('. ');
                    audio.speakGuidance(text: slotSpeech, language: language);
                  },
                  icon: const Icon(Icons.volume_up, size: 20),
                  tooltip: isTamil ? 'கேட்க' : 'Speak slot',
                ),
            ],
          ),
          const SizedBox(height: 10),
          if (medicines.isEmpty)
            Text(
              isTamil ? 'இந்த வேளை மருந்து இல்லை' : 'No medicines scheduled',
              style: const TextStyle(fontSize: 13.5, color: UnkoodaColors.slate500),
            )
          else
            ...medicines.map((med) {
              final taken = vault.isDoseTaken(slot, med);
              return Card(
                margin: const EdgeInsets.only(bottom: 8),
                color: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14),
                  side: BorderSide(
                    color: taken
                        ? UnkoodaColors.emeraldSuccess
                        : UnkoodaColors.slate200,
                    width: taken ? 1.6 : 1.0,
                  ),
                ),
                child: CheckboxListTile(
                  value: taken,
                  onChanged: (_) {
                    HapticFeedback.mediumImpact();
                    vault.toggleDoseTaken(slot, med);
                  },
                  activeColor: UnkoodaColors.emeraldSuccess,
                  controlAffinity: ListTileControlAffinity.trailing,
                  secondary: CircleAvatar(
                    backgroundColor: taken
                        ? UnkoodaColors.emeraldSoft
                        : UnkoodaColors.softMint,
                    child: Icon(
                      _pillIconFor(med),
                      color: taken
                          ? UnkoodaColors.emeraldSuccess
                          : UnkoodaColors.deepTeal,
                      size: 20,
                    ),
                  ),
                  title: Row(
                    children: [
                      Expanded(
                        child: Text(
                          med.brandName,
                          style: TextStyle(
                            fontSize: 15,
                            fontWeight: FontWeight.w800,
                            decoration:
                                taken ? TextDecoration.lineThrough : null,
                            color: UnkoodaColors.deepSlate,
                          ),
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 3,
                        ),
                        decoration: BoxDecoration(
                          color: UnkoodaColors.surfaceBg,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          med.mealInstruction.value,
                          style: const TextStyle(
                            fontSize: 10.5,
                            fontWeight: FontWeight.w700,
                            color: UnkoodaColors.slate700,
                          ),
                        ),
                      ),
                    ],
                  ),
                  subtitle: Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: Text(
                      isTamil ? med.tamilInstruction : med.englishInstruction,
                      style: const TextStyle(
                        fontSize: 13.5,
                        color: UnkoodaColors.slate700,
                      ),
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
