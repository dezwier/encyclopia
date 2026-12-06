import 'package:flutter/material.dart';
import 'package:firebase_auth/firebase_auth.dart' show FirebaseAuth;
import 'package:lfd_feedback/lfd_feedback.dart';
import 'package:lfd_legal/lfd_legal.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:provider/provider.dart';

import '../auth/auth_controller.dart';
import 'settings_cron_overview.dart';

class SettingsAppTab extends StatelessWidget {
  const SettingsAppTab({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthController>();
    final isAdmin = auth.user?.isAdmin == true;

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 20, 16, 24),
      children: [
        AppearanceRow(settings: context.read<AppSettings>()),
        const SizedBox(height: 18),
        SettingsFormStyles.settingsRow(
          context: context,
          label: 'Feedback',
          description: 'Questions, ideas or something not working? Send us a message.',
          control: Align(
            alignment: Alignment.centerRight,
            child: OutlinedButton(
              onPressed: () => showFeedbackSheet(
                context,
                source: 'encyclopia',
                email: FirebaseAuth.instance.currentUser?.email,
              ),
              child: const Text('Send'),
            ),
          ),
        ),
        const SizedBox(height: 24),
        const LegalLinks(app: 'encyclopia'),
        if (isAdmin) ...[
          const SizedBox(height: 28),
          const SettingsCronOverview(),
        ],
      ],
    );
  }
}
