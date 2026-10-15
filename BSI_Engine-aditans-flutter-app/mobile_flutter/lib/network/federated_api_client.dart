/// Federated API Client (§9.3)
///
/// HTTP client for communicating with the central PC model server.
/// Implements all 4 canonical REST endpoints:
///
///   1. GET  /api/mobile/bootstrap     → fetch global model & config
///   2. POST /api/mobile/update        → upload clipped, noised delta
///   3. POST /api/mobile/summary       → upload privacy-safe aggregates
///   4. POST /api/mobile/round/advance → advance federated round

import 'dart:convert';
import 'package:http/http.dart' as http;

class FederatedApiClient {
  /// Base URL of the central server.
  /// Examples:
  ///   - Android Emulator: "http://10.0.2.2:5050"
  ///   - USB ADB reverse:  "http://127.0.0.1:5050"
  ///   - Wi-Fi LAN:        "http://192.168.1.15:5050"
  final String baseUrl;
  final http.Client _client;

  FederatedApiClient({
    required this.baseUrl,
    http.Client? client,
  }) : _client = client ?? http.Client();

  // ── 1. Bootstrap ─────────────────────────────────────────────────

  /// Fetch the latest global model weights and coordinator state.
  Future<BootstrapResponse> fetchBootstrap() async {
    final response = await _client
        .get(Uri.parse('$baseUrl/api/mobile/bootstrap'))
        .timeout(const Duration(seconds: 10));
    if (response.statusCode == 200) {
      final json = jsonDecode(response.body) as Map<String, dynamic>;
      return BootstrapResponse.fromJson(json);
    }
    throw Exception(
        'Bootstrap failed: ${response.statusCode} — ${response.body}');
  }

  // ── 2. Upload Delta ──────────────────────────────────────────────

  /// Upload a locally trained, L₂-clipped, DP-noised parameter delta.
  Future<bool> uploadDelta({
    required String deviceId,
    required String region,
    required int roundId,
    required int modelVersion,
    required int nExamples,
    required List<double> deltaFlat,
    required List<List<int>> confusionMatrix,
    required int evalExamples,
    required double evalAccuracy,
  }) async {
    final payload = {
      'device_id': deviceId,
      'region': region,
      'round_id': roundId,
      'model_version': modelVersion,
      'n_examples': nExamples,
      'feature_dim': 143,
      'n_classes': 11,
      'params_len': 1584,
      'delta_flat': deltaFlat,
      'clip_norm': 2.0,
      'noise_multiplier': 1.2,
      'dp_mode': 'distributed',
      'app_version': '1.0.0',
      'eval_examples': evalExamples,
      'eval_accuracy': evalAccuracy,
      'confusion_matrix': confusionMatrix,
    };

    final response = await _client
        .post(
          Uri.parse('$baseUrl/api/mobile/update'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(payload),
        )
        .timeout(const Duration(seconds: 15));

    return response.statusCode == 200;
  }

  // ── 3. Upload Summary ────────────────────────────────────────────

  /// Upload a privacy-safe aggregate summary (no raw transaction data).
  Future<bool> uploadSummary(Map<String, dynamic> summary) async {
    final response = await _client
        .post(
          Uri.parse('$baseUrl/api/mobile/summary'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(summary),
        )
        .timeout(const Duration(seconds: 10));
    return response.statusCode == 200;
  }

  // ── 4. Advance Round ─────────────────────────────────────────────

  /// Request the central server to advance the federated round.
  Future<bool> advanceRound({int minUpdates = 1}) async {
    final response = await _client
        .post(
          Uri.parse('$baseUrl/api/mobile/round/advance'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'min_updates': minUpdates}),
        )
        .timeout(const Duration(seconds: 10));
    return response.statusCode == 200;
  }

  /// Clean up the HTTP client.
  void dispose() => _client.close();
}

// ── Response Models ──────────────────────────────────────────────────

/// Typed response from the bootstrap endpoint.
class BootstrapResponse {
  final int roundId;
  final int modelVersion;
  final List<double> globalFlat;
  final int? pendingUpdates;
  final Map<String, dynamic>? config;

  BootstrapResponse({
    required this.roundId,
    required this.modelVersion,
    required this.globalFlat,
    this.pendingUpdates,
    this.config,
  });

  factory BootstrapResponse.fromJson(Map<String, dynamic> json) {
    return BootstrapResponse(
      roundId: (json['round_id'] as num).toInt(),
      modelVersion: (json['model_version'] as num).toInt(),
      globalFlat: List<double>.from(
          (json['global_flat'] as List).map((x) => (x as num).toDouble())),
      pendingUpdates: (json['pending_updates'] as num?)?.toInt(),
      config: json['config'] as Map<String, dynamic>?,
    );
  }
}
