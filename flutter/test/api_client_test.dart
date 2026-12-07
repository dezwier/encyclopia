import 'dart:convert';

import 'package:adaptive_mastery/core/networking/api_client.dart';
import 'package:adaptive_mastery/core/networking/api_exception.dart';
import 'package:adaptive_mastery/core/networking/token_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('errors keep Encyclopia shape, with retryAfter from lfd_api', () async {
    final api = ApiClient(
      baseUrl: 'http://api.test',
      tokens: MemoryTokenStore()..value = 't',
      client: MockClient((request) async {
        expect(request.url.path, '/api/v1/packs');
        expect(request.headers['Authorization'], 'Bearer t');
        return http.Response(
          jsonEncode({'code': 'rate_limited', 'message': 'Later', 'details': {'terminal': false, 'retry_after': 60}}),
          429,
          headers: {'retry-after': '60'},
        );
      }),
    );
    final error = await api.post('/packs').then<ApiException?>((_) => null, onError: (Object e) => e as ApiException);
    expect(error!.status, 429);
    expect(error.code, 'rate_limited');
    expect(error.details['terminal'], false);
    expect(error.retryAfter, const Duration(minutes: 1));
  });

  test('no answer is NETWORK', () async {
    final api = ApiClient(
      baseUrl: 'http://api.test',
      tokens: MemoryTokenStore(),
      client: MockClient((_) async => throw http.ClientException('offline')),
    );
    final error = await api.post('/x').then<ApiException?>((_) => null, onError: (Object e) => e as ApiException);
    expect(error!.code, 'NETWORK');
  });
}
