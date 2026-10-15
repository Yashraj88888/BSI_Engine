import 'dart:convert';
import 'package:http/http.dart' as http;
import 'models.dart';

class BsiApi {
  final String baseUrl;
  BsiApi({String? baseUrl}) : baseUrl = baseUrl ?? const String.fromEnvironment('BSI_API_BASE_URL', defaultValue: 'https://bsi-engine.onrender.com');

  Future<String> status() async {
    try {
      final response = await http.get(Uri.parse('$baseUrl/api/mobile/status')).timeout(const Duration(seconds: 5));
      if (response.statusCode != 200) throw Exception();
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      return 'Round ${data['round_id']} · model ${data['model_version']} · ${data['pending_updates']} pending';
    } catch (_) {
      return 'Backend unavailable at $baseUrl';
    }
  }

  Future<void> upload(LocalInsights insights) async {
    final summary = {
      'device_id': 'flutter-phone',
      'region': 'Bengaluru',
      'category_totals': insights.categories,
      'n_transactions': insights.transactions.length,
      'total_spend': insights.spend,
      'total_income': insights.income,
      'hour_histogram': List<double>.filled(24, 0),
      'dow_histogram': List<double>.filled(7, 0),
      'anomaly_count': 0,
      'recurring_monthly': 0,
      'forecast_next_30d': insights.spend,
      'split_events': <dynamic>[],
    };
    final response = await http.post(Uri.parse('$baseUrl/api/mobile/summary'), headers: {'Content-Type': 'application/json'}, body: jsonEncode(summary)).timeout(const Duration(seconds: 8));
    if (response.statusCode < 200 || response.statusCode >= 300) throw Exception('Summary upload failed');
  }
}
