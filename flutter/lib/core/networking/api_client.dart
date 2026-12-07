import 'package:http/http.dart' as http;
import 'package:lfd_api/lfd_api.dart' as lfd;
import 'package:lfd_app_check/lfd_app_check.dart';

import 'api_exception.dart';
import 'token_storage.dart';

/// Encyclopia's API (`$baseUrl/api/v1`), through the shared lfd_api client
/// (learnfromdata shared/api/SPEC.md): the token from [tokens], one refresh on a 401 through
/// [refreshIdToken], retried reads, and [ApiException] for every failure.
class ApiClient {
  ApiClient({required this.baseUrl, required this.tokens, this.refreshIdToken, http.Client? client})
      : _client = client;

  final String baseUrl;
  final TokenStore tokens;
  Future<bool> Function()? refreshIdToken;
  final http.Client? _client;

  late final lfd.ApiClient _api = lfd.ApiClient(
    baseUrl: '$baseUrl/api/v1',
    token: tokens.read,
    refresh: () => refreshIdToken?.call() ?? Future.value(false),
    client: _client,
    // The App Check token (learnfromdata shared/app_check/SPEC.md); empty until the first one.
    headers: appCheckHeaders,
  );

  Future<dynamic> get(String path, {bool retry = true}) => _call(() => _api.get(path, retry: retry));

  Future<dynamic> post(String path, {Object? body, String? idempotencyKey, bool skipAuth = false}) =>
      _call(() => _api.post(path, body: body ?? const {}, idempotencyKey: idempotencyKey, skipAuth: skipAuth));

  Future<dynamic> put(String path, {Object? body}) => _call(() => _api.put(path, body: body ?? const {}));

  Future<dynamic> patch(String path, {Object? body}) => _call(() => _api.patch(path, body: body ?? const {}));

  Future<dynamic> delete(String path) => _call(() => _api.delete(path));

  /// Authenticated multipart PUT (e.g. image upload). [bytes] is the file body.
  Future<dynamic> putMultipart(
    String path, {
    required List<int> bytes,
    required String filename,
    String field = 'file',
    String? contentType,
  }) =>
      _call(() => _api.multipart(path,
          method: 'PUT', files: [lfd.ApiFile(field, bytes, filename: filename, contentType: contentType)]));

  /// Authenticated GET that returns raw response bytes (e.g. PNG).
  Future<List<int>> getBytes(String path) => _call(() => _api.getBytes(path));

  Future<T> _call<T>(Future<T> Function() request) async {
    try {
      return await request();
    } on ApiException {
      rethrow;
    } on lfd.ApiException catch (e) {
      throw ApiException.from(e);
    }
  }
}
