import 'package:flutter/material.dart';

/// What the admin chose in Manage topic: `delete`, or `save` with the edited fields.
typedef ManageTopicChoice = ({String action, String title, String description});

/// Manage topic (admins only): rename, edit the description, or delete a shared topic.
Future<ManageTopicChoice?> showManageTopicDialog(
  BuildContext context, {
  required String title,
  required String description,
}) async {
  final titleCtrl = TextEditingController(text: title);
  final descCtrl = TextEditingController(text: description);
  final action = await showDialog<String>(
    context: context,
    builder: (context) {
      final scheme = Theme.of(context).colorScheme;
      return AlertDialog(
        title: const Text('Manage topic'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextField(
                controller: titleCtrl,
                decoration: const InputDecoration(labelText: 'Title'),
                textCapitalization: TextCapitalization.sentences,
              ),
              const SizedBox(height: 12),
              TextField(
                controller: descCtrl,
                decoration: const InputDecoration(labelText: 'Description'),
                minLines: 4,
                maxLines: 10,
                textCapitalization: TextCapitalization.sentences,
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            style: TextButton.styleFrom(foregroundColor: scheme.error),
            onPressed: () => Navigator.pop(context, 'delete'),
            child: const Text('Delete'),
          ),
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, 'save'), child: const Text('Save')),
        ],
      );
    },
  );
  final choice = action == null
      ? null
      : (action: action, title: titleCtrl.text.trim(), description: descCtrl.text.trim());
  titleCtrl.dispose();
  descCtrl.dispose();
  return choice;
}
