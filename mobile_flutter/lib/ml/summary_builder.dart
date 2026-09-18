/// Privacy-Safe Summary Payload Builder (§8.3)
///
/// Builds aggregate-only payloads that can be uploaded to the central
/// dashboard without leaking any raw transaction data.  Every field
/// is itself an on-device aggregate (a total, a histogram, a count).

import '../data/models/transaction.dart';
import 'edge_insights.dart';

class PrivacySummaryBuilder {
  /// Build a privacy-safe summary payload from local transactions.
  ///
  /// This payload contains only aggregate statistics — no raw SMS,
  /// merchant names, or individual transaction amounts.
  static Map<String, dynamic> build({
    required String deviceId,
    required String region,
    required List<TransactionTx> txns,
  }) {
    final categoryTotals = <String, double>{};
    final hourHistogram = List<double>.filled(24, 0.0);
    final dowHistogram = List<double>.filled(7, 0.0);
    final domHistogram = List<double>.filled(31, 0.0);

    double totalSpend = 0.0;
    double totalIncome = 0.0;

    for (final tx in txns) {
      if (tx.isCredit) {
        totalIncome += tx.amount;
      } else {
        totalSpend += tx.amount;
        categoryTotals[tx.category] =
            (categoryTotals[tx.category] ?? 0.0) + tx.amount;
        hourHistogram[tx.timestamp.hour] += tx.amount;
        dowHistogram[tx.timestamp.weekday - 1] += tx.amount; // 0-indexed
        if (tx.timestamp.day >= 1 && tx.timestamp.day <= 31) {
          domHistogram[tx.timestamp.day - 1] += tx.amount;
        }
      }
    }

    // Anomaly count from MAD detector
    final anomalies = EdgeInsightsEngine.detectAnomalies(txns);
    final anomalyCount = anomalies.where((a) => a).length;

    // 30-day forecast
    final forecast = EdgeInsightsEngine.forecastNext30Days(txns, 0.0);

    return {
      'device_id': deviceId,
      'region': region,
      'category_totals': categoryTotals,
      'hour_histogram': hourHistogram,
      'dow_histogram': dowHistogram,
      'dom_histogram': domHistogram,
      'n_transactions': txns.length,
      'total_spend': totalSpend,
      'total_income': totalIncome,
      'anomaly_count': anomalyCount,
      'recurring_monthly': 0.0, // Placeholder — populated by recurring detector
      'forecast_next_30d': forecast,
    };
  }
}
