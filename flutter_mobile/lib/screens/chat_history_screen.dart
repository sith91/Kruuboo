import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../services/api_service.dart';
import '../services/llm_config_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_container.dart';

class ChatHistoryScreen extends StatefulWidget {
  final ApiService apiService;
  final void Function(String chatId, List<Map<String, dynamic>> messages)? onResumeSession;

  const ChatHistoryScreen({
    Key? key,
    required this.apiService,
    this.onResumeSession,
  }) : super(key: key);

  @override
  _ChatHistoryScreenState createState() => _ChatHistoryScreenState();
}

class _ChatHistoryScreenState extends State<ChatHistoryScreen> {
  List<dynamic> _sessions = [];
  bool _loading = true;
  String? _errorMsg;

  @override
  void initState() {
    super.initState();
    _loadSessions();
  }

  Future<void> _loadSessions() async {
    setState(() {
      _loading = true;
      _errorMsg = null;
    });
    final sessions = await widget.apiService.getChatSessions();
    if (mounted) {
      setState(() {
        _sessions = sessions;
        _loading = false;
      });
    }
  }

  Future<void> _deleteSession(String chatId) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        backgroundColor: const Color(0xFF1C1C1E),
        title: Text('Delete Conversation',
            style: GoogleFonts.inter(color: AppTheme.text)),
        content: Text(
          'This conversation will be permanently deleted.',
          style: GoogleFonts.inter(color: AppTheme.textDim, fontSize: 14),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppTheme.error),
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (confirmed == true) {
      await widget.apiService.deleteChat(chatId);
      _loadSessions();
    }
  }

  void _openSession(Map<String, dynamic> session) async {
    await Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => _ChatDetailScreen(
          apiService: widget.apiService,
          session: session,
          onResume: widget.onResumeSession != null
              ? (chatId, msgs) {
                  Navigator.pop(context); // pop detail
                  if (Navigator.canPop(context)) {
                    Navigator.pop(context); // pop history if pushed
                  }
                  widget.onResumeSession!(chatId, msgs);
                }
              : null,
        ),
      ),
    );
    _loadSessions();
  }

  String _formatDate(String? isoStr) {
    if (isoStr == null) return '';
    try {
      final dt = DateTime.parse(isoStr).toLocal();
      final now = DateTime.now();
      final diff = now.difference(dt);
      if (diff.inDays == 0) {
        final h = dt.hour.toString().padLeft(2, '0');
        final m = dt.minute.toString().padLeft(2, '0');
        return 'Today $h:$m';
      } else if (diff.inDays == 1) {
        return 'Yesterday';
      } else if (diff.inDays < 7) {
        const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
        return days[dt.weekday - 1];
      } else {
        return '${dt.day}/${dt.month}/${dt.year}';
      }
    } catch (_) {
      return isoStr;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.background,
      appBar: AppBar(
        backgroundColor: AppTheme.background,
        centerTitle: true,
        automaticallyImplyLeading: Navigator.canPop(context),
        title: Text(
          'CHAT HISTORY',
          style: GoogleFonts.inter(
            fontSize: 13,
            fontWeight: FontWeight.w700,
            letterSpacing: 2,
            color: AppTheme.textDim,
          ),
        ),
        leading: Navigator.canPop(context)
            ? IconButton(
                icon: const Icon(Icons.arrow_back_ios_new, size: 18),
                onPressed: () => Navigator.pop(context),
              )
            : null,
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh_rounded, size: 20),
            onPressed: _loadSessions,
            tooltip: 'Refresh',
          ),
        ],
        elevation: 0,
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(0.5),
          child: Container(height: 0.5, color: AppTheme.border),
        ),
      ),
      body: _loading
          ? const Center(
              child: CircularProgressIndicator(color: AppTheme.accent))
          : _errorMsg != null
              ? Center(
                  child: Text(_errorMsg!,
                      style: const TextStyle(color: AppTheme.textDim)))
              : _sessions.isEmpty
                  ? _buildEmpty()
                  : RefreshIndicator(
                      onRefresh: _loadSessions,
                      color: AppTheme.accent,
                      child: ListView.builder(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 16, vertical: 12),
                        itemCount: _sessions.length,
                        itemBuilder: (ctx, i) =>
                            _buildSessionTile(_sessions[i]),
                      ),
                    ),
    );
  }

  Widget _buildEmpty() {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(Icons.chat_bubble_outline_rounded,
              size: 56, color: AppTheme.textDim.withOpacity(0.4)),
          const SizedBox(height: 16),
          Text('No conversations yet',
              style: GoogleFonts.inter(
                  color: AppTheme.textDim,
                  fontSize: 15,
                  fontWeight: FontWeight.w500)),
          const SizedBox(height: 6),
          Text('Your past chats will appear here.',
              style: GoogleFonts.inter(color: AppTheme.textDim, fontSize: 13)),
        ],
      ),
    );
  }

  Widget _buildSessionTile(dynamic session) {
    final chatId = session['chat_id'] as String;
    final firstMsg = session['first_message'] as String? ?? '';
    final msgCount = session['message_count'] as int? ?? 0;
    final lastAt = _formatDate(session['last_at'] as String?);

    return Dismissible(
      key: Key(chatId),
      direction: DismissDirection.endToStart,
      background: Container(
        alignment: Alignment.centerRight,
        padding: const EdgeInsets.only(right: 20),
        margin: const EdgeInsets.only(bottom: 10),
        decoration: BoxDecoration(
          color: AppTheme.error.withOpacity(0.15),
          borderRadius: BorderRadius.circular(14),
        ),
        child: const Icon(Icons.delete_outline_rounded,
            color: AppTheme.error, size: 22),
      ),
      confirmDismiss: (_) async {
        await _deleteSession(chatId);
        return false;
      },
      child: GestureDetector(
        onTap: () => _openSession(session),
        child: Container(
          margin: const EdgeInsets.only(bottom: 10),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          decoration: BoxDecoration(
            color: AppTheme.surface,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: AppTheme.border, width: 0.5),
          ),
          child: Row(
            children: [
              Container(
                width: 42,
                height: 42,
                decoration: BoxDecoration(
                  color: AppTheme.accent.withOpacity(0.12),
                  borderRadius: BorderRadius.circular(10),
                ),
                child: const Icon(Icons.chat_bubble_outline_rounded,
                    color: AppTheme.accent, size: 20),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      firstMsg.length > 60
                          ? '${firstMsg.substring(0, 60)}…'
                          : firstMsg,
                      style: GoogleFonts.inter(
                          fontSize: 13,
                          fontWeight: FontWeight.w500,
                          color: AppTheme.text),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    const SizedBox(height: 4),
                    Row(
                      children: [
                        Text('$msgCount messages',
                            style: GoogleFonts.inter(
                                fontSize: 11, color: AppTheme.textDim)),
                        const SizedBox(width: 8),
                        Container(
                            width: 3,
                            height: 3,
                            decoration: const BoxDecoration(
                                color: AppTheme.textDim,
                                shape: BoxShape.circle)),
                        const SizedBox(width: 8),
                        Text(lastAt,
                            style: GoogleFonts.inter(
                                fontSize: 11, color: AppTheme.textDim)),
                      ],
                    ),
                  ],
                ),
              ),
              IconButton(
                icon: const Icon(Icons.delete_outline_rounded,
                    color: AppTheme.textDim, size: 18),
                onPressed: () => _deleteSession(chatId),
                tooltip: 'Delete',
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ── Interactive Chat Detail & Resume Screen ────────────────────────────────

class _ChatDetailScreen extends StatefulWidget {
  final ApiService apiService;
  final Map<String, dynamic> session;
  final void Function(String chatId, List<Map<String, dynamic>> messages)? onResume;

  const _ChatDetailScreen({
    Key? key,
    required this.apiService,
    required this.session,
    this.onResume,
  }) : super(key: key);

  @override
  __ChatDetailScreenState createState() => __ChatDetailScreenState();
}

class __ChatDetailScreenState extends State<_ChatDetailScreen> {
  List<dynamic> _messages = [];
  bool _loading = true;
  bool _sending = false;
  final TextEditingController _inputController = TextEditingController();
  final ScrollController _scrollController = ScrollController();

  @override
  void initState() {
    super.initState();
    _loadMessages();
  }

  @override
  void dispose() {
    _inputController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOutCubic,
        );
      }
    });
  }

  Future<void> _loadMessages() async {
    final msgs = await widget.apiService
        .getChatMessages(widget.session['chat_id'] as String);
    if (mounted) {
      setState(() {
        _messages = List<dynamic>.from(msgs);
        _loading = false;
      });
      _scrollToBottom();
    }
  }

  Future<void> _sendReply(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || _sending) return;
    final chatId = widget.session['chat_id'] as String;
    _inputController.clear();

    setState(() {
      _messages.add({'role': 'user', 'content': trimmed});
      _sending = true;
    });
    _scrollToBottom();

    final prefs = await SharedPreferences.getInstance();
    final config = await LLMConfigService().loadConfig();
    final response = await widget.apiService.sendQuery(
      query: trimmed,
      isVoice: false,
      language: prefs.getString('language') ?? 'English',
      assistantName: prefs.getString('assistant_name') ?? 'Kruuboo',
      llmProvider: config?.provider ?? 'Local',
      llmModel: config?.model ?? 'gemma-litert',
      apiKey: config?.apiKey ?? '',
      allowWebSearch: prefs.getBool('web_search') ?? true,
      chatId: chatId,
    );

    if (mounted) {
      setState(() {
        _sending = false;
        _messages.add({
          'role': 'assistant',
          'content': (response?['response'] ?? 'Could not reach Kruuboo backend.').toString(),
        });
      });
      _scrollToBottom();
    }
  }

  @override
  Widget build(BuildContext context) {
    final firstMsg = widget.session['first_message'] as String? ?? 'Conversation';
    final title = firstMsg.length > 30
        ? '${firstMsg.substring(0, 30)}…'
        : firstMsg;
    final chatId = widget.session['chat_id'] as String;

    return Scaffold(
      backgroundColor: AppTheme.background,
      appBar: AppBar(
        backgroundColor: AppTheme.background,
        centerTitle: true,
        title: Text(
          title,
          style: GoogleFonts.inter(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              color: AppTheme.textDim),
        ),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new, size: 18),
          onPressed: () => Navigator.pop(context),
        ),
        actions: [
          if (widget.onResume != null && !_loading)
            TextButton.icon(
              icon: const Icon(Icons.open_in_new_rounded, size: 15, color: Color(0xFF00F2FE)),
              label: const Text(
                "Main Chat",
                style: TextStyle(color: Color(0xFF00F2FE), fontSize: 12, fontWeight: FontWeight.w600),
              ),
              onPressed: () {
                final converted = _messages
                    .map<Map<String, dynamic>>((m) => {
                          'role': (m['role'] ?? 'user').toString(),
                          'content': (m['content'] ?? '').toString(),
                        })
                    .toList();
                widget.onResume!(chatId, converted);
              },
            ),
        ],
        elevation: 0,
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(0.5),
          child: Container(height: 0.5, color: AppTheme.border),
        ),
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: _loading
                  ? const Center(
                      child: CircularProgressIndicator(color: AppTheme.accent))
                  : _messages.isEmpty
                      ? Center(
                          child: Text('No messages',
                              style: GoogleFonts.inter(color: AppTheme.textDim)))
                      : ListView.builder(
                          controller: _scrollController,
                          padding: const EdgeInsets.symmetric(
                              horizontal: 16, vertical: 12),
                          itemCount: _messages.length,
                          itemBuilder: (_, i) => _buildBubble(_messages[i]),
                        ),
            ),
            if (_sending)
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 16, vertical: 4),
                child: LinearProgressIndicator(
                  backgroundColor: Colors.transparent,
                  color: Color(0xFF6B4CFF),
                ),
              ),
            // Inline Reply Input Bar so past conversations are always interactive
            Container(
              padding: const EdgeInsets.fromLTRB(12, 10, 12, 12),
              decoration: const BoxDecoration(
                color: Color(0xFF0A0A0E),
                border: Border(top: BorderSide(color: AppTheme.border, width: 0.5)),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: GlassContainer(
                      borderRadius: 24,
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      child: TextField(
                        controller: _inputController,
                        textInputAction: TextInputAction.send,
                        onSubmitted: _sendReply,
                        style: const TextStyle(color: Colors.white, fontSize: 14),
                        decoration: const InputDecoration(
                          hintText: "Continue this conversation...",
                          hintStyle: TextStyle(color: AppTheme.textDim, fontSize: 13),
                          border: InputBorder.none,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FloatingActionButton.small(
                    onPressed: () => _sendReply(_inputController.text),
                    backgroundColor: const Color(0xFF6B4CFF),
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

  Widget _buildBubble(dynamic msg) {
    final isUser = (msg['role'] as String?) == 'user';
    final content = msg['content'] as String? ?? '';
    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        constraints: BoxConstraints(
            maxWidth: MediaQuery.of(context).size.width * 0.75),
        decoration: BoxDecoration(
          color: isUser
              ? AppTheme.accent.withOpacity(0.15)
              : AppTheme.surface,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(16),
            topRight: const Radius.circular(16),
            bottomLeft: Radius.circular(isUser ? 16 : 4),
            bottomRight: Radius.circular(isUser ? 4 : 16),
          ),
          border: Border.all(
            color: isUser
                ? AppTheme.accent.withOpacity(0.3)
                : AppTheme.border,
            width: 0.5,
          ),
        ),
        child: SelectableText(
          content,
          style: GoogleFonts.inter(
              fontSize: 14, color: AppTheme.text, height: 1.5),
        ),
      ),
    );
  }
}
