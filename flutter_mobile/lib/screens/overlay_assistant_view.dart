import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_overlay_window/flutter_overlay_window.dart';
import '../widgets/orb_widget.dart';
import '../widgets/vrm_avatar_widget.dart';

class OverlayAssistantView extends StatefulWidget {
  const OverlayAssistantView({Key? key}) : super(key: key);

  @override
  State<OverlayAssistantView> createState() => _OverlayAssistantViewState();
}

class _OverlayAssistantViewState extends State<OverlayAssistantView>
    with SingleTickerProviderStateMixin {
  String _status = 'idle'; // 'idle', 'listening', 'thinking', 'speaking'
  String _avatarMode = 'vrm'; // 'vrm' or 'orb'
  String _emotion = 'neutral';
  String _feeling = 'professional';
  String? _gesture;
  int _gestureTriggerId = 0;
  bool _isSpeaking = false;
  double _lipSyncVolume = 0.0;

  late AnimationController _pulseController;
  late Animation<double> _pulseAnimation;

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1600),
    )..repeat(reverse: true);

    _pulseAnimation = Tween<double>(begin: 0.96, end: 1.04).animate(
      CurvedAnimation(parent: _pulseController, curve: Curves.easeInOut),
    );

    FlutterOverlayWindow.overlayListener.listen((event) {
      if (event != null) {
        try {
          final data = event is Map ? event : jsonDecode(event.toString());
          if (mounted) {
            setState(() {
              if (data['status'] != null) _status = data['status'];
              if (data['mode'] != null) _avatarMode = data['mode'];
              if (data['emotion'] != null) _emotion = data['emotion'];
              if (data['feeling'] != null) _feeling = data['feeling'];
              if (data['gesture'] != null) _gesture = data['gesture'].toString();
              if (data['gestureTriggerId'] is int) {
                _gestureTriggerId = data['gestureTriggerId'];
              }
              if (data['isSpeaking'] != null) _isSpeaking = data['isSpeaking'] == true;
              if (data['lipSyncVolume'] != null) {
                _lipSyncVolume = (data['lipSyncVolume'] as num).toDouble();
              }
            });
          }
        } catch (e) {
          debugPrint("Overlay event decode error: $e");
        }
      }
    });
  }

  @override
  void dispose() {
    _pulseController.dispose();
    super.dispose();
  }

  void _onTapAssistant() async {
    try {
      await FlutterOverlayWindow.shareData(jsonEncode({
        'action': 'voice_trigger'
      }));
    } catch (e) {
      debugPrint("Error sharing voice trigger from overlay: $e");
    }
  }

  void _onToggleMode() async {
    final nextMode = _avatarMode == 'vrm' ? 'orb' : 'vrm';
    setState(() {
      _avatarMode = nextMode;
    });
    try {
      await FlutterOverlayWindow.shareData(jsonEncode({
        'action': 'toggle_mode',
        'mode': nextMode,
      }));
    } catch (e) {
      debugPrint("Error toggling mode from overlay: $e");
    }
  }

  void _onClose() async {
    try {
      await FlutterOverlayWindow.closeOverlay();
    } catch (e) {
      debugPrint("Error closing overlay: $e");
    }
  }

  OrbState _getOrbState() {
    switch (_status) {
      case 'listening':
        return OrbState.listening;
      case 'thinking':
        return OrbState.thinking;
      case 'speaking':
        return OrbState.speaking;
      default:
        return OrbState.idle;
    }
  }

  Color _getStatusGlowColor() {
    switch (_status) {
      case 'listening':
        return const Color(0xFF00F2FE);
      case 'thinking':
        return const Color(0xFF9B51E0);
      case 'speaking':
        return const Color(0xFFFF007F);
      default:
        return const Color(0xFF00FF87);
    }
  }

  @override
  Widget build(BuildContext context) {
    final glowColor = _getStatusGlowColor();

    return Material(
      color: Colors.transparent,
      child: Center(
        child: ScaleTransition(
          scale: _pulseAnimation,
          child: Container(
            width: 190,
            height: 220,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(28),
              gradient: RadialGradient(
                center: Alignment.center,
                radius: 0.95,
                colors: [
                  const Color(0xFF1E293B).withValues(alpha: 0.92),
                  const Color(0xFF0F172A).withValues(alpha: 0.98),
                ],
              ),
              boxShadow: [
                BoxShadow(
                  color: glowColor.withValues(alpha: _status == 'idle' ? 0.35 : 0.6),
                  blurRadius: 28,
                  spreadRadius: _status == 'idle' ? 2 : 5,
                ),
              ],
              border: Border.all(
                color: glowColor.withValues(alpha: 0.7),
                width: 1.8,
              ),
            ),
            child: Stack(
              alignment: Alignment.center,
              children: [
                // Display VRM 3D Avatar or Siri Globe based on mode
                Positioned.fill(
                  top: 36,
                  bottom: 30,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 10),
                    child: _avatarMode == 'vrm'
                        ? ClipRRect(
                            borderRadius: BorderRadius.circular(20),
                            child: VRMAvatarWidget(
                              isSpeaking: _isSpeaking || _status == 'speaking',
                              isListening: _status == 'listening',
                              isThinking: _status == 'thinking',
                              emotion: _emotion,
                              feeling: _feeling,
                              lipSyncVolume: _lipSyncVolume,
                              framing: 'bust',
                              gesture: _gesture,
                              gestureTriggerId: _gestureTriggerId,
                              onTap: _onTapAssistant,
                            ),
                          )
                        : OrbWidget(
                            state: _getOrbState(),
                            onTap: _onTapAssistant,
                          ),
                  ),
                ),

                // Top Control Bar: Mode Toggle & Close Button
                Positioned(
                  top: 8,
                  left: 12,
                  right: 12,
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      // Mode Switcher (VRM vs Orb)
                      GestureDetector(
                        onTap: _onToggleMode,
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                          decoration: BoxDecoration(
                            color: Colors.black.withValues(alpha: 0.7),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: Colors.white24, width: 0.8),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                _avatarMode == 'vrm' ? Icons.face_3_rounded : Icons.blur_on_rounded,
                                size: 14,
                                color: const Color(0xFF00F2FE),
                              ),
                              const SizedBox(width: 4),
                              Text(
                                _avatarMode.toUpperCase(),
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 9,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),

                      // Dismiss X button
                      GestureDetector(
                        onTap: _onClose,
                        child: Container(
                          width: 24,
                          height: 24,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: Colors.black87,
                            border: Border.all(color: Colors.white30, width: 1),
                          ),
                          child: const Icon(
                            Icons.close_rounded,
                            color: Colors.white70,
                            size: 14,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),

                // Bottom Status indicator pill
                Positioned(
                  bottom: 8,
                  child: GestureDetector(
                    onTap: _onTapAssistant,
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                      decoration: BoxDecoration(
                        color: Colors.black.withValues(alpha: 0.85),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(
                          color: glowColor.withValues(alpha: 0.8),
                          width: 1,
                        ),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Container(
                            width: 6,
                            height: 6,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: glowColor,
                            ),
                          ),
                          const SizedBox(width: 6),
                          Text(
                            _status.toUpperCase(),
                            style: TextStyle(
                              color: glowColor,
                              fontSize: 9,
                              fontWeight: FontWeight.bold,
                              letterSpacing: 1.0,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
