import 'dart:async';

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:record/record.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/audio_reminder_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';

class LiveCameraScreen extends StatefulWidget {
  const LiveCameraScreen({
    super.key,
    this.autoInitCamera = true,
  });

  final bool autoInitCamera;

  @override
  State<LiveCameraScreen> createState() => _LiveCameraScreenState();
}

class _LiveCameraScreenState extends State<LiveCameraScreen> {
  CameraController? _cameraController;
  bool _cameraReady = false;
  String? _cameraNotice;

  final AudioRecorder _recorder = AudioRecorder();
  StreamSubscription<List<int>>? _audioSub;
  bool _isListening = false;

  LiveTriageSessionHandle? _liveSession;
  StreamSubscription<LiveTriageMessage>? _liveSub;
  bool _wsConnected = false;
  String? _wsNotice;

  final TextEditingController _queryController = TextEditingController();
  final List<LiveTriageMessage> _messages = [];
  String? _detectedMedicine;
  String? _detectedExpiry;
  String? _detectedBatch;
  Timer? _frameTimer;

  @override
  void initState() {
    super.initState();
    if (widget.autoInitCamera) {
      _initCamera();
    }
  }

  Future<void> _initCamera() async {
    try {
      final cameras = await availableCameras();
      if (cameras.isEmpty) {
        if (mounted) {
          setState(() {
            _cameraNotice = 'No camera detected on this device/emulator.';
          });
        }
        return;
      }
      final rear = cameras.firstWhere(
        (c) => c.lensDirection == CameraLensDirection.back,
        orElse: () => cameras.first,
      );
      final controller = CameraController(
        rear,
        ResolutionPreset.medium,
        enableAudio: false,
      );
      await controller.initialize();
      if (!mounted) {
        await controller.dispose();
        return;
      }
      setState(() {
        _cameraController = controller;
        _cameraReady = true;
      });
    } catch (_) {
      if (mounted) {
        setState(() {
          _cameraNotice =
              'Camera preview unavailable. Use voice or text triage below.';
        });
      }
    }
  }

  void _connectLiveSession() {
    if (_liveSession != null) return;
    final vault = context.read<VaultSyncService>();
    final api = context.read<ApiService>();
    final audio = context.read<AudioReminderService>();

    try {
      final session = api.connectLiveTriage(
        vaultId: vault.vaultId,
        lang: vault.preferredLang,
      );
      _liveSession = session;
      setState(() => _wsConnected = true);

      _liveSub = session.messages.listen(
        (msg) {
          if (!mounted) return;
          setState(() {
            _messages.insert(0, msg);
            if (msg.detectedMedicine != null) {
              _detectedMedicine = msg.detectedMedicine;
            }
            if (msg.expiryDate != null) {
              _detectedExpiry = msg.expiryDate;
            }
            if (msg.batchNumber != null) {
              _detectedBatch = msg.batchNumber;
            }
          });
          if (msg.text != null &&
              msg.messageType != LiveTriageMessageType.sessionStatus) {
            audio.speakGuidance(text: msg.text!, language: msg.language);
          }
        },
        onError: (_) {
          if (mounted) {
            setState(() {
              _wsConnected = false;
              _wsNotice = vault.preferredLang == LanguageCode.ta
                  ? 'நேரடி இணைப்பு துண்டிக்கப்பட்டது. கீழே டெமோ/குரல் மூலம் தொடரலாம்.'
                  : 'Live WebSocket disconnected. Use local voice/text fallback below.';
            });
          }
        },
        onDone: () {
          if (mounted) {
            setState(() {
              _wsConnected = false;
            });
          }
        },
      );

      _frameTimer?.cancel();
      _frameTimer = Timer.periodic(const Duration(seconds: 2), (_) async {
        if (!_cameraReady || _cameraController == null) return;
        try {
          final xfile = await _cameraController!.takePicture();
          final bytes = await xfile.readAsBytes();
          _liveSession?.sendVideoFrame(bytes);
        } catch (_) {}
      });
    } catch (_) {
      setState(() => _wsConnected = false);
    }
  }

