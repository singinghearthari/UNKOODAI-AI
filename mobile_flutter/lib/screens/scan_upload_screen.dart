import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';
import 'package:unkooda_ai/theme/app_theme.dart';

class ScanUploadScreen extends StatefulWidget {
  const ScanUploadScreen({super.key});

  @override
  State<ScanUploadScreen> createState() => _ScanUploadScreenState();
}

class _ScanUploadScreenState extends State<ScanUploadScreen>
    with SingleTickerProviderStateMixin {
  final ImagePicker _picker = ImagePicker();
  DocumentSourceType _selectedDocType = DocumentSourceType.prescription;
  bool _isAnalyzing = false;
  String _agentStepStatus = 'Ready to scan Rx, receipt, or lab report';
  String? _statusNote;
  String? _errorNotice;

  late final AnimationController _shimmerController;

  @override
  void initState() {
    super.initState();
    _shimmerController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1200),
    );
  }

  @override
  void dispose() {
    _shimmerController.dispose();
    super.dispose();
  }

  Future<void> _pickAndAnalyze(ImageSource source) async {
    final vault = context.read<VaultSyncService>();
    final api = context.read<ApiService>();

    try {
      final XFile? file = await _picker.pickImage(
        source: source,
        imageQuality: 85,
      );
      if (file == null) return;
      final bytes = await file.readAsBytes();
      await _runUpload(bytes, file.name, api, vault);
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'Capture or Upload Failed';
        _errorNotice = vault.preferredLang == LanguageCode.ta
            ? 'படம் எடுப்பதில் அல்லது பதிவேற்றுவதில் பிழை: $err'
            : 'Failed to pick or upload file: $err';
      });
    }
  }

  Future<void> _runUpload(
    Uint8List bytes,
    String filename,
    ApiService api,
    VaultSyncService vault,
  ) async {
    setState(() {
      _isAnalyzing = true;
      _errorNotice = null;
      _agentStepStatus = 'Running 3 Parallel ADK Agents...';
      _statusNote = null;
    });
    _shimmerController.repeat();

    try {
      final result = await api.uploadAndAnalyze(
        fileBytes: bytes,
        filename: filename,
        docType: _selectedDocType,
        vaultId: vault.vaultId,
        lang: vault.preferredLang,
        demoMode: false,
      );
      await vault.saveAuditResult(result);
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'All 3 ADK Agents Verified & Synced to Vault';
        _statusNote = result.durationMs > 0
            ? 'Completed concurrently in ${result.durationMs} ms via ${api.baseUrl}.'
            : 'Synced live via ${api.baseUrl}.';
      });
    } on FormatException catch (err) {
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'File validation error';
        _errorNotice = vault.preferredLang == LanguageCode.ta
            ? '10 MB-க்குள் உள்ள JPEG, PNG அல்லது PDF கோப்பை மட்டும் தேர்ந்தெடுக்கவும். (${err.message})'
            : err.message;
      });
    } on TimeoutException {
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'Gemini Request Timed Out';
        _errorNotice = vault.preferredLang == LanguageCode.ta
            ? 'சர்வர் பதில் நேரம் முடிந்தது. இணையம் அல்லது FastAPI சர்வரைச் சரிபார்க்கவும்.'
            : 'Live Gemini analysis timed out while contacting ${api.baseUrl}.';
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'Live Gemini Analysis Failed';
        _errorNotice = vault.preferredLang == LanguageCode.ta
            ? 'பகுப்பாய்வு தோல்வியடைந்தது: $err'
            : 'Live analysis failed: $err';
      });
    } finally {
      _shimmerController.stop();
      if (mounted) {
        setState(() => _isAnalyzing = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final vault = context.watch<VaultSyncService>();
    final lang = vault.preferredLang;
    final isTamil = lang == LanguageCode.ta;
    final audit = vault.activeAudit;
    final timings = audit?.agentTimings ?? const <String, int>{};

    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ClinicalDisclaimerBanner(language: lang),
          const SizedBox(height: 14),
          Text(
            isTamil
                ? 'மருந்துச்சீட்டு / ரசீது / ரத்தப் பரிசோதனை பதிவேற்றம்'
                : 'Scan Prescription, Bill or Lab Report',
            style: const TextStyle(
              fontSize: 19,
              fontWeight: FontWeight.w800,
              color: UnkoodaColors.deepSlate,
            ),
          ),
          const SizedBox(height: 10),

          // Document type selector
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: DocumentSourceType.values.map((docType) {
              final selected = docType == _selectedDocType;
              return ChoiceChip(
                label: Text(
                  docType.value.replaceAll('_', ' '),
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 12,
                    color: selected
                        ? UnkoodaColors.deepTeal
                        : UnkoodaColors.slate700,
                  ),
                ),
                selected: selected,
                selectedColor: const Color(0xFFCCFBF1),
                side: BorderSide(
                  color: selected
                      ? UnkoodaColors.medicalTeal
                      : UnkoodaColors.slate200,
                ),
                onSelected: (_) => setState(() => _selectedDocType = docType),
              );
            }).toList(),
          ),
          const SizedBox(height: 14),

          // Capture buttons
          Row(
            children: [
              Expanded(
                child: SizedBox(
                  height: 54,
                  child: ElevatedButton.icon(
                    onPressed: _isAnalyzing
                        ? null
                        : () => _pickAndAnalyze(ImageSource.camera),
                    icon: const Icon(Icons.camera_alt),
                    label: Text(
                      isTamil ? 'படம் எடுக்க' : 'Camera',
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: SizedBox(
                  height: 54,
                  child: OutlinedButton.icon(
                    onPressed: _isAnalyzing
                        ? null
                        : () => _pickAndAnalyze(ImageSource.gallery),
                    icon: const Icon(Icons.photo_library_outlined),
                    label: Text(
                      isTamil ? 'கேலரி' : 'Gallery',
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),

          // 3-Agent Telemetry Card
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      if (_isAnalyzing)
                        const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.3,
                            color: UnkoodaColors.medicalTeal,
                          ),
                        )
                      else
                        Icon(
                          _errorNotice != null
                              ? Icons.error_outline
                              : Icons.verified,
                          color: _errorNotice != null
                              ? UnkoodaColors.coralAlert
                              : UnkoodaColors.emeraldSuccess,
                          size: 20,
                        ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          _agentStepStatus,
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            fontSize: 14,
                            color: UnkoodaColors.deepSlate,
                          ),
                        ),
                      ),
                    ],
                  ),
                  if (_errorNotice != null) ...[
                    const SizedBox(height: 8),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: UnkoodaColors.coralSoft,
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: UnkoodaColors.coralBorder),
                      ),
                      child: Text(
                        _errorNotice!,
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: UnkoodaColors.coralAlert,
                        ),
                      ),
                    ),
                  ],
                  if (_statusNote != null) ...[
                    const SizedBox(height: 6),
                    Text(
                      _statusNote!,
                      style: const TextStyle(
                        fontSize: 12,
                        color: UnkoodaColors.slate500,
                      ),
                    ),
                  ],
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: [
                      _AgentPill(
                        label: 'Rx Auditor',
                        active: _isAnalyzing,
                        durationMs: timings['rx_auditor'],
                      ),
                      _AgentPill(
                        label: 'Jan Aushadhi + Lab',
                        active: _isAnalyzing,
                        durationMs: timings['analytics_agent'],
                      ),
                      _AgentPill(
                        label: 'Tamil Schedule',
                        active: _isAnalyzing,
                        durationMs: timings['vernacular_agent'],
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          if (_isAnalyzing)
            _ShimmerAuditSkeleton(controller: _shimmerController)
          else if (audit == null)
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: UnkoodaColors.slate200),
              ),
              child: Text(
                isTamil
                    ? 'இன்னும் நேரடி மருந்துச்சீட்டு ஸ்கேன் எதுவும் இல்லை. மேலே கேமரா அல்லது கேலரி மூலம் பதிவேற்றவும்.'
                    : 'No live prescription or lab scan in this vault yet. Capture or upload an image above to analyze via Gemini ADK.',
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 13,
                  color: UnkoodaColors.slate500,
                ),
              ),
            )
          else ...[
            // Interactive Jan Aushadhi Monthly + Yearly Savings Card
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [Color(0xFFECFDF5), Color(0xFFF0FDFA)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: const Color(0xFFA7F3D0)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: const Color(0xFFA7F3D0)),
                        ),
                        child: const Icon(
                          Icons.savings_outlined,
                          color: UnkoodaColors.emeraldSuccess,
                          size: 28,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              isTamil
                                  ? 'Jan Aushadhi மாதாந்திர சேமிப்பு'
                                  : 'Jan Aushadhi Monthly Savings',
                              style: const TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w700,
                                color: Color(0xFF065F46),
                              ),
                            ),
                            Text(
                              '₹${audit.totalMonthlySavingsInr.toStringAsFixed(0)} / month',
                              style: const TextStyle(
                                fontSize: 22,
                                fontWeight: FontWeight.w900,
                                color: Color(0xFF064E3B),
                              ),
                            ),
                          ],
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 6,
                        ),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: UnkoodaColors.mintBorder),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            const Text(
                              'YEARLY',
                              style: TextStyle(
                                fontSize: 9.5,
                                fontWeight: FontWeight.w800,
                                color: UnkoodaColors.deepTeal,
                              ),
                            ),
                            Text(
                              '₹${(audit.totalMonthlySavingsInr * 12).toStringAsFixed(0)}',
                              style: const TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.w900,
                                color: UnkoodaColors.deepSlate,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  if (audit.genericSavings.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    ExpansionTile(
                      tilePadding: EdgeInsets.zero,
                      childrenPadding: const EdgeInsets.only(top: 6),
                      title: Text(
                        isTamil
                            ? '${audit.genericSavings.length} மருந்து விலை ஒப்பீடு காண்க'
                            : 'Compare ${audit.genericSavings.length} Branded vs. Jan Aushadhi Items',
                        style: const TextStyle(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w700,
                          color: UnkoodaColors.deepTeal,
                        ),
                      ),
                      children: audit.genericSavings.map((item) {
                        return Container(
                          margin: const EdgeInsets.only(bottom: 6),
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: UnkoodaColors.slate200),
                          ),
                          child: Row(
                            children: [
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      item.brandName,
                                      style: const TextStyle(
                                        fontWeight: FontWeight.w800,
                                        fontSize: 13,
                                        color: UnkoodaColors.deepSlate,
                                      ),
                                    ),
                                    Text(
                                      item.genericName,
                                      style: const TextStyle(
                                        fontSize: 11.5,
                                        color: UnkoodaColors.slate500,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              Column(
                                crossAxisAlignment: CrossAxisAlignment.end,
                                children: [
                                  Text(
                                    '₹${item.brandedMonthlyInr.toStringAsFixed(0)} → ₹${item.janAushadhiMonthlyInr.toStringAsFixed(0)}',
                                    style: const TextStyle(
                                      fontSize: 12,
                                      fontWeight: FontWeight.w700,
                                      color: UnkoodaColors.deepTeal,
                                    ),
                                  ),
                                  Text(
                                    'Save ${item.savingsPercent.toStringAsFixed(0)}%',
                                    style: const TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w800,
                                      color: UnkoodaColors.emeraldSuccess,
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        );
                      }).toList(),
                    ),
                  ],
                ],
              ),
            ),
            const SizedBox(height: 14),

            // Safety & Food-Drug Alerts with Visual Severity Badges
            Text(
              isTamil
                  ? 'உணவு & மருந்து பாதுகாப்பு எச்சரிக்கைகள் (${audit.alerts.length})'
                  : 'Safety & Food-Drug Alerts (${audit.alerts.length})',
              style: const TextStyle(
                fontSize: 15,
                fontWeight: FontWeight.w800,
                color: UnkoodaColors.deepSlate,
              ),
            ),
            const SizedBox(height: 8),
            ...audit.alerts.map((alert) {
              final isHigh = alert.severity == AlertSeverity.high;
              final isMod = alert.severity == AlertSeverity.moderate;
              final badgeColor = isHigh
                  ? UnkoodaColors.coralAlert
                  : isMod
                      ? UnkoodaColors.amberWarning
                      : UnkoodaColors.medicalTeal;
              final badgeLabel = isHigh
                  ? 'HIGH RISK'
                  : isMod
                      ? 'TIMING / DIET'
                      : 'INFO';

              return Container(
                margin: const EdgeInsets.only(bottom: 10),
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: isHigh
                      ? UnkoodaColors.coralSoft
                      : isMod
                          ? UnkoodaColors.amberSoft
                          : UnkoodaColors.softMint,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    color: isHigh
                        ? UnkoodaColors.coralBorder
                        : isMod
                            ? const Color(0xFFFCD34D)
                            : UnkoodaColors.mintBorder,
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Icon(
                          Icons.warning_amber_rounded,
                          size: 20,
                          color: badgeColor,
                        ),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            alert.title,
                            style: const TextStyle(
                              fontWeight: FontWeight.w800,
                              fontSize: 13.5,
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
                            color: badgeColor,
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Text(
                            badgeLabel,
                            style: const TextStyle(
                              fontSize: 9.5,
                              fontWeight: FontWeight.w900,
                              color: Colors.white,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      isTamil ? alert.explanationTa : alert.explanationEn,
                      style: const TextStyle(
                        fontSize: 13.5,
                        height: 1.4,
                        color: UnkoodaColors.slate700,
                      ),
                    ),
                  ],
                ),
              );
            }),
          ],
        ],
      ),
    );
  }
}

