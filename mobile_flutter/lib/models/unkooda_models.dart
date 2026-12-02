/// Canonical Dart shared data contracts for UNKOODA AI.
/// Mirrors backend/app/schemas.py and web_nextjs/src/types/unkooda.ts.
library;

const String clinicalSafetyDisclaimer =
    'UNKOODA AI provides informational decision support only and does not replace '
    'diagnosis, dosage verification, or advice from a licensed physician or pharmacist.';

enum ScheduleSlot {
  morning('Morning'),
  afternoon('Afternoon'),
  night('Night');

  const ScheduleSlot(this.value);
  final String value;

  static ScheduleSlot fromJson(String raw) => ScheduleSlot.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid ScheduleSlot: $raw'),
      );

  String toJson() => value;
}

enum MealInstruction {
  beforeFood('Before Food'),
  afterFood('After Food'),
  withFood('With Food'),
  anytime('Anytime');

  const MealInstruction(this.value);
  final String value;

  static MealInstruction fromJson(String raw) =>
      MealInstruction.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid MealInstruction: $raw'),
      );

  String toJson() => value;
}

enum AlertSeverity {
  high('HIGH'),
  moderate('MODERATE'),
  info('INFO');

  const AlertSeverity(this.value);
  final String value;

  static AlertSeverity fromJson(String raw) => AlertSeverity.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid AlertSeverity: $raw'),
      );

  String toJson() => value;
}

enum AlertCategory {
  drugDrug('DRUG_DRUG'),
  allergy('ALLERGY'),
  southIndianDiet('SOUTH_INDIAN_DIET'),
  expiryRecall('EXPIRY_RECALL');

  const AlertCategory(this.value);
  final String value;

  static AlertCategory fromJson(String raw) => AlertCategory.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid AlertCategory: $raw'),
      );

  String toJson() => value;
}

enum RecallStatus {
  clear('CLEAR'),
  recalled('RECALLED'),
  advisory('ADVISORY'),
  unknown('UNKNOWN');

  const RecallStatus(this.value);
  final String value;

  static RecallStatus fromJson(String raw) => RecallStatus.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid RecallStatus: $raw'),
      );

  String toJson() => value;
}

enum BiomarkerStatus {
  normal('NORMAL'),
  high('HIGH'),
  low('LOW');

  const BiomarkerStatus(this.value);
  final String value;

  static BiomarkerStatus fromJson(String raw) =>
      BiomarkerStatus.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid BiomarkerStatus: $raw'),
      );

  String toJson() => value;
}

enum TrendDirection {
  improving('IMPROVING'),
  worsening('WORSENING'),
  stable('STABLE'),
  insufficientData('INSUFFICIENT_DATA');

  const TrendDirection(this.value);
  final String value;

  static TrendDirection fromJson(String raw) =>
      TrendDirection.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid TrendDirection: $raw'),
      );

  String toJson() => value;
}

enum LanguageCode {
  ta('ta'),
  en('en');

  const LanguageCode(this.value);
  final String value;

  static LanguageCode fromJson(String raw) => LanguageCode.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid LanguageCode: $raw'),
      );

  String toJson() => value;
}

enum DocumentSourceType {
  prescription('PRESCRIPTION'),
  pharmacyBill('PHARMACY_BILL'),
  labReport('LAB_REPORT'),
  blisterPack('BLISTER_PACK');

  const DocumentSourceType(this.value);
  final String value;

  static DocumentSourceType fromJson(String raw) =>
      DocumentSourceType.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid DocumentSourceType: $raw'),
      );

  String toJson() => value;
}

enum MessageDirection {
  clientToServer('CLIENT_TO_SERVER'),
  serverToClient('SERVER_TO_CLIENT');

  const MessageDirection(this.value);
  final String value;

  static MessageDirection fromJson(String raw) =>
      MessageDirection.values.firstWhere(
        (item) => item.value == raw,
        orElse: () => throw FormatException('Invalid MessageDirection: $raw'),
      );

  String toJson() => value;
}

