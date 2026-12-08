import 'package:lfd_analytics/lfd_analytics.dart';

import '../networking/api_client.dart';

/// How Encyclopia is used (shared lfd_analytics, learnfromdata shared/analytics/SPEC.md):
/// `app_open` from the phone; the steps (sign-up, topics, reviews) are recorded by the API.
/// Off in debug builds. Started by [startAnalytics] in `main.dart` once the [ApiClient] exists.
final LfdAnalytics analytics = LfdAnalytics(
  send: (body) => _api!.post('/analytics/events', body: body),
);

ApiClient? _api;

/// Sends the events through [api] (with the session's token when signed in); records app_open.
Future<void> startAnalytics(ApiClient api) {
  _api = api;
  return analytics.start();
}