class _ShimmerAuditSkeleton extends StatelessWidget {
  const _ShimmerAuditSkeleton({required this.controller});

  final AnimationController controller;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: controller,
      builder: (context, _) {
        final stop = controller.value;
        final gradient = LinearGradient(
          colors: const [
            Color(0xFFE2E8F0),
            Color(0xFFF8FAFC),
            Color(0xFFE2E8F0),
          ],
          stops: [
            (stop - 0.3).clamp(0.0, 1.0),
            stop.clamp(0.0, 1.0),
            (stop + 0.3).clamp(0.0, 1.0),
          ],
        );
        return Column(
          children: List.generate(3, (idx) {
            return Container(
              height: idx == 0 ? 84 : 68,
              margin: const EdgeInsets.only(bottom: 10),
              decoration: BoxDecoration(
                gradient: gradient,
                borderRadius: BorderRadius.circular(16),
              ),
            );
          }),
        );
      },
    );
  }
}

class _AgentPill extends StatelessWidget {
  const _AgentPill({
    required this.label,
    required this.active,
    this.durationMs,
  });

  final String label;
  final bool active;
  final int? durationMs;

  @override
  Widget build(BuildContext context) {
    final text = durationMs != null && durationMs! > 0
        ? '$label · ${durationMs}ms'
        : label;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: active ? const Color(0xFFCCFBF1) : const Color(0xFFF1F5F9),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: active ? UnkoodaColors.mintBorder : UnkoodaColors.slate200,
        ),
      ),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 11.5,
          fontWeight: FontWeight.w700,
          color: active ? UnkoodaColors.deepTeal : UnkoodaColors.slate700,
        ),
      ),
    );
  }
}
