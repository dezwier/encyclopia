import 'dart:convert';

import 'package:adaptive_mastery/core/networking/api_client.dart';
import 'package:adaptive_mastery/core/networking/token_storage.dart';
import 'package:adaptive_mastery/features/auth/auth_controller.dart';
import 'package:adaptive_mastery/features/profile/profile_hud.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

void main() {
  test('the user payload carries the avatar id', () {
    final user = UserProfile.fromJson({'id': 'u1', 'display_name': 'Ada', 'avatar': 'a07'});
    expect(user.avatar, 'a07');
  });

  test('updateProfile sends the avatar to PATCH /me', () async {
    Map<String, dynamic>? sent;
    final api = ApiClient(
      baseUrl: 'http://api.test',
      tokens: MemoryTokenStore(),
      client: MockClient((request) async {
        expect(request.method, 'PATCH');
        expect(request.url.path, '/api/v1/me');
        sent = jsonDecode(request.body) as Map<String, dynamic>;
        return http.Response(
          jsonEncode({'id': 'u1', 'display_name': 'Ada', 'timezone': 'UTC', 'avatar': sent!['avatar']}),
          200,
          headers: {'content-type': 'application/json'},
        );
      }),
    );
    final auth = AuthController(api: api);
    await auth.updateProfile(fullName: 'Ada', avatar: 'a12');
    expect(sent, {'full_name': 'Ada', 'avatar': 'a12'});
    expect(auth.user?.avatar, 'a12');
  });

  testWidgets('the HUD draws the shared avatar', (tester) async {
    final auth = AuthController(api: ApiClient(baseUrl: 'http://api.test', tokens: MemoryTokenStore()));
    auth.user = UserProfile(id: 'u1', displayName: 'Ada', timezone: 'UTC', avatar: 'a03');
    await tester.pumpWidget(
      ChangeNotifierProvider.value(
        value: auth,
        child: MaterialApp(home: Scaffold(body: ProfileHud(onTap: () {}))),
      ),
    );
    final avatar = tester.widget<LfdAvatar>(find.byType(LfdAvatar));
    expect(avatar.id, 'a03');
    expect(avatar.seed, 'u1');
  });
}