enum LiveTriageMessageType {
  videoFrame('VIDEO_FRAME'),
  audioChunk('AUDIO_CHUNK'),
  textQuery('TEXT_QUERY'),
  triageResponse('TRIAGE_RESPONSE'),
  safetyAlert('SAFETY_ALERT'),
  sessionStatus('SESSION_STATUS'),
  error('ERROR');

  const LiveTriageMessageType(this.value);
  final String value;

  static LiveTriageMessageType fromJson(String raw) =>
      LiveTriageMessageType.values.firstWhere(
        (item) => item.value == raw,
        orElse: () =>
            throw FormatException('Invalid LiveTriageMessageType: $raw'),
      );

  String toJson() => value;
}

double _asDouble(Object? raw, {double fallback = 0.0}) {
  if (raw == null) return fallback;
  if (raw is num) return raw.toDouble();
  return double.parse(raw.toString());
}

int _asInt(Object? raw, {int fallback = 0}) {
  if (raw == null) return fallback;
  if (raw is int) return raw;
  if (raw is num) return raw.toInt();
  return int.parse(raw.toString());
}

List<String> _asStringList(Object? raw) {
  if (raw == null) return const [];
  return (raw as List<dynamic>).map((item) => item.toString()).toList();
}

Map<String, dynamic> _asMap(Object? raw) {
  return Map<String, dynamic>.from(raw! as Map<dynamic, dynamic>);
}

class MedicineItem {
  const MedicineItem({
    required this.brandName,
    required this.genericSalt,
    required this.dosage,
    required this.scheduleCode,
    this.slots = const [],
    required this.mealInstruction,
    required this.durationDays,
    required this.tamilInstruction,
    required this.englishInstruction,
  });

  final String brandName;
  final String genericSalt;
  final String dosage;
  final String scheduleCode;
  final List<ScheduleSlot> slots;
  final MealInstruction mealInstruction;
  final int durationDays;
  final String tamilInstruction;
  final String englishInstruction;

  factory MedicineItem.fromJson(Map<String, dynamic> json) {
    final rawSlots = (json['slots'] as List<dynamic>?) ?? const [];
    return MedicineItem(
      brandName: json['brand_name'] as String,
      genericSalt: json['generic_salt'] as String,
      dosage: json['dosage'] as String,
      scheduleCode: json['schedule_code'] as String,
      slots: rawSlots.map((s) => ScheduleSlot.fromJson(s as String)).toList(),
      mealInstruction:
          MealInstruction.fromJson(json['meal_instruction'] as String),
      durationDays: _asInt(json['duration_days']),
      tamilInstruction: json['tamil_instruction'] as String,
      englishInstruction: json['english_instruction'] as String,
    );
  }

  Map<String, dynamic> toJson() => {
        'brand_name': brandName,
        'generic_salt': genericSalt,
        'dosage': dosage,
        'schedule_code': scheduleCode,
        'slots': slots.map((s) => s.toJson()).toList(),
        'meal_instruction': mealInstruction.toJson(),
        'duration_days': durationDays,
        'tamil_instruction': tamilInstruction,
        'english_instruction': englishInstruction,
      };
}

class SafetyAlert {
  const SafetyAlert({
    required this.severity,
    required this.category,
    required this.title,
    required this.explanationEn,
    required this.explanationTa,
    this.affectedMedicines = const [],
  });

  final AlertSeverity severity;
  final AlertCategory category;
  final String title;
  final String explanationEn;
  final String explanationTa;
  final List<String> affectedMedicines;

  factory SafetyAlert.fromJson(Map<String, dynamic> json) {
    return SafetyAlert(
      severity: AlertSeverity.fromJson(json['severity'] as String),
      category: AlertCategory.fromJson(json['category'] as String),
      title: json['title'] as String,
      explanationEn: json['explanation_en'] as String,
      explanationTa: json['explanation_ta'] as String,
      affectedMedicines: _asStringList(json['affected_medicines']),
    );
  }

  Map<String, dynamic> toJson() => {
        'severity': severity.toJson(),
        'category': category.toJson(),
        'title': title,
        'explanation_en': explanationEn,
        'explanation_ta': explanationTa,
        'affected_medicines': affectedMedicines,
      };
}

