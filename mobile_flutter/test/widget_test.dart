import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qr_flutter/qr_flutter.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:unkooda_ai/main.dart';
import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/audio_reminder_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  Future<VaultSyncService> createTestVault({
    LanguageCode lang = LanguageCode.en,
    bool seedSyncedRecords = false,
  }) async {
    final vault = VaultSyncService(
      initialLang: lang,
      enableFirebase: false,
    );
    await vault.initialize();
    if (seedSyncedRecords) {
      await vault.saveEmergencyProfile(
        VaultSyncService.defaultEmergencyProfile(vault.vaultId),
      );
      await vault.saveAuditResult(
        ApiService.buildOfflineSampleAudit(
          vaultId: vault.vaultId,
          lang: lang,
        ),
      );
    }
    return vault;
  }

  testWidgets(
    'Live mode starts with empty vault without hardcoded mock prescriptions',
    (WidgetTester tester) async {
      final vault = await createTestVault(
        lang: LanguageCode.en,
        seedSyncedRecords: false,
      );

      expect(vault.audits, isEmpty);
      expect(vault.emergencyProfile, isNull);

      await tester.pumpWidget(
        UnkoodaApp(
          vaultSyncService: vault,
          apiService: ApiService(),
          audioReminderService: AudioReminderService(),
          autoInitCamera: false,
        ),
      );

      await tester.tap(find.text('Scan Rx'));
      await tester.pumpAndSettle();
      expect(
        find.textContaining('No live prescription or lab scan in this vault yet.'),
        findsOneWidget,
      );
      expect(find.text('Run Instant Demo Prescription Scan'), findsNothing);

      await tester.tap(find.text('Emergency'));
      await tester.pumpAndSettle();
      expect(find.text('No Emergency Medical Profile Saved Yet'), findsOneWidget);
    },
  );

  testWidgets(
    'Schedule screen renders Morning/Afternoon/Night slots, checkboxes, and Tamil toggle',
    (WidgetTester tester) async {
      final vault = await createTestVault(
        lang: LanguageCode.en,
        seedSyncedRecords: true,
      );

      await tester.pumpWidget(
        UnkoodaApp(
          vaultSyncService: vault,
          apiService: ApiService(),
          audioReminderService: AudioReminderService(),
          autoInitCamera: false,
        ),
      );

      // Navigate to Schedule tab
      await tester.tap(find.text('Schedule'));
      await tester.pumpAndSettle();

      expect(find.textContaining('Morning · 08:00 AM'), findsOneWidget);
      expect(find.textContaining('Afternoon · 01:00 PM'), findsOneWidget);
      expect(find.textContaining('Night · 08:00 PM'), findsOneWidget);
      expect(find.textContaining('Glycomet-GP 1'), findsWidgets);
      expect(find.textContaining('Orofer-XT'), findsOneWidget);
      expect(find.textContaining('0 of 4 doses taken today'), findsOneWidget);
      expect(find.text(clinicalSafetyDisclaimer), findsWidgets);

      // Toggle a "Taken" checkbox
      final firstCheckbox = find.byType(Checkbox).first;
      await tester.ensureVisible(firstCheckbox);
      await tester.tap(firstCheckbox);
      await tester.pumpAndSettle();

      expect(find.textContaining('1 of 4 doses taken today'), findsOneWidget);

      final morningMed = vault.activeMedicines.firstWhere(
        (m) => m.slots.contains(ScheduleSlot.morning),
      );
      expect(vault.isDoseTaken(ScheduleSlot.morning, morningMed), isTrue);

      // Toggle language to Tamil via AppBar action chip
      await tester.tap(find.widgetWithText(ActionChip, 'EN'));
      await tester.pumpAndSettle();

      expect(find.text('இன்றைய மருந்து அட்டவணை'), findsOneWidget);
      expect(find.text('தமிழ்'), findsOneWidget);
    },
  );

  testWidgets(
    'Emergency QR screen renders saved profile, blood group, allergies, and QrImageView',
    (WidgetTester tester) async {
      final vault = await createTestVault(
        lang: LanguageCode.en,
        seedSyncedRecords: true,
      );

      await tester.pumpWidget(
        UnkoodaApp(
          vaultSyncService: vault,
          apiService: ApiService(),
          audioReminderService: AudioReminderService(),
          autoInitCamera: false,
        ),
      );

      await tester.tap(find.text('Emergency'));
      await tester.pumpAndSettle();

      expect(find.text('OFFLINE EMERGENCY MEDICAL ID'), findsOneWidget);
      expect(find.text('O+'), findsOneWidget);
      expect(find.text('Penicillin'), findsOneWidget);
      expect(find.text('Sulfa Drugs'), findsOneWidget);
      expect(find.text('Karthik Sundaram (Son)'), findsOneWidget);
      expect(find.text('Call ICE'), findsOneWidget);
      expect(find.byType(QrImageView), findsOneWidget);
      expect(
        find.textContaining('/emergency/unkooda-demo-emergency-token'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'Live Triage and Scan Rx screens render cleanly with clinical disclaimer',
    (WidgetTester tester) async {
      final vault = await createTestVault(
        lang: LanguageCode.en,
        seedSyncedRecords: true,
      );

      await tester.pumpWidget(
        UnkoodaApp(
          vaultSyncService: vault,
          apiService: ApiService(),
          audioReminderService: AudioReminderService(),
          autoInitCamera: false,
        ),
      );

      // Live Triage tab
      expect(find.byType(UnkoodaLogo), findsWidgets);
      expect(find.text('Tap to Ask by Voice (Tamil / English)'), findsOneWidget);
      expect(find.text(clinicalSafetyDisclaimer), findsWidgets);

      // Switch to Scan Rx tab and verify saved scan metrics render
      await tester.tap(find.text('Scan Rx'));
      await tester.pumpAndSettle();

      expect(find.text('Scan Prescription, Bill or Lab Report'), findsOneWidget);
      expect(find.textContaining('₹923 / month'), findsOneWidget);
      expect(find.text('YEARLY'), findsOneWidget);
    },
  );
}
