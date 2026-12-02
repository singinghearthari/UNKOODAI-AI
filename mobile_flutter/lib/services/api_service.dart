import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:web_socket_channel/web_socket_channel.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';

enum LiveConnectionStatus {
  connecting,
  connected,
  reconnecting,
  fallbackMultimodal,
  disconnected,
}

typedef WebSocketConnector = WebSocketChannel Function(Uri uri);

class LiveTriageSessionHandle {
  LiveTriageSessionHandle({
    required this.uriBuilder,
    required this.vaultId,
    required this.language,
    WebSocketConnector? connector,
    this.initialBackoff = const Duration(seconds: 3),
    this.maxBackoff = const Duration(seconds: 30),
    this.keepaliveInterval = const Duration(seconds: 15),
  }) : _connector = connector ?? WebSocketChannel.connect {
    _connect();
  }

  final Uri Function(LanguageCode lang) uriBuilder;
  final String vaultId;
  LanguageCode language;
  final WebSocketConnector _connector;
  final Duration initialBackoff;
  final Duration maxBackoff;
  final Duration keepaliveInterval;

  final StreamController<LiveTriageMessage> _messageController =
      StreamController<LiveTriageMessage>.broadcast();
  final StreamController<LiveConnectionStatus> _statusController =
      StreamController<LiveConnectionStatus>.broadcast();

  WebSocketChannel? _channel;
  StreamSubscription<dynamic>? _channelSub;
  Timer? _reconnectTimer;
  Timer? _keepaliveTimer;
  bool _closed = false;
  int _reconnectAttempt = 0;
  LiveConnectionStatus _status = LiveConnectionStatus.connecting;
  DateTime _lastFrameSent = DateTime.fromMillisecondsSinceEpoch(0);

  Stream<LiveTriageMessage> get messages => _messageController.stream;
  Stream<LiveConnectionStatus> get statusStream => _statusController.stream;
  LiveConnectionStatus get currentStatus => _status;
  int get reconnectAttempt => _reconnectAttempt;

  void _setStatus(LiveConnectionStatus next) {
    _status = next;
    if (!_statusController.isClosed) {
      _statusController.add(next);
    }
  }

  void _connect() {
    if (_closed) return;
    _setStatus(
      _reconnectAttempt == 0
          ? LiveConnectionStatus.connecting
          : LiveConnectionStatus.reconnecting,
    );

    try {
      final channel = _connector(uriBuilder(language));
      _channel = channel;
      _keepaliveTimer?.cancel();
      _keepaliveTimer = Timer.periodic(keepaliveInterval, (_) {
        sendPing();
      });

      _channelSub?.cancel();
      _channelSub = channel.stream.listen(
        (raw) {
          try {
            final decoded = jsonDecode(raw.toString()) as Map<String, dynamic>;
            final msg = LiveTriageMessage.fromJson(decoded);
            if (msg.state == 'fallback_multimodal') {
              _reconnectAttempt = 0;
              _setStatus(LiveConnectionStatus.fallbackMultimodal);
            } else if (msg.state == 'connected' ||
                msg.messageType == LiveTriageMessageType.sessionStatus) {
              _reconnectAttempt = 0;
              if (_status != LiveConnectionStatus.fallbackMultimodal) {
                _setStatus(LiveConnectionStatus.connected);
              }
            }
            if (msg.type == 'pong' || msg.text == 'keepalive') {
              return;
            }
            if (!_messageController.isClosed) {
              _messageController.add(msg);
            }
          } catch (_) {
            // Ignore malformed non-JSON control messages
          }
        },
        onError: (Object err, StackTrace st) {
          _handleDisconnect(error: err);
        },
        onDone: () {
          _handleDisconnect();
        },
        cancelOnError: true,
      );
    } catch (err) {
      _handleDisconnect(error: err);
    }
  }

  void _handleDisconnect({Object? error}) {
    _keepaliveTimer?.cancel();
    _channel = null;
    if (_closed) {
      _setStatus(LiveConnectionStatus.disconnected);
      return;
    }

    _setStatus(LiveConnectionStatus.reconnecting);
    if (error != null && !_messageController.isClosed) {
      // Surface disconnect subtly without crashing listener stream
    }

    final factor = math.pow(2, math.min(_reconnectAttempt, 4)).toInt();
    final delaySeconds = math.min(
      maxBackoff.inSeconds,
      initialBackoff.inSeconds * factor,
    );
    _reconnectAttempt += 1;

    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(Duration(seconds: delaySeconds), _connect);
  }

