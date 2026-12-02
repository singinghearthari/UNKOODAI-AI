import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/emergency_qr_screen.dart';
import 'package:unkooda_ai/screens/live_camera_screen.dart';
import 'package:unkooda_ai/screens/scan_upload_screen.dart';
import 'package:unkooda_ai/screens/schedule_screen.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/audio_reminder_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';
import 'package:unkooda_ai/theme/app_theme.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final vaultSync = VaultSyncService();
  final apiService = ApiService();

  vaultSync.initialize().then((_) async {
    await apiService.discoverBackend();
    await vaultSync.syncFromBackend(apiService);
  });

  runApp(
    UnkoodaApp(
      vaultSyncService: vaultSync,
      apiService: apiService,
      audioReminderService: AudioReminderService(),
    ),
  );
}

class UnkoodaApp extends StatelessWidget {
  const UnkoodaApp({
    super.key,
    required this.vaultSyncService,
    required this.apiService,
    required this.audioReminderService,
    this.autoInitCamera = true,
  });

  final VaultSyncService vaultSyncService;
  final ApiService apiService;
  final AudioReminderService audioReminderService;
  final bool autoInitCamera;

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider<VaultSyncService>.value(value: vaultSyncService),
        Provider<ApiService>.value(value: apiService),
        Provider<AudioReminderService>.value(value: audioReminderService),
      ],
      child: MaterialApp(
        title: 'UNKOODA AI — "With You" in Every Dose',
        debugShowCheckedModeBanner: false,
        theme: UnkoodaTheme.lightTheme,
        home: UnkoodaHomeShell(autoInitCamera: autoInitCamera),
      ),
    );
  }
}

class UnkoodaHomeShell extends StatefulWidget {
  const UnkoodaHomeShell({
    super.key,
    this.autoInitCamera = true,
    this.initialIndex = 0,
  });

  final bool autoInitCamera;
  final int initialIndex;

  @override
  State<UnkoodaHomeShell> createState() => _UnkoodaHomeShellState();
}

class _UnkoodaHomeShellState extends State<UnkoodaHomeShell> {
  late int _currentIndex;

  @override
  void initState() {
    super.initState();
    _currentIndex = widget.initialIndex;
  }

  @override
  Widget build(BuildContext context) {
    final vault = context.watch<VaultSyncService>();
    final isTamil = vault.preferredLang == LanguageCode.ta;

    final screens = [
      LiveCameraScreen(autoInitCamera: widget.autoInitCamera),
      const ScanUploadScreen(),
      const ScheduleScreen(),
      const EmergencyQrScreen(),
    ];

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const UnkoodaLogo(size: 36),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'UNKOODA AI',
                    style: TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w900,
                      letterSpacing: -0.2,
                      color: UnkoodaColors.deepSlate,
                    ),
                  ),
                  Text(
                    isTamil
                        ? 'உன்கூட · ஒவ்வொரு வேளையும்'
                        : '"With You" in Every Dose',
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                      color: UnkoodaColors.deepTeal,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 6),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              decoration: BoxDecoration(
                color: UnkoodaColors.emeraldSoft,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: const Color(0xFFA7F3D0)),
              ),
              child: const Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  CircleAvatar(
                    radius: 3.5,
                    backgroundColor: UnkoodaColors.emeraldSuccess,
                  ),
                  SizedBox(width: 5),
                  Text(
                    'Live AI',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF065F46),
                    ),
                  ),
                ],
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: ActionChip(
              avatar: const Icon(
                Icons.translate,
                size: 16,
                color: UnkoodaColors.deepTeal,
              ),
              label: Text(
                isTamil ? 'தமிழ்' : 'EN',
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  color: UnkoodaColors.deepSlate,
                ),
              ),
              backgroundColor: UnkoodaColors.softMint,
              side: const BorderSide(color: UnkoodaColors.mintBorder),
              onPressed: vault.toggleLanguage,
            ),
          ),
        ],
      ),
      body: IndexedStack(
        index: _currentIndex,
        children: screens,
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _currentIndex,
        onDestinationSelected: (idx) => setState(() => _currentIndex = idx),
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.videocam_outlined),
            selectedIcon:
                const Icon(Icons.videocam, color: UnkoodaColors.deepTeal),
            label: isTamil ? 'நேரடி' : 'Live Triage',
          ),
          NavigationDestination(
            icon: const Icon(Icons.document_scanner_outlined),
            selectedIcon: const Icon(
              Icons.document_scanner,
              color: UnkoodaColors.deepTeal,
            ),
            label: isTamil ? 'ஸ்கேன்' : 'Scan Rx',
          ),
          NavigationDestination(
            icon: const Icon(Icons.medication_outlined),
            selectedIcon:
                const Icon(Icons.medication, color: UnkoodaColors.deepTeal),
            label: isTamil ? 'அட்டவணை' : 'Schedule',
          ),
          NavigationDestination(
            icon: const Icon(Icons.qr_code_2_outlined),
            selectedIcon:
                const Icon(Icons.qr_code_2, color: UnkoodaColors.coralAlert),
            label: isTamil ? 'அவசர QR' : 'Emergency',
          ),
        ],
      ),
    );
  }
}
