import 'dart:async';
import 'dart:convert';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';
import 'package:unkooda_ai/services/api_service.dart';

class VaultSyncService extends ChangeNotifier {
  VaultSyncService({
    String initialVaultId = 'demo-family-vault',
    LanguageCode initialLang = LanguageCode.ta,
    bool enableFirebase = true,
  })  : _vaultId = initialVaultId,
        _preferredLang = initialLang,
        _enableFirebase = enableFirebase;

  static const String _profileCacheKey = 'unkooda_emergency_profile_v1';
  static const String _auditsCacheKey = 'unkooda_audits_cache_v1';
  static const String _takenCacheKey = 'unkooda_taken_doses_v1';

  final bool _enableFirebase;
  String _vaultId;
  LanguageCode _preferredLang;
  bool _firebaseReady = false;
  bool _initialized = false;
  bool _demoMode = const bool.fromEnvironment('DEMO_MODE', defaultValue: false);
  String? _syncError;
  EmergencyProfile? _emergencyProfile;
  List<PrescriptionAuditResult> _audits = const [];
  Map<String, bool> _takenDoses = {};

  StreamSubscription<QuerySnapshot<Map<String, dynamic>>>? _rxSub;
  StreamSubscription<DocumentSnapshot<Map<String, dynamic>>>? _cardSub;

  String get vaultId => _vaultId;
  LanguageCode get preferredLang => _preferredLang;
  bool get firebaseReady => _firebaseReady;
  bool get initialized => _initialized;
  bool get demoMode => _demoMode;
  String? get syncError => _syncError;
  EmergencyProfile? get emergencyProfile => _emergencyProfile;
  List<PrescriptionAuditResult> get audits => List.unmodifiable(_audits);
  PrescriptionAuditResult? get activeAudit =>
      _audits.isEmpty ? null : _audits.first;

  List<MedicineItem> get activeMedicines {
    for (final audit in _audits) {
      if (audit.medicines.isNotEmpty) return audit.medicines;
    }
    return const [];
  }

  static EmergencyProfile defaultEmergencyProfile(String vaultId) {
    return EmergencyProfile(
      vaultId: vaultId,
      patientName: 'Meenakshi Sundaram',
      age: 68,
      bloodGroup: 'O+',
      chronicConditions: const ['Type 2 Diabetes', 'Hypertension'],
      severeAllergies: const ['Penicillin', 'Sulfa Drugs'],
      activeMedications: const [
        'Glycomet-GP 1 (1-0-1 Before Food)',
        'Telma 40 (1-0-0 After Breakfast)',
        'Orofer-XT (0-1-0 After Lunch)',
      ],
      emergencyContactName: 'Karthik Sundaram (Son)',
      emergencyContactPhone: '+91-98420-12345',
      preferredLanguage: LanguageCode.ta,
      publicToken: 'unkooda-demo-emergency-token',
      updatedAt: '2026-11-27T09:30:00Z',
    );
  }

  Future<void> initialize() async {
    await _loadFromSharedPreferences();

    if (_enableFirebase) {
      try {
        if (Firebase.apps.isEmpty) {
          await Firebase.initializeApp();
        }
        final db = FirebaseFirestore.instance;
        db.settings = const Settings(persistenceEnabled: true);
        _firebaseReady = true;
        _attachFirestoreListeners(db);
      } catch (_) {
        // Offline / demo fallback mode when google-services.json is absent
        _firebaseReady = false;
      }
    }

    _initialized = true;
    notifyListeners();
  }

  void setLanguage(LanguageCode lang) {
    if (_preferredLang == lang) return;
    _preferredLang = lang;
    notifyListeners();
  }

  Future<void> syncFromBackend(ApiService api) async {
    try {
      final snapshot = await api.fetchVaultState(_vaultId);
      _audits = snapshot.prescriptions;
      _emergencyProfile = snapshot.profile;
      _syncError = null;
      await _persistToSharedPreferences();
    } catch (err) {
      _syncError = err.toString();
    }
    notifyListeners();
  }

  Future<void> setVaultId(String nextVaultId) async {
    final trimmed = nextVaultId.trim();
    if (trimmed.isEmpty || trimmed == _vaultId) return;
    _vaultId = trimmed;
    _emergencyProfile = null;
    _audits = const [];
    _syncError = null;
    if (_firebaseReady) {
      _attachFirestoreListeners(FirebaseFirestore.instance);
    }
    notifyListeners();
  }

  void toggleLanguage() {
    setLanguage(
      _preferredLang == LanguageCode.ta ? LanguageCode.en : LanguageCode.ta,
    );
  }

  void toggleDemoMode() {
    _demoMode = !_demoMode;
    notifyListeners();
  }

  bool isDoseTaken(ScheduleSlot slot, MedicineItem medicine) {
    final key = _doseKey(slot, medicine);
    return _takenDoses[key] ?? false;
  }

