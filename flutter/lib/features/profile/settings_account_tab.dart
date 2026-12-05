import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

import '../auth/account_errors.dart';

/// Account tab from the shared account spec: email, password, sign-in
/// methods, and deleting data or the account.
class SettingsAccountTab extends StatefulWidget {
  const SettingsAccountTab({super.key});

  @override
  State<SettingsAccountTab> createState() => _SettingsAccountTabState();
}

class _SettingsAccountTabState extends State<SettingsAccountTab> {
  final _email = TextEditingController();
  final _emailPassword = TextEditingController();
  final _currentPassword = TextEditingController();
  final _newPassword = TextEditingController();
  final _confirmPassword = TextEditingController();
  String? _running;
  String? _error;
  String? _notice;

  @override
  void initState() {
    super.initState();
    _email.text = context.read<AccountController>().email ?? '';
  }

  @override
  void dispose() {
    for (final c in [_email, _emailPassword, _currentPassword, _newPassword, _confirmPassword]) {
      c.dispose();
    }
    super.dispose();
  }

  /// Runs one action at a time; [key] names it for its spinner.
  Future<void> _run(String key, Future<String?> Function(AccountController account) action) async {
    setState(() {
      _running = key;
      _error = null;
      _notice = null;
    });
    try {
      final notice = await action(context.read<AccountController>());
      if (mounted) setState(() => _notice = notice);
    } catch (error) {
      if (mounted) setState(() => _error = accountErrorMessage(error));
    } finally {
      if (mounted) setState(() => _running = null);
    }
  }

  void _changeEmail() => _run('email', (account) async {
        final next = _email.text.trim();
        if (next.isEmpty || next == account.email) return null;
        final sent = await account.changeEmail(next, currentPassword: _emailPassword.text);
        _emailPassword.clear();
        return sent ? 'We sent a confirmation link to $next. Your email changes once you open it.' : null;
      });

  void _setPassword() => _run('password', (account) async {
        if (_newPassword.text != _confirmPassword.text) {
          throw const AccountException(AccountError.weakPassword, 'The new passwords do not match.');
        }
        final adding = !account.hasPassword;
        final done = await account.setPassword(
          currentPassword: _currentPassword.text,
          newPassword: _newPassword.text,
        );
        if (!done) return null;
        _currentPassword.clear();
        _newPassword.clear();
        _confirmPassword.clear();
        return adding ? 'Password added. You can now sign in with your email.' : 'Password changed.';
      });

  void _link(SignInMethod method) => _run(method.name, (account) async {
        final linked = await account.link(method);
        return linked ? '${method.label} linked.' : null;
      });

