import '../../core/networking/api_exception.dart';
import 'graph_controller.dart';
import 'models.dart';

/// Requests that read (content, learning and review tracks, image metadata, affinity) or
/// record (review answers, events, quiz thumbs) without moving the focus graph. A library of
/// its own, so graph_controller.dart stays within its size budget; it exports this one.
extension GraphControllerReads on GraphController {
  /// GET shared learn / example / check1–3 bits (never enqueues).
  Future<TopicContent?> fetchContent(String nodeId) async {
    try {
      final raw = await apiGet('/knowledge/nodes/$nodeId/content');
      return TopicContent.fromJson(raw);
    } on ApiException catch (exc) {
      surfaceError(exc.message);
      return null;
    }
  }

  /// Next learning-track pack from the focus tile's perspective.
  ///
  /// Pass [opening]: true for the first card (pack on the focus tile).
  /// Without [pickedNodeId]: dice prefetch (unlearned on tile or generate).
  /// With [pickedNodeId]: advance — that tile if ready, else neighborhood
  /// unlearned (focus → children → others), else generate for picked.
  /// Pass [excludeNodeId] + [excludePackIndex] to skip the on-screen pack.
  Future<LearningNext?> fetchLearningNext(
    String seedNodeId, {
    String? excludeNodeId,
    int? excludePackIndex,
    bool opening = false,
    String? pickedNodeId,
  }) async {
    try {
      final params = <String>['seed_node_id=$seedNodeId'];
      if (opening) params.add('opening=true');
      if (pickedNodeId != null && pickedNodeId.isNotEmpty) {
        params.add('picked_node_id=$pickedNodeId');
      }
      if (excludeNodeId != null &&
          excludeNodeId.isNotEmpty &&
          excludePackIndex != null &&
          excludePackIndex > 0) {
        params.add('exclude_node_id=$excludeNodeId');
        params.add('exclude_pack_index=$excludePackIndex');
      }
      final raw = await apiGet('/me/learning-next?${params.join('&')}');
      return LearningNext.fromJson(raw);
    } on ApiException catch (exc) {
      surfaceError(exc.message);
      return null;
    }
  }

  /// Topic iconic image URLs from the in-memory neighborhood graph, if present.
  (String? full, String? thumb) imageUrlsForNode(String? nodeId) {
    if (nodeId == null || nodeId.isEmpty) return (null, null);
    final nodes = categoryGraph?['nodes'];
    if (nodes is! List) return (null, null);
    for (final raw in nodes) {
      if (raw is Map && raw['id']?.toString() == nodeId) {
        final url = raw['image_url']?.toString().trim();
        final thumb = raw['image_thumb_url']?.toString().trim();
        return (
          (url == null || url.isEmpty) ? null : url,
          (thumb == null || thumb.isEmpty) ? null : thumb,
        );
      }
    }
    return (null, null);
  }

  /// Image metadata for a node not present in the current neighborhood graph.
  Future<({String? imageUrl, String? imageThumbUrl})?> fetchNodeImageMeta(String nodeId) async {
    try {
      final raw = await apiGet('/knowledge/nodes/$nodeId/image');
      final url = raw['image_url']?.toString().trim();
      final thumb = raw['image_thumb_url']?.toString().trim();
      return (
        imageUrl: (url == null || url.isEmpty) ? null : url,
        imageThumbUrl: (thumb == null || thumb.isEmpty) ? null : thumb,
      );
    } on ApiException {
      return null;
    }
  }

  /// Leitner hub chart + due count for the testing track.
  Future<LeitnerDistribution?> fetchReviewDistribution() async {
    try {
      final raw = await apiGet('/me/reviews/distribution');
      return LeitnerDistribution.fromJson(raw);
    } on ApiException catch (exc) {
      surfaceError(exc.message);
      return null;
    }
  }

  /// Due packs for a review session (capped server-side).
  Future<ReviewDueQueue?> fetchReviewDue({int limit = 10}) async {
    try {
      final raw = await apiGet('/me/reviews/due?limit=$limit');
      return ReviewDueQueue.fromJson(raw);
    } on ApiException catch (exc) {
      surfaceError(exc.message);
      return null;
    }
  }

  /// Submit one testing-track answer and apply Leitner moves.
  Future<ReviewSubmitResult?> submitReview({
    required String nodeId,
    required int packIndex,
    required bool correct,
    required String checkKind,
    int? choiceIndex,
    bool? answerBool,
    String? answerText,
  }) async {
    try {
      final raw = await apiPost(
        '/me/reviews/submit',
        body: {
          'node_id': nodeId,
          'pack_index': packIndex,
          'correct': correct,
          'check_kind': checkKind,
          if (choiceIndex != null) 'choice_index': choiceIndex,
          if (answerBool != null) 'answer_bool': answerBool,
          if (answerText != null) 'answer_text': answerText,
        },
      );
      return ReviewSubmitResult.fromJson(raw);
    } on ApiException catch (exc) {
      surfaceError(exc.message);
      return null;
    }
  }

  /// Fire-and-forget learn/example/check interaction (never blocks UI).
  Future<void> trackEvent({
    required String nodeId,
    required String kind,
    Map<String, dynamic>? payload,
    DateTime? occurredAt,
  }) async {
    try {
      await apiPost(
        '/me/events',
        body: {
          'events': [
            {
              'node_id': nodeId,
              'kind': kind,
              'occurred_at': (occurredAt ?? DateTime.now().toUtc()).toIso8601String(),
              if (payload != null) 'payload': payload,
            },
          ],
        },
      );
    } catch (_) {
      // Telemetry must not affect learning UX.
    }
  }

  /// Fire-and-forget thumbs on a quiz bit (`1` / `-1`, or `null` to clear).
  Future<void> submitQuizFeedback({
    required String bitId,
    required int? rating,
  }) async {
    final id = bitId.trim();
    if (id.isEmpty) return;
    if (rating != null && rating != 1 && rating != -1) return;
    try {
      await apiPost('/knowledge/bits/$id/feedback', body: {'rating': rating});
    } catch (_) {
      // Feedback must not block Next.
    }
  }

  /// Profile affinity map: scored topics + edge clusters.
  Future<Map<String, dynamic>?> fetchTopicAffinity({int limit = 24}) async {
    try {
      return await apiGet('/me/topic-affinity?limit=$limit');
    } on ApiException catch (exc) {
      surfaceError(exc.message);
      return null;
    }
  }
}
