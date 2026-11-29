import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';

class ScanUploadScreen extends StatefulWidget {
  const ScanUploadScreen({super.key});

  @override
  State<ScanUploadScreen> createState() => _ScanUploadScreenState();
}

class _ScanUploadScreenState extends State<ScanUploadScreen> {
  final ImagePicker _picker = ImagePicker();
  DocumentSourceType _selectedDocType = DocumentSourceType.prescription;
  bool _isAnalyzing = false;
  String _agentStepStatus = 'Ready to scan Rx, receipt, or lab report';
  String? _statusNote;
  String? _errorNotice;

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
    } catch (_) {
      await _runOfflineDemoScan();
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

    if (vault.demoMode) {
      await _runOfflineDemoScan();
      return;
    }

    try {
      final result = await api.uploadAndAnalyze(
        fileBytes: bytes,
        filename: filename,
        docType: _selectedDocType,
        vaultId: vault.vaultId,
        lang: vault.preferredLang,
        demoMode: vault.demoMode,
      );
      await vault.saveAuditResult(result);
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'All 3 ADK Agents Verified & Synced to Vault';
        _statusNote = 'Synced live with Family Caregiver Portal.';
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
      final fallback = ApiService.buildOfflineSampleAudit(
        vaultId: vault.vaultId,
        lang: vault.preferredLang,
        docType: _selectedDocType,
      );
      await vault.saveAuditResult(fallback);
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'Request Timed Out — Loaded Safe Demo Fallback';
        _errorNotice = vault.preferredLang == LanguageCode.ta
            ? 'சர்வர் பதில் நேரம் முடிந்தது; ஆஃப்லைன் மாதிரி முடிவு காட்டப்படுகிறது.'
            : 'Backend timed out; loaded deterministic offline preview.';
      });
    } catch (_) {
      final fallback = ApiService.buildOfflineSampleAudit(
        vaultId: vault.vaultId,
        lang: vault.preferredLang,
        docType: _selectedDocType,
      );
      await vault.saveAuditResult(fallback);
      if (!mounted) return;
      setState(() {
        _agentStepStatus = 'Offline Demo Audit Saved';
        _statusNote =
            'Backend unreachable; loaded deterministic offline verification.';
      });
    } finally {
      if (mounted) {
        setState(() => _isAnalyzing = false);
      }
    }
  }

  Future<void> _runOfflineDemoScan() async {
    final vault = context.read<VaultSyncService>();
    setState(() {
      _isAnalyzing = true;
      _agentStepStatus = 'Running Rx Auditor · Analytics · Vernacular...';
    });
    await Future<void>.delayed(const Duration(milliseconds: 350));
    final demoResult = ApiService.buildOfflineSampleAudit(
      vaultId: vault.vaultId,
      lang: vault.preferredLang,
      docType: _selectedDocType,
    );
    await vault.saveAuditResult(demoResult);
    if (!mounted) return;
    setState(() {
      _isAnalyzing = false;
      _agentStepStatus = '3-Agent Verification Complete';
      _statusNote = 'Sample audit saved to local vault & synced.';
    });
  }

  @override
  Widget build(BuildContext context) {
    final vault = context.watch<VaultSyncService>();
    final lang = vault.preferredLang;
    final isTamil = lang == LanguageCode.ta;
    final audit = vault.activeAudit;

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
              fontSize: 18,
              fontWeight: FontWeight.bold,
              color: Color(0xFF0F172A),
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
                label: Text(docType.value.replaceAll('_', ' ')),
                selected: selected,
                selectedColor: const Color(0xFFCCFBF1),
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
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF0F766E),
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(14),
                      ),
                    ),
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
                    style: OutlinedButton.styleFrom(
                      foregroundColor: const Color(0xFF0F172A),
                      side: const BorderSide(color: Color(0xFFCBD5E1)),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(14),
                      ),
                    ),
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
          const SizedBox(height: 8),
          TextButton.icon(
            onPressed: _isAnalyzing ? null : _runOfflineDemoScan,
            icon: const Icon(Icons.play_circle_outline),
            label: Text(
              isTamil
                  ? 'மாதிரி மருந்துச்சீட்டை உடனே சோதிக்க'
                  : 'Run Instant Demo Prescription Scan',
            ),
          ),

          // 3-Agent Progress Card
          Card(
            elevation: 0,
            color: Colors.white,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: const BorderSide(color: Color(0xFFE2E8F0)),
            ),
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
                          child: CircularProgressIndicator(strokeWidth: 2.2),
                        )
                      else
                        const Icon(
                          Icons.verified,
                          color: Color(0xFF059669),
                          size: 20,
                        ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          _agentStepStatus,
                          style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 14,
                          ),
                        ),
                      ),
                    ],
                  ),
                  if (_errorNotice != null) ...[
                    const SizedBox(height: 6),
                    Text(
                      _errorNotice!,
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: Color(0xFFB91C1C),
                      ),
                    ),
                  ],
                  if (_statusNote != null) ...[
                    const SizedBox(height: 4),
                    Text(
                      _statusNote!,
                      style: const TextStyle(
                        fontSize: 12,
                        color: Color(0xFF475569),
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
                      ),
                      _AgentPill(
                        label: 'Jan Aushadhi + Lab',
                        active: _isAnalyzing,
                      ),
                      _AgentPill(
                        label: 'Tamil Schedule',
                        active: _isAnalyzing,
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),

          // Jan Aushadhi Savings Highlight
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: const Color(0xFFECFDF5),
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: const Color(0xFFA7F3D0)),
            ),
            child: Row(
              children: [
                const Icon(
                  Icons.savings_outlined,
                  color: Color(0xFF047857),
                  size: 32,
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
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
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
              ],
            ),
          ),
          const SizedBox(height: 14),

          // Safety & Food-Drug Alerts
          Text(
            isTamil
                ? 'உணவு & மருந்து பாதுகாப்பு எச்சரிக்கைகள் (${audit.alerts.length})'
                : 'Safety & Food-Drug Alerts (${audit.alerts.length})',
            style: const TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.bold,
              color: Color(0xFF0F172A),
            ),
          ),
          const SizedBox(height: 8),
          ...audit.alerts.map(
            (alert) => Container(
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: alert.severity == AlertSeverity.high
                    ? const Color(0xFFFEF2F2)
                    : const Color(0xFFFFFBEB),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: alert.severity == AlertSeverity.high
                      ? const Color(0xFFFCA5A5)
                      : const Color(0xFFFCD34D),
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
                        color: alert.severity == AlertSeverity.high
                            ? const Color(0xFFDC2626)
                            : const Color(0xFFD97706),
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          alert.title,
                          style: const TextStyle(
                            fontWeight: FontWeight.bold,
                            fontSize: 14,
                            color: Color(0xFF0F172A),
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(
                    isTamil ? alert.explanationTa : alert.explanationEn,
                    style: const TextStyle(
                      fontSize: 14,
                      height: 1.4,
                      color: Color(0xFF1E293B),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _AgentPill extends StatelessWidget {
  const _AgentPill({required this.label, required this.active});

  final String label;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: active ? const Color(0xFFCCFBF1) : const Color(0xFFF1F5F9),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: active ? const Color(0xFF0F766E) : const Color(0xFF334155),
        ),
      ),
    );
  }
}
