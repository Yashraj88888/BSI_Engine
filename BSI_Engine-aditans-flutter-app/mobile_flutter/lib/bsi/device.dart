import 'dart:math';
import 'config.dart';
import 'features.dart';
import 'anomaly.dart';
import 'recurring.dart';
import 'forecast.dart';
import 'federated_client.dart';

/// What the app shows the user locally, on-device.
class DeviceInsights {
  final String deviceId;
  final String region;
  final Map<String, double> categoryTotals;
  final List<AnomalyFlag> anomalies;
  final List<RecurringPayment> recurring;
  final double forecastTotal;
  final double forecastMape;

  DeviceInsights({
    required this.deviceId,
    required this.region,
    required this.categoryTotals,
    required this.anomalies,
    required this.recurring,
    required this.forecastTotal,
    required this.forecastMape,
  });

  Map<String, dynamic> toMap() => {
        'device_id': deviceId,
        'region': region,
        'category_totals': categoryTotals,
        'anomalies': anomalies.map((a) => a.toMap()).toList(),
        'recurring': recurring.map((r) => r.toMap()).toList(),
        'forecast_total': forecastTotal,
        'forecast_mape': forecastMape,
      };
}

/// Aggregated, privacy-safe payload sent to the cloud (never raw rows).
/// Every field below is itself an on-device AGGREGATE (a total, a histogram,
/// a distribution statistic, a single scalar score).
class CloudSummary {
  final String deviceId;
  final String region;
  final Map<String, double> categoryTotals;
  final List<double> hourHistogram; // 24-bin spend-by-hour
  final List<double> dowHistogram; // 7-bin spend-by-weekday
  final int nTransactions;
  final double totalSpend;
  final double totalIncome;
  final int anomalyCount;
  final double recurringMonthly;
  final double forecastNext30d;
  final List<Map<String, dynamic>> splitEvents; // user-uploaded {peer, amount, ts}
  final Map<String, double> vendorTotals; // top-N by spend
  final Map<String, int> vendorCounts; // top-N by frequency
  final Map<String, double> channelTotals; // spend by UPI/CARD/...
  final Map<String, double> amountStats; // mean/median/std/percentiles
  final List<double> domHistogram; // 31-bin day-of-month spend
  final double weekendRatio; // weekend spend / total spend
  final Map<String, double> interTxnGapDays; // mean/median gap
  final double? savingsRate; // (income - spend) / income
  final double forecastMape;
  final double? anomalyAuc; // device-local AUC vs injected ground truth
  final int nUniqueVendors;
  final int nUniqueCategories;

  CloudSummary({
    required this.deviceId,
    required this.region,
    required this.categoryTotals,
    required this.hourHistogram,
    required this.dowHistogram,
    required this.nTransactions,
    required this.totalSpend,
    required this.totalIncome,
    required this.anomalyCount,
    required this.recurringMonthly,
    required this.forecastNext30d,
    required this.splitEvents,
    required this.vendorTotals,
    required this.vendorCounts,
    required this.channelTotals,
    required this.amountStats,
    required this.domHistogram,
    required this.weekendRatio,
    required this.interTxnGapDays,
    this.savingsRate,
    required this.forecastMape,
    this.anomalyAuc,
    required this.nUniqueVendors,
    required this.nUniqueCategories,
  });

  Map<String, dynamic> toMap() => {
        'device_id': deviceId,
        'region': region,
        'category_totals': categoryTotals,
        'hour_histogram': hourHistogram,
        'dow_histogram': dowHistogram,
        'n_transactions': nTransactions,
        'total_spend': totalSpend,
        'total_income': totalIncome,
        'anomaly_count': anomalyCount,
        'recurring_monthly': recurringMonthly,
        'forecast_next_30d': forecastNext30d,
        'split_events': splitEvents,
        'vendor_totals': vendorTotals,
        'vendor_counts': vendorCounts,
        'channel_totals': channelTotals,
        'amount_stats': amountStats,
        'dom_histogram': domHistogram,
        'weekend_ratio': weekendRatio,
        'inter_txn_gap_days': interTxnGapDays,
        'savings_rate': savingsRate,
        'forecast_mape': forecastMape,
        'anomaly_auc': anomalyAuc,
        'n_unique_vendors': nUniqueVendors,
        'n_unique_categories': nUniqueCategories,
      };
}

/// Edge device orchestrator — one simulated Android phone (Dart port of edge/device.py)
/// Wires the on-device pipeline together:
///   raw SMS -> parse -> encrypted local store -> on-device models
///   (category / anomaly / recurring / forecast) -> app-UI insights
///
/// Two things ever leave the device, both privacy-preserving:
///   * a *weight delta* during a federated round
///   * an *aggregated, privacy-safe summary* for the cloud dashboard

