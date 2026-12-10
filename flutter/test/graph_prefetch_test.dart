import 'dart:async';

import 'package:adaptive_mastery/features/knowledge_graph/graph_controller.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> _graph(String focus, List<String> others) => {
      'focus_node_id': focus,
      'nodes': [
        {'id': focus, 'title': focus, 'kind': 'focus'},
        for (final id in others) {'id': id, 'title': id, 'kind': 'child'},
      ],
      'edges': const [],
    };

void main() {
  test('a prefetched neighbor opens without waiting on the network', () async {
    final gets = <String>[];
    final slow = Completer<Map<String, dynamic>>();
    final graph = GraphController(
      loader: (path) async {
        gets.add(path);
        if (path == '/knowledge/graph/b') return slow.future;
        if (path.startsWith('/knowledge/graph/b?prefetch=1')) return _graph('b', ['a']);
        return _graph('a', ['b']);
      },
      poster: (path, {body}) async => {},
    );
    await graph.openExisting('a');
    graph.prefetchNeighborGraphs();
    await pumpEventQueue();
    expect(gets, contains('/knowledge/graph/b?prefetch=1'));

    // The real GET (which records the open) is still pending: the tap must not wait.
    unawaited(graph.openExisting('b'));
    await pumpEventQueue();
    expect(graph.focusId, 'b');
    expect(graph.refreshing, isFalse);
    expect(gets.last, '/knowledge/graph/b');
    slow.complete(_graph('b', ['a']));
  });

  test('a second tap during a slow open wins', () async {
    final pending = <String, Completer<Map<String, dynamic>>>{};
    final graph = GraphController(
      loader: (path) async {
        if (path == '/knowledge/graph/a') return _graph('a', ['b', 'c']);
        if (path.contains('prefetch=1')) throw StateError('no prefetch here');
        final id = path.split('/').last;
        return (pending[id] = Completer()).future;
      },
      poster: (path, {body}) async => {},
    );
    await graph.openExisting('a');
    final first = graph.openExisting('b');
    await pumpEventQueue();
    final second = graph.openExisting('c');
    await pumpEventQueue();
    expect(pending.keys, containsAll(['b', 'c']));

    pending['c']!.complete(_graph('c', ['a']));
    await second;
    pending['b']!.complete(_graph('b', ['a']));
    await first;
    expect(graph.focusId, 'c');
    expect(graph.refreshing, isFalse);
  });
}
