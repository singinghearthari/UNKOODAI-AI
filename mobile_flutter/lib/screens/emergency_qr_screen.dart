import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';
import 'package:qr_flutter/qr_flutter.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';
import 'package:unkooda_ai/theme/app_theme.dart';

class EmergencyQrScreen extends StatelessWidget {
  const EmergencyQrScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final vault = context.watch<VaultSyncService>();
    final profile = vault.emergencyProfile;
    final lang = vault.preferredLang;
    final isTamil = lang == LanguageCode.ta;

    if (profile == null) {
      return SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            ClinicalDisclaimerBanner(language: lang),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(22),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: UnkoodaColors.slate200),
              ),
              child: Column(
                children: [
                  const Icon(
                    Icons.qr_code_2_outlined,
                    size: 52,
                    color: UnkoodaColors.medicalTeal,
                  ),
                  const SizedBox(height: 10),
                  Text(
                    isTamil
                        ? 'அவசர மருத்துவ சுயவிவரம் இன்னும் சேமிக்கப்படவில்லை'
                        : 'No Emergency Medical Profile Saved Yet',
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w800,
                      color: UnkoodaColors.deepSlate,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    isTamil
                        ? 'குடும்ப பெட்டகத்தில் (${vault.vaultId}) அவசர அட்டை பதிவு செய்ததும் QR குறியீடு இங்கே தோன்றும்.'
                        : 'Once an EmergencyProfile is saved in vault "${vault.vaultId}", your verifiable medical QR pass will appear here.',
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 13,
                      color: UnkoodaColors.slate500,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      );
    }

    final token = profile.publicToken ?? profile.vaultId;
    final qrPayload = jsonEncode({
      'name': profile.patientName,
      'age': profile.age,
      'blood_group': profile.bloodGroup,
      'allergies': profile.severeAllergies,
      'active_meds': profile.activeMedications,
      'ice_name': profile.emergencyContactName,
      'ice_phone': profile.emergencyContactPhone,
      'emergency_url': '/emergency/$token',
    });

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ClinicalDisclaimerBanner(language: lang),
          const SizedBox(height: 12),

          // Apple Wallet-grade Emergency Medical ID Card
          Container(
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(24),
              border: Border.all(color: UnkoodaColors.coralBorder, width: 1.8),
              boxShadow: [
                BoxShadow(
                  color: UnkoodaColors.deepSlate.withValues(alpha: 0.08),
                  blurRadius: 20,
                  offset: const Offset(0, 8),
                ),
              ],
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                // Wallet Card Header
                Container(
                  padding: const EdgeInsets.all(18),
                  decoration: const BoxDecoration(
                    gradient: LinearGradient(
                      colors: [Color(0xFF9F1239), UnkoodaColors.coralAlert],
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                    ),
                    borderRadius: BorderRadius.vertical(
                      top: Radius.circular(22),
                    ),
                  ),
                  child: Row(
                    children: [
                      const UnkoodaLogo(size: 46),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              isTamil
                                  ? 'அவசர மருத்துவ அடையாள அட்டை (ஆஃப்லைன்)'
                                  : 'OFFLINE EMERGENCY MEDICAL ID',
                              style: const TextStyle(
                                color: Color(0xFFFFE4E6),
                                fontSize: 10.5,
                                fontWeight: FontWeight.w800,
                                letterSpacing: 0.8,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              '${profile.patientName} (${profile.age}Y)',
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 19,
                                fontWeight: FontWeight.w900,
                              ),
                            ),
                            if (profile.chronicConditions.isNotEmpty)
                              Text(
                                profile.chronicConditions.join(' · '),
                                style: const TextStyle(
                                  color: Color(0xFFFFE4E6),
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                          ],
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 14,
                          vertical: 9,
                        ),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(14),
                        ),
                        child: Column(
                          children: [
                            const Text(
                              'BLOOD',
                              style: TextStyle(
                                fontSize: 9.5,
                                fontWeight: FontWeight.w800,
                                color: UnkoodaColors.coralAlert,
                              ),
                            ),
                            Text(
                              profile.bloodGroup,
                              style: const TextStyle(
                                fontSize: 22,
                                fontWeight: FontWeight.w900,
                                color: Color(0xFF9F1239),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),

                Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      // QR Code centered
                      Center(
                        child: Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(color: UnkoodaColors.slate200),
                          ),
                          child: QrImageView(
                            data: qrPayload,
                            version: QrVersions.auto,
                            size: 180,
                            backgroundColor: Colors.white,
                          ),
                        ),
                      ),
                      const SizedBox(height: 8),
                      Text(
                        'Verify URL: /emergency/$token',
                        textAlign: TextAlign.center,
                        style: const TextStyle(
                          fontSize: 12,
                          color: UnkoodaColors.slate500,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      const SizedBox(height: 14),

                      // Severe Allergies Coral Alert Section
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: UnkoodaColors.coralSoft,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: UnkoodaColors.coralBorder),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              isTamil
                                  ? 'கடுமையான மருந்து ஒவ்வாமை (ALLERGIES)'
                                  : 'SEVERE DRUG ALLERGIES',
                              style: const TextStyle(
                                fontSize: 11.5,
                                fontWeight: FontWeight.w900,
                                color: Color(0xFF9F1239),
                              ),
                            ),
                            const SizedBox(height: 8),
                            Wrap(
                              spacing: 8,
                              runSpacing: 6,
                              children: profile.severeAllergies
                                  .map(
                                    (allergy) => Container(
                                      padding: const EdgeInsets.symmetric(
                                        horizontal: 11,
                                        vertical: 5,
                                      ),
                                      decoration: BoxDecoration(
                                        color: UnkoodaColors.coralAlert,
                                        borderRadius: BorderRadius.circular(20),
                                      ),
                                      child: Text(
                                        allergy,
                                        style: const TextStyle(
                                          color: Colors.white,
                                          fontWeight: FontWeight.bold,
                                          fontSize: 12.5,
                                        ),
                                      ),
                                    ),
                                  )
                                  .toList(),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 12),

                      // Active Meds
                      Text(
                        isTamil
                            ? 'தற்போதைய மருந்துகள்'
                            : 'Active Medications (Cached Offline)',
                        style: const TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w800,
                          color: UnkoodaColors.deepSlate,
                        ),
                      ),
                      const SizedBox(height: 6),
                      ...profile.activeMedications.map(
                        (med) => Padding(
                          padding: const EdgeInsets.only(bottom: 4),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Icon(
                                Icons.medication_outlined,
                                size: 15,
                                color: UnkoodaColors.medicalTeal,
                              ),
                              const SizedBox(width: 6),
                              Expanded(
                                child: Text(
                                  med,
                                  style: const TextStyle(
                                    fontSize: 13,
                                    color: UnkoodaColors.slate700,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 14),

                      // Interactive ICE Emergency Contact & Call Button
                      Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: UnkoodaColors.softMint,
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: UnkoodaColors.mintBorder),
                        ),
                        child: Row(
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    isTamil
                                        ? 'அவசரத் தொடர்பு (ICE)'
                                        : 'In Case of Emergency (ICE)',
                                    style: const TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w800,
                                      color: UnkoodaColors.deepTeal,
                                    ),
                                  ),
                                  Text(
                                    profile.emergencyContactName,
                                    style: const TextStyle(
                                      fontSize: 15,
                                      fontWeight: FontWeight.w800,
                                      color: UnkoodaColors.deepSlate,
                                    ),
                                  ),
                                  Text(
                                    profile.emergencyContactPhone,
                                    style: const TextStyle(
                                      fontSize: 13.5,
                                      fontWeight: FontWeight.w700,
                                      color: UnkoodaColors.deepTeal,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            ElevatedButton.icon(
                              onPressed: () async {
                                HapticFeedback.heavyImpact();
                                await Clipboard.setData(
                                  ClipboardData(
                                    text: profile.emergencyContactPhone,
                                  ),
                                );
                                if (context.mounted) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    SnackBar(
                                      content: Text(
                                        isTamil
                                            ? 'அவசரத் தொலைபேசி நகலெடுக்கப்பட்டது: ${profile.emergencyContactPhone}'
                                            : 'ICE number ready to call: ${profile.emergencyContactPhone}',
                                      ),
                                    ),
                                  );
                                }
                              },
                              icon: const Icon(Icons.call, size: 18),
                              label: Text(isTamil ? 'அழை' : 'Call ICE'),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
