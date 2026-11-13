import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart'; // MethodChannel & Clipboard
import 'package:record/record.dart';
import 'package:path_provider/path_provider.dart';
import 'package:audioplayers/audioplayers.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:speech_to_text/speech_to_text.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'theme/app_theme.dart';
import 'widgets/orb_widget.dart';
import 'widgets/glass_container.dart';
import 'services/api_service.dart';
import 'screens/plugin_screen.dart';
import 'screens/conversation_screen.dart';
import 'screens/llm_config_screen.dart';
import 'services/voice_trigger_service.dart';
import 'services/llm_config_service.dart';
import 'screens/chat_history_screen.dart';
import 'package:image_picker/image_picker.dart';
import 'package:flutter_overlay_window/flutter_overlay_window.dart';
import 'widgets/vrm_avatar_widget.dart';
import 'services/overlay_service.dart';
import 'screens/overlay_assistant_view.dart';
import 'screens/settings_screen.dart';

@pragma("vm:entry-point")
void overlayMain() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(
    const MaterialApp(
      debugShowCheckedModeBanner: false,
      home: OverlayAssistantView(),
    ),
  );
}

void main() {
  runApp(const AssistantApp());
}

class AssistantApp extends StatefulWidget {
  const AssistantApp({Key? key}) : super(key: key);

  @override
  _AssistantAppState createState() => _AssistantAppState();
}

class _AssistantAppState extends State<AssistantApp> {
  final VoiceTriggerService _voiceService = VoiceTriggerService();
  StreamSubscription? _wakeSub;
  final GlobalKey<_MainScreenState> _mainScreenKey = GlobalKey<_MainScreenState>();

  @override
  void initState() {
    super.initState();
    _initVoice();
  }

  Future<void> _initVoice() async {
    final prefs = await SharedPreferences.getInstance();
    final enabled = prefs.getBool('background_listening') ?? false;
    final assistantName = prefs.getString('assistant_name') ?? 'Kruuboo';
    _voiceService.setWakeWord(assistantName);
    _wakeSub = _voiceService.onWakeWordDetected.listen((_) {
      _mainScreenKey.currentState?.triggerVoiceFromWakeWord();
    });
    if (enabled) {
      await _voiceService.setEnabled(true);
    }
  }

  @override
  void dispose() {
    _wakeSub?.cancel();
    _voiceService.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Kruuboo',
      theme: AppTheme.darkTheme,
      home: MainScreen(key: _mainScreenKey),
      routes: {
        '/plugins': (context) => const PluginScreen(),
        '/conversation': (context) => const ConversationScreen(),
        '/llm-config': (context) => const LLMConfigScreen(),
      },
      debugShowCheckedModeBanner: false,
    );
  }
}

class MainScreen extends StatefulWidget {
  const MainScreen({Key? key}) : super(key: key);

  @override
  _MainScreenState createState() => _MainScreenState();
}

class _MainScreenState extends State<MainScreen> {
  final TextEditingController _controller = TextEditingController();
  final ScrollController _chatScrollController = ScrollController();
  final List<Map<String, dynamic>> _messages = [];
  final List<Map<String, dynamic>> _chatHistory = [
    {"id": "1", "title": "Current Session"}
  ];
  String _activeChatId = "1";
  String _sessionChatId = DateTime.now().millisecondsSinceEpoch.toString();

  bool _isLoading = false;
  bool _showChat = false;
  bool _backendConnected = false;
  bool _isCheckingBackend = true;
  OrbState _orbState = OrbState.idle;

  // Live voice transcript & caption state
  String _liveTranscript = "";
  String _lastVoiceReply = "";

  final ApiService _apiService = ApiService();
  final AudioRecorder _recorder = AudioRecorder();
  final AudioPlayer _audioPlayer = AudioPlayer();
  final FlutterTts _flutterTts = FlutterTts();
  final SpeechToText _speechToText = SpeechToText();
  bool _speechEnabled = false;

  // Configuration
  String _assistantName = "Kruuboo";
  String _language = "English";
  String _llmProvider = "Local";
  String _llmModel = "gemma-litert";
  String _apiKey = "";
  String _sttProvider = "local";
  bool _webSearchEnabled = true;
  bool _backgroundListening = false;
  int _selectedIndex = 0;
  String _avatarMode = "vrm"; // 'vrm', 'globe', or 'orb'
  String _vrmDisplayMode = "orb"; // 'orb' or 'full'
  double _avatarScale = 1.0; // 0.5 .. 2.0
  String _currentEmotion = "neutral";
  String _currentFeeling = "siri";
  String? _customVrmUrl;
  String? _currentGesture;
  int _gestureTriggerId = 0;
  bool _isSpeaking = false;
  double _lipSyncVolume = 0.0;
  Timer? _lipSyncTimer;
  final OverlayService _overlayService = OverlayService();
  StreamSubscription? _overlaySub;

  Process? _pythonProcess;
  StreamSubscription? _wsSubscription;
  String? _pendingImageBase64;

