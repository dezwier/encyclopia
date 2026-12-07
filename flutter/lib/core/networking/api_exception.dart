import 'package:lfd_api/lfd_api.dart' as lfd;

/// A failed request: the shared [lfd.ApiException] with Encyclopia's error shape
/// (`{code, message, details}`): [code] is never null, [details] the error's details.
class ApiException extends lfd.ApiException {
  ApiException(super.status, String code, super.message, {this.details = const {}}) : super(code: code);

  ApiException.from(lfd.ApiException e)
      : details = _details(e.body),
        super(
          e.status,
          e.message,
          code: e.isNetwork ? 'NETWORK' : (e.code ?? 'HTTP_${e.status}'),
          retryAfter: e.retryAfter,
          body: e.body,
          cause: e.cause,
        );

  final Map<String, dynamic> details;

  @override
  String get code => super.code!;

  @override
  String toString() => '$code: $message';

  static Map<String, dynamic> _details(Object? body) {
    final details = body is Map ? body['details'] : null;
    return details is Map<String, dynamic> ? details : const {};
  }
}
