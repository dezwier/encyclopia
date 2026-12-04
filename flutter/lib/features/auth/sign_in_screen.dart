import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

import '../../core/widgets/pulse_placeholder.dart';
import '../../core/widgets/study_card.dart';
import 'account_errors.dart';

/// Sign in or create an account: email and password, Google, Apple.
class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _email = TextEditingController();
  final _password = TextEditingController();
  var _creating = false;
  var _busy = false;
  String? _error;
  String? _notice;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function(AccountController account) action) async {
    setState(() {
      _busy = true;
      _error = null;
      _notice = null;
    });
    try {
      await action(context.read<AccountController>());
    } catch (error) {
      if (mounted) setState(() => _error = accountErrorMessage(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _submit() => _run((account) => _creating
      ? account.createAccount(_email.text, _password.text)
      : account.signInWithEmail(_email.text, _password.text));

  void _resetPassword() {
    if (_email.text.trim().isEmpty) {
      setState(() => _error = 'Enter your email first.');
      return;
    }
    _run((account) async {
      await account.sendPasswordReset(_email.text);
      if (mounted) setState(() => _notice = 'If an account exists for that email, we sent a reset link.');
    });
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    const fill = Color(0xFFFFFCF7);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 460),
            child: ListView(
              padding: const EdgeInsets.all(20),
              children: [
                const SizedBox(height: 24),
                StudyCard(
                  eyebrow: 'ENCYCLOPIA',
                  title: _creating ? 'Create account' : 'Sign in',
                  subtitle: 'Sign in to see and extend the shared graph.',
                  footer: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      TextField(
                        controller: _email,
                        decoration: const InputDecoration(labelText: 'Email', filled: true, fillColor: fill),
                        keyboardType: TextInputType.emailAddress,
                        autocorrect: false,
                        autofillHints: const [AutofillHints.email],
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        controller: _password,
                        decoration: InputDecoration(
                          labelText: 'Password',
                          helperText: _creating ? 'At least ${AccountException.minPasswordLength} characters' : null,
                          filled: true,
                          fillColor: fill,
                        ),
                        obscureText: true,
                        autofillHints: [_creating ? AutofillHints.newPassword : AutofillHints.password],
                        onSubmitted: (_) => _submit(),
                      ),
                      const SizedBox(height: 16),
                      if (_busy)
                        const SizedBox(height: 48, child: PulsePlaceholder())
                      else ...[
                        FilledButton(
                          onPressed: _submit,
                          child: Text(_creating ? 'Create account' : 'Sign in'),
                        ),
                        const SizedBox(height: 8),
                        _ProviderButtons(onPressed: (method) => _run((a) => a.signInWith(method))),
                      ],
                      const SizedBox(height: 4),
                      Wrap(
                        alignment: WrapAlignment.spaceBetween,
                        children: [
                          TextButton(
                            onPressed: _busy ? null : () => setState(() {
                              _creating = !_creating;
                              _error = null;
                            }),
                            child: Text(_creating ? 'I have an account' : 'Create an account'),
                          ),
                          if (!_creating)
                            TextButton(
                              onPressed: _busy ? null : _resetPassword,
                              child: const Text('Forgot password?'),
                            ),
                        ],
                      ),
                      if (_error != null) Text(_error!, style: TextStyle(color: scheme.error)),
                      if (_notice != null) Text(_notice!),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _ProviderButtons extends StatelessWidget {
  const _ProviderButtons({required this.onPressed});

  final void Function(SignInMethod method) onPressed;

  @override
  Widget build(BuildContext context) {
    final account = context.read<AccountController>();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final method in const [SignInMethod.google, SignInMethod.apple])
          FutureBuilder<bool>(
            future: account.isAvailable(method),
            builder: (context, snapshot) {
              if (snapshot.data != true) return const SizedBox.shrink();
              return Padding(
                padding: const EdgeInsets.only(top: 8),
                child: OutlinedButton.icon(
                  onPressed: () => onPressed(method),
                  icon: Icon(method == SignInMethod.google ? Icons.g_mobiledata : Icons.apple),
                  label: Text('Continue with ${method.label}'),
                ),
              );
            },
          ),
      ],
    );
  }
}
