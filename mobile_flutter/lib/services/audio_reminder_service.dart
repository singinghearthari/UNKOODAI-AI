import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:just_audio/just_audio.dart';
import 'package:timezone/data/latest_all.dart' as tz_data;
import 'package:timezone/timezone.dart' as tz;

import 'package:unkooda_ai/models/unkooda_models.dart';

class AudioReminderService {
  AudioReminderService({
    AudioPlayer? audioPlayer,
    FlutterTts? tts,
    FlutterLocalNotificationsPlugin? notifications,
  })  : _audioPlayer = audioPlayer,
        _tts = tts,
        _notifications = notifications;

  AudioPlayer? _audioPlayer;
  FlutterTts? _tts;
  FlutterLocalNotificationsPlugin? _notifications;
  bool _notificationsInitialized = false;
  bool _timezoneInitialized = false;

  Future<void> speakGuidance({
    required String text,
    required LanguageCode language,
    String? audioUrl,
  }) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;

    if (audioUrl != null && audioUrl.isNotEmpty) {
      try {
        _audioPlayer ??= AudioPlayer();
        await _audioPlayer!.setUrl(audioUrl);
        await _audioPlayer!.play();
        return;
      } catch (err) {
        debugPrint('AudioPlayer fallback to FlutterTts: $err');
      }
    }

    try {
      _tts ??= FlutterTts();
      await _tts!.stop();
      await _tts!.setLanguage(language == LanguageCode.ta ? 'ta-IN' : 'en-IN');
      await _tts!.setSpeechRate(0.45);
      await _tts!.setPitch(1.0);
      await _tts!.speak(trimmed);
    } catch (err) {
      debugPrint('FlutterTts unavailable in current environment: $err');
    }
  }

  Future<void> stopSpeaking() async {
    try {
      await _audioPlayer?.stop();
    } catch (_) {}
    try {
      await _tts?.stop();
    } catch (_) {}
  }

  Future<void> scheduleDailyPillNotifications({
    required List<MedicineItem> medicines,
    required LanguageCode language,
  }) async {
    if (medicines.isEmpty) return;

    try {
      _notifications ??= FlutterLocalNotificationsPlugin();
      if (!_notificationsInitialized) {
        const androidSettings = AndroidInitializationSettings(
          '@mipmap/ic_launcher',
        );
        const darwinSettings = DarwinInitializationSettings();
        const initSettings = InitializationSettings(
          android: androidSettings,
          iOS: darwinSettings,
        );
        await _notifications!.initialize(initSettings);
        _notificationsInitialized = true;
      }

      if (!_timezoneInitialized) {
        tz_data.initializeTimeZones();
        _timezoneInitialized = true;
      }

      final slotHours = {
        ScheduleSlot.morning: 8,
        ScheduleSlot.afternoon: 13,
        ScheduleSlot.night: 20,
      };

      const details = NotificationDetails(
        android: AndroidNotificationDetails(
          'unkooda_pill_reminders',
          'Medication Reminders',
          channelDescription:
              'Daily Morning, Afternoon, and Night pill dose alerts',
          importance: Importance.high,
          priority: Priority.high,
        ),
        iOS: DarwinNotificationDetails(),
      );

      for (final slot in ScheduleSlot.values) {
        final slotMeds =
            medicines.where((m) => m.slots.contains(slot)).toList();
        if (slotMeds.isEmpty) continue;

        final summary = slotMeds.map((m) => m.brandName).join(', ');
        final title = language == LanguageCode.ta
            ? 'UNKOODA AI — ${slot.value} மருந்து நேரம்'
            : 'UNKOODA AI — ${slot.value} Dose Reminder';
        final body = language == LanguageCode.ta
            ? '$summary எடுத்துக்கொள்ளவும்.'
            : 'Time for: $summary';

        final now = tz.TZDateTime.now(tz.local);
        var scheduled = tz.TZDateTime(
          tz.local,
          now.year,
          now.month,
          now.day,
          slotHours[slot]!,
          0,
        );
        if (scheduled.isBefore(now)) {
          scheduled = scheduled.add(const Duration(days: 1));
        }

        await _notifications!.zonedSchedule(
          slot.index + 100,
          title,
          body,
          scheduled,
          details,
          androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
          matchDateTimeComponents: DateTimeComponents.time,
        );
      }
    } catch (err) {
      debugPrint('Notification scheduling skipped cleanly: $err');
    }
  }

  Future<void> dispose() async {
    await stopSpeaking();
    await _audioPlayer?.dispose();
  }
}
