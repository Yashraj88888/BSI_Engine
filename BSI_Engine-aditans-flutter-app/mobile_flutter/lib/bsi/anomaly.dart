import 'dart:math';
import 'config.dart';

/// Anomaly flag data class
class AnomalyFlag {
  final int index;
  final String category;
  final double amount;
  final double z;
  final String reason;

  AnomalyFlag({
    required this.index,
    required this.category,
    required this.amount,
    required this.z,
    required this.reason,
  });

  Map<String, dynamic> toMap() => {
        'index': index,
        'category': category,
        'amount': amount,
        'z': z,
        'reason': reason,
      };
}

/// On-device anomaly detection — Z-score / robust-Z outlier flagging (Dart port of edge/anomaly.py)
/// Flags a transaction as anomalous when its amount is a statistical outlier *within its own spend category*
/// using the robust median/MAD variant.

class BsiAnomaly {
  /// Median/MAD-based z-score (resistant to the very outliers we hunt).
  static List<double> _robustZ(List<double> values) {
    if (values.isEmpty) return [];

    final sorted = List<double>.from(values)..sort();
    final n = sorted.length;
    final med = n % 2 == 0
        ? (sorted[n ~/ 2 - 1] + sorted[n ~/ 2]) / 2.0
        : sorted[n ~/ 2];

    final deviations = values.map((v) => (v - med).abs()).toList()..sort();
    final mad = n % 2 == 0
        ? (deviations[n ~/ 2 - 1] + deviations[n ~/ 2]) / 2.0
        : deviations[n ~/ 2];

    if (mad < 1e-9) {
      // Fallback to standard z-score
      final mean = values.reduce((a, b) => a + b) / n;
      final std = sqrt(values.map((v) => pow(v - mean, 2)).reduce((a, b) => a + b) / n);
      if (std < 1e-9) {
        return List<double>.filled(n, 0.0);
      }
      return values.map((v) => (v - mean) / std).toList();
    }

    return values.map((v) => 0.6745 * (v - med) / mad).toList();
  }

  /// Return anomaly flags for a device's debit transactions.
  /// `transactions` items need keys: amount (double), category (String), is_credit (bool)
  static List<AnomalyFlag> detect(
    List<Map<String, dynamic>> transactions, {
    double zThreshold = BsiConfig.anomalyZThreshold,
  }) {
    final flags = <AnomalyFlag>[];
    final debits = <Map<String, dynamic>>[];
    final indices = <int>[];

    for (int i = 0; i < transactions.length; i++) {
      final t = transactions[i];
      if (t['is_credit'] != true) {
        debits.add(t);
        indices.add(i);
      }
    }

    // Group by category
    final byCat = <String, List<Map<String, dynamic>>>{};
    final byCatIdx = <String, List<int>>{};
    for (int i = 0; i < debits.length; i++) {
      final t = debits[i];
      final cat = t['category'] as String;
      byCat.putIfAbsent(cat, () => []).add(t);
      byCatIdx.putIfAbsent(cat, () => []).add(indices[i]);
    }

    for (final entry in byCat.entries) {
      final cat = entry.key;
      final rows = entry.value;
      final idxs = byCatIdx[cat]!;

      if (rows.length < 4) continue;

      final amounts = rows.map((t) => (t['amount'] as num).toDouble()).toList();
      final zScores = _robustZ(amounts);

      for (int i = 0; i < rows.length; i++) {
        final zi = zScores[i];
        if (zi.abs() >= zThreshold) {
          flags.add(AnomalyFlag(
            index: idxs[i],
            category: cat,
            amount: amounts[i],
            z: zi,
            reason: '${amounts[i].toStringAsFixed(0)} is ${zi >= 0 ? '+' : ''}${zi.toStringAsFixed(1)}σ vs typical $cat spend',
          ));
        }
      }
    }

    return flags;
  }

  /// Continuous |robust-z| score per transaction (for AUC evaluation).
  static List<double> anomalyScores(List<Map<String, dynamic>> transactions) {
    final scores = List<double>.filled(transactions.length, 0.0);
    final byCat = <String, List<int>>{};

    for (int i = 0; i < transactions.length; i++) {
      final t = transactions[i];
      if (t['is_credit'] == true) continue;
      final cat = t['category'] as String;
      byCat.putIfAbsent(cat, () => []).add(i);
    }

    for (final entry in byCat.entries) {
      final idxs = entry.value;
      if (idxs.length < 4) continue;

      final amounts = idxs.map((i) => (transactions[i]['amount'] as num).toDouble()).toList();
      final z = _robustZ(amounts).map((v) => v.abs()).toList();

      for (int i = 0; i < idxs.length; i++) {
        scores[idxs[i]] = z[i];
      }
    }

    return scores;
  }

  /// On-device AUC of the anomaly score against ground-truth labels (1 = genuinely anomalous, 0 = normal),
  /// via the rank-sum (Mann-Whitney U) identity.
  /// Returns null when the device has no examples of one of the two classes (AUC is undefined).
  static double? localAuc(List<double> scores, List<int> labels) {
    final pos = labels.where((l) => l == 1).length;
    final neg = labels.where((l) => l == 0).length;

    if (pos == 0 || neg == 0) return null;

    // Rank data (handling ties with average rank)
    final indexed = <Map<String, dynamic>>[];
    for (int i = 0; i < scores.length; i++) {
      indexed.add({'score': scores[i], 'label': labels[i], 'index': i});
    }
    indexed.sort((a, b) => (a['score'] as double).compareTo(b['score'] as double));

    // Assign ranks with tie handling
    final ranks = List<double>.filled(scores.length, 0.0);
    int i = 0;
    while (i < indexed.length) {
      int j = i;
      while (j < indexed.length && (indexed[j]['score'] as double) == (indexed[i]['score'] as double)) {
        j++;
      }
      // Average rank for ties
      final avgRank = (i + 1 + j) / 2.0;
      for (int k = i; k < j; k++) {
        ranks[(indexed[k]['index'] as int)] = avgRank;
      }
      i = j;
    }

    // Sum of ranks for positive class
    double rPos = 0;
    for (int i = 0; i < scores.length; i++) {
      if (labels[i] == 1) {
        rPos += ranks[i];
      }
    }

    final auc = (rPos - pos * (pos + 1) / 2.0) / (pos * neg);
    return auc;
  }
}