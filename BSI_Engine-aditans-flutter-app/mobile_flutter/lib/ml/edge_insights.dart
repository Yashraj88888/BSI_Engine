/// Edge Insights Engine (§8.1, §8.2)
///
/// On-device analytics computed entirely from the encrypted local store:
///
/// 1. **MAD Anomaly Detection** — Median Absolute Deviation with
///    modified Z-score ≥ 3.0 threshold (robust to the very outliers
///    it detects).
///
/// 2. **30-Day Expense Forecast** — Simple daily-spend velocity
///    projection plus recurring-bill estimate.

import 'dart:math';
import '../data/models/transaction.dart';

class EdgeInsightsEngine {
  /// Detect anomalous debit transactions using Median Absolute Deviation.
  ///
  /// Returns a parallel list of booleans (same length as [txns]).
  /// `true` = anomalous, `false` = normal.
  static List<bool> detectAnomalies(List<TransactionTx> txns) {
    final amounts =
        txns.where((t) => !t.isCredit).map((t) => t.amount).toList();
    if (amounts.length < 5) return List.filled(txns.length, false);

    final sorted = List<double>.from(amounts)..sort();
    final double median = _median(sorted);

    final deviations = sorted.map((a) => (a - median).abs()).toList()..sort();
    final double mad = _median(deviations);

    if (mad == 0) return List.filled(txns.length, false);

    return txns.map((t) {
      if (t.isCredit) return false;
      final double modZ = 0.6745 * (t.amount - median).abs() / mad;
      return modZ >= 3.0;
    }).toList();
  }

  /// Compute continuous anomaly scores (|modified Z|) for each transaction.
  /// Useful for AUC evaluation and threshold tuning.
  static List<double> anomalyScores(List<TransactionTx> txns) {
    final scores = List<double>.filled(txns.length, 0.0);
    final debitIndices = <int>[];
    final debitAmounts = <double>[];

    for (int i = 0; i < txns.length; i++) {
      if (!txns[i].isCredit) {
        debitIndices.add(i);
        debitAmounts.add(txns[i].amount);
      }
    }

    if (debitAmounts.length < 5) return scores;

    final sorted = List<double>.from(debitAmounts)..sort();
    final median = _median(sorted);
    final devs = sorted.map((a) => (a - median).abs()).toList()..sort();
    final mad = _median(devs);
    if (mad == 0) return scores;

    for (int i = 0; i < debitIndices.length; i++) {
      scores[debitIndices[i]] =
          0.6745 * (debitAmounts[i] - median).abs() / mad;
    }
    return scores;
  }

  /// Forecast next 30 days of spending based on historical daily velocity.
  ///
  /// `recurringMonthly` is the estimated recurring bills (subscriptions,
  /// rent, EMIs) that should be added on top of the velocity estimate.
  static double forecastNext30Days(
    List<TransactionTx> txns,
    double recurringMonthly,
  ) {
    final debitAmounts =
        txns.where((t) => !t.isCredit).map((t) => t.amount).toList();
    if (debitAmounts.isEmpty) return recurringMonthly;

    final double totalSpend = debitAmounts.reduce((a, b) => a + b);
    final double dailyAvg = totalSpend / max(30, txns.length);
    return recurringMonthly + (dailyAvg * 30.0);
  }

  /// Compute the median of a pre-sorted list.
  static double _median(List<double> sortedList) {
    if (sortedList.isEmpty) return 0.0;
    final int middle = sortedList.length ~/ 2;
    if (sortedList.length % 2 == 1) {
      return sortedList[middle];
    } else {
      return (sortedList[middle - 1] + sortedList[middle]) / 2.0;
    }
  }
}