  Future<void> _togglePushToTalk() async {
    final vault = context.read<VaultSyncService>();
    final audio = context.read<AudioReminderService>();

    if (_isListening) {
      await _audioSub?.cancel();
      _audioSub = null;
      try {
        await _recorder.stop();
      } catch (_) {}
      if (mounted) {
        setState(() => _isListening = false);
      }
      return;
    }

    _connectLiveSession();

    try {
      final permitted = await _recorder.hasPermission();
      if (!permitted) {
        if (mounted) {
          _appendLocalDemoReply(
            vault.preferredLang,
            audio,
            'Microphone permission denied. Showing demo guidance instead.',
          );
        }
        return;
      }

      final stream = await _recorder.startStream(
        const RecordConfig(
          encoder: AudioEncoder.pcm16bits,
          sampleRate: 16000,
          numChannels: 1,
        ),
      );

      setState(() => _isListening = true);
      _audioSub = stream.listen((chunk) {
        _liveSession?.sendAudioChunk(chunk);
      });
    } catch (_) {
      if (mounted) {
        setState(() => _isListening = false);
        _appendLocalDemoReply(
          vault.preferredLang,
          audio,
          vault.preferredLang == LanguageCode.ta
              ? 'அம்மாவுக்கு BP இருக்கு, இந்த மாத்திரை சாப்பிடலாமா?'
              : 'Is this tablet safe with BP medicine?',
        );
      }
    }
  }

  void _sendTextQuestion(String text) {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;

    final vault = context.read<VaultSyncService>();
    final audio = context.read<AudioReminderService>();
    _connectLiveSession();

    setState(() {
      _messages.insert(
        0,
        LiveTriageMessage(
          messageId: 'local-${DateTime.now().millisecondsSinceEpoch}',
          vaultId: vault.vaultId,
          timestamp: DateTime.now().toUtc().toIso8601String(),
          direction: MessageDirection.clientToServer,
          messageType: LiveTriageMessageType.textQuery,
          language: vault.preferredLang,
          text: trimmed,
          isFinal: true,
        ),
      );
    });

    if (_liveSession != null && _wsConnected) {
      _liveSession!.language = vault.preferredLang;
      _liveSession!.sendTextQuery(trimmed);
    } else {
      _appendLocalDemoReply(vault.preferredLang, audio, trimmed);
    }
    _queryController.clear();
  }

  void _appendLocalDemoReply(
    LanguageCode lang,
    AudioReminderService audio,
    String query,
  ) {
    final reply = lang == LanguageCode.ta
        ? 'Glycomet-GP 1 மற்றும் Telma 40 உங்கள் பதிவில் உள்ளன. இரும்பு மாத்திரையை காலை ஃபில்டர் காபியில் இருந்து 2 மணி நேரம் கழித்து எடுக்கவும். ($query)'
        : 'Glycomet-GP 1 and Telma 40 are in your vault. Keep iron tablets 2 hours away from filter coffee or milk. ($query)';

    setState(() {
      _detectedMedicine ??= 'Glycomet-GP 1 (500mg)';
      _detectedExpiry ??= '08/2028';
      _detectedBatch ??= 'B2609A';
      _messages.insert(
        0,
        LiveTriageMessage(
          messageId: 'demo-srv-${DateTime.now().millisecondsSinceEpoch}',
          vaultId: context.read<VaultSyncService>().vaultId,
          timestamp: DateTime.now().toUtc().toIso8601String(),
          direction: MessageDirection.serverToClient,
          messageType: LiveTriageMessageType.triageResponse,
          language: lang,
          text: reply,
          detectedMedicine: _detectedMedicine,
          expiryDate: _detectedExpiry,
          batchNumber: _detectedBatch,
          isFinal: true,
          disclaimer: clinicalSafetyDisclaimer,
        ),
      );
    });
    audio.speakGuidance(text: reply, language: lang);
  }

