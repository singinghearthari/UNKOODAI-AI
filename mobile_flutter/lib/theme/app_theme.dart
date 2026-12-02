import 'package:flutter/material.dart';

class UnkoodaColors {
  UnkoodaColors._();

  static const Color deepSlate = Color(0xFF0F172A);
  static const Color slate700 = Color(0xFF334155);
  static const Color slate500 = Color(0xFF64748B);
  static const Color slate200 = Color(0xFFE2E8F0);
  static const Color surfaceBg = Color(0xFFF8FAFC);

  static const Color medicalTeal = Color(0xFF0D9488);
  static const Color deepTeal = Color(0xFF0F766E);
  static const Color softMint = Color(0xFFF0FDFA);
  static const Color mintBorder = Color(0xFF99F6E4);

  static const Color coralAlert = Color(0xFFE11D48);
  static const Color coralSoft = Color(0xFFFFF1F2);
  static const Color coralBorder = Color(0xFFFECDD3);

  static const Color amberWarning = Color(0xFFD97706);
  static const Color amberSoft = Color(0xFFFFFBEB);
  static const Color emeraldSuccess = Color(0xFF059669);
  static const Color emeraldSoft = Color(0xFFECFDF5);
  static const Color warmAmber = Color(0xFFF59E0B);
}

class UnkoodaTheme {
  UnkoodaTheme._();

  static ThemeData get lightTheme {
    final baseScheme = ColorScheme.fromSeed(
      seedColor: UnkoodaColors.medicalTeal,
      primary: UnkoodaColors.medicalTeal,
      secondary: UnkoodaColors.deepSlate,
      error: UnkoodaColors.coralAlert,
      surface: UnkoodaColors.surfaceBg,
    );

    return ThemeData(
      useMaterial3: true,
      colorScheme: baseScheme,
      scaffoldBackgroundColor: UnkoodaColors.surfaceBg,
      appBarTheme: const AppBarTheme(
        backgroundColor: Colors.white,
        foregroundColor: UnkoodaColors.deepSlate,
        surfaceTintColor: Colors.white,
        elevation: 0,
        scrolledUnderElevation: 1,
        centerTitle: false,
      ),
      cardTheme: CardThemeData(
        color: Colors.white,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: const BorderSide(color: UnkoodaColors.slate200, width: 1.2),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: UnkoodaColors.medicalTeal,
          foregroundColor: Colors.white,
          elevation: 0,
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
          ),
          textStyle: const TextStyle(
            fontWeight: FontWeight.w700,
            fontSize: 14,
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: UnkoodaColors.deepSlate,
          side: const BorderSide(color: UnkoodaColors.slate200, width: 1.3),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
          ),
          textStyle: const TextStyle(
            fontWeight: FontWeight.w700,
            fontSize: 14,
          ),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: Colors.white,
        indicatorColor: const Color(0xFFCCFBF1),
        elevation: 3,
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return TextStyle(
            fontSize: 12,
            fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
            color: selected
                ? UnkoodaColors.deepTeal
                : UnkoodaColors.slate500,
          );
        }),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: UnkoodaColors.deepSlate,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
        ),
      ),
    );
  }
}