class GenericComparison {
  const GenericComparison({
    required this.brandName,
    required this.genericName,
    required this.brandedMonthlyInr,
    required this.janAushadhiMonthlyInr,
    required this.monthlySavingsInr,
    required this.savingsPercent,
    this.sourceCitation,
    this.cdscoRecallStatus = RecallStatus.clear,
  });

  final String brandName;
  final String genericName;
  final double brandedMonthlyInr;
  final double janAushadhiMonthlyInr;
  final double monthlySavingsInr;
  final double savingsPercent;
  final String? sourceCitation;
  final RecallStatus cdscoRecallStatus;

  factory GenericComparison.fromJson(Map<String, dynamic> json) {
    return GenericComparison(
      brandName: json['brand_name'] as String,
      genericName: json['generic_name'] as String,
      brandedMonthlyInr: _asDouble(json['branded_monthly_inr']),
      janAushadhiMonthlyInr: _asDouble(json['jan_aushadhi_monthly_inr']),
      monthlySavingsInr: _asDouble(json['monthly_savings_inr']),
      savingsPercent: _asDouble(json['savings_percent']),
      sourceCitation: json['source_citation'] as String?,
      cdscoRecallStatus: json['cdsco_recall_status'] != null
          ? RecallStatus.fromJson(json['cdsco_recall_status'] as String)
          : RecallStatus.clear,
    );
  }

  Map<String, dynamic> toJson() => {
        'brand_name': brandName,
        'generic_name': genericName,
        'branded_monthly_inr': brandedMonthlyInr,
        'jan_aushadhi_monthly_inr': janAushadhiMonthlyInr,
        'monthly_savings_inr': monthlySavingsInr,
        'savings_percent': savingsPercent,
        'source_citation': sourceCitation,
        'cdsco_recall_status': cdscoRecallStatus.toJson(),
      };
}

class BiomarkerPoint {
  const BiomarkerPoint({
    required this.testName,
    required this.date,
    required this.value,
    required this.unit,
    required this.referenceRange,
    required this.status,
  });

  final String testName;
  final String date;
  final double value;
  final String unit;
  final String referenceRange;
  final BiomarkerStatus status;

  factory BiomarkerPoint.fromJson(Map<String, dynamic> json) {
    return BiomarkerPoint(
      testName: json['test_name'] as String,
      date: json['date'] as String,
      value: _asDouble(json['value']),
      unit: json['unit'] as String,
      referenceRange: json['reference_range'] as String,
      status: BiomarkerStatus.fromJson(json['status'] as String),
    );
  }

  Map<String, dynamic> toJson() => {
        'test_name': testName,
        'date': date,
        'value': value,
        'unit': unit,
        'reference_range': referenceRange,
        'status': status.toJson(),
      };
}

class BiomarkerTrend {
  const BiomarkerTrend({
    required this.testName,
    required this.unit,
    required this.referenceRange,
    this.points = const [],
    required this.latestValue,
    required this.deltaValue,
    required this.trendDirection,
    this.anomalyFlag = false,
    required this.summaryEn,
    required this.summaryTa,
  });

  final String testName;
  final String unit;
  final String referenceRange;
  final List<BiomarkerPoint> points;
  final double latestValue;
  final double deltaValue;
  final TrendDirection trendDirection;
  final bool anomalyFlag;
  final String summaryEn;
  final String summaryTa;

  factory BiomarkerTrend.fromJson(Map<String, dynamic> json) {
    final rawPoints = (json['points'] as List<dynamic>?) ?? const [];
    return BiomarkerTrend(
      testName: json['test_name'] as String,
      unit: json['unit'] as String,
      referenceRange: json['reference_range'] as String,
      points: rawPoints
          .map((item) => BiomarkerPoint.fromJson(_asMap(item)))
          .toList(),
      latestValue: _asDouble(json['latest_value']),
      deltaValue: _asDouble(json['delta_value']),
      trendDirection:
          TrendDirection.fromJson(json['trend_direction'] as String),
      anomalyFlag: (json['anomaly_flag'] as bool?) ?? false,
      summaryEn: json['summary_en'] as String,
      summaryTa: json['summary_ta'] as String,
    );
  }

