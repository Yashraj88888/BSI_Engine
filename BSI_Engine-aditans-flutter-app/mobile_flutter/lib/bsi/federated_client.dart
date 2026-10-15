import 'dart:math';
import 'dart:convert';
import 'package:crypto/crypto.dart';
import 'config.dart';
import 'model.dart';
import 'dp.dart';

/// Federated client wrapper (Dart port of federated/client.py)
/// Holds a reference to one device's local training tensors and knows how to run a local round.

class FLClient {
  final String deviceId;
  final List<List<double>> X; // Training features
  final List<int> y; // Training labels
  final List<List<double>> xVal; // Validation features
  final List<int> yVal; // Validation labels
  final Random _noiseRng;

  FLClient({
    required this.deviceId,
    required this.X,
    required this.y,
    List<List<double>>? xVal,
    List<int>? yVal,
  })  : xVal = xVal ?? [],
        yVal = yVal ?? [],
        // A PERSISTENT generator, advanced round after round (never reseeded)
        _noiseRng = _createPersistentRng(deviceId);

  static Random _createPersistentRng(String deviceId) {
    final bytes = utf8.encode(deviceId);
    final digest = md5.convert(bytes);
    final seed = int.parse(digest.toString().substring(0, 8), radix: 16) % (1 << 32);
    return Random(seed);
  }

  int get nExamples => X.length;
  int get nVal => xVal.length;

  /// Train locally from the global weights and return the *clipped*
  /// (and, in "distributed" DP_MODE, already-noised) weight delta plus the
  /// local example count (for weighted FedAvg).
  (List<double> delta, int nExamples) localUpdate(
    List<double> globalFlat, {
    required int roundSeed,
    int? nParticipants,
  }) {
    final model = SoftmaxClassifier();
    model.setFlat(List.from(globalFlat));
    model.train(
      X,
      y,
      epochs: BsiConfig.localEpochs,
      lr: BsiConfig.localLr,
      batch: BsiConfig.localBatch,
      seed: roundSeed,
    );

    final modelFlat = model.getFlat();
    var delta = <double>[];
    for (int i = 0; i < modelFlat.length; i++) {
      delta.add(modelFlat[i] - globalFlat[i]);
    }

    delta = clipDelta(delta, BsiConfig.dpClipNorm);

    if (BsiConfig.dpMode == 'distributed' &&
        nParticipants != null &&
        BsiConfig.dpNoiseMultiplier > 0) {
      // Noise added HERE, before the delta ever leaves the device
      final noise = localGaussianNoise(
        delta.length,
        BsiConfig.dpClipNorm,
        BsiConfig.dpNoiseMultiplier,
        nParticipants,
        _noiseRng,
      );
      for (int i = 0; i < delta.length; i++) {
        delta[i] += noise[i];
      }
    }

    return (delta, nExamples);
  }

  /// Federated evaluation: score the dispatched global model against
  /// this device's own held-out split. Only the accuracy, the example
  /// count and an n_classes x n_classes confusion matrix — all aggregates —
  /// ever leave the device; the validation features themselves never do.
  (double accuracy, int nVal, List<List<int>> confusionMatrix) evaluate(
    List<double> globalFlat,
  ) {
    final nClasses = BsiConfig.nClasses;
    final cm = List.generate(nClasses, (_) => List<int>.filled(nClasses, 0));

    if (nVal == 0) {
      return (0.0, 0, cm);
    }

    final model = SoftmaxClassifier();
    model.setFlat(globalFlat);
    final preds = model.predict(xVal);

    for (int i = 0; i < nVal; i++) {
      cm[yVal[i]][preds[i]]++;
    }

    final acc = preds.asMap().entries.where((e) => e.value == yVal[e.key]).length / nVal;
    return (acc, nVal, cm);
  }
}