  void sendPing() {
    final ch = _channel;
    if (_closed || ch == null) return;
    try {
      ch.sink.add(jsonEncode({'type': 'ping'}));
    } catch (_) {}
  }

  void sendVideoFrame(
    Uint8List jpegBytes, {
    Duration minInterval = const Duration(milliseconds: 550),
  }) {
    final ch = _channel;
    if (_closed || ch == null) return;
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
    ch.sink.add(jsonEncode(envelope.toJson()));
  }

  void sendAudioChunk(Uint8List pcmBytes) {
    final ch = _channel;
    if (_closed || ch == null) return;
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
    ch.sink.add(jsonEncode(envelope.toJson()));
  }

  void sendTextQuery(String queryText) {
    final ch = _channel;
    if (_closed || ch == null) return;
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
    ch.sink.add(jsonEncode(envelope.toJson()));
  }

  Future<void> close() async {
    _closed = true;
    _reconnectTimer?.cancel();
    _keepaliveTimer?.cancel();
    await _channelSub?.cancel();
    try {
      await _channel?.sink.close();
    } catch (_) {}
    _setStatus(LiveConnectionStatus.disconnected);
    await _messageController.close();
    await _statusController.close();
  }
}

class VaultSnapshot {
  const VaultSnapshot({
    required this.vaultId,
    required this.storageMode,
    this.profile,
    this.prescriptions = const [],
    this.biomarkers = const [],
  });

  factory VaultSnapshot.fromJson(Map<String, dynamic> json) {
    return VaultSnapshot(
      vaultId: (json['vault_id'] ?? '') as String,
      storageMode: (json['storage_mode'] ?? 'local_json') as String,
      profile: json['profile'] is Map
          ? EmergencyProfile.fromJson(
              Map<String, dynamic>.from(json['profile'] as Map),
            )
          : null,
      prescriptions: (json['prescriptions'] as List<dynamic>? ?? const [])
          .map(
            (item) => PrescriptionAuditResult.fromJson(
              Map<String, dynamic>.from(item as Map),
            ),
          )
          .toList(),
      biomarkers: (json['biomarkers'] as List<dynamic>? ?? const [])
          .map(
            (item) => BiomarkerPoint.fromJson(
              Map<String, dynamic>.from(item as Map),
            ),
          )
          .toList(),
    );
  }

  final String vaultId;
  final String storageMode;
  final EmergencyProfile? profile;
  final List<PrescriptionAuditResult> prescriptions;
  final List<BiomarkerPoint> biomarkers;
}

class ApiService {
  ApiService({
    String? baseUrl,
    String? wsBaseUrl,
    http.Client? httpClient,
    WebSocketConnector? webSocketConnector,
  })  : _activeBaseUrl = (baseUrl ??
                const String.fromEnvironment(
                  'API_BASE_URL',
                  defaultValue: 'http://10.0.2.2:8000',
                ))
            .replaceAll(RegExp(r'/+$'), ''),
        _explicitWsBaseUrl = wsBaseUrl?.replaceAll(RegExp(r'/+$'), '') ??
            (baseUrl != null
                ? ''
                : const String.fromEnvironment(
                    'WS_BASE_URL',
                    defaultValue: 'ws://10.0.2.2:8000',
                  ).replaceAll(RegExp(r'/+$'), '')),
        _hasExplicitBaseUrl = baseUrl != null,
        _client = httpClient ?? http.Client(),
        _webSocketConnector = webSocketConnector;

  String _activeBaseUrl;
  final String _explicitWsBaseUrl;
  final bool _hasExplicitBaseUrl;
  bool _backendDiscovered = false;
  final http.Client _client;
  final WebSocketConnector? _webSocketConnector;

  String get baseUrl => _activeBaseUrl;
  bool get backendDiscovered => _backendDiscovered;

  String get wsBaseUrl {
    if (_explicitWsBaseUrl.isNotEmpty && !_backendDiscovered) {
      return _explicitWsBaseUrl;
    }
    if (_activeBaseUrl.startsWith('https://')) {
      return _activeBaseUrl.replaceFirst('https://', 'wss://');
    }
    return _activeBaseUrl.replaceFirst('http://', 'ws://');
  }