class EdgeDevice {
  final String deviceId;
  final String region;
  final List<Map<String, dynamic>> _txns = [];

  EdgeDevice({required this.deviceId, required this.region});

  /// Get all stored transactions
  List<Map<String, dynamic>> get transactions => List.unmodifiable(_txns);

  /// Accept a phone's expense history as structured records and store them on-device.
  /// Each record may contain: ts (DateTime), amount, vendor, channel, category,
  /// is_credit, is_split, split_with.
  void ingestJson(List<Map<String, dynamic>> records) {
    for (final r in records) {
      final ts = r['ts'];
      final DateTime timestamp;
      if (ts is DateTime) {
        timestamp = ts;
      } else if (ts is String) {
        timestamp = DateTime.tryParse(ts) ?? DateTime.now();
      } else {
        timestamp = DateTime.now();
      }

      String category = r['category'] ?? 'Misc';
      if (!BsiConfig.categoryIndex.containsKey(category)) {
        category = 'Misc';
      }
      final isCredit = r['is_credit'] == true || category == 'Income';

      _txns.add({
        'ts': timestamp,
        'amount': (r['amount'] as num?)?.toDouble() ?? 0.0,
        'vendor': r['vendor'] ?? 'Unknown',
        'channel': (r['channel'] ?? 'UPI').toUpperCase(),
        'is_credit': isCredit,
        'category': category,
        'region': r['region'] ?? region,
        'is_split': r['is_split'] == true,
        'split_with': r['split_with'],
        'is_injected_anomaly': r['is_injected_anomaly'] == true,
      });
    }
  }

  /// Add a single transaction (e.g., from SMS parsing)
  void addTransaction(Map<String, dynamic> t) {
    _txns.add(t);
  }

  /// Federated training tensors (never leave except as weight deltas)
  (List<List<double>> X, List<int> y) trainingTensors() {
    return BsiFeatures.prepareTrainingData(_txns);
  }

  /// Create FL client for this device
  FLClient createFlClient({List<List<double>>? xVal, List<int>? yVal}) {
    final (X, y) = trainingTensors();
    return FLClient(
      deviceId: deviceId,
      X: X,
      y: y,
      xVal: xVal,
      yVal: yVal,
    );
  }

  /// On-device insights for the app UI
  DeviceInsights localInsights() {
    final totals = <String, double>{};
    for (final t in _txns) {
      if (t['is_credit'] == true) continue;
      totals[t['category']] = (totals[t['category']] ?? 0.0) + (t['amount'] as num).toDouble();
    }

    final flags = BsiAnomaly.detect(_txns);
    final rec = BsiRecurring.detect(_txns);
    final fc = BsiForecast.forecastSpend(_txns);

    return DeviceInsights(
      deviceId: deviceId,
      region: region,
      categoryTotals: totals,
      anomalies: flags,
      recurring: rec,
      forecastTotal: fc.predictedTotal,
      forecastMape: fc.mape,
    );
  }