  void triggerVoiceFromWakeWord() {
    if (!mounted) return;
    if (_orbState != OrbState.listening) {
      _startRecording();
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_chatScrollController.hasClients) {
        _chatScrollController.animateTo(
          _chatScrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 280),
          curve: Curves.easeOutCubic,
        );
      }
    });
  }

  Future<void> _captureImage({
    ImageSource source = ImageSource.camera,
    String? triggerAction,
    bool isVoice = false,
  }) async {
    final picker = ImagePicker();
    try {
      final XFile? image = await picker.pickImage(
        source: source,
        maxWidth: 800,
        maxHeight: 600,
        imageQuality: 85,
      );
      if (image != null) {
        final bytes = await image.readAsBytes();
        final base64Img = base64Encode(bytes);
        setState(() {
          _pendingImageBase64 = base64Img;
          _showChat = true;
          _selectedIndex = 1;
        });
        if (triggerAction != null) {
          if (triggerAction == 'visual_interpreter') {
            _sendMessage("", isVoice: isVoice);
          } else if (triggerAction == 'object_recognition') {
            final prefs = await SharedPreferences.getInstance();
            final mode = prefs.getString('object_recognition_mode') ?? 'cloud';
            if (mode == 'local') {
              setState(() {
                _isLoading = true;
                if (isVoice) _orbState = OrbState.thinking;
              });
              try {
                final String detected = await _backendChannel.invokeMethod<String>(
                        'detectObjects', {'image': base64Img}) ??
                    "No objects detected.";
                setState(() {
                  _messages.add({"role": "user", "content": "[Local Object Detection]"});
                  _messages.add({"role": "assistant", "content": detected});
                  _isLoading = false;
                  if (isVoice) {
                    _orbState = OrbState.speaking;
                    _speak(detected);
                  } else {
                    _orbState = OrbState.idle;
                  }
                  _pendingImageBase64 = null;
                });
                _scrollToBottom();
              } catch (e) {
                debugPrint("Local detection failed: $e");
                setState(() {
                  _isLoading = false;
                  _orbState = OrbState.idle;
                });
              }
            } else {
              _sendMessage("Identify and list the objects you see in this image.", isVoice: isVoice);
            }
          }
        }
      }
    } catch (e) {
      debugPrint("Failed to snap photo: $e");
    }
  }

  Widget _buildImagePreviewThumbnail() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
      alignment: Alignment.centerLeft,
      child: Stack(
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(10),
            child: Image.memory(
              base64Decode(_pendingImageBase64!),
              width: 68,
              height: 68,
              fit: BoxFit.cover,
            ),
          ),
          Positioned(
            right: 2,
            top: 2,
            child: GestureDetector(
              onTap: () => setState(() => _pendingImageBase64 = null),
              child: Container(
                decoration: const BoxDecoration(
                  color: Colors.black87,
                  shape: BoxShape.circle,
                ),
                padding: const EdgeInsets.all(3),
                child: const Icon(Icons.close, size: 12, color: Colors.white),
              ),
            ),
          ),
        ],
      ),
    );
  }

  @override
  void initState() {
    super.initState();
    _loadSettings();
    if (!Platform.environment.containsKey('FLUTTER_TEST')) {
      _startPythonBackend();
    }
    _initTts();
    _initOverlayListener();
  }

  void _initOverlayListener() {
    _overlaySub = FlutterOverlayWindow.overlayListener.listen((event) {
      if (event != null) {
        try {
          final data = event is Map ? event : jsonDecode(event.toString());
          if (data['action'] == 'voice_trigger') {
            _handleOrbTap();
          } else if (data['action'] == 'toggle_mode') {
            final String newMode = data['mode'] ?? (_avatarMode == 'vrm' ? 'globe' : 'vrm');
            setState(() {
              _avatarMode = newMode;
            });
            SharedPreferences.getInstance().then((prefs) {
              prefs.setString('avatar_mode', newMode);
            });
            _overlayService.shareDataToOverlay({
              'mode': newMode,
              'status': _orbState.name,
              'isSpeaking': _isSpeaking,
              'emotion': _currentEmotion,
              'feeling': _currentFeeling,
            });
          }
        } catch (e) {
          debugPrint("Overlay event error: $e");
        }
      }
    });
  }

  void _loadSettings() async {
    final prefs = await SharedPreferences.getInstance();
    final configService = LLMConfigService();
    final config = await configService.loadConfig();
    if (!mounted) return;
    setState(() {
      _assistantName = prefs.getString('assistant_name') ?? 'Kruuboo';
      _language = prefs.getString('language') ?? 'English';
      _sttProvider = prefs.getString('stt_engine') ?? 'local';
      _webSearchEnabled = prefs.getBool('web_search') ?? true;
      _avatarMode = prefs.getString('avatar_mode') ?? 'vrm';
      _vrmDisplayMode = prefs.getString('vrm_display_mode') ?? 'orb';
      _avatarScale = (prefs.getDouble('avatar_scale') ?? 1.0).clamp(0.5, 2.0);
      _currentFeeling = prefs.getString('feeling') ?? 'siri';
      _backgroundListening = prefs.getBool('background_listening') ?? false;
      if (config != null) {
        final validProviders = [
          "OpenAI",
          "Claude",
          "Deepseek",
          "Gemini",
          "Grok",
          "Kimi",
          "Groq",
          "OpenRouter",
          "Mistral",
          "Custom",
          "Local"
        ];
        _llmProvider = validProviders.firstWhere(
          (e) => e.toLowerCase() == config.provider.toLowerCase(),
          orElse: () => "Local",
        );
        _llmModel = config.model;
        _apiKey = config.apiKey;
      }
    });
    _updateTtsLanguage();
    VoiceTriggerService().setWakeWord(_assistantName);
    VoiceTriggerService().setEnabled(_backgroundListening);
    _updateBackgroundListening(_backgroundListening);
    _refreshCustomVrmState();
  }

  Future<void> _refreshCustomVrmState() async {
    try {
      final info = await _apiService.getVRMInfo();
      final hasCustom = info['has_custom'] == true;
      if (mounted) {
        setState(() {
          _customVrmUrl = hasCustom
              ? '${_apiService.baseUrl}/avatar_vrm?t=${DateTime.now().millisecondsSinceEpoch}'
              : null;
        });
      }
    } catch (_) {}
  }

  void _applySemanticAvatarExpressionAndGesture(String text) {
    final lower = text.toLowerCase();
    String emotion = 'neutral';
    String? gesture;

    if (RegExp(r'\b(hello|hi|hey|welcome|good morning|good evening|greetings)\b').hasMatch(lower)) {
      emotion = 'happy';
      gesture = 'wave';
    } else if (RegExp(r'\b(thank you|thanks|appreciate|grateful|love|glad to help|happy to help)\b')
        .hasMatch(lower)) {
      emotion = 'happy';
      gesture = 'heart';
    } else if (RegExp(r'\b(yes|sure|certainly|absolutely|of course|definitely|got it)\b')
        .hasMatch(lower)) {
      emotion = 'happy';
      gesture = 'nod';
    } else if (RegExp(r'\b(sorry|apologize|unfortunately|cannot|error|failed|unable)\b')
        .hasMatch(lower)) {
      emotion = 'sad';
    } else if (RegExp(r'\b(wow|amazing|incredible|interesting|surprising)\b').hasMatch(lower)) {
      emotion = 'surprised';
    } else if (RegExp(r'\b(hmm|let me think|analyzing|considering)\b').hasMatch(lower)) {
      emotion = 'thinking';
      gesture = 'thinking';
    }

    _applyAvatarState(emotion, gesture);
  }

  void _applyAvatarState(String emotion, String? gesture) {
    setState(() {
      _currentEmotion = emotion;
      if (gesture != null) {
        _currentGesture = gesture;
        _gestureTriggerId++;
      }
    });
    _overlayService.shareDataToOverlay({
      'emotion': emotion,
      if (gesture != null) 'gesture': gesture,
      if (gesture != null) 'gestureTriggerId': _gestureTriggerId,
    });
  }

  void _updateBackgroundListening(bool enabled) async {
    if (Platform.isAndroid) {
      try {
        await _backendChannel.invokeMethod('enableBackgroundListening', {'enabled': enabled});
      } catch (e) {
        debugPrint("[Backend] Failed to update background listening: $e");
      }
    }
  }

  void _initWebSocket() {
    _wsSubscription?.cancel();
    _wsSubscription = _apiService.getWebSocketStream().listen((data) {
      try {
        final event = json.decode(data);
        if (event['type'] == 'embodiment') {
          _handleEmbodimentEvent(Map<String, dynamic>.from(event['payload'] ?? event));
        } else if (event['type'] == 'message') {
          final role = event['role'];
          final content = event['content'];

          if (_messages.isNotEmpty && _messages.last['content'] == content) {
            return;
          }

          setState(() {
            _messages.add({"role": role, "content": content});
          });
          _scrollToBottom();
        }
      } catch (e) {
        debugPrint("WS Error: $e");
      }
    }, onError: (err) {
      debugPrint("WS Connection Error: $err");
      Future.delayed(const Duration(seconds: 5), _initWebSocket);
    });
  }

  // Embodiment API: an external brain (e.g. Claude Desktop through
  // python_backend/mcp_server.py) drives this avatar via POST /embodiment/event.
  static const _embodimentGestures = {'wave', 'nod', 'heart', 'thinking'};
  static const _embodimentExpressions = {'happy', 'sad', 'angry', 'surprised', 'relaxed', 'neutral'};

  void _handleEmbodimentEvent(Map<String, dynamic> p) {
    if (!mounted) return;
    final expression = p['expression'] as String?;
    final gesture = p['gesture'] as String?;
    final validExpression = _embodimentExpressions.contains(expression);
    final validGesture = _embodimentGestures.contains(gesture);
    if (validExpression || validGesture) {
      _applyAvatarState(validExpression ? expression! : _currentEmotion, validGesture ? gesture : null);
    }

    final speak = p['speak'];
    if (speak is String && speak.trim().isNotEmpty) {
      _speak(speak);
      return;
    }
    switch (p['state']) {
      case 'thinking':
        setState(() => _orbState = OrbState.thinking);
        break;
      case 'listening':
        setState(() => _orbState = OrbState.listening);
        break;
      case 'idle':
        setState(() => _orbState = OrbState.idle);
        break;
    }
  }

  void _initTts() async {
    await _flutterTts.setSpeechRate(0.5);
    await _flutterTts.setVolume(1.0);
    await _flutterTts.setPitch(1.0);
    _updateTtsLanguage();
  }

  void _updateTtsLanguage() async {
    if (_language == "English") {
      await _flutterTts.setLanguage("en-US");
    } else if (_language == "Sinhala") {
      await _flutterTts.setLanguage("si-LK");
    } else if (_language == "Tamil") {
      await _flutterTts.setLanguage("ta-IN");
    }
  }

  static const _backendChannel = MethodChannel('com.kruuboo/backend');

  void _startPythonBackend() async {
    if (Platform.isAndroid) {
      try {
        final dynamic result = await _backendChannel.invokeMethod('startBackend');
        debugPrint("[Backend] Android service result: $result");
        int port = 8000;
        if (result is int && result > 0) {
          port = result;
        } else {
          try {
            final dynamic p = await _backendChannel.invokeMethod('getBackendPort');
            if (p is int && p > 0) port = p;
          } catch (_) {}
        }
        await _apiService.setPort(port);
        _waitForBackendReady(port);
      } on MissingPluginException {
        debugPrint("[Backend] MethodChannel not available — checking configured API URL");
        _waitForBackendReady(8000);
      } catch (e) {
        debugPrint("[Backend] Failed to start Android service: $e");
        _waitForBackendReady(8000);
      }
    } else {
      try {
        _pythonProcess = await Process.start(
          'python3',
          ['main.py'],
          workingDirectory: '../python_backend',
        );
        _pythonProcess?.stdout.transform(utf8.decoder).listen((d) => debugPrint("[Backend] $d"));
        _pythonProcess?.stderr.transform(utf8.decoder).listen((d) => debugPrint("[Backend ERR] $d"));
        _waitForBackendReady(8000);
      } catch (e) {
        debugPrint("[Backend] Could not start desktop process: $e");
        _waitForBackendReady(8000);
      }
    }
  }

  Future<void> _waitForBackendReady([int port = 8000]) async {
    if (!mounted) return;
    setState(() => _isCheckingBackend = true);
    for (int i = 0; i < 12; i++) {
      try {
        final res = await http
            .get(Uri.parse('${_apiService.baseUrl}/'))
            .timeout(const Duration(seconds: 1));
        if (res.statusCode == 200) {
          _initWebSocket();
          _refreshCustomVrmState();
          if (mounted) {
            setState(() {
              _backendConnected = true;
              _isCheckingBackend = false;
            });
          }
          return;
        }
      } catch (_) {}
      await Future.delayed(const Duration(seconds: 1));
    }
    if (mounted) {
      setState(() {
        _backendConnected = false;
        _isCheckingBackend = false;
      });
    }
  }

  @override
  void dispose() {
    _lipSyncTimer?.cancel();
    _overlaySub?.cancel();
    _pythonProcess?.kill();
    _wsSubscription?.cancel();
    _controller.dispose();
    _chatScrollController.dispose();
    _recorder.dispose();
    _audioPlayer.dispose();
    super.dispose();
  }

  Future<void> _handleOrbTap() async {
    if (_orbState == OrbState.listening) {
      _stopRecording();
    } else if (_orbState == OrbState.speaking) {
      _stopSpeaking();
    } else {
      _startRecording();
    }
  }

  void _startLipSyncModulation() {
    _lipSyncTimer?.cancel();
    double tick = 0;
    _lipSyncTimer = Timer.periodic(const Duration(milliseconds: 85), (_) {
      if (!_isSpeaking || !mounted) {
        _stopLipSyncModulation();
        return;
      }
      tick += 0.45;
      final vol = (0.35 + 0.30 * math.sin(tick) + 0.20 * math.cos(tick * 2.3)).clamp(0.05, 0.95);
      setState(() {
        _lipSyncVolume = vol;
      });
      _overlayService.shareDataToOverlay({
        'status': 'speaking',
        'isSpeaking': true,
        'lipSyncVolume': vol,
      });
    });
  }

  void _stopLipSyncModulation() {
    _lipSyncTimer?.cancel();
    _lipSyncTimer = null;
    if (mounted) {
      setState(() {
        _lipSyncVolume = 0.0;
      });
    }
  }

  Future<void> _stopSpeaking() async {
    await _flutterTts.stop();
    await _audioPlayer.stop();
    _stopLipSyncModulation();
    setState(() {
      _isSpeaking = false;
      _orbState = OrbState.idle;
    });
    _overlayService.shareDataToOverlay({'status': 'idle', 'mode': _avatarMode, 'isSpeaking': false});
    VoiceTriggerService().resumeAfterActiveSession();
  }

  Future<void> _startRecording() async {
    await VoiceTriggerService().pauseForActiveSession();
    _overlayService.shareDataToOverlay({'status': 'listening', 'mode': _avatarMode, 'isSpeaking': false});
    setState(() {
      _liveTranscript = "";
    });
    if (Platform.isAndroid) {
      if (!_speechEnabled) {
        _speechEnabled = await _speechToText.initialize(
          onError: (val) {
            debugPrint('STT Error: $val');
            if (mounted) setState(() => _orbState = OrbState.idle);
            VoiceTriggerService().resumeAfterActiveSession();
          },
          onStatus: (val) {
            debugPrint('STT Status: $val');
            if ((val == 'notListening' || val == 'done') &&
                _orbState == OrbState.listening &&
                mounted) {
              setState(() => _orbState = OrbState.idle);
            }
          },
        );
      }

      if (_speechEnabled) {
        setState(() {
          _orbState = OrbState.listening;
        });

        await _speechToText.listen(
          partialResults: true,
          onResult: (result) {
            if (!mounted) return;
            setState(() {
              _liveTranscript = result.recognizedWords;
            });
            if (result.finalResult && result.recognizedWords.trim().isNotEmpty) {
              final finalWords = result.recognizedWords.trim();
              setState(() => _liveTranscript = "");
              _sendMessage(finalWords, isVoice: true);
            }
          },
          localeId: _language == 'Sinhala'
              ? 'si-LK'
              : _language == 'Tamil'
                  ? 'ta-IN'
                  : 'en-US',
        );
      } else {
        VoiceTriggerService().resumeAfterActiveSession();
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text("Microphone permission or speech recognition unavailable.")),
          );
        }
      }
    } else {
      if (await _recorder.hasPermission()) {
        final dir = await getTemporaryDirectory();
        final path = '${dir.path}/voice_input.wav';

        const config = RecordConfig(encoder: AudioEncoder.wav);
        await _recorder.start(config, path: path);

        setState(() {
          _orbState = OrbState.listening;
        });
      } else {
        VoiceTriggerService().resumeAfterActiveSession();
      }
    }
  }

  Future<void> _stopRecording() async {
    if (Platform.isAndroid) {
      await _speechToText.stop();
      if (_liveTranscript.trim().isNotEmpty) {
        final spoken = _liveTranscript.trim();
        setState(() {
          _liveTranscript = "";
          _orbState = OrbState.thinking;
        });
        _sendMessage(spoken, isVoice: true);
      } else {
        setState(() {
          _orbState = OrbState.idle;
        });
        VoiceTriggerService().resumeAfterActiveSession();
      }
    } else {
      final path = await _recorder.stop();
      setState(() {
        _orbState = OrbState.thinking;
      });

      if (path != null) {
        final file = File(path);
        final transcription = await _apiService.transcribeAudio(
            file, _language, _sttProvider == 'whisper' ? _apiKey : null);

        if (transcription != null && transcription.isNotEmpty) {
          _sendMessage(transcription, isVoice: true);
        } else {
          setState(() => _orbState = OrbState.idle);
          VoiceTriggerService().resumeAfterActiveSession();
        }
      } else {
        setState(() => _orbState = OrbState.idle);
        VoiceTriggerService().resumeAfterActiveSession();
      }
    }
  }

  void _sendMessage(String text, {bool isVoice = false}) async {
    if (text.trim().isEmpty && _pendingImageBase64 == null) return;

    String queryText = text;
    if (queryText.isEmpty && _pendingImageBase64 != null) {
      queryText = "Describe this image";
    }

    String displayPrompt = queryText;
    final imagePayload = _pendingImageBase64;
    if (imagePayload != null) {
      displayPrompt = "[Sent an Image] $queryText";
    }

    setState(() {
      _messages.add({"role": "user", "content": displayPrompt});
      _isLoading = true;
      _orbState = OrbState.thinking;
      _pendingImageBase64 = null;
    });
    _controller.clear();
    _scrollToBottom();

    final response = await _apiService.sendQuery(
      query: queryText,
      isVoice: isVoice,
      language: _language,
      assistantName: _assistantName,
      llmProvider: _llmProvider,
      llmModel: _llmModel,
      apiKey: _apiKey,
      allowWebSearch: _webSearchEnabled,
      chatId: _sessionChatId,
      image: imagePayload,
    );

    if (response != null) {
      final botResponse = (response['response'] ?? '').toString();
      final action = response['action_taken'];
      _applySemanticAvatarExpressionAndGesture(botResponse);
      setState(() {
        _backendConnected = true;
        _messages.add({"role": "assistant", "content": botResponse});
        _lastVoiceReply = botResponse;
        if (isVoice) _orbState = OrbState.speaking;
      });
      _scrollToBottom();

      if (isVoice) {
        if (action == 'error' || botResponse.contains('⚠️') || botResponse.contains('Error 503')) {
          _speak(_getVoiceErrorSummary(botResponse));
        } else {
          _speak(botResponse);
        }
      }

      if (action == 'visual_interpreter') {
        Future.delayed(const Duration(milliseconds: 1000), () {
          _captureImage(triggerAction: 'visual_interpreter', isVoice: isVoice);
        });
      } else if (action == 'object_recognition') {
        Future.delayed(const Duration(milliseconds: 1000), () {
          _captureImage(triggerAction: 'object_recognition', isVoice: isVoice);
        });
      }
    } else {
      const errMsg = "Could not reach Kruuboo backend. Check Devices or Engine settings.";
      setState(() {
        _backendConnected = false;
        _messages.add({"role": "assistant", "content": errMsg});
        _lastVoiceReply = errMsg;
        _orbState = OrbState.idle;
      });
      if (isVoice) {
        VoiceTriggerService().resumeAfterActiveSession();
      }
      _scrollToBottom();
    }

    setState(() {
      _isLoading = false;
      if (!isVoice) _orbState = OrbState.idle;
    });
  }

  String _getVoiceErrorSummary(String text) {
    final lower = text.toLowerCase();
    if (lower.contains("503") ||
        lower.contains("high demand") ||
        lower.contains("overloaded") ||
        lower.contains("service busy")) {
      return "The AI servers are currently busy. Please try again in a moment, or switch to a local model in Settings.";
    }
    if (lower.contains("404") || lower.contains("not found")) {
      return "The selected model is unavailable. Please select another model in Settings.";
    }
    if (lower.contains("429") || lower.contains("rate limit")) {
      return "The rate limit was reached. Please wait a moment or switch models in Settings.";
    }
    if (lower.contains("402") || lower.contains("balance") || lower.contains("billing")) {
      return "Your API balance is exhausted. Please check Settings.";
    }
    if (lower.contains("401") ||
        lower.contains("403") ||
        lower.contains("api key") ||
        lower.contains("authentication")) {
      return "Please check your API key in Settings.";
    }
    if (lower.contains("offline") || lower.contains("connection refused")) {
      return "Could not connect to the local model server.";
    }
    return "Sorry, I encountered an issue connecting to the AI service.";
  }

  Future<void> _speak(String text) async {
    await VoiceTriggerService().pauseForActiveSession();
    setState(() {
      _isSpeaking = true;
      _orbState = OrbState.speaking;
    });
    _startLipSyncModulation();
    _overlayService.shareDataToOverlay({
      'status': 'speaking',
      'mode': _avatarMode,
      'isSpeaking': true,
      'emotion': _currentEmotion,
      'feeling': _currentFeeling,
    });

    final file = await _apiService.getTtsAudio(text, _language);
    if (file != null) {
      await _audioPlayer.play(DeviceFileSource(file.path));
      _audioPlayer.onPlayerComplete.first.then((_) {
        _stopLipSyncModulation();
        if (mounted) {
          setState(() {
            _isSpeaking = false;
            _orbState = OrbState.idle;
          });
        }
        _overlayService.shareDataToOverlay({'status': 'idle', 'isSpeaking': false});
        VoiceTriggerService().resumeAfterActiveSession();
      });
    } else {
      await _flutterTts.speak(text);
      _flutterTts.setCompletionHandler(() {
        _stopLipSyncModulation();
        if (mounted) {
          setState(() {
            _isSpeaking = false;
            _orbState = OrbState.idle;
          });
        }
        _overlayService.shareDataToOverlay({'status': 'idle', 'isSpeaking': false});
        VoiceTriggerService().resumeAfterActiveSession();
      });
    }
  }

  void _openSettings() {
    setState(() {
      _selectedIndex = 3;
    });
  }

  void _openHistory() {
    setState(() {
      _selectedIndex = 2;
    });
  }

  void _startNewChat() {
    setState(() {
      _sessionChatId = DateTime.now().millisecondsSinceEpoch.toString();
      _messages.clear();
      _lastVoiceReply = "";
    });
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text("Started a new conversation"),
        duration: Duration(seconds: 1),
      ),
    );
  }

  Widget _buildActiveTabBody() {
    if (_selectedIndex == 2) {
      return ChatHistoryScreen(
        apiService: _apiService,
        onResumeSession: (chatId, sessionMessages) {
          setState(() {
            _sessionChatId = chatId;
            _messages
              ..clear()
              ..addAll(sessionMessages);
            _showChat = true;
            _selectedIndex = 1;
          });
          _scrollToBottom();
        },
      );
    }
    if (_selectedIndex == 3) {
      return SettingsScreen(
        apiService: _apiService,
        onSettingsSaved: () {
          _loadSettings();
          _waitForBackendReady();
        },
      );
    }
    return Column(
      children: [
        _buildHeader(),
        Expanded(
          child: (_selectedIndex == 1 || _showChat) ? _buildChatView() : _buildOrbView(),
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final isMobileWidth = MediaQuery.of(context).size.width <= 700;

    return PopScope(
      canPop: _selectedIndex == 0 && !_showChat,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) {
          setState(() {
            _selectedIndex = 0;
            _showChat = false;
          });
        }
      },
      child: Scaffold(
        backgroundColor: AppTheme.background,
        bottomNavigationBar: isMobileWidth
            ? Container(
                decoration: const BoxDecoration(
                  border: Border(top: BorderSide(color: AppTheme.border, width: 0.5)),
                ),
                child: BottomNavigationBar(
                  type: BottomNavigationBarType.fixed,
                  backgroundColor: const Color(0xFF0A0A0E),
                  selectedItemColor: const Color(0xFF6B4CFF),
                  unselectedItemColor: AppTheme.textDim,
                  selectedFontSize: 11,
                  unselectedFontSize: 11,
                  currentIndex: _selectedIndex,
                  onTap: (index) {
                    setState(() {
                      _selectedIndex = index;
                      _showChat = (index == 1);
                    });
                    if (index == 1) {
                      _scrollToBottom();
                    }
                  },
                  items: const [
                    BottomNavigationBarItem(
                      icon: Icon(Icons.auto_awesome_rounded),
                      label: 'Assistant',
                    ),
                    BottomNavigationBarItem(
                      icon: Icon(Icons.chat_bubble_outline_rounded),
                      label: 'Chat',
                    ),
                    BottomNavigationBarItem(
                      icon: Icon(Icons.history_rounded),
                      label: 'History',
                    ),
                    BottomNavigationBarItem(
                      icon: Icon(Icons.tune_rounded),
                      label: 'Settings',
                    ),
                  ],
                ),
              )
            : null,
        body: SafeArea(
          child: Row(
            children: [
              if (!isMobileWidth)
                Container(
                  width: 240,
                  decoration: const BoxDecoration(
                    border: Border(right: BorderSide(color: AppTheme.border, width: 0.5)),
                  ),
                  child: _buildSidebar(),
                ),
              Expanded(
                child: _buildActiveTabBody(),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildHeader() {
    return Container(
      height: 56,
      padding: const EdgeInsets.symmetric(horizontal: 14),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: AppTheme.border, width: 0.4)),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          if (_showChat)
            IconButton(
              tooltip: "Back to Assistant",
              icon: const Icon(Icons.arrow_back_ios_new, size: 18),
              onPressed: () => setState(() {
                _showChat = false;
                _selectedIndex = 0;
              }),
            )
          else
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                IconButton(
                  tooltip: _avatarMode == 'vrm'
                      ? "Switch to Glowing Orb"
                      : "Switch to 3D VRM Avatar",
                  icon: Icon(
                    _avatarMode == 'vrm' ? Icons.face_3_rounded : Icons.blur_on_rounded,
                    color: _avatarMode == 'vrm' ? const Color(0xFF00F2FE) : AppTheme.textDim,
                    size: 21,
                  ),
                  onPressed: () async {
                    final newMode = _avatarMode == 'vrm' ? 'globe' : 'vrm';
                    final prefs = await SharedPreferences.getInstance();
                    await prefs.setString('avatar_mode', newMode);
                    setState(() {
                      _avatarMode = newMode;
                    });
                    _overlayService.shareDataToOverlay({'mode': newMode});
                  },
                ),
                IconButton(
                  tooltip: "Launch Floating Assistant",
                  icon: const Icon(
                    Icons.picture_in_picture_alt_rounded,
                    color: Color(0xFF6B4CFF),
                    size: 20,
                  ),
                  onPressed: () async {
                    final success = await _overlayService.showFloatingOverlay();
                    if (!success && mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          content: Text("Overlay permission is required to display over other apps."),
                        ),
                      );
                    }
                  },
                ),
              ],
            ),
          Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(
                _showChat ? "CONVERSATION" : _assistantName.toUpperCase(),
                style: GoogleFonts.inter(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 2,
                  color: Colors.white,
                ),
              ),
              const SizedBox(height: 2),
              GestureDetector(
                onTap: _openSettings,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 6,
                      height: 6,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: _backendConnected
                            ? const Color(0xFF00FF87)
                            : (_isCheckingBackend
                                ? const Color(0xFFFFB800)
                                : Colors.redAccent),
                      ),
                    ),
                    const SizedBox(width: 5),
                    Text(
                      _backendConnected
                          ? _llmModel.toUpperCase()
                          : (_isCheckingBackend ? "CONNECTING..." : "OFFLINE · TAP TO PAIR"),
                      style: GoogleFonts.inter(
                        fontSize: 9,
                        fontWeight: FontWeight.w600,
                        letterSpacing: 0.8,
                        color: AppTheme.textDim,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          if (_showChat)
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                IconButton(
                  tooltip: "New Conversation",
                  icon: const Icon(Icons.add_comment_outlined, size: 19, color: Colors.white70),
                  onPressed: _startNewChat,
                ),
                IconButton(
                  tooltip: "Chat History",
                  icon: const Icon(Icons.history_rounded, size: 20, color: AppTheme.textDim),
                  onPressed: _openHistory,
                ),
              ],
            )
          else
            IconButton(
              tooltip: "Preferences",
              icon: const Icon(Icons.tune_rounded, size: 20, color: AppTheme.textDim),
              onPressed: _openSettings,
            ),
        ],
      ),
    );
  }

  Widget _buildSidebar() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 24),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                "CHATS",
                style: GoogleFonts.inter(
                    fontSize: 11,
                    fontWeight: FontWeight.bold,
                    color: AppTheme.textDim,
                    letterSpacing: 1.5),
              ),
              IconButton(
                icon: const Icon(Icons.add_rounded, size: 18, color: Colors.white70),
                onPressed: _startNewChat,
              ),
            ],
          ),
        ),
        const SizedBox(height: 8),
        Expanded(
          child: ListView.builder(
            itemCount: _chatHistory.length,
            itemBuilder: (context, index) {
              final chat = _chatHistory[index];
              final isActive = chat['id'] == _activeChatId;
              return Container(
                margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 2),
                decoration: BoxDecoration(
                  color: isActive ? AppTheme.surfaceHover : Colors.transparent,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(
                      color: isActive ? AppTheme.accent.withOpacity(0.2) : Colors.transparent),
                ),
                child: ListTile(
                  dense: true,
                  leading: const Icon(Icons.chat_outlined, size: 16),
                  title: Text(chat['title'],
                      style: GoogleFonts.inter(
                          fontSize: 13, color: isActive ? AppTheme.text : AppTheme.textDim)),
                  onTap: () => setState(() {
                    _activeChatId = chat['id'];
                    _showChat = true;
                  }),
                ),
              );
            },
          ),
        ),
        _buildSidebarFooter(),
      ],
    );
  }

  Widget _buildSidebarFooter() {
    return Container(
      padding: const EdgeInsets.all(20),
      child: Column(
        children: [
          const Divider(color: AppTheme.border),
          const SizedBox(height: 6),
          InkWell(
            onTap: _openHistory,
            borderRadius: BorderRadius.circular(8),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 8),
              child: Row(
                children: [
                  const Icon(Icons.history_rounded, size: 16, color: AppTheme.textDim),
                  const SizedBox(width: 10),
                  Text('Chat History',
                      style: GoogleFonts.inter(fontSize: 12, color: AppTheme.textDim)),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildOrbView() {
    final bool isFullBody = _vrmDisplayMode == 'full';
    final double baseWidth = isFullBody ? 280.0 : 250.0;
    final double baseHeight = isFullBody ? 360.0 : 290.0;
    final double effectiveScale = _avatarScale.clamp(0.65, 1.35);

    return Center(
      key: ValueKey("$_avatarMode-$_vrmDisplayMode"),
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (_avatarMode == 'vrm')
              Container(
                width: baseWidth * effectiveScale,
                height: baseHeight * effectiveScale,
                decoration: BoxDecoration(
                  shape: isFullBody ? BoxShape.rectangle : BoxShape.circle,
                  borderRadius: isFullBody ? BorderRadius.circular(28) : null,
                  gradient: RadialGradient(
                    center: Alignment.center,
                    radius: 0.95,
                    colors: [
                      const Color(0xFF1E293B).withOpacity(0.65),
                      const Color(0xFF0F172A).withOpacity(0.92),
                    ],
                  ),
                  border: Border.all(
                    color: _orbState == OrbState.listening
                        ? const Color(0xFF00F2FE).withOpacity(0.85)
                        : _isSpeaking
                            ? const Color(0xFFFF007F).withOpacity(0.85)
                            : const Color(0xFF6B4CFF).withOpacity(0.35),
                    width: 1.6,
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: _orbState == OrbState.listening
                          ? const Color(0xFF00F2FE).withOpacity(0.35)
                          : _isSpeaking
                              ? const Color(0xFFFF007F).withOpacity(0.35)
                              : const Color(0xFF6B4CFF).withOpacity(0.18),
                      blurRadius: 32,
                      spreadRadius: 2,
                    ),
                  ],
                ),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(isFullBody ? 26 : 999),
                  child: VRMAvatarWidget(
                    isSpeaking: _isSpeaking,
                    isListening: _orbState == OrbState.listening,
                    isThinking: _orbState == OrbState.thinking,
                    emotion: _currentEmotion,
                    feeling: _currentFeeling,
                    lipSyncVolume: _lipSyncVolume,
                    framing: isFullBody ? 'full' : 'bust',
                    customModelUrl: _customVrmUrl,
                    gesture: _currentGesture,
                    gestureTriggerId: _gestureTriggerId,
                    onTap: _handleOrbTap,
                  ),
                ),
              )
            else
              Transform.scale(
                scale: effectiveScale,
                child: OrbWidget(
                  state: _orbState,
                  apiService: _apiService,
                  onTap: _handleOrbTap,
                  onLongPress: () => setState(() {
                    _showChat = true;
                    _selectedIndex = 1;
                  }),
                ),
              ),
            const SizedBox(height: 22),

            // Status / Tap-to-speak Pill
            GestureDetector(
              onTap: _handleOrbTap,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                decoration: BoxDecoration(
                  color: AppTheme.surface,
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(
                    color: _orbState == OrbState.listening
                        ? const Color(0xFF00F2FE)
                        : _isSpeaking
                            ? const Color(0xFFFF007F)
                            : AppTheme.border,
                  ),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      _orbState == OrbState.listening
                          ? Icons.graphic_eq_rounded
                          : _isSpeaking
                              ? Icons.volume_up_rounded
                              : Icons.mic_none_rounded,
                      size: 15,
                      color: _orbState == OrbState.listening
                          ? const Color(0xFF00F2FE)
                          : _isSpeaking
                              ? const Color(0xFFFF007F)
                              : const Color(0xFF6B4CFF),
                    ),
                    const SizedBox(width: 8),
                    Text(
                      _orbState == OrbState.listening
                          ? "LISTENING — TAP TO SEND"
                          : _orbState == OrbState.thinking
                              ? "THINKING..."
                              : _isSpeaking
                                  ? "SPEAKING — TAP TO STOP"
                                  : "TAP AVATAR TO SPEAK",
                      style: GoogleFonts.inter(
                        letterSpacing: 1.5,
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        color: Colors.white,
                      ),
                    ),
                  ],
                ),
              ),
            ),

            // Live Speech Partial Transcript Pill
            if (_liveTranscript.isNotEmpty) ...[
              const SizedBox(height: 14),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                decoration: BoxDecoration(
                  color: const Color(0xFF00F2FE).withOpacity(0.1),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: const Color(0xFF00F2FE).withOpacity(0.4)),
                ),
                child: Text(
                  '"$_liveTranscript"',
                  textAlign: TextAlign.center,
                  style: GoogleFonts.inter(
                    fontSize: 13,
                    fontStyle: FontStyle.italic,
                    color: Colors.white,
                  ),
                ),
              ),
            ],

            // Assistant Last Voice Reply Caption Card
            if (_lastVoiceReply.isNotEmpty && _liveTranscript.isEmpty) ...[
              const SizedBox(height: 16),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: const Color(0xFF1E293B).withOpacity(0.65),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: AppTheme.border),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          _assistantName.toUpperCase(),
                          style: GoogleFonts.inter(
                            fontSize: 10,
                            fontWeight: FontWeight.w700,
                            letterSpacing: 1.2,
                            color: const Color(0xFF6B4CFF),
                          ),
                        ),
                        Row(
                          children: [
                            GestureDetector(
                              onTap: () => setState(() {
                                _showChat = true;
                                _selectedIndex = 1;
                              }),
                              child: const Text(
                                "Open in Chat ➔",
                                style: TextStyle(
                                  fontSize: 11,
                                  color: Color(0xFF00F2FE),
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                            const SizedBox(width: 10),
                            GestureDetector(
                              onTap: () => setState(() => _lastVoiceReply = ""),
                              child: const Icon(Icons.close, size: 14, color: AppTheme.textDim),
                            ),
                          ],
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(
                      _lastVoiceReply,
                      maxLines: 4,
                      overflow: TextOverflow.ellipsis,
                      style: GoogleFonts.inter(
                        fontSize: 13,
                        color: Colors.white,
                        height: 1.45,
                      ),
                    ),
                  ],
                ),
              ),
            ],

            const SizedBox(height: 20),
            _buildQuickActions(),
          ],
        ),
      ),
    );
  }

  Widget _buildQuickActions() {
    final actions = [
      {
        "icon": Icons.chat_bubble_outline_rounded,
        "label": "Open Chat",
        "onTap": () => setState(() {
              _showChat = true;
              _selectedIndex = 1;
            }),
      },
      {
        "icon": Icons.camera_alt_outlined,
        "label": "Camera Vision",
        "onTap": () => _captureImage(
              source: ImageSource.camera,
              triggerAction: 'object_recognition',
              isVoice: true,
            ),
      },
      {
        "icon": Icons.photo_library_outlined,
        "label": "Analyze Photo",
        "onTap": () => _captureImage(
              source: ImageSource.gallery,
              triggerAction: 'visual_interpreter',
            ),
      },
      {
        "icon": Icons.wb_sunny_outlined,
        "label": "Daily Brief",
        "onTap": () {
          setState(() {
            _showChat = true;
            _selectedIndex = 1;
          });
          _sendMessage("Give me a concise summary of my schedule, unread emails, and weather today.");
        },
      },
    ];

    return Wrap(
      spacing: 8,
      runSpacing: 8,
      alignment: WrapAlignment.center,
      children: actions.map((item) {
        return InkWell(
          borderRadius: BorderRadius.circular(20),
          onTap: item["onTap"] as VoidCallback,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 8),
            decoration: BoxDecoration(
              color: const Color(0xFF1E293B).withOpacity(0.55),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: AppTheme.border, width: 0.8),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(item["icon"] as IconData, size: 14, color: const Color(0xFF6B4CFF)),
                const SizedBox(width: 6),
                Text(
                  item["label"] as String,
                  style: GoogleFonts.inter(
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                    color: Colors.white,
                  ),
                ),
              ],
            ),
          ),
        );
      }).toList(),
    );
  }

  Widget _buildChatView() {
    return Column(
      key: const ValueKey("chat"),
      children: [
        Expanded(
          child: _messages.isEmpty
              ? _buildEmptyChatStarter()
              : ListView.builder(
                  controller: _chatScrollController,
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  itemCount: _messages.length,
                  itemBuilder: (context, index) {
                    final msg = _messages[index];
                    final isUser = msg['role'] == 'user';
                    return _ChatBubble(
                      message: (msg['content'] ?? '').toString(),
                      isUser: isUser,
                      apiService: _apiService,
                    );
                  },
                ),
        ),
        if (_pendingImageBase64 != null) _buildImagePreviewThumbnail(),
        if (_isLoading)
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 16, vertical: 4),
            child: LinearProgressIndicator(
              backgroundColor: Colors.transparent,
              color: Color(0xFF6B4CFF),
            ),
          ),
        _buildChatInput(),
      ],
    );
  }

  Widget _buildEmptyChatStarter() {
    final prompts = [
      "What's on my calendar today?",
      "Check my unread Gmail messages",
      "Turn on the living room smart lights",
      "Explain quantum computing simply",
    ];

    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              width: 56,
              height: 56,
              decoration: BoxDecoration(
                color: const Color(0xFF6B4CFF).withOpacity(0.15),
                shape: BoxShape.circle,
              ),
              child: const Icon(Icons.auto_awesome_rounded, color: Color(0xFF6B4CFF), size: 28),
            ),
            const SizedBox(height: 14),
            Text(
              "How can $_assistantName help you?",
              style: GoogleFonts.inter(
                fontSize: 17,
                fontWeight: FontWeight.w600,
                color: Colors.white,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              "Ask anything, attach a photo, or tap a suggestion below.",
              textAlign: TextAlign.center,
              style: GoogleFonts.inter(fontSize: 12, color: AppTheme.textDim),
            ),
            const SizedBox(height: 20),
            ...prompts.map(
              (p) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: InkWell(
                  borderRadius: BorderRadius.circular(14),
                  onTap: () => _sendMessage(p),
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                    decoration: BoxDecoration(
                      color: AppTheme.surface,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: AppTheme.border, width: 0.6),
                    ),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            p,
                            style: GoogleFonts.inter(fontSize: 13, color: Colors.white),
                          ),
                        ),
                        const Icon(Icons.north_west_rounded, size: 15, color: AppTheme.textDim),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildChatInput() {
    final isListening = _orbState == OrbState.listening;

    return Container(
      padding: const EdgeInsets.fromLTRB(12, 10, 12, 12),
      decoration: const BoxDecoration(
        color: Color(0xFF0A0A0E),
        border: Border(top: BorderSide(color: AppTheme.border, width: 0.5)),
      ),
      child: Row(
        children: [
          IconButton(
            tooltip: "Take Photo",
            icon: const Icon(Icons.camera_alt_outlined, color: Color(0xFF6B4CFF), size: 21),
            onPressed: () => _captureImage(source: ImageSource.camera),
          ),
          IconButton(
            tooltip: "Pick Image from Gallery",
            icon: const Icon(Icons.photo_library_outlined, color: AppTheme.textDim, size: 20),
            onPressed: () => _captureImage(source: ImageSource.gallery),
          ),
          const SizedBox(width: 4),
          Expanded(
            child: GlassContainer(
              borderRadius: 24,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: TextField(
                controller: _controller,
                textInputAction: TextInputAction.send,
                onSubmitted: (val) => _sendMessage(val),
                style: const TextStyle(color: Colors.white, fontSize: 14),
                decoration: InputDecoration(
                  hintText: isListening ? "Listening..." : "Message $_assistantName...",
                  hintStyle: const TextStyle(color: AppTheme.textDim, fontSize: 13),
                  border: InputBorder.none,
                ),
              ),
            ),
          ),
          const SizedBox(width: 6),
          IconButton(
            tooltip: isListening ? "Stop Listening" : "Voice Input",
            icon: Icon(
              isListening ? Icons.stop_circle_rounded : Icons.mic_none_rounded,
              color: isListening ? const Color(0xFF00F2FE) : Colors.white70,
              size: 22,
            ),
            onPressed: _handleOrbTap,
          ),
          FloatingActionButton.small(
            onPressed: () => _sendMessage(_controller.text),
            backgroundColor: const Color(0xFF6B4CFF),
            child: const Icon(Icons.send_rounded, size: 17, color: Colors.white),
          ),
        ],
      ),
    );
  }
}

