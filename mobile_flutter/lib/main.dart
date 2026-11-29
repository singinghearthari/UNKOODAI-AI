import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/screens/clinical_widgets.dart';
import 'package:unkooda_ai/screens/emergency_qr_screen.dart';
import 'package:unkooda_ai/screens/live_camera_screen.dart';
import 'package:unkooda_ai/screens/scan_upload_screen.dart';
import 'package:unkooda_ai/screens/schedule_screen.dart';
import 'package:unkooda_ai/services/api_service.dart';
import 'package:unkooda_ai/services/audio_reminder_service.dart';
import 'package:unkooda_ai/services/vault_sync_service.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final vaultSync = VaultSyncService();
  vaultSync.initialize();

  runApp(
    UnkoodaApp(
      vaultSyncService: vaultSync,
      apiService: ApiService(),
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
        theme: ThemeData(
          useMaterial3: true,
          colorScheme: ColorScheme.fromSeed(
            seedColor: const Color(0xFF0F766E),
            surface: const Color(0xFFF8FAFC),
          ),
          scaffoldBackgroundColor: const Color(0xFFF8FAFC),
        ),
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
        backgroundColor: Colors.white,
        surfaceTintColor: Colors.white,
        elevation: 0,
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
                      color: Color(0xFF0F172A),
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
                      color: Color(0xFF0F766E),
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
            child: ActionChip(
              label: Text(
                vault.demoMode ? 'Demo' : 'Live',
                style: TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.bold,
                  color: vault.demoMode
                      ? const Color(0xFF92400E)
                      : const Color(0xFF065F46),
                ),
              ),
              backgroundColor: vault.demoMode
                  ? const Color(0xFFFEF3C7)
                  : const Color(0xFFD1FAE5),
              onPressed: vault.toggleDemoMode,
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: ActionChip(
              avatar: const Icon(
                Icons.translate,
                size: 16,
                color: Color(0xFF0F766E),
              ),
              label: Text(
                isTamil ? 'தமிழ்' : 'EN',
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  color: Color(0xFF0F172A),
                ),
              ),
              backgroundColor: const Color(0xFFF0FDFA),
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
        backgroundColor: Colors.white,
        indicatorColor: const Color(0xFFCCFBF1),
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.videocam_outlined),
            selectedIcon: const Icon(Icons.videocam, color: Color(0xFF0F766E)),
            label: isTamil ? 'நேரடி' : 'Live Triage',
          ),
          NavigationDestination(
            icon: const Icon(Icons.document_scanner_outlined),
            selectedIcon: const Icon(
              Icons.document_scanner,
              color: Color(0xFF0F766E),
            ),
            label: isTamil ? 'ஸ்கேன்' : 'Scan Rx',
          ),
          NavigationDestination(
            icon: const Icon(Icons.medication_outlined),
            selectedIcon: const Icon(
              Icons.medication,
              color: Color(0xFF0F766E),
            ),
            label: isTamil ? 'அட்டவணை' : 'Schedule',
          ),
          NavigationDestination(
            icon: const Icon(Icons.qr_code_2_outlined),
            selectedIcon: const Icon(Icons.qr_code_2, color: Color(0xFFB91C1C)),
            label: isTamil ? 'அவசர QR' : 'Emergency',
          ),
        ],
      ),
    );
  }
}