  Future<void> _unlink(SignInMethod method) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('Unlink ${method.label}?'),
        content: Text('You will no longer be able to sign in with ${method.label}.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          TextButton(onPressed: () => Navigator.pop(context, true), child: const Text('Unlink')),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    await _run(method.name, (account) async {
      await account.unlink(method);
      return '${method.label} unlinked.';
    });
  }

  Future<void> _deleteData() async {
    if (!await _confirmTyped(
      title: 'Delete your data?',
      body: 'This deletes your reviews, history and learning progress. Your account and profile stay. '
          'The shared graph is not affected.',
      phrase: 'DELETE DATA',
    )) {
      return;
    }
    await _run('data', (account) async {
      await account.deleteData();
      return 'Your data was deleted.';
    });
  }

  Future<void> _deleteAccount() async {
    if (!await _confirmTyped(
      title: 'Delete your account?',
      body: 'This permanently deletes your account, profile, photo and all your data. It cannot be undone.',
      phrase: 'DELETE',
    )) {
      return;
    }
    if (!mounted) return;
    final account = context.read<AccountController>();
    final navigator = Navigator.of(context);
    setState(() => _running = 'account');
    try {
      await account.deleteAccount();
      navigator.pop();
    } catch (error) {
      if (mounted) {
        setState(() {
          _running = null;
          _error = accountErrorMessage(error);
        });
      }
    }
  }

  Future<bool> _confirmTyped({required String title, required String body, required String phrase}) async {
    final typed = TextEditingController();
    try {
      final ok = await showDialog<bool>(
        context: context,
        builder: (context) => StatefulBuilder(
          builder: (context, setDialogState) => AlertDialog(
            title: Text(title),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(body),
                const SizedBox(height: 16),
                Text('Type $phrase to confirm.'),
                const SizedBox(height: 8),
                TextField(
                  controller: typed,
                  autofocus: true,
                  decoration: InputDecoration(hintText: phrase, border: const OutlineInputBorder()),
                  onChanged: (_) => setDialogState(() {}),
                ),
              ],
            ),
            actions: [
              TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
              TextButton(
                onPressed: typed.text.trim() == phrase ? () => Navigator.pop(context, true) : null,
                child: Text('Delete', style: TextStyle(color: Theme.of(context).colorScheme.error)),
              ),
            ],
          ),
        ),
      );
      return ok == true;
    } finally {
      typed.dispose();
    }
  }

  @override
  Widget build(BuildContext context) {
    final account = context.watch<AccountController>();
    final scheme = Theme.of(context).colorScheme;
    final busy = _running != null;
    final hasPassword = account.hasPassword;

    Widget heading(String text, {Color? color}) => Padding(
          padding: const EdgeInsets.only(top: 24, bottom: 8),
          child: Text(
            text,
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold, color: color),
          ),
        );

    Widget field(TextEditingController controller, String label, {bool secret = false, TextInputType? type}) =>
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: TextField(
            controller: controller,
            obscureText: secret,
            keyboardType: type,
            autocorrect: false,
            decoration: SettingsFormStyles.fieldDecoration(context, labelText: label),
          ),
        );

    Widget action(String key, String label, VoidCallback onPressed) => Align(
          alignment: Alignment.centerRight,
          child: FilledButton.tonal(
            onPressed: busy ? null : onPressed,
            child: _running == key
                ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                : Text(label),
          ),
        );

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
      children: [
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(top: 16),
            child: Text(_error!, style: TextStyle(color: scheme.error)),
          ),
        if (_notice != null)
          Padding(padding: const EdgeInsets.only(top: 16), child: Text(_notice!)),
        heading('Email'),
        field(_email, 'Email', type: TextInputType.emailAddress),
        if (hasPassword) field(_emailPassword, 'Current password', secret: true),
        action('email', 'Change email', _changeEmail),
        heading('Password'),
        if (!hasPassword)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Text(
              'Add a password to also sign in with your email.',
              style: SettingsFormStyles.finePrintStyle(context),
            ),
          ),
        if (hasPassword) field(_currentPassword, 'Current password', secret: true),
        field(_newPassword, 'New password', secret: true),
        field(_confirmPassword, 'Confirm new password', secret: true),
        action('password', hasPassword ? 'Change password' : 'Add password', _setPassword),
        heading('Sign-in methods'),
        for (final method in SignInMethod.values.where(account.methods.contains))
          _MethodRow(
            method: method,
            linked: account.linked.contains(method),
            canUnlink: account.canUnlink(method),
            running: _running == method.name,
            enabled: !busy,
            onLink: () => _link(method),
            onUnlink: () => _unlink(method),
          ),
        heading('Danger zone', color: scheme.error),
        Row(
          children: [
            Expanded(
              child: OutlinedButton.icon(
                onPressed: busy ? null : _deleteData,
                icon: const Icon(Icons.delete_sweep_outlined),
                label: const Text('Delete data'),
                style: OutlinedButton.styleFrom(foregroundColor: scheme.error),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: FilledButton.icon(
                onPressed: busy ? null : _deleteAccount,
                icon: const Icon(Icons.delete_forever_outlined),
                label: const Text('Delete account'),
                style: FilledButton.styleFrom(backgroundColor: scheme.error, foregroundColor: scheme.onError),
              ),
            ),
          ],
        ),
      ],
    );
  }
}

class _MethodRow extends StatelessWidget {
  const _MethodRow({
    required this.method,
    required this.linked,
    required this.canUnlink,
    required this.running,
    required this.enabled,
    required this.onLink,
    required this.onUnlink,
  });

  final SignInMethod method;
  final bool linked;
  final bool canUnlink;
  final bool running;
  final bool enabled;
  final VoidCallback onLink;
  final VoidCallback onUnlink;

  @override
  Widget build(BuildContext context) {
    final icon = switch (method) {
      SignInMethod.password => Icons.lock_outline,
      SignInMethod.google => Icons.g_mobiledata,
      SignInMethod.apple => Icons.apple,
    };
    final Widget trailing;
    if (running) {
      trailing = const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2));
    } else if (!linked) {
      // A password is added in the Password section above.
      trailing = method == SignInMethod.password
          ? Text('Add above', style: SettingsFormStyles.finePrintStyle(context))
          : TextButton(onPressed: enabled ? onLink : null, child: const Text('Link'));
    } else if (canUnlink) {
      trailing = TextButton(onPressed: enabled ? onUnlink : null, child: const Text('Unlink'));
    } else {
      trailing = Text('Only method', style: SettingsFormStyles.finePrintStyle(context));
    }
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: Icon(icon),
      title: Text(method.label),
      subtitle: Text(linked ? 'Linked' : 'Not linked'),
      trailing: trailing,
    );
  }
}
