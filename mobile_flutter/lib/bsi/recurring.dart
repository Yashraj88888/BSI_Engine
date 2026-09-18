import 'dart:math';
import 'config.dart';

/// Recurring payment data class
class RecurringPayment {
  final String vendor;
  final String category;
  final double typicalAmount;
  final int count;
  final double periodDays;
  final double regularity; // 1 - CoV of gaps; higher = more regular
  final String kind; // "recurring" | "frequent"
  final double monthlyEstimate;

  RecurringPayment({
    required this.vendor,
    required this.category,
    required this.typicalAmount,
    required this.count,
    required this.periodDays,
    required this.regularity,
    required this.kind,
    required this.monthlyEstimate,
  });

  Map<String, dynamic> toMap() => {
        'vendor': vendor,
        'category': category,
        'amount': typicalAmount,
        'period_days': periodDays,
        'kind': kind,
        'monthly_estimate': monthlyEstimate,
      };
}

/// On-device recurring / frequent payment detection (Dart port of edge/recurring.py)
/// Rule-based and cheap: groups debits by vendor, then flags a group as *recurring*
/// when it repeats often enough at a regular cadence (low coefficient-of-variation on the inter-payment gaps).

class BsiRecurring {
  static List<RecurringPayment> detect(List<Map<String, dynamic>> transactions) {
    final groups = <String, List<Map<String, dynamic>>>{};

    for (final t in transactions) {
      if (t['is_credit'] == true) continue;
      final vendor = t['vendor'] as String;
      groups.putIfAbsent(vendor, () => []).add(t);
    }

    final results = <RecurringPayment>[];

    for (final entry in groups.entries) {
      final vendor = entry.key;
      final rows = entry.value;

      if (rows.length < BsiConfig.recurringMinOccurrences) continue;

      rows.sort((a, b) => (a['ts'] as DateTime).compareTo(b['ts'] as DateTime));

      final times = rows.map((t) => t['ts'] as DateTime).toList();
      final gaps = <double>[];
      for (int i = 0; i < times.length - 1; i++) {
        final gap = times[i + 1].difference(times[i]).inDays.toDouble();
        if (gap > 0) gaps.add(gap);
      }

      if (gaps.isEmpty) continue;

      final meanGap = gaps.reduce((a, b) => a + b) / gaps.length;
      final variance = gaps.map((g) => pow(g - meanGap, 2)).reduce((a, b) => a + b) / gaps.length;
      final stdDev = sqrt(variance);
      final cov = meanGap > 0 ? stdDev / meanGap : 1.0;

      final amounts = rows.map((t) => (t['amount'] as num).toDouble()).toList();
      amounts.sort();
      final typical = amounts.length % 2 == 0
          ? (amounts[amounts.length ~/ 2 - 1] + amounts[amounts.length ~/ 2]) / 2.0
          : amounts[amounts.length ~/ 2];

      final monthly = meanGap > 0 ? typical * (30.0 / meanGap) : typical;

      final isRegular = cov <= BsiConfig.recurringIntervalTol && meanGap >= 5;

      results.add(RecurringPayment(
        vendor: vendor,
        category: rows[0]['category'] as String,
        typicalAmount: typical,
        count: rows.length,
        periodDays: meanGap,
        regularity: max(0.0, 1.0 - cov),
        kind: isRegular ? 'recurring' : 'frequent',
        monthlyEstimate: monthly,
      ));
    }

    // Sort: recurring first, then by monthly estimate descending
    results.sort((a, b) {
      if (a.kind != b.kind) {
        return a.kind == 'recurring' ? -1 : 1;
      }
      return b.monthlyEstimate.compareTo(a.monthlyEstimate);
    });

    return results;
  }
}