  /// Privacy-safe cloud summary
  CloudSummary cloudSummary() {
    final hour = List<double>.filled(24, 0.0);
    final dow = List<double>.filled(7, 0.0);
    final dom = List<double>.filled(31, 0.0);
    final catTotals = <String, double>{};
    final vendorTotals = <String, double>{};
    final vendorCounts = <String, int>{};
    final channelTotals = <String, double>{};
    double totalSpend = 0.0;
    double totalIncome = 0.0;
    double weekendSpend = 0.0;
    final debitAmounts = <double>[];
    final debitTimes = <DateTime>[];

    for (final t in _txns) {
      if (t['is_credit'] == true) {
        totalIncome += (t['amount'] as num).toDouble();
        continue;
      }
      final amount = (t['amount'] as num).toDouble();
      final ts = t['ts'] as DateTime;

      totalSpend += amount;
      hour[ts.hour] += amount;
      dow[ts.weekday % 7] += amount;
      dom[ts.day - 1] += amount;
      catTotals[t['category']] = (catTotals[t['category']] ?? 0.0) + amount;
      vendorTotals[t['vendor']] = (vendorTotals[t['vendor']] ?? 0.0) + amount;
      vendorCounts[t['vendor']] = (vendorCounts[t['vendor']] ?? 0) + 1;
      channelTotals[t['channel']] = (channelTotals[t['channel']] ?? 0.0) + amount;

      if (ts.weekday >= DateTime.saturday) weekendSpend += amount;
      debitAmounts.add(amount);
      debitTimes.add(ts);
    }

    final flags = BsiAnomaly.detect(_txns);
    final rec = BsiRecurring.detect(_txns);
    final fc = BsiForecast.forecastSpend(_txns);

    final splits = _txns
        .where((t) => t['is_split'] == true && t['split_with'] != null)
        .map((t) => {
              'peer': t['split_with'],
              'amount': (t['amount'] as num).toDouble(),
              'ts': (t['ts'] as DateTime).toIso8601String(),
            })
        .toList();

    // Top-N vendors only (bounds payload size)
    final topVendorTotals = Map.fromEntries(
      vendorTotals.entries.toList()
        ..sort((a, b) => b.value.compareTo(a.value))
        ..take(BsiConfig.vendorTopN),
    );
    final topVendorCounts = Map.fromEntries(
      vendorCounts.entries.toList()
        ..sort((a, b) => b.value.compareTo(a.value))
        ..take(BsiConfig.vendorTopN),
    );

    double mean = 0, median = 0, std = 0, minVal = 0, maxVal = 0, p25 = 0, p75 = 0, p90 = 0, p95 = 0;
    if (debitAmounts.isNotEmpty) {
      final sorted = List<double>.from(debitAmounts)..sort();
      final n = sorted.length;
      mean = sorted.reduce((a, b) => a + b) / n;
      median = n % 2 == 0
          ? (sorted[n ~/ 2 - 1] + sorted[n ~/ 2]) / 2.0
          : sorted[n ~/ 2];
      minVal = sorted.first;
      maxVal = sorted.last;
      p25 = sorted[(n * 0.25).floor()];
      p75 = sorted[(n * 0.75).floor()];
      p90 = sorted[(n * 0.90).floor()];
      p95 = sorted[(n * 0.95).floor()];
      final variance = sorted.map((v) => pow(v - mean, 2)).reduce((a, b) => a + b) / n;
      std = sqrt(variance);
    }

    final amountStats = {
      'mean': double.parse(mean.toStringAsFixed(2)),
      'median': double.parse(median.toStringAsFixed(2)),
      'std': double.parse(std.toStringAsFixed(2)),
      'min': double.parse(minVal.toStringAsFixed(2)),
      'max': double.parse(maxVal.toStringAsFixed(2)),
      'p25': double.parse(p25.toStringAsFixed(2)),
      'p75': double.parse(p75.toStringAsFixed(2)),
      'p90': double.parse(p90.toStringAsFixed(2)),
      'p95': double.parse(p95.toStringAsFixed(2)),
    };

    final orderedTimes = List<DateTime>.from(debitTimes)..sort();
    double meanGap = 0.0, medianGap = 0.0;
    if (orderedTimes.length >= 2) {
      final gaps = <double>[];
      for (int i = 0; i < orderedTimes.length - 1; i++) {
        final gap = orderedTimes[i + 1].difference(orderedTimes[i]).inSeconds / 86400.0;
        if (gap >= 0) gaps.add(gap);
      }
      if (gaps.isNotEmpty) {
        gaps.sort();
        meanGap = gaps.reduce((a, b) => a + b) / gaps.length;
        medianGap = gaps.length % 2 == 0
            ? (gaps[gaps.length ~/ 2 - 1] + gaps[gaps.length ~/ 2]) / 2.0
            : gaps[gaps.length ~/ 2];
      }
    }

    final gapStats = {
      'mean_days': double.parse(meanGap.toStringAsFixed(2)),
      'median_days': double.parse(medianGap.toStringAsFixed(2)),
    };

    final weekendRatio = totalSpend > 0 ? weekendSpend / totalSpend : 0.0;
    final savingsRate = totalIncome > 0 ? (totalIncome - totalSpend) / totalIncome : null;

    // Anomaly AUC (device-local)
    final labels = _txns.map((t) => t['is_injected_anomaly'] == true ? 1 : 0).toList();
    final scores = BsiAnomaly.anomalyScores(_txns);
    final auc = BsiAnomaly.localAuc(scores, labels);

    return CloudSummary(
      deviceId: deviceId,
      region: region,
      categoryTotals: catTotals,
      hourHistogram: hour,
      dowHistogram: dow,
      nTransactions: _txns.length,
      totalSpend: totalSpend,
      totalIncome: totalIncome,
      anomalyCount: flags.length,
      recurringMonthly: rec.where((r) => r.kind == 'recurring').fold(0.0, (sum, r) => sum + r.monthlyEstimate),
      forecastNext30d: fc.predictedTotal,
      splitEvents: splits,
      vendorTotals: topVendorTotals,
      vendorCounts: topVendorCounts,
      channelTotals: channelTotals,
      amountStats: amountStats,
      domHistogram: dom,
      weekendRatio: double.parse(weekendRatio.toStringAsFixed(4)),
      interTxnGapDays: gapStats,
      savingsRate: savingsRate != null ? double.parse(savingsRate.toStringAsFixed(4)) : null,
      forecastMape: fc.mape,
      anomalyAuc: auc,
      nUniqueVendors: vendorTotals.length,
      nUniqueCategories: catTotals.length,
    );
  }
}
