import 'package:adaptive_mastery/features/profile/settings_account_tab.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';

class _FirebaseAuth extends Mock implements FirebaseAuth {}

class _User extends Mock implements User {}

class _Info extends Mock implements UserInfo {}

class _Backend extends Mock implements AccountBackend {}

Future<void> _pumpTab(WidgetTester tester, List<String> providerIds) async {
  final infos = <UserInfo>[];
  for (final id in providerIds) {
    final info = _Info();
    when(() => info.providerId).thenReturn(id);
    infos.add(info);
  }
  final user = _User();
  when(() => user.email).thenReturn('ada@example.com');
  when(() => user.providerData).thenReturn(infos);
  final firebase = _FirebaseAuth();
  when(() => firebase.userChanges()).thenAnswer((_) => const Stream.empty());
  when(() => firebase.currentUser).thenReturn(user);
  final account = AccountController(
    backend: _Backend(),
    auth: firebase,
    methods: {SignInMethod.password, SignInMethod.google, SignInMethod.apple},
  );
  tester.view.physicalSize = const Size(800, 2400);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetDevicePixelRatio);
  addTearDown(tester.view.resetPhysicalSize);
  await tester.pumpWidget(
    MaterialApp(
      home: Scaffold(
        body: ChangeNotifierProvider.value(value: account, child: const SettingsAccountTab()),
      ),
    ),
  );
}

void main() {
  testWidgets('a Google-only account can add a password but not unlink Google', (tester) async {
    await _pumpTab(tester, ['google.com']);
    expect(find.text('ada@example.com'), findsOneWidget);
    expect(find.text('Add password'), findsOneWidget);
    expect(find.text('Current password'), findsNothing);
    expect(find.text('Only method'), findsOneWidget);
    expect(find.text('Unlink'), findsNothing);
    expect(find.text('Link'), findsOneWidget); // Apple
  });

  testWidgets('with a password and Google, both can be unlinked', (tester) async {
    await _pumpTab(tester, ['password', 'google.com']);
    expect(find.text('Change password'), findsOneWidget);
    expect(find.text('Current password'), findsNWidgets(2)); // email and password sections
    expect(find.text('Unlink'), findsNWidgets(2));
    expect(find.text('Delete account'), findsOneWidget);
    expect(find.text('Delete data'), findsOneWidget);
  });

  testWidgets('delete account needs the typed confirmation', (tester) async {
    await _pumpTab(tester, ['password']);
    await tester.tap(find.text('Delete account'));
    await tester.pumpAndSettle();
    final delete = find.widgetWithText(TextButton, 'Delete');
    expect(tester.widget<TextButton>(delete).onPressed, isNull);
    await tester.enterText(find.byType(TextField).last, 'DELETE');
    await tester.pump();
    expect(tester.widget<TextButton>(delete).onPressed, isNotNull);
  });
}
