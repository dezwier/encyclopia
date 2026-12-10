part of 'graph_controller.dart';

/// Neighborhood payloads fetched ahead of a tap, so a tile opens without waiting
/// on the network. Prefetches use `?prefetch=1`: the API records no focus event
/// and no resume request for them; the real open still sends the plain GET.
class _GraphPayloadCache {
  static const int maxEntries = 40;
  static const Duration maxAge = Duration(minutes: 5);

  final Map<String, ({Map<String, dynamic> payload, DateTime at})> _entries = {};

  Map<String, dynamic>? fresh(String id) {
    final hit = _entries[id];
    if (hit == null) return null;
    if (DateTime.now().difference(hit.at) > maxAge) {
      _entries.remove(id);
      return null;
    }
    return hit.payload;
  }

  bool has(String id) => fresh(id) != null;

  void put(String id, Map<String, dynamic> payload) {
    _entries.remove(id);
    _entries[id] = (payload: payload, at: DateTime.now());
    while (_entries.length > maxEntries) {
      _entries.remove(_entries.keys.first);
    }
  }

  void clear() => _entries.clear();
}

/// Kinds worth warming first: what sits right around the focus tile.
const _prefetchKinds = {'parent', 'child', 'sibling', 'related'};

extension GraphControllerPrefetch on GraphController {
  /// Warm the neighborhoods of the tiles around the focus (at most [limit]).
  /// Idempotent per focus graph: call it whenever the canvas settles.
  void prefetchNeighborGraphs({int limit = 12}) {
    final graph = categoryGraph;
    final focus = focusId;
    final nodes = graph?['nodes'];
    if (graph == null || focus == null || nodes is! List) return;
    if (identical(graph, _prefetchedFor)) return;
    _prefetchedFor = graph;
    final near = <String>[];
    final far = <String>[];
    for (final raw in nodes) {
      if (raw is! Map) continue;
      final id = raw['id']?.toString();
      if (id == null || id == focus || _graphCache.has(id)) continue;
      (_prefetchKinds.contains(raw['kind']) ? near : far).add(id);
    }
    _prefetchQueue
      ..clear()
      ..addAll([...near, ...far].take(limit));
    for (var i = 0; i < 2; i++) {
      unawaited(_drainPrefetch());
    }
  }

  Future<void> _drainPrefetch() async {
    while (_prefetchQueue.isNotEmpty && !_disposed) {
      final id = _prefetchQueue.removeAt(0);
      if (_graphCache.has(id)) continue;
      final generation = _cacheGeneration;
      try {
        final payload = await _get('/knowledge/graph/$id?prefetch=1');
        // A write landed meanwhile: this payload may already be stale.
        final sameFocus = payload['focus_node_id']?.toString() == id;
        if (sameFocus && generation == _cacheGeneration) _graphCache.put(id, payload);
      } on ApiException {
        // Best effort: the tap falls back to a normal fetch.
      }
    }
  }

  /// Drop every warmed payload (after any write that can change the graph).
  void _invalidateGraphCache() {
    _cacheGeneration++;
    _graphCache.clear();
    _prefetchQueue.clear();
    _prefetchedFor = null;
  }

  /// After opening from the cache: the real GET records the open on the server
  /// and replaces the payload if the graph moved on since the prefetch.
  Future<void> _confirmOpen(String id, Map<String, dynamic> shown) async {
    try {
      final payload = await _get('/knowledge/graph/$id');
      _graphCache.put(id, payload);
      if (_disposed || focusId != id || !identical(categoryGraph, shown)) return;
      if (_sameGraph(payload, shown)) return;
      categoryGraph = payload;
      _notifyImages();
    } on ApiException {
      // The cached graph stays on screen.
    }
  }

  bool _sameGraph(Map<String, dynamic> a, Map<String, dynamic> b) {
    String key(Map<String, dynamic> m) =>
        jsonEncode(Map<String, dynamic>.from(m)..remove('request_id'));
    return key(a) == key(b);
  }
}
