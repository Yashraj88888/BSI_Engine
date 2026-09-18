import 'dart:math';
import 'config.dart';
import 'random.dart';



/// Softmax classifier (Dart port of federated/model.py)
/// A linear multinomial logistic-regression model (W: features×classes, b: classes).
/// Chosen because FedAvg needs differentiable, averageable parameters.

class SoftmaxClassifier {
  final int nFeatures;
  final int nClasses;
  late List<List<double>> W; // [nFeatures][nClasses]
  late List<double> b; // [nClasses]

  SoftmaxClassifier({
    int? nFeatures,
    int? nClasses,
    int seed = 0,
  })  : nFeatures = nFeatures ?? BsiConfig.featureDim,
        nClasses = nClasses ?? BsiConfig.nClasses,
        W = [],
        b = [] {
    final rng = Random(seed);
    final nf = this.nFeatures;
    final nc = this.nClasses;
    // Small random init (same as Python: normal(0, 0.01))
    W = List.generate(nf, (_) => List.generate(nc, (_) => rng.nextGaussian() * 0.01));
    b = List<double>.filled(nc, 0.0);
  }

  /// Get flat parameter vector for FL transport (W.ravel() + b.ravel())
  List<double> getFlat() {
    final flat = <double>[];
    for (int i = 0; i < nFeatures; i++) {
      flat.addAll(W[i]);
    }
    flat.addAll(b);
    return flat;
  }

  /// Set parameters from flat vector
  void setFlat(List<double> flat) {
    final nW = nFeatures * nClasses;
    if (flat.length != nW + nClasses) {
      throw ArgumentError('Flat vector length mismatch: expected ${nW + nClasses}, got ${flat.length}');
    }

    W = List.generate(nFeatures, (i) => flat.sublist(i * nClasses, (i + 1) * nClasses));
    b = flat.sublist(nW);
  }

  int get nParams => nFeatures * nClasses + nClasses;

  /// Softmax function
  static List<double> _softmax(List<double> z) {
    final maxZ = z.reduce(max);
    final expZ = z.map((v) => exp(v - maxZ)).toList();
    final sumExp = expZ.reduce((a, b) => a + b);
    return expZ.map((v) => v / sumExp).toList();
  }

  /// Matrix-vector multiply: X @ W + b
  /// X: [batch, nFeatures], W: [nFeatures, nClasses]
  static List<List<double>> _matmul(List<List<double>> X, List<List<double>> W) {
    final batch = X.length;
    final nClasses = W[0].length;
    final result = List.generate(batch, (_) => List<double>.filled(nClasses, 0.0));

    for (int i = 0; i < batch; i++) {
      for (int j = 0; j < nClasses; j++) {
        double sum = 0.0;
        for (int k = 0; k < X[i].length; k++) {
          sum += X[i][k] * W[k][j];
        }
        result[i][j] = sum;
      }
    }
    return result;
  }

  /// Add bias to each row
  static void _addBias(List<List<double>> logits, List<double> b) {
    for (int i = 0; i < logits.length; i++) {
      for (int j = 0; j < b.length; j++) {
        logits[i][j] += b[j];
      }
    }

    // Apply softmax in place
    for (int i = 0; i < logits.length; i++) {
      logits[i] = _softmax(logits[i]);
    }
  }

  /// Predict class probabilities
  List<List<double>> predictProba(List<List<double>> X) {
    final logits = _matmul(X, W);
    _addBias(logits, b);
    return logits;
  }

  /// Predict class labels
  List<int> predict(List<List<double>> X) {
    final probs = predictProba(X);
    return probs.map((p) => p.indexWhere((v) => v == p.reduce(max))).toList();
  }

  /// Raw logits (before softmax)
  List<List<double>> logits(List<List<double>> X) {
    final result = _matmul(X, W);
    for (int i = 0; i < result.length; i++) {
      for (int j = 0; j < b.length; j++) {
        result[i][j] += b[j];
      }
    }
    return result;
  }

  /// Local training (mini-batch SGD on device's own data)
  void train(
    List<List<double>> X,
    List<int> y, {
    required int epochs,
    required double lr,
    required int batch,
    double l2 = 1e-4,
    int seed = 0,
  }) {
    final n = X.length;
    if (n == 0) return;

    final rng = Random(seed);
    // One-hot encode labels
    final Y = List.generate(n, (i) {
      final row = List<double>.filled(nClasses, 0.0);
      if (y[i] >= 0 && y[i] < nClasses) row[y[i]] = 1.0;
      return row;
    });

    for (int epoch = 0; epoch < epochs; epoch++) {
      // Shuffle indices
      final order = List<int>.generate(n, (i) => i)..shuffle(rng);

      for (int start = 0; start < n; start += batch) {
        final end = min(start + batch, n);
        final idx = order.sublist(start, end);
        final batchSize = idx.length;

        // Extract mini-batch
        final xb = idx.map((i) => X[i]).toList();
        final yb = idx.map((i) => Y[i]).toList();

        // Forward pass
        final probs = predictProba(xb);

        // Gradient: d(loss)/d(logits) = probs - yb
        final grad = List.generate(batchSize, (i) =>
            List.generate(nClasses, (j) => probs[i][j] - yb[i][j]));

        // Gradient w.r.t W: xb.T @ grad / batchSize + l2 * W
        final gW = List.generate(nFeatures, (k) => List<double>.filled(nClasses, 0.0));
        for (int i = 0; i < batchSize; i++) {
          for (int k = 0; k < nFeatures; k++) {
            for (int j = 0; j < nClasses; j++) {
              gW[k][j] += xb[i][k] * grad[i][j];
            }
          }
        }
        for (int k = 0; k < nFeatures; k++) {
          for (int j = 0; j < nClasses; j++) {
            gW[k][j] = gW[k][j] / batchSize + l2 * W[k][j];
          }
        }

        // Gradient w.r.t b: grad.mean(axis=0)
        final gb = List<double>.filled(nClasses, 0.0);
        for (int j = 0; j < nClasses; j++) {
          double sum = 0.0;
          for (int i = 0; i < batchSize; i++) {
            sum += grad[i][j];
          }
          gb[j] = sum / batchSize;
        }

        // Update parameters
        for (int k = 0; k < nFeatures; k++) {
          for (int j = 0; j < nClasses; j++) {
            W[k][j] -= lr * gW[k][j];
          }
        }
        for (int j = 0; j < nClasses; j++) {
          b[j] -= lr * gb[j];
        }
      }
    }
  }

  /// Compute accuracy on given data
  double accuracy(List<List<double>> X, List<int> y) {
    if (X.isEmpty) return 0.0;
    final preds = predict(X);
    int correct = 0;
    for (int i = 0; i < preds.length; i++) {
      if (preds[i] == y[i]) correct++;
    }
    return correct / preds.length;
  }

  /// Clone the model
  SoftmaxClassifier clone() {
    final m = SoftmaxClassifier(nFeatures: nFeatures, nClasses: nClasses);
    m.setFlat(getFlat());
    return m;
  }
}