class _CommandExecutionCard extends StatefulWidget {
  final String command;
  final ApiService apiService;

  const _CommandExecutionCard({
    Key? key,
    required this.command,
    required this.apiService,
  }) : super(key: key);

  @override
  _CommandExecutionCardState createState() => _CommandExecutionCardState();
}

class _CommandExecutionCardState extends State<_CommandExecutionCard> {
  bool _isExecuting = false;
  bool _hasExecuted = false;
  bool _success = false;
  String _stdout = "";
  String _stderr = "";
  String _error = "";

  void _execute() async {
    setState(() {
      _isExecuting = true;
    });

    final res = await widget.apiService.runCommand(widget.command);
    if (!mounted) return;

    if (res != null) {
      setState(() {
        _isExecuting = false;
        _hasExecuted = true;
        _success = res['success'] == true;
        _stdout = res['stdout'] ?? "";
        _stderr = res['stderr'] ?? "";
        _error = res['error'] ?? "";
      });
    } else {
      setState(() {
        _isExecuting = false;
        _hasExecuted = true;
        _success = false;
        _error = "Connection failed. Could not reach backend.";
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.symmetric(vertical: 8),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.black.withOpacity(0.4),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.white10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.terminal_rounded, color: Colors.white, size: 18),
              const SizedBox(width: 8),
              Text(
                "Execute Command",
                style: GoogleFonts.inter(
                    fontSize: 12, fontWeight: FontWeight.bold, color: Colors.white),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFF111111),
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: const Color(0x3300FF87)),
            ),
            child: Text(
              widget.command,
              style: const TextStyle(
                  fontFamily: 'monospace', fontSize: 11, color: Color(0xFF00FF87)),
            ),
          ),
          const SizedBox(height: 12),
          ElevatedButton(
            style: ElevatedButton.styleFrom(
              backgroundColor: _hasExecuted
                  ? (_success ? const Color(0xFF28A745) : const Color(0xFFDC3545))
                  : AppTheme.accent,
              foregroundColor: Colors.white,
              minimumSize: const Size(double.infinity, 38),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
            ),
            onPressed: (_isExecuting || _hasExecuted) ? null : _execute,
            child: Text(
              _isExecuting
                  ? "Executing..."
                  : (_hasExecuted
                      ? (_success ? "Executed Successfully" : "Execution Failed")
                      : "Approve & Execute"),
              style: GoogleFonts.inter(fontWeight: FontWeight.w600, fontSize: 12),
            ),
          ),
          if (_hasExecuted) ...[
            const SizedBox(height: 12),
            Container(
              width: double.infinity,
              constraints: const BoxConstraints(maxHeight: 150),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: const Color(0xFF111111),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: Colors.white10),
              ),
              child: SingleChildScrollView(
                child: Text(
                  _success
                      ? (_stdout.isNotEmpty ? _stdout : "(Executed successfully, no output)")
                      : ("Error: $_error\n$_stderr"),
                  style: TextStyle(
                    fontFamily: 'monospace',
                    fontSize: 11,
                    color: _success ? const Color(0xFF00FF87) : const Color(0xFFFF4C4C),
                  ),
                ),
              ),
            ),
          ]
        ],
      ),
    );
  }
}

