import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../services/api_service.dart';
import '../services/llm_config_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_container.dart';

class ConversationScreen extends StatefulWidget {
  const ConversationScreen({Key? key}) : super(key: key);

  @override
  State<ConversationScreen> createState() => _ConversationScreenState();
}

class _ConversationScreenState extends State<ConversationScreen> {
  final ApiService _apiService = ApiService();
  final TextEditingController _controller = TextEditingController();
  final List<Map<String, String>> _messages = [];
  bool _isLoading = false;

  Future<void> _send(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;
    _controller.clear();
    setState(() {
      _messages.add({'role': 'user', 'content': trimmed});
      _isLoading = true;
    });

    final prefs = await SharedPreferences.getInstance();
    final config = await LLMConfigService().loadConfig();
    final res = await _apiService.sendQuery(
      query: trimmed,
      isVoice: false,
      language: prefs.getString('language') ?? 'English',
      assistantName: prefs.getString('assistant_name') ?? 'Kruuboo',
      llmProvider: config?.provider ?? 'Local',
      llmModel: config?.model ?? 'gemma-litert',
      apiKey: config?.apiKey ?? '',
    );

    if (mounted) {
      setState(() {
        _isLoading = false;
        _messages.add({
          'role': 'assistant',
          'content': (res?['response'] ?? 'Could not reach Kruuboo backend.').toString(),
        });
      });
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.background,
      appBar: AppBar(
        backgroundColor: AppTheme.background,
        elevation: 0,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new, size: 18),
          onPressed: () => Navigator.pop(context),
        ),
        title: Text(
          'CONVERSATION',
          style: GoogleFonts.inter(
            fontSize: 13,
            fontWeight: FontWeight.w700,
            letterSpacing: 2,
            color: Colors.white,
          ),
        ),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(0.5),
          child: Container(height: 0.5, color: AppTheme.border),
        ),
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView.builder(
                padding: const EdgeInsets.all(16),
                itemCount: _messages.length,
                itemBuilder: (context, index) {
                  final m = _messages[index];
                  final isUser = m['role'] == 'user';
                  return Align(
                    alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
                    child: Container(
                      margin: const EdgeInsets.only(bottom: 10),
                      padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 11),
                      constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.75),
                      decoration: BoxDecoration(
                        color: isUser ? const Color(0xFF6B4CFF).withOpacity(0.2) : AppTheme.surface,
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(
                          color: isUser ? const Color(0xFF6B4CFF).withOpacity(0.4) : AppTheme.border,
                        ),
                      ),
                      child: Text(
                        m['content'] ?? '',
                        style: GoogleFonts.inter(fontSize: 14, color: Colors.white, height: 1.45),
                      ),
                    ),
                  );
                },
              ),
            ),
            if (_isLoading)
              const LinearProgressIndicator(
                backgroundColor: Colors.transparent,
                color: Color(0xFF6B4CFF),
              ),
            Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(
                    child: GlassContainer(
                      borderRadius: 24,
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      child: TextField(
                        controller: _controller,
                        onSubmitted: _send,
                        style: const TextStyle(color: Colors.white, fontSize: 14),
                        decoration: const InputDecoration(
                          hintText: 'Message Kruuboo...',
                          hintStyle: TextStyle(color: AppTheme.textDim, fontSize: 13),
                          border: InputBorder.none,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FloatingActionButton.small(
                    backgroundColor: const Color(0xFF6B4CFF),
                    onPressed: () => _send(_controller.text),
                    child: const Icon(Icons.send_rounded, size: 17, color: Colors.white),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
