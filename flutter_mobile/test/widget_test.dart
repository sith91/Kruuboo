import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:ai_assistant_app/main.dart';

void main() {
  testWidgets('AssistantApp builds and displays main UI', (WidgetTester tester) async {
    // Build our app and trigger a frame.
    await tester.pumpWidget(const AssistantApp());
    await tester.pump();

    // Verify that the assistant header text 'KRUUBOO' is displayed.
    expect(find.text('KRUUBOO'), findsAtLeastNWidgets(1));

    // Verify that settings button is present.
    expect(find.byIcon(Icons.tune_rounded), findsOneWidget);
  });
}
