import 'package:flutter/material.dart';

import 'package:unkooda_ai/models/unkooda_models.dart';

class UnkoodaLogo extends StatelessWidget {
  const UnkoodaLogo({
    super.key,
    this.size = 38,
    this.framed = true,
  });

  final double size;
  final bool framed;

  @override
  Widget build(BuildContext context) {
    final svgSize = framed ? size * 0.746 : size;
    final painter = SizedBox(
      width: svgSize,
      height: svgSize,
      child: CustomPaint(
        painter: _UnkoodaLogoPainter(),
      ),
    );

    if (!framed) return painter;

    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(size * 0.22),
        border: Border.all(color: const Color(0xFFE2E8F0)),
      ),
      alignment: Alignment.center,
      child: painter,
    );
  }
}

class _UnkoodaLogoPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final scaleX = size.width / 64.0;
    final scaleY = size.height / 64.0;
    canvas.save();
    canvas.scale(scaleX, scaleY);

    final amberPaint = Paint()
      ..color = const Color(0xFFF59E0B)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 4.6
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    final amberPath = Path()
      ..moveTo(32, 53)
      ..cubicTo(45, 44, 54, 34.5, 54, 22.5)
      ..cubicTo(54, 15, 48.2, 10.5, 41.5, 10.5)
      ..cubicTo(36.8, 10.5, 33.8, 13.5, 32.5, 17);
    canvas.drawPath(amberPath, amberPaint);

    final tealPaint = Paint()
      ..color = const Color(0xFF0D9488)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 4.6
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    final tealPath = Path()
      ..moveTo(32, 53)
      ..cubicTo(19, 44, 10, 34.5, 10, 22.5)
      ..cubicTo(10, 15, 15.8, 10.5, 22.5, 10.5)
      ..cubicTo(28, 10.5, 31.5, 14.5, 31.5, 20)
      ..cubicTo(31.5, 25.2, 27.5, 28.5, 22.5, 28.5);
    canvas.drawPath(tealPath, tealPaint);

    canvas.drawCircle(
      const Offset(37, 24.5),
      2.3,
      Paint()..color = const Color(0xFF0F172A),
    );
    canvas.drawCircle(
      const Offset(33, 31.5),
      2.3,
      Paint()..color = const Color(0xFF0D9488),
    );
    canvas.drawCircle(
      const Offset(41, 31.5),
      2.3,
      Paint()..color = const Color(0xFFF59E0B),
    );

    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

class ClinicalDisclaimerBanner extends StatelessWidget {
  const ClinicalDisclaimerBanner({
    super.key,
    required this.language,
  });

  final LanguageCode language;

  @override
  Widget build(BuildContext context) {
    final text = language == LanguageCode.ta
        ? 'UNKOODA AI தகவல் உதவிக்காக மட்டுமே; இது மருத்துவர் அல்லது மருந்தாளரின் ஆலோசனைக்கு மாற்றாகாது.'
        : clinicalSafetyDisclaimer;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: const Color(0xFFF0FDFA),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color(0xFF99F6E4)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(
            Icons.verified_user_outlined,
            size: 18,
            color: Color(0xFF0F766E),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              text,
              style: const TextStyle(
                fontSize: 12,
                height: 1.35,
                color: Color(0xFF134E4A),
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