  /// Probe `http://localhost:8000/health` (adb reverse) and
  /// `http://10.0.2.2:8000/health` (Android Emulator) in parallel and select
  /// whichever responds first with HTTP 200.
  Future<String> discoverBackend({
    Duration timeout = const Duration(seconds: 2),
  }) async {
    if (_hasExplicitBaseUrl) {
      return _activeBaseUrl;
    }
    const envBase = String.fromEnvironment(
      'API_BASE_URL',
      defaultValue: '',
    );
    final candidates = <String>{
      'http://localhost:8000',
      'http://10.0.2.2:8000',
      if (envBase.trim().isNotEmpty) envBase.trim().replaceAll(RegExp(r'/+$'), ''),
    }.toList();

    final completer = Completer<String?>();
    var remaining = candidates.length;

    for (final candidate in candidates) {
      _client
          .get(Uri.parse('$candidate/health'))
          .timeout(timeout)
          .then((res) {
        if (res.statusCode == 200 && !completer.isCompleted) {
          completer.complete(candidate);
        }
      }).catchError((_) {
        // Probe failed for this candidate host
      }).whenComplete(() {
        remaining -= 1;
        if (remaining == 0 && !completer.isCompleted) {
          completer.complete(null);
        }
      });
    }

    final winner = await completer.future;
    if (winner != null) {
      _activeBaseUrl = winner;
      _backendDiscovered = true;
    }
    return _activeBaseUrl;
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
      var detail = response.body;
      try {
        final errJson = jsonDecode(response.body) as Map<String, dynamic>;
        if (errJson['detail'] != null) {
          detail = errJson['detail'].toString();
        }
      } catch (_) {}
      throw Exception(
        'Analyze API returned ${response.statusCode}: $detail',
      );
    }
    final jsonMap = jsonDecode(response.body) as Map<String, dynamic>;
    return PrescriptionAuditResult.fromJson(jsonMap);
  }

  Future<LiveTriageMessage> analyzeLiveFrameHttp({
    required String vaultId,
    required LanguageCode lang,
    Uint8List? jpegBytes,
    String mimeType = 'image/jpeg',
    String? text,
  }) async {
    final uri = Uri.parse('$baseUrl/api/v1/live-triage/frame');
    final res = await _client
        .post(
          uri,
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'vault_id': vaultId,
            'language': lang.toJson(),
            if (jpegBytes != null) 'image_base64': base64Encode(jpegBytes),
            'mime_type': mimeType,
            if (text != null && text.trim().isNotEmpty) 'text': text.trim(),
          }),
        )
        .timeout(const Duration(seconds: 25));

    if (res.statusCode < 200 || res.statusCode >= 300) {
      var detail = res.body;
      try {
        final errJson = jsonDecode(res.body) as Map<String, dynamic>;
        if (errJson['detail'] != null) detail = errJson['detail'].toString();
      } catch (_) {}
      throw Exception('HTTP Live Triage failed (${res.statusCode}): $detail');
    }
    return LiveTriageMessage.fromJson(
      jsonDecode(res.body) as Map<String, dynamic>,
    );
  }

  Future<VaultSnapshot> fetchVaultState(String vaultId, {int days = 180}) async {
    final uri = Uri.parse(
      '$baseUrl/api/v1/vault/${Uri.encodeComponent(vaultId)}?days=$days',
    );
    final res = await _client.get(uri).timeout(const Duration(seconds: 10));
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw Exception('Vault sync failed (${res.statusCode}): ${res.body}');
    }
    return VaultSnapshot.fromJson(
      jsonDecode(res.body) as Map<String, dynamic>,
    );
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
    return LiveTriageSessionHandle(
      vaultId: vaultId,
      language: lang,
      connector: _webSocketConnector,
      uriBuilder: (currentLang) => Uri.parse(
        '$wsBaseUrl/ws/v1/live-triage?vault_id=${Uri.encodeQueryComponent(vaultId)}&lang=${currentLang.toJson()}',
      ),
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
        'Can we switch Glycomet-GP 1 and Telma 40 to Jan Aushadhi generics?',
        'What is the ideal gap between Orofer-XT and morning filter coffee?',
        'When should we schedule the next HbA1c test?',
      ],
      patientQuestionsTa: const [
        'Glycomet-GP 1 மற்றும் Telma 40-க்கு பதிலாக Jan Aushadhi மருந்து எடுக்கலாமா?',
        'Orofer-XT மாத்திரைக்கும் காலை காபிக்கும் இடையே எவ்வளவு இடைவெளி தேவை?',
        'அடுத்த HbA1c ரத்தப் பரிசோதனை எப்போது செய்ய வேண்டும்?',
      ],
    );
  }
}
