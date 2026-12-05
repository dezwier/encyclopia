import 'package:flutter/material.dart';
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
        if (isAdmin) ...[
          const SizedBox(height: 28),
          const SettingsCronOverview(),
        ],
      ],
    );
  }
}
