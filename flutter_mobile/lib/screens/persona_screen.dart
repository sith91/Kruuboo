import 'dart:io';

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:image_picker/image_picker.dart';
import 'package:file_picker/file_picker.dart';

import '../models/persona.dart';
import '../services/persona_service.dart';
import '../theme/app_theme.dart';

class PersonaScreen extends StatefulWidget {
  const PersonaScreen({Key? key}) : super(key: key);

  @override
  State<PersonaScreen> createState() => _PersonaScreenState();
}

class _PersonaScreenState extends State<PersonaScreen> {
  final PersonaService _service = PersonaService();
  List<Persona> _personas = [];

  @override
  void initState() {
    super.initState();
    _loadPersonas();
  }

  Future<void> _loadPersonas() async {
    final list = await _service.getPersonas();
    if (mounted) {
      setState(() {
        _personas = list;
      });
    }
  }

  Future<void> _showPersonaDialog({Persona? persona}) async {
    final isNew = persona == null;
    final nameController = TextEditingController(text: persona?.name ?? '');
    String language = persona?.language ?? 'English';
    String? avatarPath = persona?.avatarPath;
    String? voicePath = persona?.voicePath;

    await showDialog(
      context: context,
      builder: (ctx) {
        return StatefulBuilder(
          builder: (ctx, setDialogState) {
            return AlertDialog(
              backgroundColor: const Color(0xFF1E293B),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
              title: Text(
                isNew ? 'Add Custom Persona' : 'Edit Custom Persona',
                style: GoogleFonts.inter(color: Colors.white, fontSize: 16, fontWeight: FontWeight.w600),
              ),
              content: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    TextField(
                      controller: nameController,
                      style: const TextStyle(color: Colors.white, fontSize: 14),
                      decoration: InputDecoration(
                        labelText: 'Persona Name',
                        labelStyle: const TextStyle(color: AppTheme.textDim, fontSize: 12),
                        filled: true,
                        fillColor: AppTheme.surface,
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(10),
                          borderSide: BorderSide.none,
                        ),
                      ),
                    ),
                    const SizedBox(height: 12),
                    DropdownButtonFormField<String>(
                      value: ['English', 'Sinhala', 'Tamil'].contains(language) ? language : 'English',
                      dropdownColor: const Color(0xFF1E293B),
                      style: const TextStyle(color: Colors.white, fontSize: 14),
                      decoration: InputDecoration(
                        labelText: 'Language',
                        labelStyle: const TextStyle(color: AppTheme.textDim, fontSize: 12),
                        filled: true,
                        fillColor: AppTheme.surface,
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(10),
                          borderSide: BorderSide.none,
                        ),
                      ),
                      items: const [
                        DropdownMenuItem(value: 'English', child: Text('English')),
                        DropdownMenuItem(value: 'Sinhala', child: Text('Sinhala')),
                        DropdownMenuItem(value: 'Tamil', child: Text('Tamil')),
                      ],
                      onChanged: (v) => setDialogState(() => language = v ?? language),
                    ),
                    const SizedBox(height: 14),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                      decoration: BoxDecoration(
                        color: AppTheme.surface,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.image_outlined, color: Color(0xFF6B4CFF), size: 18),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              avatarPath != null ? avatarPath!.split('/').last : 'No Avatar Selected',
                              style: const TextStyle(color: Colors.white70, fontSize: 12),
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                          IconButton(
                            icon: const Icon(Icons.upload_rounded, color: Colors.white, size: 18),
                            onPressed: () async {
                              final picker = ImagePicker();
                              final XFile? img = await picker.pickImage(source: ImageSource.gallery);
                              if (img != null) {
                                setDialogState(() => avatarPath = img.path);
                              }
                            },
                          ),
                          if (avatarPath != null)
                            IconButton(
                              icon: const Icon(Icons.clear, color: Colors.redAccent, size: 18),
                              onPressed: () => setDialogState(() => avatarPath = null),
                            ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 10),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                      decoration: BoxDecoration(
                        color: AppTheme.surface,
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.audiotrack_outlined, color: Color(0xFF6B4CFF), size: 18),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              voicePath != null ? voicePath!.split('/').last : 'No Voice Sample',
                              style: const TextStyle(color: Colors.white70, fontSize: 12),
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                          IconButton(
                            icon: const Icon(Icons.upload_rounded, color: Colors.white, size: 18),
                            onPressed: () async {
                              final result = await FilePicker.pickFiles(
                                type: FileType.custom,
                                allowedExtensions: ['wav', 'mp3', 'm4a'],
                              );
                              if (result != null && result.files.single.path != null) {
                                setDialogState(() => voicePath = result.files.single.path);
                              }
                            },
                          ),
                          if (voicePath != null)
                            IconButton(
                              icon: const Icon(Icons.clear, color: Colors.redAccent, size: 18),
                              onPressed: () => setDialogState(() => voicePath = null),
                            ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(ctx),
                  child: const Text('Cancel', style: TextStyle(color: AppTheme.textDim)),
                ),
                ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF6B4CFF),
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                  onPressed: () async {
                    final trimmedName = nameController.text.trim();
                    if (trimmedName.isEmpty) return;
                    final newPersona = Persona(
                      id: persona?.id ?? DateTime.now().millisecondsSinceEpoch.toString(),
                      name: trimmedName,
                      language: language,
                      avatarPath: avatarPath,
                      voicePath: voicePath,
                    );
                    if (isNew) {
                      await _service.addPersona(newPersona);
                    } else {
                      await _service.updatePersona(newPersona);
                    }
                    await _loadPersonas();
                    if (ctx.mounted) Navigator.pop(ctx);
                  },
                  child: Text(isNew ? 'Add' : 'Save'),
                ),
              ],
            );
          },
        );
      },
    );
    nameController.dispose();
  }

  Future<void> _deletePersona(String id) async {
    await _service.deletePersona(id);
    await _loadPersonas();
  }

  Widget _buildAvatar(String? path) {
    if (path == null || path.isEmpty) {
      return CircleAvatar(
        backgroundColor: const Color(0xFF6B4CFF).withOpacity(0.2),
        child: const Icon(Icons.person, color: Color(0xFF6B4CFF)),
      );
    }
    if (path.startsWith('http')) {
      return CircleAvatar(backgroundImage: NetworkImage(path));
    }
    return CircleAvatar(backgroundImage: FileImage(File(path)));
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
          'CUSTOM PERSONAS',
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
      body: _personas.isEmpty
          ? Center(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(Icons.people_outline_rounded, size: 54, color: AppTheme.textDim.withOpacity(0.4)),
                  const SizedBox(height: 12),
                  Text(
                    'No custom personas yet',
                    style: GoogleFonts.inter(color: AppTheme.textDim, fontSize: 15, fontWeight: FontWeight.w500),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Tap + to create a custom assistant persona.',
                    style: GoogleFonts.inter(color: AppTheme.textDim, fontSize: 12),
                  ),
                ],
              ),
            )
          : ListView.builder(
              padding: const EdgeInsets.all(16),
              itemCount: _personas.length,
              itemBuilder: (context, index) {
                final p = _personas[index];
                return Container(
                  margin: const EdgeInsets.only(bottom: 10),
                  decoration: BoxDecoration(
                    color: AppTheme.surface,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: AppTheme.border, width: 0.5),
                  ),
                  child: ListTile(
                    leading: _buildAvatar(p.avatarPath),
                    title: Text(p.name, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600, fontSize: 14)),
                    subtitle: Text(p.language, style: const TextStyle(color: AppTheme.textDim, fontSize: 12)),
                    trailing: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        IconButton(
                          icon: const Icon(Icons.edit_outlined, color: Colors.white70, size: 18),
                          onPressed: () => _showPersonaDialog(persona: p),
                        ),
                        IconButton(
                          icon: const Icon(Icons.delete_outline, color: Colors.redAccent, size: 18),
                          onPressed: () => _deletePersona(p.id),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
      floatingActionButton: FloatingActionButton(
        backgroundColor: const Color(0xFF6B4CFF),
        foregroundColor: Colors.white,
        onPressed: () => _showPersonaDialog(),
        child: const Icon(Icons.add),
      ),
    );
  }
}
