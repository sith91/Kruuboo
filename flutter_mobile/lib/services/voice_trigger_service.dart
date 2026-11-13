import 'dart:async';
import 'package:speech_to_text/speech_to_text.dart' as stt;
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_recognition_error.dart';

/// Service that listens for a wake-word ("Kruuboo" / custom name)
/// ONLY when Voice Activation (Wake Word) is enabled in Settings, and pauses
/// automatically whenever active voice recording or TTS playback is in progress.
class VoiceTriggerService {
  VoiceTriggerService._internal();
  static final VoiceTriggerService _instance = VoiceTriggerService._internal();
  factory VoiceTriggerService() => _instance;

  final stt.SpeechToText _speech = stt.SpeechToText();
  final StreamController<void> _wakeWordController = StreamController<void>.broadcast();
  Stream<void> get onWakeWordDetected => _wakeWordController.stream;

  bool _initialized = false;
  bool _enabled = false;
  bool _listening = false;
  bool _pausedForActiveSession = false;
  String _wakeWord = "kruuboo";

  bool get isEnabled => _enabled;

  void setWakeWord(String name) {
    final trimmed = name.trim().toLowerCase();
    if (trimmed.isNotEmpty) {
      _wakeWord = trimmed;
    }
  }

  /// Enable or disable wake-word listening based on user Settings.
  Future<void> setEnabled(bool enabled) async {
    _enabled = enabled;
    if (!_enabled) {
      await stopListening();
      return;
    }
    if (!_pausedForActiveSession) {
      await init();
    }
  }

  /// Initialise the SpeechToText engine only when enabled.
  Future<void> init() async {
    if (!_enabled || _pausedForActiveSession) return;
    if (!_initialized) {
      _initialized = await _speech.initialize(
        onStatus: _statusListener,
        onError: _errorListener,
      );
    }
    if (!_initialized) return;
    await startListening();
  }

  /// Temporarily release the microphone while MainScreen is recording or speaking.
  Future<void> pauseForActiveSession() async {
    _pausedForActiveSession = true;
    await stopListening();
  }

  /// Resume wake-word listening after MainScreen finishes recording/speaking.
  Future<void> resumeAfterActiveSession() async {
    _pausedForActiveSession = false;
    if (_enabled) {
      await Future.delayed(const Duration(milliseconds: 400));
      if (_enabled && !_pausedForActiveSession) {
        await startListening();
      }
    }
  }

  Future<void> startListening() async {
    if (!_enabled || _pausedForActiveSession || _listening) return;
    if (!_initialized) {
      await init();
      return;
    }
    _listening = true;
    await _speech.listen(
      onResult: _resultListener,
      listenMode: stt.ListenMode.confirmation,
      partialResults: true,
      cancelOnError: true,
    );
  }

  Future<void> stopListening() async {
    if (!_listening && !_speech.isListening) return;
    _listening = false;
    try {
      await _speech.stop();
    } catch (_) {}
  }

  void _resultListener(SpeechRecognitionResult result) {
    if (!_enabled || _pausedForActiveSession) return;
    final words = result.recognizedWords.toLowerCase();
    if (words.contains(_wakeWord) ||
        words.contains("kruboo") ||
        words.contains("kruuboo")) {
      _wakeWordController.add(null);
      pauseForActiveSession();
    }
  }

  void _statusListener(String status) {
    if (status == 'notListening' && _listening && _enabled && !_pausedForActiveSession) {
      _listening = false;
      Future.delayed(const Duration(milliseconds: 500), () {
        if (_enabled && !_pausedForActiveSession) {
          startListening();
        }
      });
    }
  }

  void _errorListener(SpeechRecognitionError error) {
    _listening = false;
    if (_enabled && !_pausedForActiveSession) {
      Future.delayed(const Duration(seconds: 2), () {
        if (_enabled && !_pausedForActiveSession) {
          startListening();
        }
      });
    }
  }

  void dispose() {
    _enabled = false;
    _wakeWordController.close();
    _speech.stop();
  }
}
