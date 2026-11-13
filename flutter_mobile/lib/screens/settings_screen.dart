import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:file_picker/file_picker.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import '../theme/app_theme.dart';
import '../services/api_service.dart';
import '../services/persona_service.dart';
import '../services/llm_config_service.dart';
import '../models/persona.dart';
import 'persona_screen.dart';
import 'chat_history_screen.dart';

class SettingsScreen extends StatefulWidget {
  final ApiService apiService;
  final VoidCallback? onSettingsSaved;
  final String? initialTabId;

  const SettingsScreen({
    Key? key,
    required this.apiService,
    this.onSettingsSaved,
    this.initialTabId,
  }) : super(key: key);

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> with SingleTickerProviderStateMixin {
  int _activeTabIndex = 0;

  // ── 1. General Settings ────────────────────────────────────────────────────
  bool _voiceActivation = false;
  String _assistantName = "Kruuboo";
  String _feeling = "siri";
  String _activePersonaId = "";
  List<Persona> _personas = [];
  late TextEditingController _assistantNameController;

  // ── 2. Identity Settings ───────────────────────────────────────────────────
  String _avatarMode = "globe"; // 'globe', 'vrm'
  String _vrmDisplayMode = "orb"; // 'orb', 'full'
  double _avatarScale = 1.0; // 0.5 .. 2.0
  Map<String, dynamic>? _vrmInfo;

  // ── 3. Languages Settings ──────────────────────────────────────────────────
  String _langSelection = "en-US"; // 'en-US', 'si-LK', 'ta-IN'
  String _sttEngine = "local"; // 'local', 'whisper', 'browser'
  String _sttLang = "en-US"; // 'en-US', 'si-LK', 'ta-IN'
  String _voiceMode = "offline"; // 'offline', 'neural', 'google_cloud'
  String _ttsLang = "en"; // 'en', 'si', 'ta'
  String _elevenKey = "";
  String _googleTtsKey = "";
  late TextEditingController _elevenKeyController;
  late TextEditingController _googleTtsKeyController;

  // ── 4. Plugins (Connections) Settings ──────────────────────────────────────
  bool _webSearch = true;
  bool _gmailLinked = false;
  bool _calendarLinked = false;

  // ── 5. Devices Settings ────────────────────────────────────────────────────
  Map<String, dynamic>? _syncStatus;

  // ── 6. Smart Home (IoT) Settings ───────────────────────────────────────────
  Map<String, dynamic> _activeIot = {};
  late TextEditingController _iotTasmotaIpController;
  late TextEditingController _iotWledIpController;
  late TextEditingController _iotHueIpController;
  late TextEditingController _iotTuyaIdController;
  late TextEditingController _iotTuyaSecretController;

  // ── 7. Engine (AI) Settings ────────────────────────────────────────────────
  String _selectedModelId = "gemma-litert";
  String _apiKey = "";
  String _customBaseUrl = "";
  String _customModelName = "";
  String _visionMode = "cloud"; // 'cloud', 'local'
  bool _privacyMode = false;
  Map<String, dynamic>? _litertStatus;
  bool _isDownloadingLiteRT = false;
  late TextEditingController _apiKeyController;
  late TextEditingController _customBaseUrlController;
  late TextEditingController _customModelNameController;

  // ── 8. Memory Settings ─────────────────────────────────────────────────────
  List<dynamic> _memories = [];
  String _memorySearchQuery = "";
  final TextEditingController _memorySearchController = TextEditingController();
  final TextEditingController _personalMemoryController = TextEditingController();
  final TextEditingController _generalMemoryController = TextEditingController();

  // ── 9. Automations Settings ────────────────────────────────────────────────
  List<dynamic> _automations = [];
  final TextEditingController _autoNameController = TextEditingController();
  String _autoDevice = "both";
  String _autoTrigger = "time";
  String _autoAction = "open_app";
  final TextEditingController _autoActionValController = TextEditingController();
  final TextEditingController _triggerTimeController = TextEditingController(text: "08:00");
  final TextEditingController _triggerBatteryController = TextEditingController();
  final TextEditingController _triggerEmailController = TextEditingController();
  final TextEditingController _triggerWeatherController = TextEditingController();
  final TextEditingController _triggerStockSymbolController = TextEditingController();
  String _triggerStockDir = "above";
  final TextEditingController _triggerStockPriceController = TextEditingController();
  final TextEditingController _triggerVoiceController = TextEditingController();
  final TextEditingController _triggerCalendarMinsController = TextEditingController();

  bool _isLoading = true;

  static const Map<String, String> _modelHints = {
    'gemma-litert': '🔒 Runs entirely on your device — your data never leaves. Supports 140+ languages including Sinhala. Uses GPU for fast responses.',
    'llama-3': '🔒 Private, offline CPU inference. Basic quality, English-focused. Good for simple tasks.',
    'mistral': '🔒 Private, offline CPU inference. Better than Phi-3 but slower. English only.',
    'gpt-4': '☁️ Best-in-class reasoning. Excels at complex analysis, math, and coding. Requires OpenAI API key (\$).',
    'claude-3': '☁️ Exceptional writing quality and nuance. Great for creative, empathetic conversations. Requires Anthropic key (\$).',
    'deepseek': '☁️ Excellent coder at low cost. Strong technical reasoning at a fraction of GPT-4 price.',
    'kimi': '☁️ Moonshot AI Kimi. Ultra-long 128k context reasoning, excels in deep document analysis and multilingual tasks. Requires Moonshot API key (\$).',
    'grok': '☁️ Real-time internet knowledge. Unfiltered, witty personality. Requires X.AI key (\$).',
    'gemini-3.8-flash': '☁️ Free tier available. Ultra-fast multimodal model (text + images). Official latest from Google.',
    'groq': '☁️ Groq LPU inference. Lightning-fast responses for LLaMA 3.3. Requires Groq API key.',
    'openrouter': '☁️ Universal gateway to 200+ AI models. Requires OpenRouter API key.',
    'mistral-large': '☁️ Mistral Large — Enterprise European LLM. Requires Mistral API key.',
    'custom': '⚙️ Custom OpenAI-Compatible model. Instantly connect ANY cloud or local endpoint (Groq, Together, vLLM, LM Studio, Ollama, etc.).',
  };

  final List<Map<String, dynamic>> _tabs = [
    // Group 0: General
    {"id": "general", "label": "General", "icon": Icons.home_rounded, "group": 0},
    {"id": "identity", "label": "Identity", "icon": Icons.person_rounded, "group": 0},
    {"id": "languages", "label": "Languages", "icon": Icons.language_rounded, "group": 0},
    // Group 1: Connectivity
    {"id": "connections", "label": "Plugins", "icon": Icons.extension_rounded, "group": 1},
    {"id": "devices", "label": "Devices", "icon": Icons.devices_rounded, "group": 1},
    {"id": "iot", "label": "Smart Home", "icon": Icons.home_work_rounded, "group": 1},
    // Group 2: Intelligence
    {"id": "ai", "label": "Engine", "icon": Icons.psychology_rounded, "group": 2},
    {"id": "memory", "label": "Memory", "icon": Icons.storage_rounded, "group": 2},
    {"id": "automations", "label": "Automations", "icon": Icons.bolt_rounded, "group": 2},
  ];

  @override
  void initState() {
    super.initState();
    if (widget.initialTabId != null) {
      final idx = _tabs.indexWhere((t) => t['id'] == widget.initialTabId);
      if (idx >= 0) _activeTabIndex = idx;
    }
    _assistantNameController = TextEditingController(text: _assistantName);
    _elevenKeyController = TextEditingController();
    _googleTtsKeyController = TextEditingController();
    _iotTasmotaIpController = TextEditingController();
    _iotWledIpController = TextEditingController();
    _iotHueIpController = TextEditingController();
    _iotTuyaIdController = TextEditingController();
    _iotTuyaSecretController = TextEditingController();
    _apiKeyController = TextEditingController();
    _customBaseUrlController = TextEditingController();
    _customModelNameController = TextEditingController();
    _loadAllSettings();
  }

  @override
  void didUpdateWidget(covariant SettingsScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialTabId != null && widget.initialTabId != oldWidget.initialTabId) {
      final idx = _tabs.indexWhere((t) => t['id'] == widget.initialTabId);
      if (idx >= 0) {
        setState(() => _activeTabIndex = idx);
      }
    }
  }

