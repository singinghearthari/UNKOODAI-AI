import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';

void main() {
  group('UNKOODA AI canonical Dart models', () {
    test('PrescriptionAuditResult and nested models roundtrip JSON cleanly', () {
      const sampleJson = <String, dynamic>{
        'audit_id': 'audit-test-001',
        'vault_id': 'vault-erode-01',
        'created_at': '2026-11-27T12:00:00Z',
        'source_type': 'PRESCRIPTION',
        'preferred_lang': 'ta',
        'medicines': [
          {
            'brand_name': 'Orofer-XT',
            'generic_salt': 'Ferrous Ascorbate 100mg + Folic Acid',
            'dosage': '1 tablet',
            'schedule_code': '0-1-0',
            'slots': ['Afternoon'],
            'meal_instruction': 'After Food',
            'duration_days': 30,
            'tamil_instruction': 'மதிய உணவுக்கு பின் 1 மாத்திரை.',
            'english_instruction': 'Take 1 tablet after lunch.',
          },
        ],
        'alerts': [
          {
            'severity': 'MODERATE',
            'category': 'SOUTH_INDIAN_DIET',
            'title': 'Filter Coffee / Milk Iron Spacing',
            'explanation_en': 'Space 2h away from filter coffee or milk.',
            'explanation_ta': 'காபி/பாலுடன் சேர்க்க வேண்டாம்.',
            'affected_medicines': ['Orofer-XT'],
          },
        ],
        'generic_savings': [
          {
            'brand_name': 'Orofer-XT',
            'generic_name': 'Ferrous Ascorbate (Jan Aushadhi)',
            'branded_monthly_inr': 310,
            'jan_aushadhi_monthly_inr': 54,
            'monthly_savings_inr': 256,
            'savings_percent': 82.6,
            'source_citation': 'PMBJP',
            'cdsco_recall_status': 'CLEAR',
          },
        ],
        'total_monthly_savings_inr': 256,
        'biomarkers': [
          {
            'test_name': 'HbA1c',
            'date': '2026-11-20',
            'value': 7.4,
            'unit': '%',
            'reference_range': '4.0 - 5.6 %',
            'status': 'HIGH',
          },
        ],
        'biomarker_trends': [
          {
            'test_name': 'HbA1c',
            'unit': '%',
            'reference_range': '4.0 - 5.6 %',
            'points': [
              {
                'test_name': 'HbA1c',
                'date': '2026-11-20',
                'value': 7.4,
                'unit': '%',
                'reference_range': '4.0 - 5.6 %',
                'status': 'HIGH',
              },
            ],
            'latest_value': 7.4,
            'delta_value': -0.5,
            'trend_direction': 'IMPROVING',
            'anomaly_flag': false,
            'summary_en': 'Improving HbA1c',
            'summary_ta': 'HbA1c மேம்படுகிறது',
          },
        ],
        'caregiver_digest': {
          'digest_id': 'dig-1',
          'vault_id': 'vault-erode-01',
          'generated_at': '2026-11-27T12:00:00Z',
          'patient_name': 'Meenakshi',
          'summary_en': '1 afternoon dose',
          'summary_ta': 'மதியம் 1 மாத்திரை',
          'morning_medicines': <String>[],
          'afternoon_medicines': ['Orofer-XT'],
          'night_medicines': <String>[],
          'high_priority_alert_count': 0,
          'total_monthly_savings_inr': 256,
          'tamil_audio_url': null,
          'english_audio_url': null,
          'ics_calendar_content': null,
        },
        'tamil_audio_url': null,
        'english_audio_url': null,
        'doctor_brief_en': '# Brief',
        'patient_questions_en': ['Q1', 'Q2', 'Q3'],
        'patient_questions_ta': ['கே1', 'கே2', 'கே3'],
        'disclaimer': clinicalSafetyDisclaimer,
      };

      final parsed = PrescriptionAuditResult.fromJson({
        ...sampleJson,
        'duration_ms': 3180,
        'agent_timings': {
          'rx_auditor': 1200,
          'analytics_agent': 1520,
          'vernacular_agent': 980,
        },
      });
      expect(parsed.auditId, 'audit-test-001');
      expect(parsed.durationMs, 3180);
      expect(parsed.agentTimings['rx_auditor'], 1200);
      expect(parsed.medicines.single.slots, [ScheduleSlot.afternoon]);
      expect(parsed.genericSavings.single.brandedMonthlyInr, 310.0);
      expect(parsed.biomarkerTrends.single.trendDirection, TrendDirection.improving);
      expect(parsed.disclaimer, clinicalSafetyDisclaimer);

      final reencoded = jsonDecode(jsonEncode(parsed.toJson())) as Map<String, dynamic>;
      final reparsed = PrescriptionAuditResult.fromJson(reencoded);
      expect(reparsed.toJson(), parsed.toJson());
    });

    test('EmergencyProfile, DoctorBrief, and LiveTriageMessage serialize cleanly', () {
      const emergency = EmergencyProfile(
        vaultId: 'v1',
        patientName: 'Meenakshi',
        age: 68,
        bloodGroup: 'O+',
        chronicConditions: ['Diabetes'],
        severeAllergies: ['Penicillin'],
        activeMedications: ['Metformin'],
        emergencyContactName: 'Karthik',
        emergencyContactPhone: '+91-98420-12345',
        publicToken: 'tok-123',
        updatedAt: '2026-11-27T12:00:00Z',
      );
      final eBack = EmergencyProfile.fromJson(emergency.toJson());
      expect(eBack.bloodGroup, 'O+');
      expect(eBack.publicToken, 'tok-123');

      const brief = DoctorBrief(
        briefId: 'b1',
        vaultId: 'v1',
        generatedAt: '2026-11-27T12:00:00Z',
        patientSummary: 'Summary',
        briefMarkdown: '# Brief',
      );
      expect(DoctorBrief.fromJson(brief.toJson()).disclaimer, clinicalSafetyDisclaimer);

      const live = LiveTriageMessage(
        messageId: 'm1',
        vaultId: 'v1',
        timestamp: '2026-11-27T12:00:00Z',
        direction: MessageDirection.serverToClient,
        messageType: LiveTriageMessageType.triageResponse,
        detectedMedicine: 'Glycomet-GP 1',
        expiryDate: '08/2028',
        batchNumber: 'B2609A',
        isFinal: true,
      );
      final liveBack = LiveTriageMessage.fromJson(live.toJson());
      expect(liveBack.detectedMedicine, 'Glycomet-GP 1');
      expect(liveBack.expiryDate, '08/2028');
    });

    test('Offline demo audit builder includes food-drug alert and disclaimer', () {
      final demo = ApiService.buildOfflineSampleAudit(
        vaultId: 'demo-family-vault',
        lang: LanguageCode.ta,
      );
      expect(demo.medicines.length, 3);
      expect(
        demo.alerts.any((a) => a.category == AlertCategory.southIndianDiet),
        isTrue,
      );
      expect(demo.totalMonthlySavingsInr, greaterThan(0));
      expect(demo.disclaimer, clinicalSafetyDisclaimer);
    });

    test('Document signature validation and Demo Mode defaults work cleanly', () {
      expect(ApiService.maxUploadBytes, 10 * 1024 * 1024);
      expect(
        ApiService.isSupportedDocumentBytes(Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE0])),
        isTrue,
      );
      expect(
        ApiService.isSupportedDocumentBytes(
          Uint8List.fromList([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]),
        ),
        isTrue,
      );
      expect(
        ApiService.isSupportedDocumentBytes(Uint8List.fromList([0x25, 0x50, 0x44, 0x46, 0x2D])),
        isTrue,
      );
      expect(
        ApiService.isSupportedDocumentBytes(Uint8List.fromList([0x4D, 0x5A, 0x90, 0x00])),
        isFalse,
      );

      final api = ApiService();
      expect(api.baseUrl, 'http://10.0.2.2:8000');
      expect(api.wsBaseUrl, 'ws://10.0.2.2:8000');

      final vaultSnap = VaultSnapshot.fromJson(const <String, dynamic>{
        'vault_id': 'demo-family-vault',
        'storage_mode': 'local_json',
        'profile': null,
        'prescriptions': <dynamic>[],
        'biomarkers': <dynamic>[],
      });
      expect(vaultSnap.vaultId, 'demo-family-vault');
      expect(vaultSnap.storageMode, 'local_json');

      final vault = VaultSyncService(enableFirebase: false);
      expect(vault.demoMode, isFalse);
      expect(vault.audits, isEmpty);
      expect(vault.emergencyProfile, isNull);
      vault.toggleDemoMode();
      expect(vault.demoMode, isTrue);
    });

    test('Smart backend discovery selects first healthy host and HTTP frame fallback parses', () async {
      final mockHttp = MockClient((request) async {
        if (request.url.toString() == 'http://localhost:8000/health') {
          return http.Response('{"status": "ok"}', 200);
        }
        if (request.url.toString() == 'http://localhost:8000/api/v1/live-triage/frame') {
          return http.Response(
            jsonEncode({
              'message_id': 'fb-1',
              'vault_id': 'demo-family-vault',
              'timestamp': '2026-12-02T15:00:00Z',
              'direction': 'SERVER_TO_CLIENT',
              'message_type': 'TRIAGE_RESPONSE',
              'type': 'triage',
              'state': 'fallback_multimodal',
              'language': 'en',
              'text': 'Telma 40 detected.',
              'detected_medicine': 'Telma 40',
              'alerts': <dynamic>[],
              'is_final': true,
            }),
            200,
          );
        }
        return http.Response('unreachable', 503);
      });

      final api = ApiService(httpClient: mockHttp);
      final discovered = await api.discoverBackend();
      expect(discovered, 'http://localhost:8000');
      expect(api.wsBaseUrl, 'ws://localhost:8000');

      final msg = await api.analyzeLiveFrameHttp(
        vaultId: 'demo-family-vault',
        lang: LanguageCode.en,
        text: 'Check Telma',
      );
      expect(msg.detectedMedicine, 'Telma 40');
      expect(msg.state, 'fallback_multimodal');
    });
  });
}