  Map<String, dynamic> toJson() => {
        'test_name': testName,
        'unit': unit,
        'reference_range': referenceRange,
        'points': points.map((p) => p.toJson()).toList(),
        'latest_value': latestValue,
        'delta_value': deltaValue,
        'trend_direction': trendDirection.toJson(),
        'anomaly_flag': anomalyFlag,
        'summary_en': summaryEn,
        'summary_ta': summaryTa,
      };
}

class CaregiverDigest {
  const CaregiverDigest({
    required this.digestId,
    required this.vaultId,
    required this.generatedAt,
    required this.patientName,
    required this.summaryEn,
    required this.summaryTa,
    this.morningMedicines = const [],
    this.afternoonMedicines = const [],
    this.nightMedicines = const [],
    this.highPriorityAlertCount = 0,
    this.totalMonthlySavingsInr = 0.0,
    this.tamilAudioUrl,
    this.englishAudioUrl,
    this.icsCalendarContent,
  });

  final String digestId;
  final String vaultId;
  final String generatedAt;
  final String patientName;
  final String summaryEn;
  final String summaryTa;
  final List<String> morningMedicines;
  final List<String> afternoonMedicines;
  final List<String> nightMedicines;
  final int highPriorityAlertCount;
  final double totalMonthlySavingsInr;
  final String? tamilAudioUrl;
  final String? englishAudioUrl;
  final String? icsCalendarContent;

  factory CaregiverDigest.fromJson(Map<String, dynamic> json) {
    return CaregiverDigest(
      digestId: json['digest_id'] as String,
      vaultId: json['vault_id'] as String,
      generatedAt: json['generated_at'] as String,
      patientName: json['patient_name'] as String,
      summaryEn: json['summary_en'] as String,
      summaryTa: json['summary_ta'] as String,
      morningMedicines: _asStringList(json['morning_medicines']),
      afternoonMedicines: _asStringList(json['afternoon_medicines']),
      nightMedicines: _asStringList(json['night_medicines']),
      highPriorityAlertCount: _asInt(json['high_priority_alert_count']),
      totalMonthlySavingsInr: _asDouble(json['total_monthly_savings_inr']),
      tamilAudioUrl: json['tamil_audio_url'] as String?,
      englishAudioUrl: json['english_audio_url'] as String?,
      icsCalendarContent: json['ics_calendar_content'] as String?,
    );
  }

  Map<String, dynamic> toJson() => {
        'digest_id': digestId,
        'vault_id': vaultId,
        'generated_at': generatedAt,
        'patient_name': patientName,
        'summary_en': summaryEn,
        'summary_ta': summaryTa,
        'morning_medicines': morningMedicines,
        'afternoon_medicines': afternoonMedicines,
        'night_medicines': nightMedicines,
        'high_priority_alert_count': highPriorityAlertCount,
        'total_monthly_savings_inr': totalMonthlySavingsInr,
        'tamil_audio_url': tamilAudioUrl,
        'english_audio_url': englishAudioUrl,
        'ics_calendar_content': icsCalendarContent,
      };
}

class DoctorBrief {
  const DoctorBrief({
    required this.briefId,
    required this.vaultId,
    required this.generatedAt,
    this.periodDays = 90,
    required this.patientSummary,
    this.activeMedications = const [],
    this.keyAlerts = const [],
    this.biomarkerTrends = const [],
    required this.briefMarkdown,
    this.questionsEn = const [],
    this.questionsTa = const [],
    this.icsContent,
    this.disclaimer = clinicalSafetyDisclaimer,
  });

  final String briefId;
  final String vaultId;
  final String generatedAt;
  final int periodDays;
  final String patientSummary;
  final List<MedicineItem> activeMedications;
  final List<SafetyAlert> keyAlerts;
  final List<BiomarkerTrend> biomarkerTrends;
  final String briefMarkdown;
  final List<String> questionsEn;
  final List<String> questionsTa;
  final String? icsContent;
  final String disclaimer;

