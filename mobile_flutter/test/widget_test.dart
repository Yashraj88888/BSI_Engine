// This is a basic Flutter widget test.
//
// To perform an interaction with a widget in your test, use the WidgetTester
// utility in the flutter_test package. For example, you can send tap and scroll
// gestures. You can also use WidgetTester to find child widgets in the widget
// tree, read text, and verify that the values of widget properties are correct.

import 'package:flutter_test/flutter_test.dart';

import 'package:bsi_mobile/bsi.dart';

void main() {
  test('on-device insight models produce usable results', () {
    final device = EdgeDevice(deviceId: 'test-device', region: 'Bengaluru');
    final start = DateTime(2026, 1, 1, 12);
    final records = <Map<String, dynamic>>[];

    // A 35-day history exercises forecasting, plus a regular monthly bill and
    // a genuine outlier for recurring and anomaly detection respectively.
    for (var day = 0; day < 35; day++) {
      records.add({
        'ts': start.add(Duration(days: day)),
        'amount': 100 + (day % 3) * 5,
        'vendor': 'Daily Mart',
        'channel': 'UPI',
        'category': 'Groceries',
        'is_credit': false,
      });
    }
    for (final day in [0, 10, 20, 30]) {
      records.add({
        'ts': start.add(Duration(days: day)),
        'amount': 499,
        'vendor': 'StreamBox',
        'channel': 'CARD',
        'category': 'Entertainment',
        'is_credit': false,
      });
    }
    records.add({
      'ts': start.add(const Duration(days: 34, hours: 2)),
      'amount': 5000,
      'vendor': 'Daily Mart',
      'channel': 'UPI',
      'category': 'Groceries',
      'is_credit': false,
    });
    device.ingestJson(records);

    final insight = device.localInsights();
    expect(insight.anomalies, isNotEmpty);
    expect(insight.recurring.where((item) => item.vendor == 'StreamBox'), isNotEmpty);
    expect(insight.forecastTotal, greaterThan(0));
    expect(device.trainingTensors().$1, hasLength(records.length));
  });
}
