/// 143-Dimensional Feature Extractor (§5.1, §5.2)
///
/// Builds the exact feature vector specified in the Mobile Handoff Pack:
///
///   [0]      log10(amount + 1.0)
///   [1]      amount − floor(amount)
///   [2]      sin(2π · hour/24)
///   [3]      cos(2π · hour/24)
///   [4]      sin(2π · weekday/7)     (0 = Monday … 6 = Sunday)
///   [5]      cos(2π · weekday/7)
///   [6]      1.0 if Saturday|Sunday
///   [7]      day / 31.0
///   [8]      1.0 if amount mod 50 == 0
///   [9]      1.0 if credit
///   [10..137]  128-bin vendor hash: MD5(vendor.lower().trim()) mod 128
///   [138..142] one-hot channel: [UPI, CARD, NETBANKING, WALLET, CASH]
///
/// Uses [Float64List] for cache-friendly, zero-copy computation.

import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';
import 'package:crypto/crypto.dart';
import '../data/models/transaction.dart';

class FeatureExtractor {
  static const int featureDim = 143;
  static const int _denseDim = 10;
  static const int vendorHashDim = 128;
  static const List<String> channels = [
    'UPI',
    'CARD',
    'NETBANKING',
    'WALLET',
    'CASH',
  ];

  /// Extract a 143-dimensional feature vector from a single transaction.
  /// When [pythonParity] is true (default), matches the central server
  /// reference implementation in `edge/features.py` and test fixtures.
  static Float64List extract(TransactionTx tx, {bool pythonParity = true}) {
    final features = Float64List(featureDim);
    final dt = tx.timestamp;

    // ── Dense features [0..9] ──────────────────────────────────────

    if (pythonParity) {
      // Python reference in edge/features.py:
      final double amt = max(tx.amount, 1.0);
      features[0] = log(amt + 1.0) / 12.0; // scaled log1p(amount)
      features[1] = tx.amount - tx.amount.floorToDouble();

      final double hour = dt.hour + dt.minute / 60.0;
      features[2] = sin(2.0 * pi * hour / 24.0);
      features[3] = cos(2.0 * pi * hour / 24.0);

      final int weekday = dt.weekday - 1; // 0=Mon ... 6=Sun
      features[4] = sin(2.0 * pi * weekday / 7.0);
      features[5] = cos(2.0 * pi * weekday / 7.0);
      features[6] = (weekday >= 5) ? 1.0 : 0.0;

      features[7] = dt.day / 31.0;

      // Round to 10s rule in Python:
      final bool isRound = (tx.amount - (tx.amount / 10.0).round() * 10.0).abs() < 1e-6;
      features[8] = isRound ? 1.0 : 0.0;

      features[9] = tx.isCredit ? 1.0 : 0.0;

      // Vendor Hash: MD5 big-integer mod 128
      final String cleanVendor = tx.vendor.toLowerCase().trim();
      final String hexStr = md5.convert(utf8.encode(cleanVendor)).toString();
      final int vendorSlot =
          BigInt.parse(hexStr, radix: 16).remainder(BigInt.from(vendorHashDim)).toInt();
      features[_denseDim + vendorSlot] = 1.0;
    } else {
      // Handoff Pack §5.2 specification:
      features[0] = log(tx.amount + 1.0) / ln10;
      features[1] = tx.amount - tx.amount.floorToDouble();

      final double hourFrac = dt.hour / 24.0;
      features[2] = sin(2.0 * pi * hourFrac);
      features[3] = cos(2.0 * pi * hourFrac);

      final int weekdayZeroIndexed = dt.weekday - 1;
      final double dowFrac = weekdayZeroIndexed / 7.0;
      features[4] = sin(2.0 * pi * dowFrac);
      features[5] = cos(2.0 * pi * dowFrac);
      features[6] = (weekdayZeroIndexed >= 5) ? 1.0 : 0.0;

      features[7] = dt.day / 31.0;

      final bool isRound = (tx.amount > 0) && ((tx.amount % 50.0).abs() < 1e-4);
      features[8] = isRound ? 1.0 : 0.0;

      features[9] = tx.isCredit ? 1.0 : 0.0;

      final String cleanVendor = tx.vendor.toLowerCase().trim();
      final List<int> md5Bytes = md5.convert(utf8.encode(cleanVendor)).bytes;
      final int hashVal = (md5Bytes[0] |
              (md5Bytes[1] << 8) |
              (md5Bytes[2] << 16) |
              (md5Bytes[3] << 24)) &
          0x7FFFFFFF;
      final int vendorSlot = hashVal % vendorHashDim;
      features[_denseDim + vendorSlot] = 1.0;
    }

    // ── Channel One-Hot [138..142] ─────────────────────────────────
    final int channelIndex = channels.indexOf(tx.channel.toUpperCase());
    if (channelIndex >= 0) {
      features[_denseDim + vendorHashDim + channelIndex] = 1.0;
    }

    return features;
  }

  /// Batch feature extraction for a list of transactions.
  static List<Float64List> extractBatch(List<TransactionTx> txns) {
    return txns.map(extract).toList();
  }
}