  factory DoctorBrief.fromJson(Map<String, dynamic> json) {
    final rawMeds = (json['active_medications'] as List<dynamic>?) ?? const [];
    final rawAlerts = (json['key_alerts'] as List<dynamic>?) ?? const [];
    final rawTrends = (json['biomarker_trends'] as List<dynamic>?) ?? const [];
    return DoctorBrief(
      briefId: json['brief_id'] as String,
      vaultId: json['vault_id'] as String,
      generatedAt: json['generated_at'] as String,
      periodDays: _asInt(json['period_days'], fallback: 90),
      patientSummary: json['patient_summary'] as String,
      activeMedications:
          rawMeds.map((item) => MedicineItem.fromJson(_asMap(item))).toList(),
      keyAlerts:
          rawAlerts.map((item) => SafetyAlert.fromJson(_asMap(item))).toList(),
      biomarkerTrends: rawTrends
          .map((item) => BiomarkerTrend.fromJson(_asMap(item)))
          .toList(),
      briefMarkdown: json['brief_markdown'] as String,
      questionsEn: _asStringList(json['questions_en']),
      questionsTa: _asStringList(json['questions_ta']),
      icsContent: json['ics_content'] as String?,
      disclaimer:
          (json['disclaimer'] as String?) ?? clinicalSafetyDisclaimer,
    );
  }

  Map<String, dynamic> toJson() => {
        'brief_id': briefId,
        'vault_id': vaultId,
        'generated_at': generatedAt,
        'period_days': periodDays,
        'patient_summary': patientSummary,
        'active_medications':
            activeMedications.map((m) => m.toJson()).toList(),
        'key_alerts': keyAlerts.map((a) => a.toJson()).toList(),
        'biomarker_trends': biomarkerTrends.map((t) => t.toJson()).toList(),
        'brief_markdown': briefMarkdown,
        'questions_en': questionsEn,
        'questions_ta': questionsTa,
        'ics_content': icsContent,
        'disclaimer': disclaimer,
      };
}

class EmergencyProfile {
  const EmergencyProfile({
    required this.vaultId,
    required this.patientName,
    required this.age,
    required this.bloodGroup,
    this.chronicConditions = const [],
    this.severeAllergies = const [],
    this.activeMedications = const [],
    required this.emergencyContactName,
    required this.emergencyContactPhone,
    this.preferredLanguage = LanguageCode.ta,
    this.publicToken,
    required this.updatedAt,
  });

  final String vaultId;
  final String patientName;
  final int age;
  final String bloodGroup;
  final List<String> chronicConditions;
  final List<String> severeAllergies;
  final List<String> activeMedications;
  final String emergencyContactName;
  final String emergencyContactPhone;
  final LanguageCode preferredLanguage;
  final String? publicToken;
  final String updatedAt;

  factory EmergencyProfile.fromJson(Map<String, dynamic> json) {
    return EmergencyProfile(
      vaultId: json['vault_id'] as String,
      patientName: json['patient_name'] as String,
      age: _asInt(json['age']),
      bloodGroup: json['blood_group'] as String,
      chronicConditions: _asStringList(json['chronic_conditions']),
      severeAllergies: _asStringList(json['severe_allergies']),
      activeMedications: _asStringList(json['active_medications']),
      emergencyContactName: json['emergency_contact_name'] as String,
      emergencyContactPhone: json['emergency_contact_phone'] as String,
      preferredLanguage: json['preferred_language'] != null
          ? LanguageCode.fromJson(json['preferred_language'] as String)
          : LanguageCode.ta,
      publicToken: json['public_token'] as String?,
      updatedAt: json['updated_at'] as String,
    );
  }

  Map<String, dynamic> toJson() => {
        'vault_id': vaultId,
        'patient_name': patientName,
        'age': age,
        'blood_group': bloodGroup,
        'chronic_conditions': chronicConditions,
        'severe_allergies': severeAllergies,
        'active_medications': activeMedications,
        'emergency_contact_name': emergencyContactName,
        'emergency_contact_phone': emergencyContactPhone,
        'preferred_language': preferredLanguage.toJson(),
        'public_token': publicToken,
        'updated_at': updatedAt,
      };
}

