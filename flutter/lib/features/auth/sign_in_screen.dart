import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

import 'auth_controller.dart';

/// Sign in or create an account: the shared screen (lfd_account `SignInView`,
/// learnfromdata shared/account/SPEC.md), with Encyclopia's mark above it.
class SignInScreen extends StatelessWidget {
  const SignInScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    // Read now: the router swaps this screen out as soon as the account is in,
    // before a new account's username is saved.
    final auth = context.read<AuthController>();
    final messenger = ScaffoldMessenger.of(context);
    void say(String message) => messenger.showSnackBar(SnackBar(content: Text(message)));
    return Scaffold(
      body: SafeArea(
        child: SignInView(
          account: context.read<AccountController>(),
          saveUsername: (name) => auth.updateProfile(username: name),
          onError: say,
          onNotice: say,
          header: Padding(
            padding: const EdgeInsets.only(top: 24),
            child: Image.asset(
              dark ? 'assets/branding/splash_mark_dark.png' : 'assets/branding/splash_mark.png',
              width: 72,
              height: 72,
              filterQuality: FilterQuality.high,
            ),
          ),
        ),
      ),
    );
  }
}