class _ChatBubble extends StatelessWidget {
  final String message;
  final bool isUser;
  final ApiService apiService;

  const _ChatBubble({
    Key? key,
    required this.message,
    required this.isUser,
    required this.apiService,
  }) : super(key: key);

  List<TextSpan> _parseInlineMarkdown(String text) {
    final List<TextSpan> spans = [];
    final RegExp pattern = RegExp(r'(\*\*([^*]+)\*\*|`([^`]+)`)');
    int lastEnd = 0;

    for (final match in pattern.allMatches(text)) {
      if (match.start > lastEnd) {
        spans.add(TextSpan(text: text.substring(lastEnd, match.start)));
      }
      if (match.group(2) != null) {
        spans.add(TextSpan(
          text: match.group(2),
          style: const TextStyle(fontWeight: FontWeight.w700, color: Colors.white),
        ));
      } else if (match.group(3) != null) {
        spans.add(TextSpan(
          text: match.group(3),
          style: const TextStyle(
            fontFamily: 'monospace',
            fontSize: 12.5,
            backgroundColor: Color(0xFF111827),
            color: Color(0xFF00F2FE),
          ),
        ));
      }
      lastEnd = match.end;
    }

    if (lastEnd < text.length) {
      spans.add(TextSpan(text: text.substring(lastEnd)));
    }
    return spans;
  }

