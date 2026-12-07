import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:provider/provider.dart';

import '../../core/media/image_pick.dart';
import '../auth/account_errors.dart';
import '../auth/auth_controller.dart';
import 'settings_app_tab.dart';

Future<void> showAccountSettingsSheet(BuildContext context) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    useSafeArea: true,
    builder: (context) => const AccountSettingsSheet(),
  );
}

class AccountSettingsSheet extends StatefulWidget {
  const AccountSettingsSheet({super.key});

  @override
  State<AccountSettingsSheet> createState() => _AccountSettingsSheetState();
}

class _AccountSettingsSheetState extends State<AccountSettingsSheet> with SingleTickerProviderStateMixin {
  late final TabController _tabs;
  final _username = TextEditingController();
  final _fullName = TextEditingController();
  String? _photoUrl;
  var _saving = false;
  var _photoBusy = false;
  String? _error;
  var _tabIndex = 0;

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 3, vsync: this);
    _tabs.addListener(() {
      if (_tabs.indexIsChanging) return;
      setState(() => _tabIndex = _tabs.index);
    });
    final user = context.read<AuthController>().user;
    _username.text = user?.username ?? '';
    _fullName.text = user?.fullName ?? user?.displayName ?? '';
    _photoUrl = user?.photoUrl;
  }

  @override
  void dispose() {
    _tabs.dispose();
    _username.dispose();
    _fullName.dispose();
    super.dispose();
  }

  // The Account tab saves each change with its own button.
  bool get _showSave => _tabIndex == 1;

  Future<void> _save() async {
    final auth = context.read<AuthController>();
    final user = auth.user;
    if (user == null) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await auth.updateProfile(username: _username.text.trim(), fullName: _fullName.text.trim());
      if (mounted) Navigator.of(context).pop();
    } catch (exc) {
      setState(() => _error = exc.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _pickPhoto() async {
    final auth = context.read<AuthController>();
    final picked = await pickImageBytes();
    if (picked == null || !mounted) return;
    setState(() {
      _photoBusy = true;
      _error = null;
    });
    try {
      await auth.uploadPhoto(bytes: picked.bytes, filename: picked.filename, contentType: picked.mimeType);
      if (!mounted) return;
      setState(() => _photoUrl = auth.user?.photoUrl);
    } catch (exc) {
      if (mounted) setState(() => _error = exc.toString());
    } finally {
      if (mounted) setState(() => _photoBusy = false);
    }
  }

  Future<void> _clearPhoto() async {
    final auth = context.read<AuthController>();
    setState(() {
      _photoBusy = true;
      _error = null;
    });
    try {
      await auth.clearPhoto();
      if (!mounted) return;
      setState(() => _photoUrl = null);
    } catch (exc) {
      if (mounted) setState(() => _error = exc.toString());
    } finally {
      if (mounted) setState(() => _photoBusy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final user = context.watch<AuthController>().user;
    final height = MediaQuery.sizeOf(context).height * 0.85;

    return SizedBox(
      height: height,
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 8, 0),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    'Settings',
                    style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
                  ),
                ),
                IconButton(
                  tooltip: 'Close',
                  onPressed: () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
          ),
          TabBar(
            controller: _tabs,
            labelColor: scheme.primary,
            unselectedLabelColor: scheme.onSurface.withValues(alpha: 0.6),
            tabAlignment: TabAlignment.fill,
            tabs: const [
              Tab(text: 'App'),
              Tab(text: 'Profile'),
              Tab(text: 'Account'),
            ],
          ),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
              child: Text(_error!, style: TextStyle(color: scheme.error)),
            ),
          Expanded(
            child: TabBarView(
              controller: _tabs,
              children: [
                const SettingsAppTab(),
                if (user == null)
                  const Center(child: Text('Sign in to edit profile'))
                else
                  ProfileTab(
                    avatar: _ProfileAvatar(
                      initial: user.initial,
                      photoUrl: _photoUrl,
                      photoBytes: context.watch<AuthController>().photoBytes,
                      busy: _photoBusy,
                      onPick: () => unawaited(_pickPhoto()),
                      onClear: () => unawaited(_clearPhoto()),
                    ),
                    usernameController: _username,
                    fullNameController: _fullName,
                  ),
                if (user == null)
                  const Center(child: Text('Sign in to manage your account'))
                else
                  AccountTab(
                    account: context.read<AccountController>(),
                    deleteDataBody:
                        'This deletes your reviews, history and learning progress. '
                        'Your account and profile stay. The shared graph is not affected.',
                    errorMessage: accountErrorMessage,
                    onAccountDeleted: () => Navigator.of(context).pop(),
                  ),
              ],
            ),
          ),
          if (_showSave)
            SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                child: Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: _saving ? null : () => Navigator.of(context).pop(),
                        child: const Text('Cancel'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: FilledButton(
                        onPressed: _saving ? null : _save,
                        child: _saving
                            ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                            : const Text('Save'),
                      ),
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// The profile photo (or the initial) with Change photo and Remove photo.
class _ProfileAvatar extends StatelessWidget {
  const _ProfileAvatar({
    required this.initial,
    required this.photoUrl,
    required this.photoBytes,
    required this.busy,
    required this.onPick,
    required this.onClear,
  });

  final String initial;
  final String? photoUrl;
  final Uint8List? photoBytes;
  final bool busy;
  final VoidCallback onPick;
  final VoidCallback onClear;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final bytes = photoBytes;
    final url = photoUrl?.trim() ?? '';
    final hasPhoto = (bytes != null && bytes.isNotEmpty) || url.isNotEmpty;
    ImageProvider? image;
    if (bytes != null && bytes.isNotEmpty) {
      image = MemoryImage(bytes);
    } else if (url.startsWith('http://') || url.startsWith('https://')) {
      image = NetworkImage(url);
    }
    return Column(
      children: [
        GestureDetector(
          onTap: busy ? null : onPick,
          child: Stack(
            alignment: Alignment.center,
            children: [
              CircleAvatar(
                radius: 36,
                backgroundColor: scheme.primary.withValues(alpha: 0.15),
                backgroundImage: image,
                onBackgroundImageError: image != null ? (_, _) {} : null,
                child: image == null
                    ? Text(
                        initial,
                        style: TextStyle(color: scheme.primary, fontWeight: FontWeight.w700, fontSize: 28),
                      )
                    : null,
              ),
              if (busy) const SizedBox(width: 28, height: 28, child: CircularProgressIndicator(strokeWidth: 2)),
            ],
          ),
        ),
        const SizedBox(height: 8),
        TextButton(onPressed: busy ? null : onPick, child: const Text('Change photo')),
        if (hasPhoto) TextButton(onPressed: busy ? null : onClear, child: const Text('Remove photo')),
        Text(
          'Upload a photo from your library.',
          style: SettingsFormStyles.finePrintStyle(context),
          textAlign: TextAlign.center,
        ),
      ],
    );
  }
}
