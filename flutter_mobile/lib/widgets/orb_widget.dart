import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../services/api_service.dart';

enum OrbState { idle, listening, thinking, speaking }

class OrbWidget extends StatefulWidget {
  final OrbState state;
  final ApiService? apiService;
  final VoidCallback onTap;
  final VoidCallback? onLongPress;

  const OrbWidget({
    Key? key,
    required this.state,
    this.apiService,
    required this.onTap,
    this.onLongPress,
  }) : super(key: key);

  @override
  _OrbWidgetState createState() => _OrbWidgetState();
}

class _OrbWidgetState extends State<OrbWidget> with TickerProviderStateMixin {
  late AnimationController _pulseController;
  late AnimationController _rotationController;
  late AnimationController _auraController;

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1800),
    )..repeat(reverse: true);

    _rotationController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 12),
    )..repeat();

    _auraController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1600),
    )..repeat();
  }

  @override
  void dispose() {
    _pulseController.dispose();
    _rotationController.dispose();
    _auraController.dispose();
    super.dispose();
  }

  List<Color> _getThemeColors() {
    switch (widget.state) {
      case OrbState.listening:
        return [const Color(0xFFFF007F), const Color(0xFF7928CA), const Color(0xFF00F2FE)];
      case OrbState.thinking:
        return [const Color(0xFF9B51E0), const Color(0xFFF2994A), const Color(0xFFFF007F)];
      case OrbState.speaking:
        return [const Color(0xFF00FF87), const Color(0xFF6B4CFF), const Color(0xFF00F2FE)];
      case OrbState.idle:
        return [const Color(0xFF00F2FE), const Color(0xFF6B4CFF), const Color(0xFF1E293B)];
    }
  }

  Color _getPrimaryGlowColor() {
    switch (widget.state) {
      case OrbState.listening:
        return const Color(0xFFFF007F);
      case OrbState.thinking:
        return const Color(0xFF9B51E0);
      case OrbState.speaking:
        return const Color(0xFF00FF87);
      case OrbState.idle:
        return const Color(0xFF00F2FE);
    }
  }

  @override
  Widget build(BuildContext context) {
    final bool isActive = widget.state != OrbState.idle;
    final primaryGlow = _getPrimaryGlowColor();

    return GestureDetector(
      onTap: widget.onTap,
      onLongPress: widget.onLongPress,
      child: Stack(
        alignment: Alignment.center,
        children: [
          // Aura Pulse Rings
          if (isActive)
            ...List.generate(3, (index) {
              return AnimatedBuilder(
                animation: _auraController,
                builder: (context, child) {
                  double progress = (_auraController.value + (index * 0.33)) % 1.0;
                  return Container(
                    width: 80 + (progress * 130),
                    height: 80 + (progress * 130),
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      border: Border.all(
                        color: primaryGlow.withValues(alpha: (1.0 - progress) * 0.4),
                        width: 1.5,
                      ),
                    ),
                  );
                },
              );
            }),

          // Deep Atmospheric Glow
          AnimatedBuilder(
            animation: _pulseController,
            builder: (context, child) {
              double scale = 1.0 + (_pulseController.value * (isActive ? 0.22 : 0.08));
              return Container(
                width: 130 * scale,
                height: 130 * scale,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  boxShadow: [
                    BoxShadow(
                      color: primaryGlow.withValues(alpha: isActive ? 0.5 : 0.25),
                      blurRadius: 45 * scale,
                      spreadRadius: 8 * scale,
                    ),
                  ],
                ),
              );
            },
          ),

          // Main Animated Rotating Sphere
          AnimatedBuilder(
            animation: _pulseController,
            builder: (context, child) {
              double scale = 1.0 + (_pulseController.value * (isActive ? 0.12 : 0.04));
              return Transform.scale(
                scale: scale,
                child: widget.apiService != null
                    ? Image.network(
                        '${widget.apiService!.baseUrl}/pet/${widget.state.name}',
                        width: 110,
                        height: 110,
                        fit: BoxFit.contain,
                        gaplessPlayback: true,
                        errorBuilder: (context, error, stackTrace) {
                          return _buildFuturisticGlobe();
                        },
                      )
                    : _buildFuturisticGlobe(),
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _buildFuturisticGlobe() {
    final colors = _getThemeColors();
    final bool isListening = widget.state == OrbState.listening;
    final bool isSpeaking = widget.state == OrbState.speaking;

    return Container(
      width: 100,
      height: 100,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(color: Colors.white.withValues(alpha: 0.35), width: 1.2),
        boxShadow: [
          BoxShadow(
            color: colors.first.withValues(alpha: 0.4),
            blurRadius: 15,
            spreadRadius: 2,
          ),
        ],
      ),
      child: ClipOval(
        child: Stack(
          alignment: Alignment.center,
          children: [
            // Rotating Internal Nebula Gradient
            AnimatedBuilder(
              animation: _rotationController,
              builder: (context, child) {
                return Transform.rotate(
                  angle: _rotationController.value * 2 * math.pi,
                  child: Container(
                    decoration: BoxDecoration(
                      gradient: SweepGradient(
                        colors: [
                          colors[0],
                          colors[1],
                          colors[2],
                          colors[0],
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),

            // Inner Core Shadow & Depth Overlay
            Container(
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: RadialGradient(
                  center: const Alignment(-0.2, -0.3),
                  radius: 0.85,
                  colors: [
                    Colors.white.withValues(alpha: 0.35),
                    Colors.transparent,
                    Colors.black.withValues(alpha: 0.6),
                  ],
                ),
              ),
            ),

            // Gloss Reflection Highlight
            Positioned(
              top: 8,
              left: 18,
              child: Container(
                width: 38,
                height: 18,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(20),
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [
                      Colors.white.withValues(alpha: 0.65),
                      Colors.white.withValues(alpha: 0.05),
                    ],
                  ),
                ),
              ),
            ),

            // Equalizer Sound Wave Bars when active
            if (isListening || isSpeaking)
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(5, (index) {
                  return _WaveBar(
                    index: index,
                    baseHeight: 10 + (index % 3 * 7.0),
                    color: isSpeaking ? const Color(0xFF00FF87) : Colors.white,
                  );
                }),
              ),
          ],
        ),
      ),
    );
  }
}

class _WaveBar extends StatefulWidget {
  final int index;
  final double baseHeight;
  final Color color;

  const _WaveBar({
    Key? key,
    required this.index,
    required this.baseHeight,
    this.color = Colors.white,
  }) : super(key: key);

  @override
  __WaveBarState createState() => __WaveBarState();
}

class __WaveBarState extends State<_WaveBar> with SingleTickerProviderStateMixin {
  late AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: Duration(milliseconds: 350 + (widget.index * 120)),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, child) {
        return Container(
          margin: const EdgeInsets.symmetric(horizontal: 2.5),
          width: 3.5,
          height: widget.baseHeight + (_controller.value * 16),
          decoration: BoxDecoration(
            color: widget.color.withValues(alpha: 0.9),
            borderRadius: BorderRadius.circular(3),
            boxShadow: [
              BoxShadow(
                color: widget.color.withValues(alpha: 0.6),
                blurRadius: 4,
              ),
            ],
          ),
        );
      },
    );
  }
}