  @override
  void dispose() {
    _frameTimer?.cancel();
    _audioSub?.cancel();
    _liveSub?.cancel();
    _liveSession?.close();
    _cameraController?.dispose();
    _recorder.dispose();
    _queryController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final vault = context.watch<VaultSyncService>();
    final lang = vault.preferredLang;
    final isTamil = lang == LanguageCode.ta;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ClinicalDisclaimerBanner(language: lang),
          const SizedBox(height: 12),
          // Camera preview with blister-pack framing overlay
          ClipRRect(
            borderRadius: BorderRadius.circular(18),
            child: Container(
              height: 250,
              color: const Color(0xFF0F172A),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  if (_cameraReady && _cameraController != null)
                    CameraPreview(_cameraController!)
                  else
                    Center(
                      child: Padding(
                        padding: const EdgeInsets.all(20),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(
                              Icons.medication_outlined,
                              size: 46,
                              color: Color(0xFF5EEAD4),
                            ),
                            const SizedBox(height: 8),
                            Text(
                              _cameraNotice ??
                                  (isTamil
                                      ? 'மாத்திரை அட்டை அல்லது மருந்துச்சீட்டை கேமரா முன் காட்டவும்'
                                      : 'Point rear camera at tablet strip or prescription'),
                              textAlign: TextAlign.center,
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 14,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  // Framing guide box
                  Center(
                    child: Container(
                      width: 240,
                      height: 135,
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(
                          color: const Color(0xFF2DD4BF),
                          width: 2.2,
                        ),
                      ),
                      alignment: Alignment.bottomCenter,
                      padding: const EdgeInsets.only(bottom: 6),
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 2,
                        ),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.65),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          isTamil
                              ? 'மாத்திரை அட்டை / EXP பகுதியை நேராக்கவும்'
                              : 'Align Blister Strip & Expiry Date',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ),
                  ),
                  // Live WebSocket status pill
                  Positioned(
                    top: 10,
                    right: 10,
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 10,
                        vertical: 4,
                      ),
                      decoration: BoxDecoration(
                        color: _wsConnected
                            ? const Color(0xFF065F46)
                            : const Color(0xFF1E293B),
                        borderRadius: BorderRadius.circular(20),
                      ),
                      child: Text(
                        _wsConnected ? 'Gemini Live ON' : 'Ready (Live / Demo)',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 11,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // Detected medicine / expiry / batch chips
          if (_detectedMedicine != null || _detectedExpiry != null)
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (_detectedMedicine != null)
                  Chip(
                    avatar: const Icon(Icons.check_circle, size: 18),
                    label: Text(_detectedMedicine!),
                    backgroundColor: const Color(0xFFCCFBF1),
                  ),
                if (_detectedExpiry != null)
                  Chip(
                    avatar: const Icon(Icons.event_available, size: 18),
                    label: Text('EXP: $_detectedExpiry'),
                    backgroundColor: const Color(0xFFFEF3C7),
                  ),
                if (_detectedBatch != null)
                  Chip(
                    label: Text('Batch: $_detectedBatch'),
                    backgroundColor: const Color(0xFFE2E8F0),
                  ),
              ],
            ),

          const SizedBox(height: 10),

          if (_wsNotice != null)
            Container(
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: const Color(0xFFFFFBEB),
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: const Color(0xFFFCD34D)),
              ),
              child: Text(
                _wsNotice!,
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF92400E),
                ),
              ),
            ),

          // Push-to-talk Tamil / English voice button
          SizedBox(
            height: 56,
            child: ElevatedButton.icon(
              onPressed: _togglePushToTalk,
              style: ElevatedButton.styleFrom(
                backgroundColor: _isListening
                    ? const Color(0xFFDC2626)
                    : const Color(0xFF0F766E),
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14),
                ),
              ),
              icon: Icon(_isListening ? Icons.stop_circle : Icons.mic, size: 26),
              label: Text(
                _isListening
                    ? (isTamil
                        ? 'பேச்சை நிறுத்த அழுத்தவும்'
                        : 'Listening... Tap to Stop')
                    : (isTamil
                        ? 'தமிழில் / ஆங்கிலத்தில் பேச அழுத்தவும்'
                        : 'Tap to Ask by Voice (Tamil / English)'),
                style: const TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ),
          ),

          const SizedBox(height: 10),

          // Quick ask text row
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _queryController,
                  decoration: InputDecoration(
                    hintText: isTamil
                        ? 'எ.கா: அம்மாவுக்கு BP இருக்கு, இந்த மாத்திரை சாப்பிடலாமா?'
                        : 'Ask about expiry, BP safety, or coffee timing...',
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    contentPadding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 12,
                    ),
                  ),
                  onSubmitted: _sendTextQuestion,
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                onPressed: () => _sendTextQuestion(_queryController.text),
                style: IconButton.styleFrom(
                  backgroundColor: const Color(0xFF0F172A),
                ),
                icon: const Icon(Icons.send),
              ),
            ],
          ),

          const SizedBox(height: 10),

          // Quick sample question chips
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              ActionChip(
                label: Text(
                  isTamil
                      ? 'அம்மாவுக்கு BP இருக்கு, சாப்பிடலாமா?'
                      : 'Safe with BP medicine?',
                ),
                onPressed: () => _sendTextQuestion(
                  isTamil
                      ? 'அம்மாவுக்கு BP இருக்கு, இந்த மாத்திரை சாப்பிடலாமா?'
                      : 'Mom has BP, is this tablet safe?',
                ),
              ),
              ActionChip(
                label: Text(
                  isTamil
                      ? 'காலை காபியுடன் எடுக்கலாமா?'
                      : 'Take with filter coffee?',
                ),
                onPressed: () => _sendTextQuestion(
                  isTamil
                      ? 'இந்த மாத்திரையை காலை காபியுடன் எடுக்கலாமா?'
                      : 'Can I take this with morning filter coffee?',
                ),
              ),
            ],
          ),

          const SizedBox(height: 14),

          // Live transcript bubbles
          Text(
            isTamil ? 'நேரடி உரையாடல்' : 'Live Triage Transcript',
            style: const TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.bold,
              color: Color(0xFF0F172A),
            ),
          ),
          const SizedBox(height: 8),
          if (_messages.isEmpty)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: const Color(0xFFE2E8F0)),
              ),
              child: Text(
                isTamil
                    ? 'கேள்வி கேட்டவுடன் தமிழ் மற்றும் ஆங்கில பதில்கள் இங்கே தோன்றும்.'
                    : 'Live Tamil & English guidance will stream here as you scan or ask.',
                style: const TextStyle(color: Color(0xFF64748B), fontSize: 13),
              ),
            )
          else
            ..._messages.take(6).map((msg) {
              final isClient =
                  msg.direction == MessageDirection.clientToServer;
              return Container(
                margin: const EdgeInsets.only(bottom: 8),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: isClient
                      ? const Color(0xFFE2E8F0)
                      : msg.messageType == LiveTriageMessageType.safetyAlert
                          ? const Color(0xFFFEF2F2)
                          : Colors.white,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: msg.messageType == LiveTriageMessageType.safetyAlert
                        ? const Color(0xFFFCA5A5)
                        : const Color(0xFFE2E8F0),
                  ),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Text(
                        msg.text ?? msg.messageType.value,
                        style: const TextStyle(
                          fontSize: 14,
                          color: Color(0xFF0F172A),
                        ),
                      ),
                    ),
                    if (!isClient && msg.text != null)
                      IconButton(
                        icon: const Icon(
                          Icons.volume_up,
                          color: Color(0xFF0F766E),
                        ),
                        onPressed: () => context
                            .read<AudioReminderService>()
                            .speakGuidance(
                              text: msg.text!,
                              language: msg.language,
                            ),
                      ),
                  ],
                ),
              );
            }),
        ],
      ),
    );
  }
}
