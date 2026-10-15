import 'dart:convert';
import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:bsi_mobile/data/models/transaction.dart';
import 'package:bsi_mobile/ml/feature_extractor.dart';

void main() {
  test('143-D Feature Parity with Python Reference', () async {
    // Locate mobile_test_vectors.json from repository artifacts
    final possiblePaths = [
      '../artifacts/mobile_test_vectors.json',
      '../../artifacts/mobile_test_vectors.json',
      'artifacts/mobile_test_vectors.json',
    ];

    File? fixtureFile;
    for (final p in possiblePaths) {
      final f = File(p);
      if (f.existsSync()) {
        fixtureFile = f;
        break;
      }
    }

    expect(fixtureFile, isNotNull,
        reason: 'mobile_test_vectors.json fixture must exist');

    final jsonContent = await fixtureFile!.readAsString();
    final data = json.decode(jsonContent) as Map<String, dynamic>;
    final txns = data['transactions'] as List<dynamic>;

    expect(txns.length, equals(3));

    for (int i = 0; i < txns.length; i++) {
      final t = txns[i] as Map<String, dynamic>;
      final amount = (t['amount'] as num).toDouble();
      final vendor = t['vendor'] as String;
      final channel = t['channel'] as String;
      final ts = DateTime.parse(t['ts'] as String);
      final isCredit = t['is_credit'] as bool;
      final expectedVector = (t['feature_vector'] as List<dynamic>)
          .map((v) => (v as num).toDouble())
          .toList();

      final tx = TransactionTx(
        timestamp: ts,
        vendor: vendor,
        amount: amount,
        channel: channel,
        category: isCredit ? 'Income' : 'Misc',
        region: 'Bengaluru',
        isCredit: isCredit,
      );

      final extracted = FeatureExtractor.extract(tx, pythonParity: true);

      expect(extracted.length, equals(143));
      for (int d = 0; d < 143; d++) {
        expect(
          extracted[d],
          closeTo(expectedVector[d], 1e-6),
          reason:
              'Transaction #$i ($vendor) dimension $d mismatch: extracted=${extracted[d]}, expected=${expectedVector[d]}',
        );
      }
    }
  });
}
