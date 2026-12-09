import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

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
  String? _avatar;
  var _saving = false;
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
    _avatar = user?.avatar;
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
      await auth.updateProfile(
        username: _username.text.trim(),
        fullName: _fullName.text.trim(),
        avatar: _avatar != user.avatar ? _avatar : null,
      );
      if (mounted) Navigator.of(context).pop();
    } catch (exc) {
      setState(() => _error = exc.toString());
    } finally {
      if (mounted) setState(() => _saving = false);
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
                    avatar: _avatar,
                    avatarSeed: user.id,
                    onAvatarChanged: (id) => setState(() => _avatar = id),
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