class PrescriptionAuditResult {
  const PrescriptionAuditResult({
    required this.auditId,
    required this.vaultId,
    required this.createdAt,
    this.sourceType = DocumentSourceType.prescription,
    this.preferredLang = LanguageCode.ta,
    this.medicines = const [],
    this.alerts = const [],
    this.genericSavings = const [],
    this.totalMonthlySavingsInr = 0.0,
    this.biomarkers = const [],
    this.biomarkerTrends = const [],
    this.caregiverDigest,
    this.tamilAudioUrl,
    this.englishAudioUrl,
    required this.doctorBriefEn,
    this.patientQuestionsEn = const [],
    this.patientQuestionsTa = const [],
    this.durationMs = 0,
    this.agentTimings = const {},
    this.disclaimer = clinicalSafetyDisclaimer,
  });

  final String auditId;
  final String vaultId;
  final String createdAt;
  final DocumentSourceType sourceType;
  final LanguageCode preferredLang;
  final List<MedicineItem> medicines;
  final List<SafetyAlert> alerts;
  final List<GenericComparison> genericSavings;
  final double totalMonthlySavingsInr;
  final List<BiomarkerPoint> biomarkers;
  final List<BiomarkerTrend> biomarkerTrends;
  final CaregiverDigest? caregiverDigest;
  final String? tamilAudioUrl;
  final String? englishAudioUrl;
  final String doctorBriefEn;
  final List<String> patientQuestionsEn;
  final List<String> patientQuestionsTa;
  final int durationMs;
  final Map<String, int> agentTimings;
  final String disclaimer;

  factory PrescriptionAuditResult.fromJson(Map<String, dynamic> json) {
    final rawMeds = (json['medicines'] as List<dynamic>?) ?? const [];
    final rawAlerts = (json['alerts'] as List<dynamic>?) ?? const [];
    final rawSavings = (json['generic_savings'] as List<dynamic>?) ?? const [];
    final rawBiomarkers = (json['biomarkers'] as List<dynamic>?) ?? const [];
    final rawTrends =
        (json['biomarker_trends'] as List<dynamic>?) ?? const [];
    final rawTimings = _asMap(json['agent_timings']);
    final parsedTimings = rawTimings.map(
      (k, v) => MapEntry(k, (v is num) ? v.toInt() : int.tryParse('$v') ?? 0),
    );
    return PrescriptionAuditResult(
      auditId: json['audit_id'] as String,
      vaultId: json['vault_id'] as String,
      createdAt: json['created_at'] as String,
      sourceType: json['source_type'] != null
          ? DocumentSourceType.fromJson(json['source_type'] as String)
          : DocumentSourceType.prescription,
      preferredLang: json['preferred_lang'] != null
          ? LanguageCode.fromJson(json['preferred_lang'] as String)
          : LanguageCode.ta,
      medicines:
          rawMeds.map((item) => MedicineItem.fromJson(_asMap(item))).toList(),
      alerts:
          rawAlerts.map((item) => SafetyAlert.fromJson(_asMap(item))).toList(),
      genericSavings: rawSavings
          .map((item) => GenericComparison.fromJson(_asMap(item)))
          .toList(),
      totalMonthlySavingsInr: _asDouble(json['total_monthly_savings_inr']),
      biomarkers: rawBiomarkers
          .map((item) => BiomarkerPoint.fromJson(_asMap(item)))
          .toList(),
      biomarkerTrends: rawTrends
          .map((item) => BiomarkerTrend.fromJson(_asMap(item)))
          .toList(),
      caregiverDigest: json['caregiver_digest'] != null
          ? CaregiverDigest.fromJson(_asMap(json['caregiver_digest']))
          : null,
      tamilAudioUrl: json['tamil_audio_url'] as String?,
      englishAudioUrl: json['english_audio_url'] as String?,
      doctorBriefEn: json['doctor_brief_en'] as String,
      patientQuestionsEn: _asStringList(json['patient_questions_en']),
      patientQuestionsTa: _asStringList(json['patient_questions_ta']),
      durationMs: (json['duration_ms'] as num?)?.toInt() ?? 0,
      agentTimings: parsedTimings,
      disclaimer:
          (json['disclaimer'] as String?) ?? clinicalSafetyDisclaimer,
    );
  }

