import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:web_socket_channel/web_socket_channel.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';

class LiveTriageSessionHandle {
  LiveTriageSessionHandle({
    required WebSocketChannel channel,
    required this.vaultId,
    required this.language,
  }) : _channel = channel;

  final WebSocketChannel _channel;
  final String vaultId;
  LanguageCode language;
  DateTime _lastFrameSent = DateTime.fromMillisecondsSinceEpoch(0);

  Stream<LiveTriageMessage> get messages => _channel.stream.map((raw) {
        final decoded = jsonDecode(raw.toString()) as Map<String, dynamic>;
        return LiveTriageMessage.fromJson(decoded);
      });

  void sendVideoFrame(
    Uint8List jpegBytes, {
    Duration minInterval = const Duration(milliseconds: 1200),
  }) {
    final now = DateTime.now();
    if (now.difference(_lastFrameSent) < minInterval) return;
    _lastFrameSent = now;

    final envelope = LiveTriageMessage(
      messageId: 'mob-frame-${now.microsecondsSinceEpoch}',
      vaultId: vaultId,
      timestamp: now.toUtc().toIso8601String(),
      direction: MessageDirection.clientToServer,
      messageType: LiveTriageMessageType.videoFrame,
      language: language,
      imageBase64: base64Encode(jpegBytes),
      mimeType: 'image/jpeg',
    );
    _channel.sink.add(jsonEncode(envelope.toJson()));
  }

  void sendAudioChunk(Uint8List pcmBytes) {
    final now = DateTime.now();
    final envelope = LiveTriageMessage(
      messageId: 'mob-aud-${now.microsecondsSinceEpoch}',
      vaultId: vaultId,
      timestamp: now.toUtc().toIso8601String(),
      direction: MessageDirection.clientToServer,
      messageType: LiveTriageMessageType.audioChunk,
      language: language,
      audioBase64: base64Encode(pcmBytes),
      mimeType: 'audio/pcm;rate=16000',
    );
    _channel.sink.add(jsonEncode(envelope.toJson()));
  }

  void sendTextQuery(String queryText) {
    final now = DateTime.now();
    final envelope = LiveTriageMessage(
      messageId: 'mob-txt-${now.microsecondsSinceEpoch}',
      vaultId: vaultId,
      timestamp: now.toUtc().toIso8601String(),
      direction: MessageDirection.clientToServer,
      messageType: LiveTriageMessageType.textQuery,
      language: language,
      text: queryText,
      isFinal: true,
    );
    _channel.sink.add(jsonEncode(envelope.toJson()));
  }

  Future<void> close() => _channel.sink.close();
}

class ApiService {
  ApiService({
    String? baseUrl,
    http.Client? httpClient,
  })  : baseUrl = (baseUrl ??
                const String.fromEnvironment(
                  'API_BASE_URL',
                  defaultValue: 'http://10.0.2.2:8000',
                ))
            .replaceAll(RegExp(r'/+$'), ''),
        _client = httpClient ?? http.Client();

  final String baseUrl;
  final http.Client _client;

  String get wsBaseUrl {
    if (baseUrl.startsWith('https://')) {
      return baseUrl.replaceFirst('https://', 'wss://');
    }
    return baseUrl.replaceFirst('http://', 'ws://');
  }

  static const int maxUploadBytes = 10 * 1024 * 1024;

  static bool isSupportedDocumentBytes(Uint8List bytes) {
    if (bytes.length >= 3 &&
        bytes[0] == 0xFF &&
        bytes[1] == 0xD8 &&
        bytes[2] == 0xFF) {
      return true;
    }
    if (bytes.length >= 8 &&
        bytes[0] == 0x89 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x4E &&
        bytes[3] == 0x47) {
      return true;
    }
    if (bytes.length >= 5 &&
        bytes[0] == 0x25 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x44 &&
        bytes[3] == 0x46 &&
        bytes[4] == 0x2D) {
      return true;
    }
    return false;
  }

