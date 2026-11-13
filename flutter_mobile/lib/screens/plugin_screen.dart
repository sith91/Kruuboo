import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';

class PluginScreen extends StatefulWidget {
  const PluginScreen({Key? key}) : super(key: key);

  @override
  _PluginScreenState createState() => _PluginScreenState();
}

class _PluginScreenState extends State<PluginScreen> {
  final ApiService _api = ApiService();
  List<dynamic> _plugins = [];
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _loadPlugins();
  }

  Future<void> _loadPlugins() async {
    setState(() => _isLoading = true);
    final data = await _api.getPlugins();
    final fallback = [
      {
        'id': 1,
        'name': 'Web Browser Agent',
        'description': 'Autonomous web browsing and live page extraction',
        'enabled': true,
      },
      {
        'id': 2,
        'name': 'File Manager',
        'description': 'Local workspace file management & inspection',
        'enabled': true,
      },
      {
        'id': 3,
        'name': 'Gmail Plugin',
        'description': 'Read unread emails and draft responses',
        'enabled': false,
      },
      {
        'id': 4,
        'name': 'Google Calendar Plugin',
        'description': 'Schedule and query calendar events',
        'enabled': false,
      },
    ];
    final plugins = data.isNotEmpty ? data : fallback;
    if (mounted) {
      setState(() {
        _plugins = plugins;
        _isLoading = false;
      });
    }
  }

  Future<void> _togglePlugin(String name, bool currentlyEnabled) async {
    final ok = await _api.togglePluginByName(name, !currentlyEnabled);
    if (ok) {
      _loadPlugins();
    } else if (mounted) {
      setState(() {
        for (final p in _plugins) {
          if (p['name'] == name) {
            p['enabled'] = !currentlyEnabled;
            p['active'] = !currentlyEnabled ? 1 : 0;
          }
        }
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.background,
      appBar: AppBar(
        backgroundColor: AppTheme.background,
        elevation: 0,
        leading: Navigator.canPop(context)
            ? IconButton(
                icon: const Icon(Icons.arrow_back_ios_new, size: 18),
                onPressed: () => Navigator.pop(context),
              )
            : null,
        title: Text(
          'PLUGINS',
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
      body: _isLoading
          ? const Center(child: CircularProgressIndicator(color: Color(0xFF6B4CFF)))
          : GridView.builder(
              padding: const EdgeInsets.all(16),
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 12,
                mainAxisSpacing: 12,
                childAspectRatio: 0.95,
              ),
              itemCount: _plugins.length,
              itemBuilder: (context, index) {
                final p = _plugins[index];
                final isEnabled = (p['enabled'] == true) || (p['active'] == 1);
                final name = (p['name'] ?? 'Unnamed').toString();
                return Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: AppTheme.surface,
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: isEnabled ? const Color(0xFF6B4CFF).withOpacity(0.5) : AppTheme.border,
                      width: 0.8,
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Icon(Icons.extension_rounded, size: 32, color: Color(0xFF6B4CFF)),
                      const SizedBox(height: 10),
                      Text(
                        name,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: GoogleFonts.inter(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: Colors.white,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        (p['description'] ?? '').toString(),
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: GoogleFonts.inter(fontSize: 11, color: AppTheme.textDim),
                      ),
                      const Spacer(),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            isEnabled ? 'Active' : 'Inactive',
                            style: GoogleFonts.inter(
                              fontSize: 11,
                              fontWeight: FontWeight.w600,
                              color: isEnabled ? const Color(0xFF00FF87) : AppTheme.textDim,
                            ),
                          ),
                          Switch(
                            value: isEnabled,
                            activeColor: const Color(0xFF6B4CFF),
                            onChanged: (_) => _togglePlugin(name, isEnabled),
                          ),
                        ],
                      ),
                    ],
                  ),
                );
              },
            ),
    );
  }
}