  @override
  void dispose() {
    _assistantNameController.dispose();
    _elevenKeyController.dispose();
    _googleTtsKeyController.dispose();
    _iotTasmotaIpController.dispose();
    _iotWledIpController.dispose();
    _iotHueIpController.dispose();
    _iotTuyaIdController.dispose();
    _iotTuyaSecretController.dispose();
    _apiKeyController.dispose();
    _customBaseUrlController.dispose();
    _customModelNameController.dispose();
    _memorySearchController.dispose();
    _personalMemoryController.dispose();
    _generalMemoryController.dispose();
    _autoNameController.dispose();
    _autoActionValController.dispose();
    _triggerTimeController.dispose();
    _triggerBatteryController.dispose();
    _triggerEmailController.dispose();
    _triggerWeatherController.dispose();
    _triggerStockSymbolController.dispose();
    _triggerStockPriceController.dispose();
    _triggerVoiceController.dispose();
    _triggerCalendarMinsController.dispose();
    super.dispose();
  }

  String _langCodeToName(String code) {
    if (code.startsWith('si')) return 'Sinhala';
    if (code.startsWith('ta')) return 'Tamil';
    return 'English';
  }

  String _langNameToCode(String nameOrCode) {
    if (nameOrCode == 'Sinhala' || nameOrCode == 'si-LK') return 'si-LK';
    if (nameOrCode == 'Tamil' || nameOrCode == 'ta-IN') return 'ta-IN';
    return 'en-US';
  }

  Map<String, String> _mapModelAuthorityToProviderAndModel(String modelId) {
    switch (modelId) {
      case 'gemma-litert':
      case 'llama-3':
      case 'mistral':
        return {'provider': 'Local', 'model': modelId};
      case 'gpt-4':
        return {'provider': 'OpenAI', 'model': 'gpt-4'};
      case 'claude-3':
        return {'provider': 'Claude', 'model': 'claude-3-5-sonnet-20241022'};
      case 'deepseek':
        return {'provider': 'Deepseek', 'model': 'deepseek-chat'};
      case 'kimi':
        return {'provider': 'Kimi', 'model': 'moonshot-v1-128k'};
      case 'grok':
        return {'provider': 'Grok', 'model': 'grok-2-latest'};
      case 'gemini-3.8-flash':
        return {'provider': 'Gemini', 'model': 'gemini-3.8-flash'};
      case 'groq':
        return {'provider': 'Groq', 'model': 'llama-3.3-70b-versatile'};
      case 'openrouter':
        return {'provider': 'OpenRouter', 'model': 'openrouter'};
      case 'mistral-large':
        return {'provider': 'Mistral', 'model': 'mistral-large-latest'};
      case 'custom':
        return {
          'provider': 'Custom',
          'model': _customModelName.isNotEmpty ? _customModelName : 'custom',
        };
      default:
        return {'provider': 'OpenAI', 'model': modelId};
    }
  }

  Future<void> _loadAllSettings() async {
    final prefs = await SharedPreferences.getInstance();
    final configService = LLMConfigService();
    final config = await configService.loadConfig();
    final personas = await PersonaService().getPersonas();

    setState(() {
      _assistantName = prefs.getString('assistant_name') ?? "Kruuboo";
      _assistantNameController.text = _assistantName;
      _voiceActivation = prefs.getBool('background_listening') ?? false;
      _feeling = prefs.getString('feeling') ?? "siri";
      _activePersonaId = prefs.getString('active_persona_id') ?? "";
      _personas = personas;

      _avatarMode = prefs.getString('avatar_mode') ?? "globe";
      if (_avatarMode == "orb") _avatarMode = "globe";
      final savedFraming = prefs.getString('vrm_display_mode') ?? "orb";
      _vrmDisplayMode = (savedFraming == "full") ? "full" : "orb";
      _avatarScale = prefs.getDouble('avatar_scale') ?? 1.0;

      final savedLang = prefs.getString('lang_selection') ?? prefs.getString('language') ?? "en-US";
      _langSelection = _langNameToCode(savedLang);
      _sttEngine = prefs.getString('stt_engine') ?? "local";
      _sttLang = prefs.getString('stt_lang') ?? "en-US";
      _voiceMode = prefs.getString('voice_mode') ?? "offline";
      _ttsLang = prefs.getString('tts_lang') ?? "en";
      _elevenKey = prefs.getString('eleven_key') ?? "";
      _googleTtsKey = prefs.getString('google_tts_key') ?? "";
      _elevenKeyController.text = _elevenKey;
      _googleTtsKeyController.text = _googleTtsKey;

      _webSearch = prefs.getBool('web_search') ?? true;

      _selectedModelId = prefs.getString('llm_model_authority') ?? "gemma-litert";
      _customBaseUrl = prefs.getString('custom_base_url') ?? "";
      _customModelName = prefs.getString('custom_model_name') ?? "";
      _customBaseUrlController.text = _customBaseUrl;
      _customModelNameController.text = _customModelName;
      _visionMode = prefs.getString('object_recognition_mode') ?? "cloud";
      _privacyMode = prefs.getBool('privacy_mode') ?? false;

      if (config != null) {
        _apiKey = config.apiKey;
        _apiKeyController.text = _apiKey;
        if (!prefs.containsKey('llm_model_authority') && config.model.isNotEmpty) {
          if (_modelHints.containsKey(config.model)) {
            _selectedModelId = config.model;
          }
        }
      }

      _isLoading = false;
    });

    _fetchBackendStatus();
  }

  Future<void> _fetchBackendStatus() async {
    final sync = await widget.apiService.getSyncStatus();
    final litert = await widget.apiService.getLiteRTStatus();
    final vrm = await widget.apiService.getVRMInfo();
    final activeIot = await widget.apiService.getIoTActive();
    final memories = await widget.apiService.getMemories();
    final automations = await widget.apiService.getAutomations();
    final unified = await widget.apiService.getUnifiedSettings();

    if (mounted) {
      setState(() {
        _syncStatus = sync;
        _litertStatus = litert;
        _vrmInfo = vrm;
        _activeIot = activeIot;
        _memories = memories;
        _automations = automations;

        if (activeIot['tasmota'] is Map) {
          _iotTasmotaIpController.text = activeIot['tasmota']['ip_address']?.toString() ?? '';
        }
        if (activeIot['wled'] is Map) {
          _iotWledIpController.text = activeIot['wled']['ip_address']?.toString() ?? '';
        }
        if (activeIot['philips_hue'] is Map) {
          _iotHueIpController.text = activeIot['philips_hue']['bridge_ip']?.toString() ?? '';
        }
        if (activeIot['tuya'] is Map) {
          _iotTuyaIdController.text = activeIot['tuya']['api_key']?.toString() ?? '';
          _iotTuyaSecretController.text = activeIot['tuya']['api_secret']?.toString() ?? '';
        }

        // Apply synced backend settings if available
        if (unified.isNotEmpty) {
          if (unified['name'] != null && unified['name'].toString().isNotEmpty) {
            _assistantName = unified['name'].toString();
            _assistantNameController.text = _assistantName;
          }
          if (unified['feeling'] != null) _feeling = unified['feeling'].toString();
          if (unified['lang'] != null) _langSelection = _langNameToCode(unified['lang'].toString());
          if (unified['model'] != null) _selectedModelId = unified['model'].toString();
          if (unified['sttEngine'] != null) _sttEngine = unified['sttEngine'].toString();
          if (unified['sttLang'] != null) _sttLang = unified['sttLang'].toString();
          if (unified['voiceMode'] != null) _voiceMode = unified['voiceMode'].toString();
          if (unified['ttsLang'] != null) _ttsLang = unified['ttsLang'].toString();
          if (unified['objectRecognitionMode'] != null) _visionMode = unified['objectRecognitionMode'].toString();
          if (unified['privacyMode'] is bool) _privacyMode = unified['privacyMode'];
          if (unified['avatarMode'] != null) _avatarMode = unified['avatarMode'].toString();
          if (unified['vrmDisplayMode'] != null) _vrmDisplayMode = unified['vrmDisplayMode'].toString();
          if (unified['avatarScale'] is num) _avatarScale = (unified['avatarScale'] as num).toDouble().clamp(0.5, 2.0);
        }
      });
    }
  }

