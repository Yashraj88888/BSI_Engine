/// Local Differential Privacy & Clipping (§7.1, §7.2)
///
/// Implements:
/// 1. L₂ norm sensitivity clipping (C = 2.0):
///    ‖Δθ‖₂ = √(Σ Δθᵢ²),  Δθ_clipped = Δθ · min(1, C/‖Δθ‖₂)
///
/// 2. Box-Muller Gaussian noise (σ = 1.2):
///    σ_eff = σ · C = 1.2 · 2.0 = 2.4
///    Each parameter receives z ~ N(0, σ_eff²)

import 'dart:math';
import 'dart:typed_data';

class LocalDifferentialPrivacy {
  static const double clipNorm = 2.0;
  static const double noiseMultiplier = 1.2;

  /// Computes the parameter delta, clips its L₂ norm, and adds
  /// calibrated Gaussian noise via the Box-Muller transform.
  ///
  /// Returns a [ProcessedDelta] containing:
  /// - The raw L₂ norm (before clipping)
  /// - The clipped L₂ norm (≤ C = 2.0)
  /// - The noisy delta (ready for upload)
  static ProcessedDelta processDelta({
    required List<double> localFlat,
    required List<double> globalFlat,
  }) {
    final int len = localFlat.length;
    final rawDelta = Float64List(len);
    double sumSquares = 0.0;

    // 1. Compute raw delta: Δθ = θ_local − θ_global
    for (int i = 0; i < len; i++) {
      final double diff = localFlat[i] - globalFlat[i];
      rawDelta[i] = diff;
      sumSquares += diff * diff;
    }

    final double rawNorm = sqrt(sumSquares);

    // 2. L₂ Clipping: Δθ_clipped = Δθ · min(1, C / ‖Δθ‖₂)
    final double scaling =
        (rawNorm > clipNorm && rawNorm > 0) ? (clipNorm / rawNorm) : 1.0;
    final clippedDelta = Float64List(len);
    double clippedSumSquares = 0.0;
    for (int i = 0; i < len; i++) {
      final val = rawDelta[i] * scaling;
      clippedDelta[i] = val;
      clippedSumSquares += val * val;
    }
    final double clippedNorm = sqrt(clippedSumSquares);

    // 3. Add Gaussian noise via Box-Muller transform
    //    σ_eff = noiseMultiplier × clipNorm = 1.2 × 2.0 = 2.4
    final double sigmaEff = noiseMultiplier * clipNorm;
    final noisyDelta = Float64List(len);
    final Random rng = Random();

    for (int i = 0; i < len; i += 2) {
      // Box-Muller: generate two N(0,1) samples from two U(0,1) samples
      double u1 = rng.nextDouble();
      while (u1 <= 1e-15) {
        u1 = rng.nextDouble(); // Prevent log(0)
      }
      final double u2 = rng.nextDouble();

      final double radius = sqrt(-2.0 * log(u1)) * sigmaEff;
      final double z0 = radius * cos(2.0 * pi * u2);
      final double z1 = radius * sin(2.0 * pi * u2);

      noisyDelta[i] = clippedDelta[i] + z0;
      if (i + 1 < len) {
        noisyDelta[i + 1] = clippedDelta[i + 1] + z1;
      }
    }

    return ProcessedDelta(
      rawNorm: rawNorm,
      clippedNorm: clippedNorm,
      noisyDeltaFlat: noisyDelta.toList(),
    );
  }

  /// Clip-only (no noise) — useful for diagnostics display.
  static (List<double> clipped, double rawNorm, double clippedNorm) clipOnly({
    required List<double> localFlat,
    required List<double> globalFlat,
  }) {
    final int len = localFlat.length;
    double sumSquares = 0.0;
    final rawDelta = List<double>.generate(len, (i) {
      final d = localFlat[i] - globalFlat[i];
      sumSquares += d * d;
      return d;
    });
    final rawNorm = sqrt(sumSquares);
    final scale =
        (rawNorm > clipNorm && rawNorm > 0) ? (clipNorm / rawNorm) : 1.0;
    final clipped = rawDelta.map((v) => v * scale).toList();
    final clippedNorm = sqrt(clipped.fold(0.0, (a, v) => a + v * v));
    return (clipped, rawNorm, clippedNorm);
  }
}

/// Result of the DP processing pipeline.
class ProcessedDelta {
  final double rawNorm;
  final double clippedNorm;
  final List<double> noisyDeltaFlat;

  ProcessedDelta({
    required this.rawNorm,
    required this.clippedNorm,
    required this.noisyDeltaFlat,
  });
}