  Future<PrescriptionAuditResult> uploadAndAnalyze({
    required Uint8List fileBytes,
    required String filename,
    required DocumentSourceType docType,
    required String vaultId,
    required LanguageCode lang,
    bool demoMode = false,
  }) async {
    if (fileBytes.isEmpty) {
      throw const FormatException('Selected file is empty.');
    }
    if (fileBytes.length > maxUploadBytes) {
      throw const FormatException('Selected file exceeds 10 MB limit.');
    }
    if (!isSupportedDocumentBytes(fileBytes)) {
      throw const FormatException('Only JPEG, PNG, or PDF files are supported.');
    }

    final uri = Uri.parse('$baseUrl/api/v1/analyze');
    final request = http.MultipartRequest('POST', uri)
      ..fields['doc_type'] = docType.toJson()
      ..fields['vault_id'] = vaultId
      ..fields['lang'] = lang.toJson()
      ..fields['demo_mode'] = demoMode.toString()
      ..files.add(
        http.MultipartFile.fromBytes(
          'file',
          fileBytes,
          filename: filename,
        ),
      );

    final streamed = await _client
        .send(request)
        .timeout(const Duration(seconds: 45));
    final response = await http.Response.fromStream(streamed);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw Exception(
        'Analyze API returned ${response.statusCode}: ${response.body}',
      );
    }
    final jsonMap = jsonDecode(response.body) as Map<String, dynamic>;
    return PrescriptionAuditResult.fromJson(jsonMap);
  }

  Future<EmergencyProfile?> fetchEmergencyCard(String token) async {
    final uri = Uri.parse('$baseUrl/api/v1/emergency/${Uri.encodeComponent(token)}');
    final res = await _client.get(uri).timeout(const Duration(seconds: 10));
    if (res.statusCode == 404) return null;
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw Exception('Emergency lookup failed (${res.statusCode})');
    }
    return EmergencyProfile.fromJson(
      jsonDecode(res.body) as Map<String, dynamic>,
    );
  }

  LiveTriageSessionHandle connectLiveTriage({
    required String vaultId,
    required LanguageCode lang,
  }) {
    final uri = Uri.parse(
      '$wsBaseUrl/ws/v1/live-triage?vault_id=${Uri.encodeQueryComponent(vaultId)}&lang=${lang.toJson()}',
    );
    final channel = WebSocketChannel.connect(uri);
    return LiveTriageSessionHandle(
      channel: channel,
      vaultId: vaultId,
      language: lang,
    );
  }

  static PrescriptionAuditResult buildOfflineSampleAudit({
    required String vaultId,
    required LanguageCode lang,
    DocumentSourceType docType = DocumentSourceType.prescription,
  }) {
    final nowIso = DateTime.now().toUtc().toIso8601String();
    const meds = [
      MedicineItem(
        brandName: 'Glycomet-GP 1',
        genericSalt: 'Glimepiride 1mg + Metformin 500mg',
        dosage: '1 tablet',
        scheduleCode: '1-0-1',
        slots: [ScheduleSlot.morning, ScheduleSlot.night],
        mealInstruction: MealInstruction.beforeFood,
        durationDays: 30,
        tamilInstruction:
            'காலை மற்றும் இரவு உணவுக்கு 15 நிமிடம் முன் 1 மாத்திரை.',
        englishInstruction: 'Take 1 tablet before breakfast and dinner.',
      ),
      MedicineItem(
        brandName: 'Telma 40',
        genericSalt: 'Telmisartan 40mg',
        dosage: '1 tablet',
        scheduleCode: '1-0-0',
        slots: [ScheduleSlot.morning],
        mealInstruction: MealInstruction.afterFood,
        durationDays: 30,
        tamilInstruction: 'காலை சிற்றுண்டிக்குப் பின் 1 மாத்திரை.',
        englishInstruction: 'Take 1 tablet after breakfast.',
      ),
      MedicineItem(
        brandName: 'Orofer-XT',
        genericSalt: 'Ferrous Ascorbate 100mg + Folic Acid',
        dosage: '1 tablet',
        scheduleCode: '0-1-0',
        slots: [ScheduleSlot.afternoon],
        mealInstruction: MealInstruction.afterFood,
        durationDays: 30,
        tamilInstruction:
            'மதிய உணவுக்கு பின் 1 மாத்திரை. காபி/பாலுடன் சேர்க்க வேண்டாம்.',
        englishInstruction:
            'Take 1 tablet after lunch; avoid coffee/milk for 2 hours.',
      ),
    ];

    const alerts = [
      SafetyAlert(
        severity: AlertSeverity.moderate,
        category: AlertCategory.southIndianDiet,
        title: 'Filter Coffee / Milk Blocks Iron Absorption',
        explanationEn:
            'Space Orofer-XT at least 2 hours away from filter coffee, tea, or milk.',
        explanationTa:
            'Orofer-XT மாத்திரையை ஃபில்டர் காபி, டீ அல்லது பாலில் இருந்து 2 மணி நேர இடைவெளி விட்டு எடுக்கவும்.',
        affectedMedicines: ['Orofer-XT'],
      ),
    ];

    const savings = [
      GenericComparison(
        brandName: 'Glycomet-GP 1',
        genericName: 'Glimepiride 1mg + Metformin 500mg (Jan Aushadhi)',
        brandedMonthlyInr: 420,
        janAushadhiMonthlyInr: 68,
        monthlySavingsInr: 352,
        savingsPercent: 83.8,
        sourceCitation: 'PMBJP Reference Rate',
      ),
      GenericComparison(
        brandName: 'Telma 40',
        genericName: 'Telmisartan 40mg (Jan Aushadhi)',
        brandedMonthlyInr: 360,
        janAushadhiMonthlyInr: 45,
        monthlySavingsInr: 315,
        savingsPercent: 87.5,
        sourceCitation: 'PMBJP Reference Rate',
      ),
      GenericComparison(
        brandName: 'Orofer-XT',
        genericName: 'Ferrous Ascorbate + Folic Acid (Jan Aushadhi)',
        brandedMonthlyInr: 310,
        janAushadhiMonthlyInr: 54,
        monthlySavingsInr: 256,
        savingsPercent: 82.6,
        sourceCitation: 'PMBJP Reference Rate',
      ),
    ];

    return PrescriptionAuditResult(
      auditId: 'mob-demo-${DateTime.now().millisecondsSinceEpoch}',
      vaultId: vaultId,
      createdAt: nowIso,
      sourceType: docType,
      preferredLang: lang,
      medicines: meds,
      alerts: alerts,
      genericSavings: savings,
      totalMonthlySavingsInr: 923,
      doctorBriefEn: 'Offline mobile demo regimen summary.',
      patientQuestionsEn: const [
        'Can we switch to Jan Aushadhi generics?',
        'Is 2-hour coffee spacing enough for Orofer-XT?',
        'Should we recheck HbA1c in 3 months?',
      ],
      patientQuestionsTa: const [
        'Jan Aushadhi ஜெனரிக் மருந்துகளுக்கு மாற்றலாமா?',
        'Orofer-XT மருந்துக்கு காபி இடைவெளி 2 மணி நேரம் போதுமா?',
        '3 மாதங்களில் மீண்டும் HbA1c பரிசோதனை செய்ய வேண்டுமா?',
      ],
      disclaimer: clinicalSafetyDisclaimer,
    );
  }
}
