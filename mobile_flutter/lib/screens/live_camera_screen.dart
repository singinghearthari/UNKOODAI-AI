import 'dart:async';
import 'dart:math' as math;

import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';
import 'package:record/record.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/audio_reminder_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';
import 'package:unkooda_ai/theme/app_theme.dart';

class LiveCameraScreen extends StatefulWidget {
  const LiveCameraScreen({
    super.key,
    this.autoInitCamera = true,
  });

  final bool autoInitCamera;

  @override
  State<LiveCameraScreen> createState() => _LiveCameraScreenState();
}

class _LiveCameraScreenState extends State<LiveCameraScreen>
    with SingleTickerProviderStateMixin {
  CameraController? _cameraController;
  bool _cameraReady = false;
  String? _cameraNotice;

  final AudioRecorder _recorder = AudioRecorder();
  StreamSubscription<List<int>>? _audioSub;
  bool _isListening = false;
  bool _httpInspecting = false;

  LiveTriageSessionHandle? _liveSession;
  StreamSubscription<LiveTriageMessage>? _liveSub;
  StreamSubscription<LiveConnectionStatus>? _statusSub;
  LiveConnectionStatus _connStatus = LiveConnectionStatus.disconnected;
  String? _wsNotice;

  final TextEditingController _queryController = TextEditingController();
  final List<LiveTriageMessage> _messages = [];
  String? _detectedMedicine;
  String? _detectedExpiry;
  String? _detectedBatch;
  Uint8List? _lastCapturedJpeg;
  Timer? _frameTimer;

  late final AnimationController _hudAnimController;

  @override
  void initState() {
    super.initState();
    _hudAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1800),
    );
    if (widget.autoInitCamera) {
      _hudAnimController.repeat(reverse: true);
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
    final audio = context.read<AudioReminderService>();
    final vault = context.read<VaultSyncService>();
    final api = context.read<ApiService>();

    try {
      final session = api.connectLiveTriage(
        vaultId: vault.vaultId,
        lang: vault.preferredLang,
      );
      _liveSession = session;
      setState(() {
        _connStatus = session.currentStatus;
        _wsNotice = null;
      });

      _statusSub?.cancel();
      _statusSub = session.statusStream.listen((status) {
        if (!mounted) return;
        setState(() {
          _connStatus = status;
        });
      });

      _liveSub?.cancel();
      _liveSub = session.messages.listen(
        (msg) {
          if (!mounted) return;
          setState(() {
            _messages.insert(0, msg);
            if (msg.messageType == LiveTriageMessageType.error) {
              _wsNotice = msg.text ?? 'Gemini Live stream error.';
            }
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
              msg.messageType != LiveTriageMessageType.sessionStatus &&
              msg.messageType != LiveTriageMessageType.error) {
            audio.speakGuidance(text: msg.text!, language: msg.language);
          }
        },
        onError: (err) {
          if (mounted) {
            setState(() {
              _connStatus = LiveConnectionStatus.reconnecting;
              _wsNotice = vault.preferredLang == LanguageCode.ta
                  ? 'நேரடி இணைப்பு மீண்டும் முயற்சிக்கிறது: $err'
                  : 'Reconnecting Live AI socket ($err)...';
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
          _lastCapturedJpeg = bytes;
          if (_connStatus == LiveConnectionStatus.connected ||
              _connStatus == LiveConnectionStatus.fallbackMultimodal) {
            _liveSession?.sendVideoFrame(bytes);
          }
        } catch (_) {}
      });
    } catch (err) {
      setState(() {
        _connStatus = LiveConnectionStatus.disconnected;
        _wsNotice = 'Failed to open WebSocket to ${api.wsBaseUrl}: $err';
      });
    }
  }

  Future<void> _captureSingleHttpFrame({String? query}) async {
    final vault = context.read<VaultSyncService>();
    final api = context.read<ApiService>();
    final audio = context.read<AudioReminderService>();

    setState(() {
      _httpInspecting = true;
      _wsNotice = null;
    });

    try {
      Uint8List? bytes = _lastCapturedJpeg;
      if (_cameraReady && _cameraController != null) {
        final xfile = await _cameraController!.takePicture();
        bytes = await xfile.readAsBytes();
        _lastCapturedJpeg = bytes;
      }

      final msg = await api.analyzeLiveFrameHttp(
        vaultId: vault.vaultId,
        lang: vault.preferredLang,
        jpegBytes: bytes,
        text: query,
      );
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
      if (msg.text != null) {
        await audio.speakGuidance(text: msg.text!, language: msg.language);
      }
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _wsNotice = err.toString();
      });
    } finally {
      if (mounted) {
        setState(() => _httpInspecting = false);
      }
    }
  }

  Future<void> _togglePushToTalk() async {
    HapticFeedback.selectionClick();
    final vault = context.read<VaultSyncService>();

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
          setState(() {
            _wsNotice = vault.preferredLang == LanguageCode.ta
                ? 'மைக்ரோஃபோன் அனுமதி மறுக்கப்பட்டது.'
                : 'Microphone permission denied. Grant mic permission to stream live voice.';
          });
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
    } catch (err) {
      if (mounted) {
        setState(() {
          _isListening = false;
          _wsNotice = vault.preferredLang == LanguageCode.ta
              ? 'ஒலிப் பதிவு பிழை: $err'
              : 'Live microphone capture failed: $err';
        });
      }
    }
  }

  Future<void> _sendTextQuestion(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;

    final vault = context.read<VaultSyncService>();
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
    _queryController.clear();

    if (_liveSession != null &&
        (_connStatus == LiveConnectionStatus.connected ||
            _connStatus == LiveConnectionStatus.fallbackMultimodal)) {
      _liveSession!.language = vault.preferredLang;
      _liveSession!.sendTextQuery(trimmed);
    } else {
      await _captureSingleHttpFrame(query: trimmed);
    }
  }

  @override
  void dispose() {
    _hudAnimController.dispose();
    _frameTimer?.cancel();
    _audioSub?.cancel();
    _statusSub?.cancel();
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

    late final Color statusColor;
    late final String statusLabel;
    switch (_connStatus) {
      case LiveConnectionStatus.connected:
        statusColor = UnkoodaColors.emeraldSuccess;
        statusLabel = 'Live AI Connected';
      case LiveConnectionStatus.fallbackMultimodal:
        statusColor = UnkoodaColors.medicalTeal;
        statusLabel = 'Flash Multimodal';
      case LiveConnectionStatus.connecting:
      case LiveConnectionStatus.reconnecting:
        statusColor = UnkoodaColors.warmAmber;
        statusLabel = 'Reconnecting...';
      case LiveConnectionStatus.disconnected:
        statusColor = UnkoodaColors.slate500;
        statusLabel = 'Live Standby';
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ClinicalDisclaimerBanner(language: lang),
          const SizedBox(height: 12),

          // Full-bleed HUD Camera Viewfinder
          ClipRRect(
            borderRadius: BorderRadius.circular(22),
            child: Container(
              height: 310,
              decoration: const BoxDecoration(
                gradient: LinearGradient(
                  colors: [Color(0xFF0F172A), Color(0xFF132A3A)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
              ),
              child: Stack(
                fit: StackFit.expand,
                children: [
                  if (_cameraReady && _cameraController != null)
                    CameraPreview(_cameraController!)
                  else
                    Center(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 24),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Container(
                              padding: const EdgeInsets.all(14),
                              decoration: BoxDecoration(
                                color: Colors.white.withValues(alpha: 0.08),
                                shape: BoxShape.circle,
                                border: Border.all(
                                  color: const Color(0xFF2DD4BF)
                                      .withValues(alpha: 0.4),
                                ),
                              ),
                              child: const Icon(
                                Icons.medication_outlined,
                                size: 38,
                                color: Color(0xFF5EEAD4),
                              ),
                            ),
                            const SizedBox(height: 10),
                            Text(
                              _cameraNotice ??
                                  (isTamil
                                      ? 'மாத்திரை அட்டை அல்லது மருந்துச்சீட்டை கேமரா முன் காட்டவும்'
                                      : 'Point rear camera at blister strip or Rx sheet'),
                              textAlign: TextAlign.center,
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 13.5,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),

                  // Animated Corner Scan Brackets Overlay
                  IgnorePointer(
                    child: AnimatedBuilder(
                      animation: _hudAnimController,
                      builder: (context, _) {
                        return CustomPaint(
                          painter: _HudScanBracketsPainter(
                            pulse: _hudAnimController.value,
                            active: _connStatus == LiveConnectionStatus.connected,
                          ),
                        );
                      },
                    ),
                  ),

                  // Top HUD Bar: Pulsing Connection Badge & Voice-Wave Orb
                  Positioned(
                    top: 12,
                    left: 12,
                    right: 12,
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        AnimatedBuilder(
                          animation: _hudAnimController,
                          builder: (context, _) {
                            final pulseScale =
                                0.85 + (_hudAnimController.value * 0.35);
                            return Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 12,
                                vertical: 6,
                              ),
                              decoration: BoxDecoration(
                                color: Colors.black.withValues(alpha: 0.72),
                                borderRadius: BorderRadius.circular(24),
                                border: Border.all(
                                  color: statusColor.withValues(alpha: 0.65),
                                ),
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Transform.scale(
                                    scale: _connStatus ==
                                            LiveConnectionStatus.connected
                                        ? pulseScale
                                        : 1.0,
                                    child: Container(
                                      width: 8,
                                      height: 8,
                                      decoration: BoxDecoration(
                                        color: statusColor,
                                        shape: BoxShape.circle,
                                      ),
                                    ),
                                  ),
                                  const SizedBox(width: 7),
                                  Text(
                                    statusLabel,
                                    style: const TextStyle(
                                      color: Colors.white,
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ],
                              ),
                            );
                          },
                        ),
                        Row(
                          children: [
                            if (_isListening)
                              AnimatedBuilder(
                                animation: _hudAnimController,
                                builder: (context, _) {
                                  return _VoiceWaveOrb(
                                    phase: _hudAnimController.value,
                                  );
                                },
                              ),
                            const SizedBox(width: 6),
                            Material(
                              color: Colors.black.withValues(alpha: 0.68),
                              borderRadius: BorderRadius.circular(20),
                              child: InkWell(
                                borderRadius: BorderRadius.circular(20),
                                onTap: _httpInspecting
                                    ? null
                                    : () => _captureSingleHttpFrame(),
                                child: Padding(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 10,
                                    vertical: 6,
                                  ),
                                  child: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      if (_httpInspecting)
                                        const SizedBox(
                                          width: 12,
                                          height: 12,
                                          child: CircularProgressIndicator(
                                            strokeWidth: 2,
                                            color: Colors.white,
                                          ),
                                        )
                                      else
                                        const Icon(
                                          Icons.camera_enhance_outlined,
                                          size: 14,
                                          color: Color(0xFF5EEAD4),
                                        ),
                                      const SizedBox(width: 5),
                                      Text(
                                        isTamil ? 'ஸ்னாப்' : 'Snap',
                                        style: const TextStyle(
                                          color: Colors.white,
                                          fontSize: 11,
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),

                  // Floating Bottom Medicine / Expiry Detection Card
                  Positioned(
                    left: 12,
                    right: 12,
                    bottom: 12,
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 10,
                      ),
                      decoration: BoxDecoration(
                        color: UnkoodaColors.deepSlate.withValues(alpha: 0.88),
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(
                          color: Colors.white.withValues(alpha: 0.16),
                        ),
                      ),
                      child: (_detectedMedicine != null ||
                              _detectedExpiry != null ||
                              _detectedBatch != null)
                          ? Wrap(
                              spacing: 8,
                              runSpacing: 6,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              children: [
                                const Icon(
                                  Icons.verified_outlined,
                                  size: 16,
                                  color: Color(0xFF5EEAD4),
                                ),
                                if (_detectedMedicine != null)
                                  Text(
                                    _detectedMedicine!,
                                    style: const TextStyle(
                                      color: Colors.white,
                                      fontSize: 12.5,
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                if (_detectedExpiry != null)
                                  Container(
                                    padding: const EdgeInsets.symmetric(
                                      horizontal: 7,
                                      vertical: 2,
                                    ),
                                    decoration: BoxDecoration(
                                      color: const Color(0xFFFEF3C7),
                                      borderRadius: BorderRadius.circular(6),
                                    ),
                                    child: Text(
                                      'EXP $_detectedExpiry',
                                      style: const TextStyle(
                                        fontSize: 10.5,
                                        fontWeight: FontWeight.w800,
                                        color: Color(0xFF92400E),
                                      ),
                                    ),
                                  ),
                                if (_detectedBatch != null)
                                  Container(
                                    padding: const EdgeInsets.symmetric(
                                      horizontal: 7,
                                      vertical: 2,
                                    ),
                                    decoration: BoxDecoration(
                                      color: Colors.white.withValues(alpha: 0.14),
                                      borderRadius: BorderRadius.circular(6),
                                    ),
                                    child: Text(
                                      'Batch $_detectedBatch',
                                      style: const TextStyle(
                                        fontSize: 10.5,
                                        fontWeight: FontWeight.w700,
                                        color: Colors.white,
                                      ),
                                    ),
                                  ),
                              ],
                            )
                          : Row(
                              children: [
                                const Icon(
                                  Icons.center_focus_weak,
                                  size: 16,
                                  color: Color(0xFF5EEAD4),
                                ),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: Text(
                                    isTamil
                                        ? 'மாத்திரை பெயர், காலாவதி தேதி மற்றும் பேட்ச் எண் இங்கே தோன்றும்'
                                        : 'Detected brand, expiry (EXP), and batch tags appear here live',
                                    style: const TextStyle(
                                      color: Color(0xFFCBD5E1),
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w500,
                                    ),
                                  ),
                                ),
                              ],
                            ),
                    ),
                  ),
                ],
              ),
            ),
          ),

          const SizedBox(height: 12),

          if (_wsNotice != null)
            Container(
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(11),
              decoration: BoxDecoration(
                color: UnkoodaColors.amberSoft,
                borderRadius: BorderRadius.circular(12),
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

          // Push-to-talk Tamil / English voice button with Voice-Wave Indicator
          SizedBox(
            height: 56,
            child: ElevatedButton.icon(
              onPressed: _togglePushToTalk,
              style: ElevatedButton.styleFrom(
                backgroundColor: _isListening
                    ? UnkoodaColors.coralAlert
                    : UnkoodaColors.medicalTeal,
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(16),
                ),
              ),
              icon: Icon(_isListening ? Icons.stop_circle : Icons.mic, size: 24),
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

          // Quick ask text row (uses WS if connected, else HTTP frame fallback)
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _queryController,
                  decoration: InputDecoration(
                    hintText: isTamil
                        ? 'எ.கா: அம்மாவுக்கு BP இருக்கு, இந்த மாத்திரை சாப்பிடலாமா?'
                        : 'Ask about expiry, BP safety, or coffee timing...',
                    filled: true,
                    fillColor: Colors.white,
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(14),
                      borderSide: const BorderSide(color: UnkoodaColors.slate200),
                    ),
                    enabledBorder: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(14),
                      borderSide: const BorderSide(color: UnkoodaColors.slate200),
                    ),
                    contentPadding: const EdgeInsets.symmetric(
                      horizontal: 14,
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
                  backgroundColor: UnkoodaColors.deepSlate,
                  padding: const EdgeInsets.all(14),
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
                backgroundColor: UnkoodaColors.softMint,
                side: const BorderSide(color: UnkoodaColors.mintBorder),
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
                backgroundColor: UnkoodaColors.softMint,
                side: const BorderSide(color: UnkoodaColors.mintBorder),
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
              fontWeight: FontWeight.w800,
              color: UnkoodaColors.deepSlate,
            ),
          ),
          const SizedBox(height: 8),
          if (_messages.isEmpty)
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: UnkoodaColors.slate200),
              ),
              child: Text(
                isTamil
                    ? 'கேள்வி கேட்க அல்லது மாத்திரை அட்டையை ஸ்கேன் செய்ய மேலே உள்ள பொத்தானை அழுத்தவும்.'
                    : 'Tap the voice button, Snap camera frame, or ask a question above to connect.',
                style: const TextStyle(
                  fontSize: 13,
                  color: UnkoodaColors.slate500,
                ),
              ),
            )
          else
            ..._messages.map((msg) {
              final isClient = msg.direction == MessageDirection.clientToServer;
              final isAlert =
                  msg.messageType == LiveTriageMessageType.safetyAlert ||
                      msg.messageType == LiveTriageMessageType.error;
              return Container(
                margin: const EdgeInsets.only(bottom: 8),
                padding: const EdgeInsets.all(13),
                decoration: BoxDecoration(
                  color: isClient
                      ? UnkoodaColors.softMint
                      : isAlert
                          ? UnkoodaColors.coralSoft
                          : Colors.white,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    color: isAlert
                        ? UnkoodaColors.coralBorder
                        : UnkoodaColors.slate200,
                  ),
                ),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            msg.messageType.value.replaceAll('_', ' '),
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.w800,
                              color: isAlert
                                  ? UnkoodaColors.coralAlert
                                  : UnkoodaColors.deepTeal,
                            ),
                          ),
                          const SizedBox(height: 3),
                          Text(
                            msg.text ?? msg.messageType.value,
                            style: const TextStyle(
                              fontSize: 13.5,
                              height: 1.35,
                              color: UnkoodaColors.deepSlate,
                            ),
                          ),
                        ],
                      ),
                    ),
                    if (!isClient && msg.text != null)
                      IconButton(
                        icon: const Icon(
                          Icons.volume_up,
                          color: UnkoodaColors.deepTeal,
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

class _HudScanBracketsPainter extends CustomPainter {
  _HudScanBracketsPainter({required this.pulse, required this.active});

  final double pulse;
  final bool active;

  @override
  void paint(Canvas canvas, Size size) {
    final insetX = size.width * 0.14;
    final insetY = size.height * 0.22;
    final rect = Rect.fromLTRB(
      insetX,
      insetY,
      size.width - insetX,
      size.height - insetY,
    );
    const cornerLen = 22.0;

    final color = (active
            ? const Color(0xFF34D399)
            : const Color(0xFF2DD4BF))
        .withValues(alpha: 0.65 + (pulse * 0.35));

    final paint = Paint()
      ..color = color
      ..strokeWidth = 3.2
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;

    // Top-left
    canvas.drawPath(
      Path()
        ..moveTo(rect.left, rect.top + cornerLen)
        ..lineTo(rect.left, rect.top)
        ..lineTo(rect.left + cornerLen, rect.top),
      paint,
    );
    // Top-right
    canvas.drawPath(
      Path()
        ..moveTo(rect.right - cornerLen, rect.top)
        ..lineTo(rect.right, rect.top)
        ..lineTo(rect.right, rect.top + cornerLen),
      paint,
    );
    // Bottom-left
    canvas.drawPath(
      Path()
        ..moveTo(rect.left, rect.bottom - cornerLen)
        ..lineTo(rect.left, rect.bottom)
        ..lineTo(rect.left + cornerLen, rect.bottom),
      paint,
    );
    // Bottom-right
    canvas.drawPath(
      Path()
        ..moveTo(rect.right - cornerLen, rect.bottom)
        ..lineTo(rect.right, rect.bottom)
        ..lineTo(rect.right, rect.bottom - cornerLen),
      paint,
    );
  }

  @override
  bool shouldRepaint(covariant _HudScanBracketsPainter oldDelegate) =>
      oldDelegate.pulse != pulse || oldDelegate.active != active;
}

class _VoiceWaveOrb extends StatelessWidget {
  const _VoiceWaveOrb({required this.phase});

  final double phase;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
      decoration: BoxDecoration(
        color: UnkoodaColors.coralAlert.withValues(alpha: 0.9),
        borderRadius: BorderRadius.circular(18),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: List.generate(4, (idx) {
          final h = 6.0 + (math.sin((phase * math.pi * 2) + idx) + 1) * 5.0;
          return Container(
            margin: const EdgeInsets.symmetric(horizontal: 1.5),
            width: 3,
            height: h,
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(2),
            ),
          );
        }),
      ),
    );
  }
}
