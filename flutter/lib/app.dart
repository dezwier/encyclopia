import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';
import 'package:flutter_native_splash/flutter_native_splash.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:lfd_app_update/lfd_app_update.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:provider/provider.dart';

import 'core/router/app_router.dart';
import 'core/theme/app_theme.dart';
import 'core/widgets/app_status_badge.dart';
import 'features/auth/auth_controller.dart';
import 'features/knowledge_graph/graph_controller.dart';
import 'features/splash/branded_splash.dart';

class AdaptiveMasteryApp extends StatefulWidget {
  const AdaptiveMasteryApp({
    super.key,
    required this.auth,
    required this.account,
    required this.graph,
    this.settings,
    this.splashHold = const Duration(milliseconds: 650),
    this.showBrandedSplash = true,
    this.appUpdate,
  });

  final AuthController auth;
  final AccountController account;
  final GraphController graph;
  /// Appearance, loaded before runApp; null in tests (system, not saved).
  final AppSettings? settings;
  final Duration splashHold;
  final bool showBrandedSplash;

  /// Blocks the app while this version is too old; null in tests.
  final AppUpdate? appUpdate;

  @override
  State<AdaptiveMasteryApp> createState() => _AdaptiveMasteryAppState();
}

class _AdaptiveMasteryAppState extends State<AdaptiveMasteryApp> {
  late final router = buildRouter(widget.auth);
  late final AppSettings themes = widget.settings ?? AppSettings.fixed();
  var _ready = false;
  var _nativeRemoved = false;

  @override
  void initState() {
    super.initState();
    if (!widget.showBrandedSplash) {
      _ready = true;
      WidgetsBinding.instance.addPostFrameCallback((_) => _removeNativeSplash());
    } else {
      _boot();
    }
  }

  void _removeNativeSplash() {
    if (_nativeRemoved) return;
    _nativeRemoved = true;
    FlutterNativeSplash.remove();
    // iOS often keeps the launch screen until the next frame / touch without this.
    SchedulerBinding.instance.scheduleFrame();
  }

  Future<void> _boot() async {
    // Drop the (often system-light) native splash as soon as our themed splash paints.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _removeNativeSplash();
    });

    await Future.wait([
      widget.auth.loadMe(),
      Future<void>.delayed(widget.splashHold),
    ]);
    if (!mounted) return;

    // Load the graph under the splash so the first visible frame is centered.
    // Otherwise InteractiveViewer paints one identity-transform frame (left strip
    // of a wide canvas — looks like a drawer covering the right).
    if (widget.auth.user != null) {
      await widget.graph.resume();
      if (!mounted) return;
      // Router may still be mounting GraphScreen; give it frames to layout + snap.
      for (var i = 0; i < 4; i++) {
        await WidgetsBinding.instance.endOfFrame;
        if (!mounted) return;
      }
    }

    setState(() => _ready = true);
    // Force a paint so the overlay actually tears down without waiting for a gesture.
    SchedulerBinding.instance.scheduleFrame();
  }

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider.value(value: widget.auth),
        ChangeNotifierProvider.value(value: widget.account),
        ChangeNotifierProvider.value(value: themes),
        ChangeNotifierProvider.value(value: widget.graph),
      ],
      child: ListenableBuilder(
        listenable: themes,
        builder: (context, _) {
          final platform = WidgetsBinding.instance.platformDispatcher.platformBrightness;
          final splashDark = themes.isDark(platform);
          return MaterialApp.router(
            title: 'Encyclopia',
            debugShowCheckedModeBanner: false,
            theme: buildTheme(),
            darkTheme: buildTheme(brightness: Brightness.dark),
            themeMode: themes.themeMode,
            routerConfig: router,
            builder: (context, child) {
              final app = Stack(
                fit: StackFit.expand,
                children: [
                  // Match scaffold paper under the router so no black window shows through.
                  ColoredBox(
                    color: splashDark ? BrandedSplash.paperDark : BrandedSplash.paperLight,
                  ),
                  if (child != null) child,
                  // Above every route / drawer / sheet so limit notices stay readable.
                  if (_ready) const AppStatusBadgeHost(),
                  if (!_ready)
                    Positioned.fill(
                      child: AbsorbPointer(
                        child: BrandedSplash(dark: splashDark),
                      ),
                    ),
                ],
              );
              final update = widget.appUpdate;
              return update == null ? app : AppUpdateGate(update: update, child: app);
            },
          );
        },
      ),
    );
  }
}