  Map<String, dynamic> toJson() => {
        'audit_id': auditId,
        'vault_id': vaultId,
        'created_at': createdAt,
        'source_type': sourceType.toJson(),
        'preferred_lang': preferredLang.toJson(),
        'medicines': medicines.map((m) => m.toJson()).toList(),
        'alerts': alerts.map((a) => a.toJson()).toList(),
        'generic_savings': genericSavings.map((g) => g.toJson()).toList(),
        'total_monthly_savings_inr': totalMonthlySavingsInr,
        'biomarkers': biomarkers.map((b) => b.toJson()).toList(),
        'biomarker_trends': biomarkerTrends.map((t) => t.toJson()).toList(),
        'caregiver_digest': caregiverDigest?.toJson(),
        'tamil_audio_url': tamilAudioUrl,
        'english_audio_url': englishAudioUrl,
        'doctor_brief_en': doctorBriefEn,
        'patient_questions_en': patientQuestionsEn,
        'patient_questions_ta': patientQuestionsTa,
        'duration_ms': durationMs,
        'agent_timings': agentTimings,
        'disclaimer': disclaimer,
      };
}

class LiveTriageMessage {
  const LiveTriageMessage({
    required this.messageId,
    required this.vaultId,
    required this.timestamp,
    required this.direction,
    required this.messageType,
    this.type,
    this.state,
    this.language = LanguageCode.ta,
    this.text,
    this.audioBase64,
    this.imageBase64,
    this.mimeType,
    this.detectedMedicine,
    this.expiryDate,
    this.batchNumber,
    this.alerts = const [],
    this.isFinal = false,
    this.disclaimer,
  });

  final String messageId;
  final String vaultId;
  final String timestamp;
  final MessageDirection direction;
  final LiveTriageMessageType messageType;
  final String? type;
  final String? state;
  final LanguageCode language;
  final String? text;
  final String? audioBase64;
  final String? imageBase64;
  final String? mimeType;
  final String? detectedMedicine;
  final String? expiryDate;
  final String? batchNumber;
  final List<SafetyAlert> alerts;
  final bool isFinal;
  final String? disclaimer;

  factory LiveTriageMessage.fromJson(Map<String, dynamic> json) {
    final rawAlerts = (json['alerts'] as List<dynamic>?) ?? const [];
    return LiveTriageMessage(
      messageId: json['message_id'] as String,
      vaultId: json['vault_id'] as String,
      timestamp: json['timestamp'] as String,
      direction: MessageDirection.fromJson(json['direction'] as String),
      messageType:
          LiveTriageMessageType.fromJson(json['message_type'] as String),
      type: json['type'] as String?,
      state: json['state'] as String?,
      language: json['language'] != null
          ? LanguageCode.fromJson(json['language'] as String)
          : LanguageCode.ta,
      text: json['text'] as String?,
      audioBase64: json['audio_base64'] as String?,
      imageBase64: json['image_base64'] as String?,
      mimeType: json['mime_type'] as String?,
      detectedMedicine: json['detected_medicine'] as String?,
      expiryDate: json['expiry_date'] as String?,
      batchNumber: json['batch_number'] as String?,
      alerts:
          rawAlerts.map((item) => SafetyAlert.fromJson(_asMap(item))).toList(),
      isFinal: (json['is_final'] as bool?) ?? false,
      disclaimer: json['disclaimer'] as String?,
    );
  }

  Map<String, dynamic> toJson() => {
        'message_id': messageId,
        'vault_id': vaultId,
        'timestamp': timestamp,
        'direction': direction.toJson(),
        'message_type': messageType.toJson(),
        'type': type,
        'state': state,
        'language': language.toJson(),
        'text': text,
        'audio_base64': audioBase64,
        'image_base64': imageBase64,
        'mime_type': mimeType,
        'detected_medicine': detectedMedicine,
        'expiry_date': expiryDate,
        'batch_number': batchNumber,
        'alerts': alerts.map((a) => a.toJson()).toList(),
        'is_final': isFinal,
        'disclaimer': disclaimer,
      };
}
