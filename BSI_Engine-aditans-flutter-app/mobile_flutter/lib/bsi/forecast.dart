import 'dart:math';

/// Forecast result data class
class Forecast {
  final int horizonDays;
  final double predictedTotal;
  final List<double> daily;
  final double mape; // back-test error on a held-out tail

  Forecast({
    required this.horizonDays,
    required this.predictedTotal,
    required this.daily,
    required this.mape,
  });

  Map<String, dynamic> toMap() => {
        'horizon_days': horizonDays,
        'predicted_total': predictedTotal,
        'daily': daily,
        'mape': mape,
      };
}

/// On-device short-term spend forecasting (Dart port of edge/forecast.py)
/// Damped Holt linear-trend + weekly seasonal profile (ARIMA-family forecaster)

class BsiForecast {
  /// Aggregate debit transactions into a dense daily-spend series.
  static (List<DateTime>, List<double>) _dailySeries(List<Map<String, dynamic>> transactions) {
    final debits = <Map<String, dynamic>>[];
    for (final t in transactions) {
      if (t['is_credit'] != true) {
        debits.add(t);
      }
    }

    if (debits.isEmpty) {
      return (<DateTime>[], <double>[]);
    }

    debits.sort((a, b) => (a['ts'] as DateTime).compareTo(b['ts'] as DateTime));
    final start = (debits.first['ts'] as DateTime).toLocal();
    final end = (debits.last['ts'] as DateTime).toLocal();
    final n = end.difference(start).inDays + 1;

    final series = List<double>.filled(n, 0.0);
    for (final t in debits) {
      final ts = (t['ts'] as DateTime).toLocal();
      final dayIndex = ts.difference(start).inDays;
      series[dayIndex] += (t['amount'] as num).toDouble();
    }

    final days = List<DateTime>.generate(n, (i) => start.add(Duration(days: i)));
    return (days, series);
  }

  /// Damped-trend exponential smoothing (an ARIMA(0,1,1)+drift analogue).
  static List<double> _holtForecast(List<double> series, int horizon,
      {double alpha = 0.4, double beta = 0.1, double phi = 0.9}) {
    if (series.isEmpty) {
      return List<double>.filled(horizon, 0.0);
    }

    double level = series[0];
    double trend = 0.0;

    for (int i = 1; i < series.length; i++) {
      final y = series[i];
      final prevLevel = level;
      level = alpha * y + (1 - alpha) * (level + phi * trend);
      trend = beta * (level - prevLevel) + (1 - beta) * phi * trend;
    }

    final out = <double>[];
    double damp = 0.0;
    for (int h = 1; h <= horizon; h++) {
      damp += pow(phi, h);
      final pred = level + damp * trend;
      out.add(max(0.0, pred));
    }

    return out;
  }

  /// Forecast spend for the next [horizonDays] days.
  static Forecast forecastSpend(List<Map<String, dynamic>> transactions, {int horizonDays = 30}) {
    final (days, series) = _dailySeries(transactions);

    if (series.length < 7) {
      double total = 0.0;
      for (final v in series) total += v;
      final avg = series.isEmpty ? 0.0 : total / series.length;
      return Forecast(
        horizonDays: horizonDays,
        predictedTotal: avg * horizonDays,
        daily: List<double>.filled(horizonDays, avg),
        mape: 0.0,
      );
    }

    // Weekly seasonal profile (multiplicative) layered on the trend.
    final weekly = List<double>.filled(7, 0.0);
    final counts = List<double>.filled(7, 0.0);
    for (int i = 0; i < series.length; i++) {
      final dow = days[i].weekday % 7;
      weekly[dow] += series[i];
      counts[dow] += 1;
    }

    final weeklyFactor = List<double>.generate(7, (i) => counts[i] > 0 ? weekly[i] / counts[i] : 0.0);
    double weeklyMean = 0.0;
    for (final v in weeklyFactor) weeklyMean += v;
    weeklyMean /= 7;
    for (int i = 0; i < 7; i++) {
      weeklyFactor[i] = weeklyMean > 1e-9 ? weeklyFactor[i] / weeklyMean : 1.0;
    }

    // Back-test on the last 7 days for a MAPE the eval gate can read.
    final split = series.length - 7;
    final base = _holtForecast(series.sublist(0, split), 7);
    final actual = series.sublist(split);
    final factorTail = List<double>.generate(7, (i) => weeklyFactor[days[split + i].weekday % 7]);
    final predTail = List<double>.generate(7, (i) => base[i] * factorTail[i]);

    // Weighted absolute % error (WAPE): stable when individual days are ~0
    double totalActual = 0.0;
    for (final v in actual) totalActual += v;
    double mape = 0.0;
    if (totalActual > 1e-6) {
      double sumAbsError = 0.0;
      for (int i = 0; i < 7; i++) {
        sumAbsError += (predTail[i] - actual[i]).abs();
      }
      mape = sumAbsError / totalActual;
    }

    // Full forecast
    final fc = _holtForecast(series, horizonDays);
    final lastDow = days.last.weekday % 7;
    final factors = List<double>.generate(horizonDays, (i) => weeklyFactor[(lastDow + 1 + i) % 7]);
    final daily = List<double>.generate(horizonDays, (i) => max(0.0, fc[i] * factors[i]));
    double predictedTotal = 0.0;
    for (final v in daily) predictedTotal += v;

    return Forecast(
      horizonDays: horizonDays,
      predictedTotal: predictedTotal,
      daily: daily,
      mape: mape,
    );
  }
}