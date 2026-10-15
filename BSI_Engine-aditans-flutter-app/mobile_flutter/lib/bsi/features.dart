import 'dart:convert';
import 'dart:math';
import 'package:crypto/crypto.dart';
import 'config.dart';

class BsiFeatures {
  static const List<String> _denseNames = [
    'log_amount',
    'amount_frac',
    'hour_sin',
    'hour_cos',
    'dow_sin',
    'dow_cos',
    'is_weekend',
    'day_of_month',
    'is_round_amount',
    'is_credit',
  ];

  static int vendorHash(String vendor) {
    final bytes = utf8.encode(vendor.toLowerCase().trim());
    final digest = md5.convert(bytes);
    final hex = digest.toString().substring(0, 8);
    final hashInt = int.parse(hex, radix: 16);
    return hashInt % BsiConfig.vendorHashDim;
  }

  static List<double> transactionFeatures({
    required double amount,
    required String vendor,
    required String channel,
    required DateTime ts,
    required bool isCredit,
  }) {
    final vec = List<double>.filled(BsiConfig.featureDim, 0.0);
    final safeAmount = amount < 1.0 ? 1.0 : amount;
    vec[0] = log(safeAmount) / 12.0;
    vec[1] = safeAmount - safeAmount.floor();
    final hour = ts.hour + ts.minute / 60.0;
    vec[2] = sin(2 * pi * hour / 24);
    vec[3] = cos(2 * pi * hour / 24);
    final dow = ts.weekday % 7;
    vec[4] = sin(2 * pi * dow / 7);
    vec[5] = cos(2 * pi * dow / 7);
    vec[6] = (dow >= 5) ? 1.0 : 0.0;
    vec[7] = ts.day / 31.0;
    vec[8] = (safeAmount - (safeAmount / 10).round() * 10).abs() < 1e-6 ? 1.0 : 0.0;
    vec[9] = isCredit ? 1.0 : 0.0;
    final vendorIdx = _denseNames.length + vendorHash(vendor);
    if (vendorIdx < BsiConfig.featureDim) vec[vendorIdx] = 1.0;
    final chBase = _denseNames.length + BsiConfig.vendorHashDim;
    final chIdx = BsiConfig.channels.indexOf(channel.toUpperCase());
    if (chIdx >= 0 && chBase + chIdx < BsiConfig.featureDim) vec[chBase + chIdx] = 1.0;
    return vec;
  }

  static List<List<double>> batchFeatures(List<Map<String, dynamic>> rows) {
    if (rows.isEmpty) return <List<double>>[];
    return rows.map((r) => transactionFeatures(
          amount: (r['amount'] as num).toDouble(),
          vendor: r['vendor'] as String,
          channel: r['channel'] as String,
          ts: r['ts'] as DateTime,
          isCredit: r['isCredit'] as bool,
        )).toList();
  }

  static (List<List<double>>, List<int>) prepareTrainingData(
      List<Map<String, dynamic>> transactions) {
    final rows = <Map<String, dynamic>>[];
    for (final t in transactions) {
      if (t['is_credit'] == true) continue;
      rows.add({
        'amount': t['amount'],
        'vendor': t['vendor'],
        'channel': t['channel'],
        'ts': t['ts'],
        'isCredit': t['is_credit'],
      });
    }
    final X = batchFeatures(rows);
    final y = rows
        .map((r) => BsiConfig.categoryIndex[r['category']] ?? BsiConfig.categoryIndex['Misc']!)
        .toList();
    return (X, y);
  }
}
