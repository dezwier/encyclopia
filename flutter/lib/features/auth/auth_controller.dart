import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart';
import 'package:lfd_account/lfd_account.dart';

import '../../core/networking/api_client.dart';
import '../../core/networking/api_exception.dart';

class UserProfile {
  UserProfile({
    required this.id,
    required this.displayName,
    required this.timezone,
    this.email,
    this.username,
    this.fullName,
    this.avatar,
    this.isAdmin = false,
  });

  final String id;
  final String displayName;
  final String timezone;
  final String? email;
  final String? username;
  final String? fullName;
  /// The shared avatar id (lfd_account `Avatars`); the API sends the user's fallback until one is picked.
  final String? avatar;
  final bool isAdmin;

  String get hudName {
    final user = username?.trim();
    if (user != null && user.isNotEmpty) return _titleCase(user);
    final full = fullName?.trim();
    if (full != null && full.isNotEmpty) return _titleCase(full);
    return _titleCase(displayName);
  }

  String get initial {
    final name = hudName.trim();
    if (name.isEmpty) return 'L';
    return name.substring(0, 1).toUpperCase();
  }

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    return UserProfile(
      id: json['id'].toString(),
      displayName: (json['display_name'] ?? json['email'] ?? 'Learner').toString(),
      timezone: (json['timezone'] ?? 'UTC').toString(),
      email: json['email']?.toString(),
      username: json['username']?.toString(),
      fullName: json['full_name']?.toString(),
      avatar: json['avatar']?.toString(),
      isAdmin: json['is_admin'] == true,
    );
  }

  static String _titleCase(String value) {
    return value
        .split(RegExp(r'\s+'))
        .where((part) => part.isNotEmpty)
        .map((part) => '${part[0].toUpperCase()}${part.substring(1)}')
        .join(' ');
  }
}

/// The signed-in learner's profile and app session.
///
/// Credentials live in Firebase and are handled by `AccountController`
/// (lfd_account); this class is its [AccountBackend].
class AuthController extends ChangeNotifier implements AccountBackend {
  AuthController({required this.api, Future<String?> Function()? freshIdToken})
      : _freshIdToken = freshIdToken ?? (() async => FirebaseAuth.instance.currentUser?.getIdToken(true));

  final ApiClient api;
  final Future<String?> Function() _freshIdToken;
  UserProfile? user;
  bool loading = false;
  String? error;

  @override
  Future<void> signedIn(String firebaseIdToken) async {
    final response = await api.post('/auth/firebase', body: {'id_token': firebaseIdToken}, skipAuth: true);
    await api.tokens.write(response['access_token'] as String);
    user = UserProfile.fromJson(Map<String, dynamic>.from(response['user'] as Map));
    error = null;
    notifyListeners();
  }

  @override
  Future<void> signedOut() async {
    await api.tokens.write(null);
    user = null;
    notifyListeners();
  }

  @override
  Future<void> deleteData() async {
    await api.delete('/account/data');
  }

  @override
  Future<void> deleteAccount() async {
    await api.delete('/account');
  }

  Future<bool> refreshSession() async {
    try {
      final idToken = await _freshIdToken();
      if (idToken == null) return false;
      final response = await api.post('/auth/firebase', body: {'id_token': idToken}, skipAuth: true);
      await api.tokens.write(response['access_token'] as String);
      return true;
    } catch (_) {
      user = null;
      await api.tokens.write(null);
      notifyListeners();
      return false;
    }
  }

  Future<void> loadMe() async {
    final token = await api.tokens.read();
    if (token == null) return;
    loading = true;
    notifyListeners();
    try {
      user = UserProfile.fromJson(Map<String, dynamic>.from(await api.get('/me') as Map));
      error = null;
    } on ApiException catch (exc) {
      if (exc.status == 401) {
        error = 'Session expired';
        user = null;
      } else {
        error = exc.message;
      }
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  Future<void> updateProfile({
    String? username,
    String? fullName,
    String? avatar,
  }) async {
    final body = <String, dynamic>{};
    if (username != null) body['username'] = username;
    if (fullName != null) body['full_name'] = fullName;
    if (avatar != null) body['avatar'] = avatar;
    if (body.isEmpty) return;
    final raw = Map<String, dynamic>.from(await api.patch('/me', body: body) as Map);
    user = UserProfile.fromJson(raw);
    notifyListeners();
  }
}
