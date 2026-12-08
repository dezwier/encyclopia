import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_native_splash/flutter_native_splash.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:lfd_app_check/lfd_app_check.dart';
import 'package:lfd_app_update/lfd_app_update.dart';
import 'package:lfd_errors/lfd_errors.dart';
import 'package:lfd_settings/lfd_settings.dart';

import 'app.dart';
import 'core/analytics/app_analytics.dart';
import 'core/config.dart';
import 'core/firebase/firebase_options.dart';
import 'core/networking/api_client.dart';
import 'core/networking/token_storage.dart';
import 'features/auth/auth_controller.dart';
import 'features/knowledge_graph/graph_controller.dart';

/// Crash reporting (shared lfd_errors): the encyclopia-flutter Sentry project.
const _sentryDsn =
    'https://e1b8ec8934eb2c12fac0d9f529408620@o4510934646587392.ingest.de.sentry.io/4512547643654224';

Future<void> main() async {
  final binding = WidgetsFlutterBinding.ensureInitialized();
  FlutterNativeSplash.preserve(widgetsBinding: binding);

  // Resolve theme before the first frame so splash isn't stuck on system-light white.
  final settings = await AppSettings.load();

  final config = const AppConfig();
  final tokens = SecureTokenStore();
  final api = ApiClient(baseUrl: config.baseUrl, tokens: tokens);
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  await LfdAppCheck.activate();
  final auth = AuthController(api: api);
  final account = AccountController(
    backend: auth,
    methods: {SignInMethod.password, SignInMethod.google, SignInMethod.apple},
    // OAuth web client of the learnfromai Firebase project (public). Google sign-in on Android needs it.
    googleServerClientId: const String.fromEnvironment(
      'GOOGLE_WEB_CLIENT_ID',
      defaultValue: '124258867891-u16bsai4rllra5dh6aobs7bev2lot880.apps.googleusercontent.com',
    ),
  );
  api.refreshIdToken = auth.refreshSession;
  unawaited(startAnalytics(api)); // app_open, with the stored session's token when signed in
  final graph = GraphController(api: api);
  final appUpdate = AppUpdate(
    fetchPolicy: () => api.get('/config/app-version', retry: false),
    // Set once Encyclopia is in the App Store: https://apps.apple.com/app/id…
    appStoreUrl: null,
  )..start();

  await LfdErrors.run(
    AdaptiveMasteryApp(
      auth: auth,
      account: account,
      graph: graph,
      settings: settings,
      appUpdate: appUpdate,
    ),
    dsn: _sentryDsn,
  );
}