  Widget _buildRichMessageContent(BuildContext context, String raw) {
    if (!raw.contains('```')) {
      return RichText(
        text: TextSpan(
          style: GoogleFonts.inter(fontSize: 14, color: AppTheme.text, height: 1.5),
          children: _parseInlineMarkdown(raw),
        ),
      );
    }

    final parts = raw.split('```');
    final List<Widget> children = [];
    for (int i = 0; i < parts.length; i++) {
      final segment = parts[i];
      if (i.isEven) {
        if (segment.trim().isNotEmpty) {
          children.add(
            RichText(
              text: TextSpan(
                style: GoogleFonts.inter(fontSize: 14, color: AppTheme.text, height: 1.5),
                children: _parseInlineMarkdown(segment.trim()),
              ),
            ),
          );
        }
      } else {
        final lines = segment.split('\n');
        final code = lines.length > 1 ? lines.sublist(1).join('\n').trim() : segment.trim();
        children.add(
          Container(
            margin: const EdgeInsets.symmetric(vertical: 8),
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: const Color(0xFF0B0F19),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: AppTheme.border),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      lines.first.trim().isEmpty ? "code" : lines.first.trim(),
                      style: const TextStyle(fontSize: 10, color: AppTheme.textDim),
                    ),
                    GestureDetector(
                      onTap: () {
                        Clipboard.setData(ClipboardData(text: code));
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(
                            content: Text("Code copied to clipboard"),
                            duration: Duration(seconds: 1),
                          ),
                        );
                      },
                      child: const Icon(Icons.copy_rounded, size: 13, color: AppTheme.textDim),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Text(
                    code,
                    style: const TextStyle(
                      fontFamily: 'monospace',
                      fontSize: 12,
                      color: Color(0xFF00FF87),
                    ),
                  ),
                ),
              ],
            ),
          ),
        );
      }
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: children,
    );
  }

  @override
  Widget build(BuildContext context) {
    final bool isProposedCommand = !isUser && message.startsWith("PROPOSED_COMMAND: ");
    final String cleanMessage =
        isProposedCommand ? message.substring("PROPOSED_COMMAND: ".length).trim() : message;

    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Column(
          crossAxisAlignment: isUser ? CrossAxisAlignment.end : CrossAxisAlignment.start,
          children: [
            if (isProposedCommand)
              ConstrainedBox(
                constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.8),
                child: _CommandExecutionCard(command: cleanMessage, apiService: apiService),
              )
            else
              GestureDetector(
                onLongPress: () {
                  Clipboard.setData(ClipboardData(text: message));
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text("Message copied to clipboard"),
                      duration: Duration(seconds: 1),
                    ),
                  );
                },
                child: GlassContainer(
                  borderRadius: 16,
                  color: isUser ? const Color(0xFF6B4CFF).withOpacity(0.18) : AppTheme.surface,
                  border: Border.all(
                      color: isUser
                          ? const Color(0xFF6B4CFF).withOpacity(0.35)
                          : AppTheme.border,
                      width: 0.5),
                  padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 11),
                  child: ConstrainedBox(
                    constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.75),
                    child: _buildRichMessageContent(context, message),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