  Future<void> _saveSettings() async {
    _assistantName = _assistantNameController.text.trim().isEmpty ? "Kruuboo" : _assistantNameController.text.trim();
    _elevenKey = _elevenKeyController.text.trim();
    _googleTtsKey = _googleTtsKeyController.text.trim();
    _apiKey = _apiKeyController.text.trim();
    _customBaseUrl = _customBaseUrlController.text.trim();
    _customModelName = _customModelNameController.text.trim();

    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('assistant_name', _assistantName);
    await prefs.setBool('background_listening', _voiceActivation);
    await prefs.setString('feeling', _feeling);
    await prefs.setString('active_persona_id', _activePersonaId);

    await prefs.setString('avatar_mode', _avatarMode);
    await prefs.setString('vrm_display_mode', _vrmDisplayMode);
    await prefs.setDouble('avatar_scale', _avatarScale);

    await prefs.setString('lang_selection', _langSelection);
    await prefs.setString('language', _langCodeToName(_langSelection));
    await prefs.setString('stt_engine', _sttEngine);
    await prefs.setString('stt_lang', _sttLang);
    await prefs.setString('voice_mode', _voiceMode);
    await prefs.setString('tts_lang', _ttsLang);
    await prefs.setString('eleven_key', _elevenKey);
    await prefs.setString('google_tts_key', _googleTtsKey);

    await prefs.setBool('web_search', _webSearch);

    await prefs.setString('llm_model_authority', _selectedModelId);
    await prefs.setString('custom_base_url', _customBaseUrl);
    await prefs.setString('custom_model_name', _customModelName);
    await prefs.setString('object_recognition_mode', _visionMode);
    await prefs.setBool('privacy_mode', _privacyMode);

    final mapped = _mapModelAuthorityToProviderAndModel(_selectedModelId);
    final configService = LLMConfigService();
    await configService.saveConfig(LLMConfig(
      provider: mapped['provider']!,
      model: mapped['model']!,
      apiKey: _apiKey,
    ));

    if (_activePersonaId.isNotEmpty) {
      await PersonaService().setActivePersona(_activePersonaId);
    }

    // Sync unified payload with backend (matches Electron settings.html schema)
    await widget.apiService.saveUnifiedSettings({
      'name': _assistantName,
      'lang': _langSelection,
      'model': _selectedModelId,
      'apiKey': _apiKey,
      'customBaseUrl': _customBaseUrl,
      'customModelName': _customModelName,
      'elevenKey': _elevenKey,
      'googleKey': _googleTtsKey,
      'voiceMode': _voiceMode,
      'voiceActivation': _voiceActivation,
      'sttEngine': _sttEngine,
      'sttLang': _sttLang,
      'ttsLang': _ttsLang,
      'objectRecognitionMode': _visionMode,
      'feeling': _feeling,
      'privacyMode': _privacyMode,
      'webSearch': _webSearch,
      'avatarMode': _avatarMode,
      'vrmDisplayMode': _vrmDisplayMode,
      'avatarScale': _avatarScale,
    });

    widget.onSettingsSaved?.call();
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text("Settings saved & synced"),
          backgroundColor: Color(0xFF6B4CFF),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Scaffold(
        backgroundColor: AppTheme.background,
        body: Center(
          child: CircularProgressIndicator(color: Color(0xFF6B4CFF)),
        ),
      );
    }

    final isWide = MediaQuery.of(context).size.width > 700;