  Future<void> toggleDoseTaken(ScheduleSlot slot, MedicineItem medicine) async {
    final key = _doseKey(slot, medicine);
    final nextVal = !(_takenDoses[key] ?? false);
    _takenDoses = {..._takenDoses, key: nextVal};
    notifyListeners();

    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_takenCacheKey, jsonEncode(_takenDoses));
    } catch (_) {}

    if (_firebaseReady) {
      try {
        final dateKey = _todayDateKey();
        await FirebaseFirestore.instance
            .collection('vaults')
            .doc(_vaultId)
            .collection('adherence')
            .doc(dateKey)
            .set({
          key: nextVal,
          'updated_at': DateTime.now().toUtc().toIso8601String(),
        }, SetOptions(merge: true));
      } catch (_) {}
    }
  }

  Future<void> saveAuditResult(PrescriptionAuditResult result) async {
    _audits = [
      result,
      ..._audits.where((item) => item.auditId != result.auditId),
    ];

    if (result.medicines.isNotEmpty && _emergencyProfile != null) {
      final current = _emergencyProfile!;
      _emergencyProfile = EmergencyProfile(
        vaultId: current.vaultId,
        patientName: current.patientName,
        age: current.age,
        bloodGroup: current.bloodGroup,
        chronicConditions: current.chronicConditions,
        severeAllergies: current.severeAllergies,
        activeMedications: result.medicines
            .map(
              (m) =>
                  '${m.brandName} (${m.scheduleCode} ${m.mealInstruction.value})',
            )
            .toList(),
        emergencyContactName: current.emergencyContactName,
        emergencyContactPhone: current.emergencyContactPhone,
        preferredLanguage: _preferredLang,
        publicToken: current.publicToken,
        updatedAt: DateTime.now().toUtc().toIso8601String(),
      );
    }
    _syncError = null;
    notifyListeners();

    await _persistToSharedPreferences();

    if (_firebaseReady) {
      try {
        final db = FirebaseFirestore.instance;
        final vaultRef = db.collection('vaults').doc(_vaultId);
        await vaultRef
            .collection('prescriptions')
            .doc(result.auditId)
            .set(result.toJson());
        if (_emergencyProfile != null) {
          await vaultRef
              .collection('emergency_pass')
              .doc('public_card')
              .set(_emergencyProfile!.toJson());
        }
      } catch (err) {
        _syncError = err.toString();
        notifyListeners();
      }
    }
  }

  Future<void> saveEmergencyProfile(EmergencyProfile profile) async {
    _emergencyProfile = profile;
    notifyListeners();
    await _persistToSharedPreferences();
  }

  String _doseKey(ScheduleSlot slot, MedicineItem med) {
    return '${_todayDateKey()}_${slot.value}_${med.brandName}';
  }

  String _todayDateKey() {
    final now = DateTime.now();
    final m = now.month.toString().padLeft(2, '0');
    final d = now.day.toString().padLeft(2, '0');
    return '${now.year}-$m-$d';
  }

  Future<void> _loadFromSharedPreferences() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final rawProfile = prefs.getString(_profileCacheKey);
      if (rawProfile != null && rawProfile.isNotEmpty) {
        _emergencyProfile = EmergencyProfile.fromJson(
          jsonDecode(rawProfile) as Map<String, dynamic>,
        );
      }

      final rawAudits = prefs.getString(_auditsCacheKey);
      if (rawAudits != null && rawAudits.isNotEmpty) {
        final list = jsonDecode(rawAudits) as List<dynamic>;
        if (list.isNotEmpty) {
          _audits = list
              .map(
                (item) => PrescriptionAuditResult.fromJson(
                  Map<String, dynamic>.from(item as Map),
                ),
              )
              .toList();
        }
      }

      final rawTaken = prefs.getString(_takenCacheKey);
      if (rawTaken != null && rawTaken.isNotEmpty) {
        final map = jsonDecode(rawTaken) as Map<String, dynamic>;
        _takenDoses = map.map((k, v) => MapEntry(k, v == true));
      }
    } catch (_) {
      // Safe fallback in unit tests without SharedPreferences channel
    }
  }

  Future<void> _persistToSharedPreferences() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      if (_emergencyProfile != null) {
        await prefs.setString(
          _profileCacheKey,
          jsonEncode(_emergencyProfile!.toJson()),
        );
      }
      await prefs.setString(
        _auditsCacheKey,
        jsonEncode(_audits.take(15).map((a) => a.toJson()).toList()),
      );
    } catch (_) {}
  }

  void _attachFirestoreListeners(FirebaseFirestore db) {
    _rxSub?.cancel();
    _cardSub?.cancel();

    final vaultRef = db.collection('vaults').doc(_vaultId);
    _rxSub = vaultRef
        .collection('prescriptions')
        .orderBy('created_at', descending: true)
        .limit(15)
        .snapshots()
        .listen((snap) {
      if (snap.docs.isEmpty) return;
      _audits = snap.docs
          .map((d) => PrescriptionAuditResult.fromJson(d.data()))
          .toList();
      _persistToSharedPreferences();
      notifyListeners();
    });

    _cardSub = vaultRef
        .collection('emergency_pass')
        .doc('public_card')
        .snapshots()
        .listen((snap) {
      final data = snap.data();
      if (data == null) return;
      _emergencyProfile = EmergencyProfile.fromJson(data);
      _persistToSharedPreferences();
      notifyListeners();
    });
  }

  @override
  void dispose() {
    _rxSub?.cancel();
    _cardSub?.cancel();
    super.dispose();
  }
}
