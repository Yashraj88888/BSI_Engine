import 'dart:math';
import 'random.dart';

/// Differential privacy utilities (Dart port of federated/dp.py)

/// L2-clip a vector to max norm
List<double> clipDelta(List<double> delta, double clipNorm) {
  final norm = sqrt(delta.map((v) => v * v).reduce((a, b) => a + b));
  if (norm <= clipNorm || norm < 1e-12) return List.from(delta);
  final scale = clipNorm / norm;
  return delta.map((v) => v * scale).toList();
}

/// Add Gaussian noise for distributed DP (client-side, before transmission)
/// Each client adds its own share scaled by 1/sqrt(n_participants)
/// so the securely-aggregated sum carries exactly the same total noise variance.
List<double> localGaussianNoise(
  int shape,
  double clipNorm,
  double noiseMultiplier,
  int nParticipants,
  Random rng,
) {
  if (noiseMultiplier <= 0 || nParticipants <= 0) {
    return List<double>.filled(shape, 0.0);
  }
  // sigma = clip_norm * noise_multiplier / sqrt(n_participants)
  final sigma = clipNorm * noiseMultiplier / sqrt(nParticipants);
  return List<double>.generate(shape, (_) => rng.nextGaussian() * sigma);
}

/// Legacy central DP mode: noise added once to the aggregate (server-side)
List<double> gaussianNoise(int shape, double clipNorm, double noiseMultiplier, Random rng) {
  if (noiseMultiplier <= 0) return List<double>.filled(shape, 0.0);
  final sigma = clipNorm * noiseMultiplier;
  return List<double>.generate(shape, (_) => rng.nextGaussian() * sigma);
}

/// Rényi DP Accountant (from-scratch moments accountant for Sampled Gaussian Mechanism)
/// Tracks cumulative (ε, δ) budget across rounds.
class RDPAccountant {
  final List<double> _orders;
  final List<double> _logMoments;

  RDPAccountant({List<double>? orders})
      : _orders = orders ?? _defaultOrders(),
        _logMoments = List<double>.filled(_defaultOrders().length, 0.0);

  static List<double> _defaultOrders() {
    // Standard orders for RDP accounting
    return [
      1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0,
      6.0, 7.0, 8.0, 9.0, 10.0, 12.0, 14.0, 16.0,
      20.0, 24.0, 28.0, 32.0, 40.0, 48.0, 56.0, 64.0
    ];
  }

  /// Step the accountant for one round of Sampled Gaussian Mechanism
  /// samplingRate = n_participants / n_total (typically clientsPerRound / N_DEVICES)
  void step(double samplingRate, double noiseMultiplier) {
    if (samplingRate <= 0 || noiseMultiplier <= 0) return;

    for (int i = 0; i < _orders.length; i++) {
      final alpha = _orders[i];
      // RDP of Sampled Gaussian Mechanism
      final sigmaSq = noiseMultiplier * noiseMultiplier;
      final term = exp(alpha / sigmaSq) - 1;
      final logA = log(1.0 + samplingRate * term);
      _logMoments[i] += logA;
    }
  }

  /// Get (ε, δ) for the accumulated privacy spend
  /// Uses the standard conversion: ε = min_α (log_moments[α] + log(1/δ) / (α - 1))
  (double eps, double delta) getPrivacyBudget(double targetDelta) {
    double bestEps = double.infinity;
    for (int i = 0; i < _orders.length; i++) {
      final alpha = _orders[i];
      if (alpha <= 1) continue;
      final eps = _logMoments[i] + log(1.0 / targetDelta) / (alpha - 1);
      if (eps < bestEps) bestEps = eps;
    }
    return (bestEps, targetDelta);
  }

  /// Check if budget is exhausted
  bool isBudgetExhausted(double epsilonBudget, double targetDelta) {
    final (eps, _) = getPrivacyBudget(targetDelta);
    return eps >= epsilonBudget;
  }

  void reset() {
    for (int i = 0; i < _logMoments.length; i++) {
      _logMoments[i] = 0.0;
    }
  }
}