    return Scaffold(
      backgroundColor: AppTheme.background,
      appBar: AppBar(
        backgroundColor: AppTheme.background,
        elevation: 0,
        automaticallyImplyLeading: Navigator.of(context).canPop(),
        leading: Navigator.of(context).canPop()
            ? IconButton(
                icon: const Icon(Icons.arrow_back_ios_new, size: 18),
                onPressed: () => Navigator.of(context).pop(),
              )
            : null,
        title: Row(
          children: [
            const Text('⚙️', style: TextStyle(fontSize: 16)),
            const SizedBox(width: 8),
            Text(
              'PREFERENCES',
              style: GoogleFonts.inter(
                fontSize: 15,
                fontWeight: FontWeight.w600,
                letterSpacing: 1.5,
                color: Colors.white,
              ),
            ),
          ],
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: ElevatedButton.icon(
              style: ElevatedButton.styleFrom(
                backgroundColor: const Color(0xFF6B4CFF),
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              ),
              icon: const Icon(Icons.check, size: 16),
              label: const Text('Save & Sync', style: TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
              onPressed: _saveSettings,
            ),
          ),
        ],
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(0.5),
          child: Container(color: AppTheme.border, height: 0.5),
        ),
      ),
      body: isWide ? _buildDesktopLayout() : _buildMobileLayout(),
    );
  }

  Widget _buildDesktopLayout() {
    return Row(
      children: [
        Container(
          width: 200,
          decoration: const BoxDecoration(
            color: Color(0xFF0F172A),
            border: Border(right: BorderSide(color: AppTheme.border, width: 0.5)),
          ),
          child: ListView(
            padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
            children: [
              _buildSidebarGroup("GENERAL", 0),
              _buildSidebarGroup("CONNECTIVITY", 1),
              _buildSidebarGroup("INTELLIGENCE", 2),
            ],
          ),
        ),
        Expanded(
          child: Container(
            color: AppTheme.background,
            child: _buildActiveTabContent(),
          ),
        ),
      ],
    );
  }

  Widget _buildMobileLayout() {
    return Column(
      children: [
        Container(
          height: 48,
          decoration: const BoxDecoration(
            color: Color(0xFF0F172A),
            border: Border(bottom: BorderSide(color: AppTheme.border, width: 0.5)),
          ),
          child: ListView.builder(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
            itemCount: _tabs.length,
            itemBuilder: (context, index) {
              final tab = _tabs[index];
              final isActive = _activeTabIndex == index;
              return Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4),
                child: ChoiceChip(
                  label: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(tab['icon'], size: 14, color: isActive ? Colors.white : AppTheme.textDim),
                      const SizedBox(width: 6),
                      Text(tab['label']),
                    ],
                  ),
                  selected: isActive,
                  selectedColor: const Color(0xFF6B4CFF),
                  backgroundColor: AppTheme.surface,
                  labelStyle: TextStyle(
                    fontSize: 12,
                    fontWeight: isActive ? FontWeight.w600 : FontWeight.w500,
                    color: isActive ? Colors.white : AppTheme.textDim,
                  ),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  onSelected: (selected) {
                    if (selected) setState(() => _activeTabIndex = index);
                  },
                ),
              );
            },
          ),
        ),
        Expanded(
          child: _buildActiveTabContent(),
        ),
      ],
    );
  }

  Widget _buildSidebarGroup(String title, int groupIndex) {
    final groupTabs = _tabs.where((t) => t['group'] == groupIndex).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          child: Text(
            title,
            style: GoogleFonts.inter(fontSize: 10, fontWeight: FontWeight.w700, color: const Color(0xFF64748B), letterSpacing: 1.2),
          ),
        ),
        ...groupTabs.map((tab) {
          final index = _tabs.indexOf(tab);
          final isActive = _activeTabIndex == index;
          return Container(
            margin: const EdgeInsets.symmetric(vertical: 2),
            child: ListTile(
              dense: true,
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
              tileColor: isActive ? const Color(0xFF6B4CFF).withOpacity(0.25) : Colors.transparent,
              leading: Icon(tab['icon'], size: 16, color: isActive ? const Color(0xFF6B4CFF) : AppTheme.textDim),
              title: Text(
                tab['label'],
                style: GoogleFonts.inter(
                  fontSize: 13,
                  fontWeight: isActive ? FontWeight.w600 : FontWeight.w500,
                  color: isActive ? Colors.white : AppTheme.text,
                ),
              ),
              onTap: () => setState(() => _activeTabIndex = index),
            ),
          );
        }).toList(),
        const SizedBox(height: 8),
      ],
    );
  }

  Widget _buildActiveTabContent() {
    final activeId = _tabs[_activeTabIndex]['id'];

    switch (activeId) {
      case 'general': return _buildGeneralTab();
      case 'identity': return _buildIdentityTab();
      case 'languages': return _buildLanguagesTab();
      case 'connections': return _buildConnectionsTab();
      case 'devices': return _buildDevicesTab();
      case 'iot': return _buildIotTab();
      case 'ai': return _buildAIEngineTab();
      case 'memory': return _buildMemoryTab();
      case 'automations': return _buildAutomationsTab();
      default: return _buildGeneralTab();
    }
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 1. GENERAL TAB (Voice Control + Assistant Persona)
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildGeneralTab() {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        _buildSectionCard(
          title: "VOICE CONTROL",
          child: SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text("Voice Activation (Wake Word)", style: TextStyle(fontSize: 14, color: Colors.white, fontWeight: FontWeight.w500)),
            subtitle: const Text("Listen continuously for trigger phrase in background", style: TextStyle(fontSize: 12, color: AppTheme.textDim)),
            value: _voiceActivation,
            activeColor: const Color(0xFF6B4CFF),
            onChanged: (val) => setState(() => _voiceActivation = val),
          ),
        ),
        _buildSectionCard(
          title: "ASSISTANT PERSONA",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (_personas.isNotEmpty) ...[
                DropdownButtonFormField<String>(
                  value: _activePersonaId.isEmpty ? null : _activePersonaId,
                  decoration: InputDecoration(
                    labelText: "Select Persona",
                    labelStyle: const TextStyle(color: AppTheme.textDim, fontSize: 12),
                    filled: true,
                    fillColor: AppTheme.surface,
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(10), borderSide: BorderSide.none),
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                  ),
                  dropdownColor: const Color(0xFF1E293B),
                  style: const TextStyle(color: Colors.white, fontSize: 13),
                  hint: const Text("-- Select Persona --", style: TextStyle(color: AppTheme.textDim)),
                  items: [
                    const DropdownMenuItem<String>(value: '', child: Text("-- Select Persona --")),
                    ..._personas.map((p) => DropdownMenuItem<String>(value: p.id, child: Text(p.name))),
                  ],
                  onChanged: (val) {
                    setState(() {
                      _activePersonaId = val ?? '';
                      final selected = _personas.where((p) => p.id == _activePersonaId).toList();
                      if (selected.isNotEmpty) {
                        _assistantName = selected.first.name;
                        _assistantNameController.text = _assistantName;
                        _langSelection = _langNameToCode(selected.first.language);
                      }
                    });
                  },
                ),
                const SizedBox(height: 14),
              ],
              _buildControllerTextField("Name", _assistantNameController, hint: "Kruuboo"),
              const SizedBox(height: 14),
              _buildDropdownField(
                label: "Persona / Feeling",
                value: _feeling,
                items: const [
                  "siri",
                  "professional",
                  "friendly",
                  "witty",
                  "energetic",
                  "calm",
                  "romantic",
                  "sarcastic",
                  "lethargic",
                ],
                displayNames: const [
                  "Siri (Concise & Voice-Optimized)",
                  "Professional & Direct",
                  "Friendly & Enthusiastic",
                  "Witty & Clever",
                  "Energetic & Dynamic",
                  "Calm & Meditative",
                  "Warm & Romantic",
                  "Sarcastic & Bold",
                  "Lethargic / Relaxed",
                ],
                onChanged: (val) => setState(() => _feeling = val),
              ),
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.white,
                    side: const BorderSide(color: AppTheme.border),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                  icon: const Icon(Icons.people_outline, size: 16),
                  label: const Text("Manage Custom Personas"),
                  onPressed: () {
                    Navigator.push(context, MaterialPageRoute(builder: (_) => const PersonaScreen()))
                        .then((_) => _loadAllSettings());
                  },
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 2. IDENTITY TAB (Avatar + Voice Clone + Avatar Display Mode + 3D VRM)
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildIdentityTab() {
    final hasCustomVrm = _vrmInfo?['has_custom'] == true;

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        // Upload Grid (Avatar & Voice Clone — matching Desktop's .identity-grid)
        Row(
          children: [
            Expanded(
              child: InkWell(
                borderRadius: BorderRadius.circular(16),
                onTap: () async {
                  final result = await FilePicker.pickFiles(type: FileType.image);
                  if (result != null && result.files.single.path != null) {
                    final file = File(result.files.single.path!);
                    final ok = await widget.apiService.uploadAvatar(file);
                    if (ok && mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text("Avatar uploaded successfully!"), backgroundColor: Colors.green),
                      );
                    }
                  }
                },
                child: Container(
                  padding: const EdgeInsets.symmetric(vertical: 20),
                  decoration: BoxDecoration(
                    color: const Color(0xFF1E293B).withOpacity(0.5),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: AppTheme.border, width: 0.8),
                  ),
                  child: const Column(
                    children: [
                      Text("👤", style: TextStyle(fontSize: 26)),
                      SizedBox(height: 8),
                      Text("AVATAR", style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 1.0)),
                    ],
                  ),
                ),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: InkWell(
                borderRadius: BorderRadius.circular(16),
                onTap: () async {
                  final result = await FilePicker.pickFiles(
                    type: FileType.custom,
                    allowedExtensions: ['wav', 'mp3', 'm4a'],
                  );
                  if (result != null && result.files.single.path != null) {
                    final file = File(result.files.single.path!);
                    final ok = await widget.apiService.uploadVoice(file);
                    if (ok && mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text("Voice sample uploaded successfully for cloning!"), backgroundColor: Colors.green),
                      );
                    }
                  }
                },
                child: Container(
                  padding: const EdgeInsets.symmetric(vertical: 20),
                  decoration: BoxDecoration(
                    color: const Color(0xFF1E293B).withOpacity(0.5),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: AppTheme.border, width: 0.8),
                  ),
                  child: const Column(
                    children: [
                      Text("🎙️", style: TextStyle(fontSize: 26)),
                      SizedBox(height: 8),
                      Text("VOICE CLONE", style: TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 1.0)),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),

        // Avatar Display Mode
        _buildSectionCard(
          title: "✨ AVATAR DISPLAY MODE",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildDropdownField(
                label: "Visual Mode",
                value: _avatarMode,
                items: const ["globe", "vrm"],
                displayNames: const [
                  "Glowing Globe / Orb (Default)",
                  "3D VRM Model (Interactive Avatar)",
                ],
                onChanged: (val) => setState(() => _avatarMode = val),
              ),
              const SizedBox(height: 6),
              const Text(
                "Choose between the classic floating glowing orb or a real-time 3D VRM humanoid avatar.",
                style: TextStyle(fontSize: 11, color: AppTheme.textDim),
              ),
              const SizedBox(height: 14),
              _buildDropdownField(
                label: "3D Avatar Display Size / Framing",
                value: _vrmDisplayMode,
                items: const ["orb", "full"],
                displayNames: const [
                  "🔮 Orb Framing (Head / Bust in Circular Orb)",
                  "🧍 Full Avatar (Standing Full Body Character)",
                ],
                onChanged: (val) => setState(() => _vrmDisplayMode = val),
              ),
              const SizedBox(height: 6),
              const Text(
                "Select whether the 3D character is framed inside the floating circular orb or rendered as a standing full avatar.",
                style: TextStyle(fontSize: 11, color: AppTheme.textDim),
              ),
              const SizedBox(height: 14),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text("Avatar Scale / Size", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
                  Text(
                    "${(_avatarScale * 100).round()}%",
                    style: const TextStyle(color: Color(0xFF6B4CFF), fontSize: 12, fontWeight: FontWeight.w700),
                  ),
                ],
              ),
              Slider(
                value: _avatarScale.clamp(0.5, 2.0),
                min: 0.5,
                max: 2.0,
                divisions: 30,
                activeColor: const Color(0xFF6B4CFF),
                onChanged: (val) => setState(() => _avatarScale = val),
              ),
              const Text(
                "Scale the avatar or orb on your screen (50% – 200%).",
                style: TextStyle(fontSize: 11, color: AppTheme.textDim),
              ),
            ],
          ),
        ),

        // 3D VRM Model & Live Preview
        _buildSectionCard(
          title: "🎭 3D VRM MODEL & LIVE PREVIEW",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 68,
                    height: 68,
                    decoration: BoxDecoration(
                      color: const Color(0xFF0F172A),
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: AppTheme.border),
                    ),
                    child: const Center(
                      child: Icon(Icons.face_retouching_natural_rounded, color: Color(0xFF6B4CFF), size: 32),
                    ),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          hasCustomVrm ? "✨ Custom VRM Avatar Active" : "📦 Bundled Default VRM Avatar",
                          style: TextStyle(
                            color: hasCustomVrm ? const Color(0xFF38EF7D) : Colors.white,
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 4),
                        const Text(
                          "Features real-time breathing, blinking, natural hand gestures, and speech lip-sync.",
                          style: TextStyle(color: AppTheme.textDim, fontSize: 11),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    flex: 2,
                    child: ElevatedButton.icon(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFF6B4CFF),
                        foregroundColor: Colors.white,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        padding: const EdgeInsets.symmetric(vertical: 12),
                      ),
                      icon: const Icon(Icons.upload_file_rounded, size: 16),
                      label: const Text("Upload Custom .VRM", style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                      onPressed: () async {
                        final result = await FilePicker.pickFiles(
                          type: FileType.custom,
                          allowedExtensions: ['vrm'],
                        );
                        if (result != null && result.files.single.path != null) {
                          final file = File(result.files.single.path!);
                          final success = await widget.apiService.uploadVRM(file);
                          if (success) {
                            setState(() => _avatarMode = 'vrm');
                            if (mounted) {
                              ScaffoldMessenger.of(context).showSnackBar(
                                const SnackBar(
                                  content: Text("Custom 3D VRM model uploaded! Switched to 3D VRM mode."),
                                  backgroundColor: Colors.green,
                                ),
                              );
                            }
                            _fetchBackendStatus();
                          }
                        }
                      },
                    ),
                  ),
                  if (hasCustomVrm) ...[
                    const SizedBox(width: 10),
                    Expanded(
                      flex: 1,
                      child: OutlinedButton(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.white70,
                          side: const BorderSide(color: AppTheme.border),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                          padding: const EdgeInsets.symmetric(vertical: 12),
                        ),
                        onPressed: () async {
                          await widget.apiService.deleteVRM();
                          _fetchBackendStatus();
                        },
                        child: const Text("Reset Default", style: TextStyle(fontSize: 12)),
                      ),
                    ),
                  ],
                ],
              ),
              const SizedBox(height: 8),
              const Text(
                "Supports VRM 0.0 & 1.0 humanoid and creature models from VRoid Studio, Booth, etc.",
                style: TextStyle(fontSize: 10, color: AppTheme.textDim),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 3. LANGUAGES TAB (Response Lang + STT + TTS + Voice Service API Keys)
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildLanguagesTab() {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        _buildSectionCard(
          title: "🗣️ ASSISTANT RESPONSE LANGUAGE",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildDropdownField(
                label: "System Language",
                value: _langSelection,
                items: const ["en-US", "si-LK", "ta-IN"],
                displayNames: const [
                  "🇬🇧 English (US)",
                  "🇱🇰 Sinhala (සිංහල)",
                  "🇮🇳 Tamil (தமிழ்)",
                ],
                onChanged: (val) => setState(() => _langSelection = val),
              ),
              const SizedBox(height: 6),
              const Text(
                "The language the assistant will respond in. Make sure your chosen LLM supports this language.",
                style: TextStyle(fontSize: 11, color: AppTheme.textDim),
              ),
            ],
          ),
        ),
        _buildSectionCard(
          title: "🎤 SPEECH-TO-TEXT (STT)",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildDropdownField(
                label: "STT Engine",
                value: _sttEngine,
                items: const ["local", "whisper", "browser"],
                displayNames: const [
                  "Vosk — Local / Offline (English only)",
                  "OpenAI Whisper — Cloud (Multilingual incl. Sinhala)",
                  "Web Speech API — Browser / Native (Free)",
                ],
                onChanged: (val) => setState(() => _sttEngine = val),
              ),
              const SizedBox(height: 14),
              _buildDropdownField(
                label: "STT Input Language",
                value: _sttLang,
                items: const ["en-US", "si-LK", "ta-IN"],
                displayNames: const [
                  "🇬🇧 English (US)",
                  "🇱🇰 Sinhala (සිංහල)",
                  "🇮🇳 Tamil (தமிழ்)",
                ],
                onChanged: (val) => setState(() => _sttLang = val),
              ),
              const SizedBox(height: 6),
              const Text(
                "⚠️ Sinhala STT requires OpenAI Whisper or Web Speech API. Vosk only supports English.",
                style: TextStyle(fontSize: 11, color: AppTheme.textDim),
              ),
            ],
          ),
        ),
        _buildSectionCard(
          title: "🔊 TEXT-TO-SPEECH (TTS)",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildDropdownField(
                label: "TTS Engine",
                value: _voiceMode,
                items: const ["offline", "neural", "google_cloud"],
                displayNames: const [
                  "gTTS — Free / Offline-capable (Supports Sinhala)",
                  "ElevenLabs — Neural Voice Clone (English only)",
                  "Google Cloud TTS — Premium Sinhala voice",
                ],
                onChanged: (val) => setState(() => _voiceMode = val),
              ),
              const SizedBox(height: 14),
              _buildDropdownField(
                label: "TTS Output Language",
                value: _ttsLang,
                items: const ["en", "si", "ta"],
                displayNames: const [
                  "🇬🇧 English",
                  "🇱🇰 Sinhala (සිංහල)",
                  "🇮🇳 Tamil",
                ],
                onChanged: (val) => setState(() => _ttsLang = val),
              ),
              const SizedBox(height: 6),
              const Text(
                "⚠️ ElevenLabs does not support Sinhala. Use gTTS or Google Cloud TTS for Sinhala output.",
                style: TextStyle(fontSize: 11, color: AppTheme.textDim),
              ),
            ],
          ),
        ),
        _buildSectionCard(
          title: "🔑 VOICE SERVICE API KEYS",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildControllerTextField(
                "ElevenLabs API Key (Neural voice cloning — English)",
                _elevenKeyController,
                hint: "eb-...",
                obscure: true,
              ),
              const SizedBox(height: 14),
              _buildControllerTextField(
                "Google Cloud API Key (Premium Sinhala/Tamil TTS)",
                _googleTtsKeyController,
                hint: "AIza...",
                obscure: true,
              ),
              const SizedBox(height: 6),
              const Text(
                "Google Cloud TTS key enables the high-quality si-LK-Standard-A Sinhala voice.",
                style: TextStyle(fontSize: 11, color: AppTheme.textDim),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 4. PLUGINS (CONNECTIONS) TAB
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildConnectionsTab() {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        _buildSectionCard(
          title: "CORE PLUGINS",
          child: Column(
            children: [
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Text("🌐", style: TextStyle(fontSize: 18)),
                title: const Text("Web Browser Agent", style: TextStyle(color: Colors.white, fontSize: 14)),
                trailing: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: const Color(0xFF00FF87).withOpacity(0.15),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: const Text("Active", style: TextStyle(color: Color(0xFF00FF87), fontSize: 11, fontWeight: FontWeight.w600)),
                ),
              ),
              const Divider(color: AppTheme.border),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Text("📂", style: TextStyle(fontSize: 18)),
                title: const Text("File Manager", style: TextStyle(color: Colors.white, fontSize: 14)),
                trailing: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: const Color(0xFF00FF87).withOpacity(0.15),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: const Text("Active", style: TextStyle(color: Color(0xFF00FF87), fontSize: 11, fontWeight: FontWeight.w600)),
                ),
              ),
              const Divider(color: AppTheme.border),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                secondary: const Text("🔍", style: TextStyle(fontSize: 18)),
                title: const Text("Live Internet Search", style: TextStyle(color: Colors.white, fontSize: 14)),
                subtitle: const Text("Search the web in real time for up-to-date answers", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
                value: _webSearch,
                activeColor: const Color(0xFF6B4CFF),
                onChanged: (val) => setState(() => _webSearch = val),
              ),
            ],
          ),
        ),
        _buildSectionCard(
          title: "GOOGLE PLUGINS (CONNECTORS)",
          child: Column(
            children: [
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Text("📧", style: TextStyle(fontSize: 18)),
                title: const Text("Gmail Plugin", style: TextStyle(color: Colors.white, fontSize: 14)),
                subtitle: Text(_gmailLinked ? "Active" : "Disconnected", style: TextStyle(color: _gmailLinked ? const Color(0xFF00FF87) : AppTheme.textDim, fontSize: 12)),
                trailing: ElevatedButton(
                  style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF6B4CFF)),
                  onPressed: _gmailLinked
                      ? null
                      : () async {
                          final res = await widget.apiService.authGmail();
                          if (res?['status'] == 'success') {
                            setState(() => _gmailLinked = true);
                          }
                          if (mounted) {
                            ScaffoldMessenger.of(context).showSnackBar(
                              SnackBar(content: Text(res?['message'] ?? "Gmail authorization requested.")),
                            );
                          }
                        },
                  child: Text(_gmailLinked ? "Linked" : "Connect", style: const TextStyle(fontSize: 12, color: Colors.white)),
                ),
              ),
              const Divider(color: AppTheme.border),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Text("📅", style: TextStyle(fontSize: 18)),
                title: const Text("Google Calendar Plugin", style: TextStyle(color: Colors.white, fontSize: 14)),
                subtitle: Text(_calendarLinked ? "Active" : "Disconnected", style: TextStyle(color: _calendarLinked ? const Color(0xFF00FF87) : AppTheme.textDim, fontSize: 12)),
                trailing: ElevatedButton(
                  style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF6B4CFF)),
                  onPressed: _calendarLinked
                      ? null
                      : () async {
                          final res = await widget.apiService.authCalendar();
                          if (res?['status'] == 'success') {
                            setState(() => _calendarLinked = true);
                          }
                          if (mounted) {
                            ScaffoldMessenger.of(context).showSnackBar(
                              SnackBar(content: Text(res?['message'] ?? "Calendar authorization requested.")),
                            );
                          }
                        },
                  child: Text(_calendarLinked ? "Linked" : "Connect", style: const TextStyle(fontSize: 12, color: Colors.white)),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 5. DEVICES TAB
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildDevicesTab() {
    final ip = _syncStatus?['local_ip'] ?? "Unknown";
    final token = _syncStatus?['pairing_token'] ?? "";
    final qrDataUri = _syncStatus?['pairing_qr']?.toString() ?? "";

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        _buildSectionCard(
          title: "DEVICE PAIRING",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(Icons.wifi_tethering_rounded, color: Color(0xFF00F2FE), size: 18),
                  const SizedBox(width: 8),
                  Text("Backend Host IP: $ip", style: const TextStyle(color: Colors.white, fontSize: 13, fontWeight: FontWeight.w600)),
                ],
              ),
              if (token.toString().isNotEmpty) ...[
                const SizedBox(height: 6),
                Text("Pairing Code: $token", style: const TextStyle(color: Color(0xFF6B4CFF), fontSize: 12, fontWeight: FontWeight.w600)),
              ],
              if (qrDataUri.startsWith("data:image")) ...[
                const SizedBox(height: 14),
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Image.memory(
                    base64Decode(qrDataUri.split(',').last),
                    width: 160,
                    height: 160,
                  ),
                ),
              ],
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton.icon(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF6B4CFF),
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    padding: const EdgeInsets.symmetric(vertical: 12),
                  ),
                  icon: const Icon(Icons.qr_code_scanner_rounded),
                  label: const Text("Scan Desktop QR Code to Pair"),
                  onPressed: () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (_) => Scaffold(
                          appBar: AppBar(title: const Text("Scan Pairing QR")),
                          body: MobileScanner(
                            onDetect: (capture) async {
                              final barcodes = capture.barcodes;
                              for (final barcode in barcodes) {
                                if (barcode.rawValue != null) {
                                  try {
                                    final val = barcode.rawValue!;
                                    // Parse JSON {"ip": ..., "port": ..., "token": ...} or IP:Port|Token
                                    if (val.trim().startsWith('{')) {
                                      final decoded = jsonDecode(val);
                                      final hostIp = decoded['ip']?.toString() ?? '127.0.0.1';
                                      final hostPort = int.tryParse(decoded['port']?.toString() ?? '8000') ?? 8000;
                                      final hostToken = decoded['token']?.toString() ?? '';
                                      await widget.apiService.updateConnection(hostIp, hostPort, hostToken);
                                    }
                                    if (mounted) {
                                      Navigator.pop(context);
                                      _fetchBackendStatus();
                                      ScaffoldMessenger.of(context).showSnackBar(
                                        SnackBar(content: Text("Paired with desktop host: $val")),
                                      );
                                    }
                                    break;
                                  } catch (_) {}
                                }
                              }
                            },
                          ),
                        ),
                      ),
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 6. SMART HOME (IOT) TAB (Inline Cards matching Desktop)
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildIotTab() {
    final tasmotaConnected = _activeIot.containsKey('tasmota');
    final wledConnected = _activeIot.containsKey('wled');
    final hueConnected = _activeIot.containsKey('philips_hue');
    final tuyaConnected = _activeIot.containsKey('tuya');

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        // Tasmota Connector
        _buildSectionCard(
          title: "🔌 TASMOTA / SONOFF SMART PLUG",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text("Connect your local Tasmota-flashed smart plugs and switches.", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
              const SizedBox(height: 10),
              _buildControllerTextField("Device IP Address", _iotTasmotaIpController, hint: "e.g. 192.168.1.50"),
              const SizedBox(height: 10),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: tasmotaConnected ? const Color(0xFF00FF87).withOpacity(0.2) : const Color(0xFF6B4CFF),
                    foregroundColor: tasmotaConnected ? const Color(0xFF00FF87) : Colors.white,
                  ),
                  onPressed: () => _connectIoTVendor('tasmota', {'ip_address': _iotTasmotaIpController.text.trim()}),
                  child: Text(tasmotaConnected ? "Connected" : "Connect"),
                ),
              ),
            ],
          ),
        ),

        // WLED Connector
        _buildSectionCard(
          title: "🌈 WLED STRIP LIGHTS",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text("Control ESP32-based addressable LED strip lights locally.", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
              const SizedBox(height: 10),
              _buildControllerTextField("WLED IP Address", _iotWledIpController, hint: "e.g. 192.168.1.52"),
              const SizedBox(height: 10),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: wledConnected ? const Color(0xFF00FF87).withOpacity(0.2) : const Color(0xFF6B4CFF),
                    foregroundColor: wledConnected ? const Color(0xFF00FF87) : Colors.white,
                  ),
                  onPressed: () => _connectIoTVendor('wled', {'ip_address': _iotWledIpController.text.trim()}),
                  child: Text(wledConnected ? "Connected" : "Connect"),
                ),
              ),
            ],
          ),
        ),

        // Philips Hue Connector
        _buildSectionCard(
          title: "💡 PHILIPS HUE BRIDGE",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text("Connect your Hue Bridge for premium local lighting control.", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
              const SizedBox(height: 10),
              _buildControllerTextField("Bridge IP Address", _iotHueIpController, hint: "e.g. 192.168.1.40"),
              const SizedBox(height: 10),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: hueConnected ? const Color(0xFF00FF87).withOpacity(0.2) : const Color(0xFF6B4CFF),
                    foregroundColor: hueConnected ? const Color(0xFF00FF87) : Colors.white,
                  ),
                  onPressed: () => _connectIoTVendor('philips_hue', {'bridge_ip': _iotHueIpController.text.trim()}),
                  child: Text(hueConnected ? "Connected" : "Connect"),
                ),
              ),
            ],
          ),
        ),

        // Tuya Connector
        _buildSectionCard(
          title: "🏠 TUYA / SMART LIFE (CLOUD)",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text("Connect global cloud-based Tuya IoT devices.", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
              const SizedBox(height: 10),
              _buildControllerTextField("Access ID / Client ID", _iotTuyaIdController, hint: "Access ID"),
              const SizedBox(height: 10),
              _buildControllerTextField("Access Secret", _iotTuyaSecretController, hint: "Access Secret Key", obscure: true),
              const SizedBox(height: 10),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: tuyaConnected ? const Color(0xFF00FF87).withOpacity(0.2) : const Color(0xFF6B4CFF),
                    foregroundColor: tuyaConnected ? const Color(0xFF00FF87) : Colors.white,
                  ),
                  onPressed: () => _connectIoTVendor('tuya', {
                    'api_key': _iotTuyaIdController.text.trim(),
                    'api_secret': _iotTuyaSecretController.text.trim(),
                  }),
                  child: Text(tuyaConnected ? "Connected" : "Connect"),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Future<void> _connectIoTVendor(String vendorId, Map<String, dynamic> config) async {
    final ok = await widget.apiService.activateIoTConnector(vendorId, config);
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(ok ? "Successfully connected to $vendorId!" : "Failed to connect to $vendorId"),
          backgroundColor: ok ? Colors.green : Colors.redAccent,
        ),
      );
      _fetchBackendStatus();
    }
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 7. ENGINE (AI) TAB (Core Brain + LiteRT-LM + Vision + Privacy Mode)
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildAIEngineTab() {
    final isModelDownloaded = _litertStatus?['litert_model_downloaded'] == true;
    final isCloud = !['gemma-litert', 'llama-3', 'mistral'].contains(_selectedModelId);
    final isCustom = _selectedModelId == 'custom';

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        _buildSectionCard(
          title: "CORE BRAIN",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildDropdownField(
                label: "Model Authority",
                value: _selectedModelId,
                items: const [
                  "gemma-litert",
                  "llama-3",
                  "mistral",
                  "gpt-4",
                  "claude-3",
                  "deepseek",
                  "kimi",
                  "grok",
                  "gemini-3.8-flash",
                  "groq",
                  "openrouter",
                  "mistral-large",
                  "custom",
                ],
                displayNames: const [
                  "🔒 ⭐ Gemma 4 E2B — Fast · Multilingual · GPU",
                  "🔒 Phi-3 Mini — Basic · English Only · CPU",
                  "🔒 Mistral 7B — Moderate · English · CPU",
                  "☁️ GPT-4 Turbo — Premium · Strongest Reasoning",
                  "☁️ Claude 3.5 Sonnet — Premium · Best Writing",
                  "☁️ DeepSeek V3 — Affordable · Great for Code",
                  "☁️ Kimi (Moonshot AI) — 128k Long Context",
                  "☁️ Grok 2 — Real-time Knowledge · Witty",
                  "☁️ Gemini 3.8 Flash — Free Tier · Multimodal",
                  "☁️ Groq (LLaMA 3.3 70B) — Ultra-Fast Cloud",
                  "☁️ OpenRouter — Universal Multi-Model Gateway",
                  "☁️ Mistral Large — Enterprise European LLM",
                  "⚙️ Custom Model (OpenAI-Compatible / Any Endpoint)",
                ],
                onChanged: (val) => setState(() => _selectedModelId = val),
              ),
              const SizedBox(height: 8),
              Text(
                _modelHints[_selectedModelId] ?? "",
                style: const TextStyle(fontSize: 11, color: AppTheme.textDim, height: 1.4),
              ),
              if (isCustom) ...[
                const SizedBox(height: 14),
                _buildControllerTextField(
                  "Custom Base URL (OpenAI-compatible)",
                  _customBaseUrlController,
                  hint: "e.g. https://api.groq.com/openai/v1 or https://openrouter.ai/api/v1",
                ),
                const SizedBox(height: 12),
                _buildControllerTextField(
                  "Custom Model Identifier",
                  _customModelNameController,
                  hint: "e.g. llama-3.3-70b-versatile or anthropic/claude-3.5-sonnet",
                ),
              ],
              if (isCloud) ...[
                const SizedBox(height: 14),
                _buildControllerTextField(
                  "Provider API Key",
                  _apiKeyController,
                  hint: "Enter API key for selected provider...",
                  obscure: true,
                ),
              ],
            ],
          ),
        ),

        // LiteRT-LM Model (Gemma 4)
        _buildSectionCard(
          title: "🚀 LITERT-LM MODEL (GEMMA 4)",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    isModelDownloaded ? Icons.check_circle_rounded : Icons.warning_amber_rounded,
                    color: isModelDownloaded ? const Color(0xFF34D399) : const Color(0xFFF0B400),
                    size: 18,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      isModelDownloaded
                          ? "✅ Gemma 4 E2B model ready"
                          : "⚠ Model not downloaded — Download Gemma 4 E2B (~1.5 GB) for fast local inference.",
                      style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600),
                    ),
                  ),
                ],
              ),
              if (_litertStatus != null) ...[
                const SizedBox(height: 6),
                Text(
                  isModelDownloaded
                      ? "Model size: ${_litertStatus?['litert_model_size_mb'] ?? ''} MB | Engine: ${_litertStatus?['engine'] ?? 'LiteRT'}"
                      : (_litertStatus?['gguf_available'] == true
                          ? "Currently using legacy Phi-3/Mistral fallback"
                          : "No local model available"),
                  style: const TextStyle(color: AppTheme.textDim, fontSize: 11),
                ),
              ],
              if (!isModelDownloaded) ...[
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF34D399),
                      foregroundColor: Colors.black,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    ),
                    icon: _isDownloadingLiteRT
                        ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.black))
                        : const Icon(Icons.download_rounded, size: 16),
                    label: Text(
                      _isDownloadingLiteRT ? "⬇ Downloading..." : "⬇ Download",
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                    onPressed: _isDownloadingLiteRT
                        ? null
                        : () async {
                            setState(() => _isDownloadingLiteRT = true);
                            await widget.apiService.downloadLiteRTModel();
                            if (mounted) {
                              ScaffoldMessenger.of(context).showSnackBar(
                                const SnackBar(content: Text("LiteRT-LM Gemma 4 E2B download started.")),
                              );
                            }
                          },
                  ),
                ),
              ],
            ],
          ),
        ),

        // Vision Settings
        _buildSectionCard(
          title: "VISION SETTINGS",
          child: _buildDropdownField(
            label: "Object Recognition Mode",
            value: _visionMode,
            items: const ["cloud", "local"],
            displayNames: const [
              "Cloud (LLM Configured)",
              "Local (On-Device MobileNet-SSD)",
            ],
            onChanged: (val) => setState(() => _visionMode = val),
          ),
        ),

        // Privacy Mode
        _buildSectionCard(
          title: "🛡️ PRIVACY MODE",
          child: SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text(
              "Enable Privacy Mode for Cloud LLM",
              style: TextStyle(fontSize: 13, color: Color(0xFFF0D000), fontWeight: FontWeight.w600),
            ),
            subtitle: const Text(
              "When enabled, your personal memories, chat history, and sensitive data (names, emails, phone numbers) are stripped before each request is sent to a cloud AI provider.",
              style: TextStyle(fontSize: 11, color: AppTheme.textDim, height: 1.4),
            ),
            value: _privacyMode,
            activeColor: const Color(0xFFF0B400),
            onChanged: (val) => setState(() => _privacyMode = val),
          ),
        ),
      ],
    );
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 8. MEMORY TAB (Inline Search + Personal Details + General Details)
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildMemoryTab() {
    final filtered = _memories.where((m) {
      final fact = (m['fact'] ?? '').toString().toLowerCase();
      return _memorySearchQuery.isEmpty || fact.contains(_memorySearchQuery.toLowerCase());
    }).toList();

    final personalList = filtered.where((m) => (m['category'] ?? 'general') == 'personal').toList();
    final generalList = filtered.where((m) => (m['category'] ?? 'general') != 'personal').toList();

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        // Search Bar
        Container(
          margin: const EdgeInsets.only(bottom: 16),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
          decoration: BoxDecoration(
            color: const Color(0xFF6B4CFF).withOpacity(0.1),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: const Color(0xFF6B4CFF), width: 0.8),
          ),
          child: Row(
            children: [
              const Text("🔍", style: TextStyle(fontSize: 16)),
              const SizedBox(width: 10),
              Expanded(
                child: TextField(
                  controller: _memorySearchController,
                  style: const TextStyle(color: Colors.white, fontSize: 13),
                  decoration: const InputDecoration(
                    hintText: "Search memories...",
                    hintStyle: TextStyle(color: AppTheme.textDim, fontSize: 13),
                    border: InputBorder.none,
                  ),
                  onChanged: (val) => setState(() => _memorySearchQuery = val),
                ),
              ),
            ],
          ),
        ),

        // Personal Details
        _buildSectionCard(
          title: "PERSONAL DETAILS",
          child: Column(
            children: [
              if (personalList.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 12),
                  child: Text("No personal details saved.", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
                )
              else
                ...personalList.map((m) => _buildMemoryItemRow(m)),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: _buildControllerTextField(
                      "Add personal detail...",
                      _personalMemoryController,
                    ),
                  ),
                  const SizedBox(width: 8),
                  ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF6B4CFF),
                      foregroundColor: Colors.white,
                      minimumSize: const Size(44, 44),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    ),
                    onPressed: () => _addMemoryFact('personal', _personalMemoryController),
                    child: const Text("+", style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                  ),
                ],
              ),
            ],
          ),
        ),

        // General Details
        _buildSectionCard(
          title: "GENERAL DETAILS",
          child: Column(
            children: [
              if (generalList.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 12),
                  child: Text("No general details saved.", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
                )
              else
                ...generalList.map((m) => _buildMemoryItemRow(m)),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: _buildControllerTextField(
                      "Add general detail...",
                      _generalMemoryController,
                    ),
                  ),
                  const SizedBox(width: 8),
                  ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFF6B4CFF),
                      foregroundColor: Colors.white,
                      minimumSize: const Size(44, 44),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    ),
                    onPressed: () => _addMemoryFact('general', _generalMemoryController),
                    child: const Text("+", style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                  ),
                ],
              ),
            ],
          ),
        ),

        // Chat Sessions & Transcripts
        _buildSectionCard(
          title: "CHAT SESSIONS & TRANSCRIPTS",
          child: ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.history_rounded, color: Color(0xFF6B4CFF)),
            title: const Text("Chat History", style: TextStyle(color: Colors.white, fontSize: 14, fontWeight: FontWeight.w500)),
            subtitle: const Text("Review previous conversations and session logs", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
            trailing: const Icon(Icons.chevron_right, color: AppTheme.textDim),
            onTap: () {
              Navigator.push(context, MaterialPageRoute(builder: (_) => ChatHistoryScreen(apiService: widget.apiService)));
            },
          ),
        ),
      ],
    );
  }

  Widget _buildMemoryItemRow(dynamic m) {
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: AppTheme.surface,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppTheme.border, width: 0.5),
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(m['fact']?.toString() ?? '', style: const TextStyle(color: Colors.white, fontSize: 13)),
          ),
          InkWell(
            onTap: () async {
              await widget.apiService.deleteMemory(m['id']);
              _fetchBackendStatus();
            },
            child: const Padding(
              padding: EdgeInsets.all(4.0),
              child: Text("✕", style: TextStyle(color: Colors.redAccent, fontSize: 14, fontWeight: FontWeight.bold)),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _addMemoryFact(String category, TextEditingController controller) async {
    final text = controller.text.trim();
    if (text.isEmpty) return;
    controller.clear();
    await widget.apiService.addMemory(text, category);
    _fetchBackendStatus();
  }

  // ═════════════════════════════════════════════════════════════════════════
  // 9. AUTOMATIONS TAB (Inline New Automation Builder + Active Rules)
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildAutomationsTab() {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        _buildSectionCard(
          title: "NEW AUTOMATION",
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildControllerTextField("Rule Name (e.g. Battery Saver)", _autoNameController),
              const SizedBox(height: 12),
              _buildDropdownField(
                label: "Device",
                value: _autoDevice,
                items: const ["both", "desktop", "mobile"],
                displayNames: const [
                  "Both (Desktop & Mobile)",
                  "Desktop only",
                  "Mobile only",
                ],
                onChanged: (val) => setState(() => _autoDevice = val),
              ),
              const SizedBox(height: 12),
              _buildDropdownField(
                label: "Trigger",
                value: _autoTrigger,
                items: const [
                  "time",
                  "battery",
                  "email",
                  "weather",
                  "stock",
                  "voice",
                  "calendar_reminder",
                ],
                displayNames: const [
                  "Time of Day",
                  "Battery Level",
                  "Incoming Email",
                  "Weather Condition",
                  "Stock Price",
                  "Voice Phrase",
                  "Calendar Reminder",
                ],
                onChanged: (val) => setState(() => _autoTrigger = val),
              ),
              const SizedBox(height: 12),

              // Dynamic Trigger Config Fields (matching Desktop settings.html)
              if (_autoTrigger == 'time')
                _buildControllerTextField("Time (HH:MM)", _triggerTimeController, hint: "08:00"),
              if (_autoTrigger == 'battery')
                _buildControllerTextField("Battery % threshold (e.g. 20)", _triggerBatteryController, hint: "20"),
              if (_autoTrigger == 'email')
                _buildControllerTextField("Sender email address", _triggerEmailController, hint: "boss@company.com"),
              if (_autoTrigger == 'weather')
                _buildControllerTextField("Condition (e.g. rain, clouds, clear)", _triggerWeatherController, hint: "rain"),
              if (_autoTrigger == 'stock')
                Row(
                  children: [
                    Expanded(
                      flex: 2,
                      child: _buildControllerTextField("Symbol (e.g. AAPL)", _triggerStockSymbolController),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      flex: 2,
                      child: _buildDropdownField(
                        label: "Direction",
                        value: _triggerStockDir,
                        items: const ["above", "below"],
                        displayNames: const ["Above", "Below"],
                        onChanged: (val) => setState(() => _triggerStockDir = val),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      flex: 2,
                      child: _buildControllerTextField("Price", _triggerStockPriceController),
                    ),
                  ],
                ),
              if (_autoTrigger == 'voice')
                _buildControllerTextField("Spoken phrase (e.g. initiate lockdown)", _triggerVoiceController),
              if (_autoTrigger == 'calendar_reminder')
                _buildControllerTextField("Minutes before meeting (e.g. 5)", _triggerCalendarMinsController),

              const SizedBox(height: 12),
              _buildDropdownField(
                label: "Action",
                value: _autoAction,
                items: const [
                  "open_app",
                  "close_app",
                  "media_control",
                  "notification",
                  "voice_alert",
                ],
                displayNames: const [
                  "Open Application",
                  "Close Application",
                  "Media Command (Pause/Next)",
                  "Push Notification",
                  "Voice Alert (Speak)",
                ],
                onChanged: (val) => setState(() => _autoAction = val),
              ),
              const SizedBox(height: 12),
              _buildControllerTextField("Target (e.g. Slack or Notification text)", _autoActionValController),
              const SizedBox(height: 14),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF6B4CFF),
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                  onPressed: _addAutomationRule,
                  child: const Text("Add Rule", style: TextStyle(fontWeight: FontWeight.w600)),
                ),
              ),
            ],
          ),
        ),

        _buildSectionCard(
          title: "ACTIVE RULES",
          child: Column(
            children: [
              if (_automations.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 12),
                  child: Text("No active automations.", style: TextStyle(color: AppTheme.textDim, fontSize: 12)),
                )
              else
                ..._automations.map((a) => Container(
                      margin: const EdgeInsets.only(bottom: 8),
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                      decoration: BoxDecoration(
                        color: AppTheme.surface,
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: AppTheme.border, width: 0.5),
                      ),
                      child: Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(a['name']?.toString() ?? '', style: const TextStyle(color: Colors.white, fontSize: 13, fontWeight: FontWeight.w600)),
                                const SizedBox(height: 2),
                                Text(
                                  "${a['trigger_type']} ➔ ${a['action_type']} (${a['device'] ?? 'both'})",
                                  style: const TextStyle(color: AppTheme.textDim, fontSize: 11),
                                ),
                              ],
                            ),
                          ),
                          InkWell(
                            onTap: () async {
                              await widget.apiService.deleteAutomation(a['id']);
                              _fetchBackendStatus();
                            },
                            child: const Padding(
                              padding: EdgeInsets.all(4.0),
                              child: Text("✕", style: TextStyle(color: Colors.redAccent, fontSize: 14, fontWeight: FontWeight.bold)),
                            ),
                          ),
                        ],
                      ),
                    )),
            ],
          ),
        ),
      ],
    );
  }

  Future<void> _addAutomationRule() async {
    final name = _autoNameController.text.trim();
    if (name.isEmpty) return;
    final actionVal = _autoActionValController.text.trim();

    Map<String, dynamic> triggerConfig = {};
    if (_autoTrigger == 'time') {
      triggerConfig = {'time': _triggerTimeController.text.trim()};
    } else if (_autoTrigger == 'battery') {
      triggerConfig = {'threshold': _triggerBatteryController.text.trim()};
    } else if (_autoTrigger == 'email') {
      triggerConfig = {'sender': _triggerEmailController.text.trim()};
    } else if (_autoTrigger == 'weather') {
      triggerConfig = {'condition': _triggerWeatherController.text.trim()};
    } else if (_autoTrigger == 'stock') {
      triggerConfig = {
        'symbol': _triggerStockSymbolController.text.trim(),
        'direction': _triggerStockDir,
        'price': _triggerStockPriceController.text.trim(),
      };
    } else if (_autoTrigger == 'voice') {
      triggerConfig = {'phrase': _triggerVoiceController.text.trim()};
    } else if (_autoTrigger == 'calendar_reminder') {
      triggerConfig = {'minutes': _triggerCalendarMinsController.text.trim()};
    }

    Map<String, dynamic> actionConfig = {};
    if (_autoAction == 'open_app' || _autoAction == 'close_app') {
      actionConfig = {'app_name': actionVal};
    } else if (_autoAction == 'media_control') {
      actionConfig = {'command': actionVal};
    } else if (_autoAction == 'notification' || _autoAction == 'voice_alert') {
      actionConfig = {'message': actionVal};
    }

    await widget.apiService.addAutomation({
      'name': name,
      'trigger_type': _autoTrigger,
      'trigger_config': triggerConfig,
      'action_type': _autoAction,
      'action_config': actionConfig,
      'device': _autoDevice,
    });

    _autoNameController.clear();
    _autoActionValController.clear();
    _fetchBackendStatus();
  }

  // ═════════════════════════════════════════════════════════════════════════
  // REUSABLE UI BUILDERS
  // ═════════════════════════════════════════════════════════════════════════
  Widget _buildSectionCard({required String title, required Widget child}) {
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF1E293B).withOpacity(0.5),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppTheme.border, width: 0.8),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: GoogleFonts.inter(
              fontSize: 10,
              fontWeight: FontWeight.w700,
              letterSpacing: 1.3,
              color: const Color(0xFF6B4CFF),
            ),
          ),
          const SizedBox(height: 12),
          child,
        ],
      ),
    );
  }

  Widget _buildControllerTextField(
    String label,
    TextEditingController controller, {
    String? hint,
    bool obscure = false,
  }) {
    return TextField(
      controller: controller,
      obscureText: obscure,
      style: const TextStyle(color: Colors.white, fontSize: 13),
      decoration: InputDecoration(
        labelText: label,
        hintText: hint,
        labelStyle: const TextStyle(color: AppTheme.textDim, fontSize: 12),
        hintStyle: const TextStyle(color: AppTheme.textDim, fontSize: 12),
        filled: true,
        fillColor: AppTheme.surface,
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(10), borderSide: BorderSide.none),
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      ),
    );
  }

  Widget _buildDropdownField({
    required String label,
    required String value,
    required List<String> items,
    List<String>? displayNames,
    required Function(String) onChanged,
  }) {
    final validItems = items.contains(value) ? items : [value, ...items];

    return DropdownButtonFormField<String>(
      value: value,
      isExpanded: true,
      decoration: InputDecoration(
        labelText: label,
        labelStyle: const TextStyle(color: AppTheme.textDim, fontSize: 12),
        filled: true,
        fillColor: AppTheme.surface,
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(10), borderSide: BorderSide.none),
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      ),
      dropdownColor: const Color(0xFF1E293B),
      style: const TextStyle(color: Colors.white, fontSize: 13),
      items: validItems.map((it) {
        final index = items.indexOf(it);
        final title = (displayNames != null && index >= 0 && index < displayNames.length) ? displayNames[index] : it;
        return DropdownMenuItem<String>(
          value: it,
          child: Text(title, overflow: TextOverflow.ellipsis),
        );
      }).toList(),
      onChanged: (val) {
        if (val != null) onChanged(val);
      },
    );
  }
}
