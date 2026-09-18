/// Softmax Classifier & Local Mini-Batch SGD (§6.1, §6.2)
///
/// A 143×11 multinomial logistic-regression model with 1,584 float
/// parameters (1,573 weights + 11 biases).
///
/// Uses [Float64List] for cache-friendly, zero-copy typed arrays.
/// Row-major flattened weights: W[i * nClasses + j].

import 'dart:math';
import 'dart:typed_data';

class SoftmaxClassifier {
  static const int nFeatures = 143;
  static const int nClasses = 11;
  static const int nParams = 1584; // 143 * 11 + 11

  /// Weights stored flattened row-major: W[i * 11 + j]
  final Float64List _weights = Float64List(nFeatures * nClasses);
  final Float64List _biases = Float64List(nClasses);

  /// Load parameters from a flat vector [W.ravel(), b.ravel()].
  void setFlatParameters(List<double> flat) {
    if (flat.length != nParams) {
      throw ArgumentError(
          'Expected $nParams floats, received ${flat.length}');
    }
    for (int i = 0; i < nFeatures * nClasses; i++) {
      _weights[i] = flat[i];
    }
    for (int j = 0; j < nClasses; j++) {
      _biases[j] = flat[nFeatures * nClasses + j];
    }
  }

  /// Export parameters as a flat vector.
  Float64List getFlatParameters() {
    final out = Float64List(nParams);
    out.setRange(0, nFeatures * nClasses, _weights);
    out.setRange(nFeatures * nClasses, nParams, _biases);
    return out;
  }

  /// Evaluate numerically stable softmax: z = x·W + b → softmax(z).
  Float64List predictProba(Float64List x) {
    final logits = Float64List(nClasses);
    double maxLogit = -double.infinity;

    for (int j = 0; j < nClasses; j++) {
      double sum = _biases[j];
      for (int i = 0; i < nFeatures; i++) {
        sum += x[i] * _weights[i * nClasses + j];
      }
      logits[j] = sum;
      if (sum > maxLogit) maxLogit = sum;
    }

    double sumExp = 0.0;
    final probs = Float64List(nClasses);
    for (int j = 0; j < nClasses; j++) {
      final double e = exp(logits[j] - maxLogit);
      probs[j] = e;
      sumExp += e;
    }

    for (int j = 0; j < nClasses; j++) {
      probs[j] /= sumExp;
    }
    return probs;
  }

  /// Predict the most likely class label.
  int predict(Float64List x) {
    final probs = predictProba(x);
    int bestClass = 0;
    double maxP = probs[0];
    for (int j = 1; j < nClasses; j++) {
      if (probs[j] > maxP) {
        maxP = probs[j];
        bestClass = j;
      }
    }
    return bestClass;
  }

  /// Batch predict class labels.
  List<int> predictBatch(List<Float64List> xList) {
    return xList.map(predict).toList();
  }

  /// Runs local mini-batch SGD training (§6.2).
  ///
  /// Returns [TrainingResult] with loss before and after training.
  TrainingResult train({
    required List<Float64List> xList,
    required List<int> yList,
    int epochs = 10,
    double lr = 0.6,
    int batchSize = 32,
  }) {
    final int nSamples = xList.length;
    if (nSamples == 0) throw ArgumentError('Training dataset is empty');

    final double lossBefore = computeLoss(xList, yList);
    final Random rng = Random(42);

    for (int epoch = 0; epoch < epochs; epoch++) {
      // Shuffle indices each epoch
      final indices = List<int>.generate(nSamples, (i) => i)..shuffle(rng);

      for (int start = 0; start < nSamples; start += batchSize) {
        final int end = min(start + batchSize, nSamples);
        final int currentBatchSize = end - start;

        final gradW = Float64List(nFeatures * nClasses);
        final gradB = Float64List(nClasses);

        for (int b = start; b < end; b++) {
          final idx = indices[b];
          final x = xList[idx];
          final int y = yList[idx];
          final probs = predictProba(x);

          // Error residual: p - one_hot(y)
          probs[y] -= 1.0;

          for (int j = 0; j < nClasses; j++) {
            final double pj = probs[j];
            gradB[j] += pj;
            for (int i = 0; i < nFeatures; i++) {
              gradW[i * nClasses + j] += x[i] * pj;
            }
          }
        }

        // Apply updates: θ ← θ − lr · (∇/batch_size)
        final double invBatch = 1.0 / currentBatchSize;
        for (int k = 0; k < nFeatures * nClasses; k++) {
          _weights[k] -= lr * (gradW[k] * invBatch);
        }
        for (int j = 0; j < nClasses; j++) {
          _biases[j] -= lr * (gradB[j] * invBatch);
        }
      }
    }

    final double lossAfter = computeLoss(xList, yList);
    return TrainingResult(lossBefore: lossBefore, lossAfter: lossAfter);
  }

  /// Cross-entropy loss: −(1/N) Σ log p(y_i).
  double computeLoss(List<Float64List> xList, List<int> yList) {
    if (xList.isEmpty) return 0.0;
    double totalLoss = 0.0;
    for (int i = 0; i < xList.length; i++) {
      final probs = predictProba(xList[i]);
      final p = probs[yList[i]];
      totalLoss -= log(max(p, 1e-12));
    }
    return totalLoss / xList.length;
  }

  /// Classification accuracy on given data.
  double accuracy(List<Float64List> xList, List<int> yList) {
    if (xList.isEmpty) return 0.0;
    int correct = 0;
    for (int i = 0; i < xList.length; i++) {
      if (predict(xList[i]) == yList[i]) correct++;
    }
    return correct / xList.length;
  }
}

/// Result of an on-device training run.
class TrainingResult {
  final double lossBefore;
  final double lossAfter;

  TrainingResult({required this.lossBefore, required this.lossAfter});

  double get deltaLoss => lossAfter - lossBefore;
  bool get improved => lossAfter < lossBefore;
}
