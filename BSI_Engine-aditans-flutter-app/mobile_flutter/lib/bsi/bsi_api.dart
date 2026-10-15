import 'dart:convert';
import 'package:http/http.dart' as http;
import 'config.dart';
import 'device.dart';

class BsiApi {
  final String baseUrl;
  final http.Client _client;
  BsiApi({String? baseUrl, http.Client? client})
      : baseUrl = baseUrl ?? const String.fromEnvironment('BSI_API_BASE_URL', defaultValue: 'https://bsi-engine.onrender.com'),
        _client = client ?? http.Client();

  Future<String> status() async {
    try {
      final r = await _client.get(Uri.parse('$baseUrl/api/mobile/status')).timeout(const Duration(seconds: 5));
      if (r.statusCode != 200) throw Exception();
      final d = jsonDecode(r.body) as Map<String, dynamic>;
      return 'Round ${d['round_id']} · model ${d['model_version']} · ${d['pending_updates']} pending';
    } catch (_) {
      return 'Backend unavailable at $baseUrl';
    }
  }

  Future<Map<String, dynamic>?> bootstrap() async {
    try {
      final r = await _client.get(Uri.parse('$baseUrl/api/mobile/bootstrap')).timeout(const Duration(seconds: 10));
      if (r.statusCode != 200) return null;
      return jsonDecode(r.body) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  Future<bool> uploadSummary(CloudSummary s) async {
    try {
      final r = await http.post(Uri.parse('$baseUrl/api/mobile/summary'),
          headers: {'Content-Type': 'application/json'}, body: jsonEncode(s.toMap())).timeout(const Duration(seconds: 10));
      return r.statusCode >= 200 && r.statusCode < 300;
    } catch (_) {
      return false;
    }
  }

  Future<bool> uploadUpdate({
    required String deviceId,
    required String region,
    required int roundId,
    required int modelVersion,
    required int nExamples,
    required List<double> deltaFlat,
    required int evalExamples,
    required List<List<int>> confusionMatrix,
  }) async {
    try {
      final payload = {
        'device_id': deviceId,
        'region': region,
        'round_id': roundId,
        'model_version': modelVersion,
        'n_examples': nExamples,
        'feature_dim': BsiConfig.featureDim,
        'n_classes': BsiConfig.nClasses,
        'params_len': BsiConfig.featureDim * BsiConfig.nClasses + BsiConfig.nClasses,
        'delta_flat': deltaFlat,
        'clip_norm': BsiConfig.dpClipNorm,
        'noise_multiplier': BsiConfig.dpNoiseMultiplier,
        'dp_mode': BsiConfig.dpMode,
        'app_version': BsiConfig.modelVersion,
        'eval_examples': evalExamples,
        'confusion_matrix': confusionMatrix,
      };
      final r = await _client
          .post(Uri.parse('$baseUrl/api/mobile/update'), headers: {'Content-Type': 'application/json'}, body: jsonEncode(payload))
          .timeout(const Duration(seconds: 15));
      return r.statusCode >= 200 && r.statusCode < 300;
    } catch (_) {
      return false;
    }
  }

  Future<Map<String, dynamic>?> advanceRound({int minUpdates = 2}) async {
    try {
      final r = await _client
          .post(Uri.parse('$baseUrl/api/mobile/round/advance'),
              headers: {'Content-Type': 'application/json'}, body: jsonEncode({'min_updates': minUpdates}))
          .timeout(const Duration(seconds: 10));
      if (r.statusCode != 200) return null;
      return jsonDecode(r.body) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  void dispose() => _client.close();
}
