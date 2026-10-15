/// Background Isolate Training Runner (§6.3)
///
/// Offloads the SGD training loop to a separate Dart isolate via
/// `compute()` so the Flutter UI thread remains at 120 FPS.
///
/// The training task is fully self-contained: it receives the global
/// model weights and training data, runs the SGD loop, and returns
/// the trained flat parameters + loss metrics.

import 'package:flutter/foundation.dart';
import 'softmax_model.dart';

/// Input payload sent to the background isolate.
class IsolateTrainingTask {
  final List<double> globalFlat;
  final List<Float64List> xData;
  final List<int> yData;
  final int epochs;
  final double lr;
  final int batchSize;

  IsolateTrainingTask({
    required this.globalFlat,
    required this.xData,
    required this.yData,
    this.epochs = 10,
    this.lr = 0.6,
    this.batchSize = 32,
  });
}

/// Output payload returned from the background isolate.
class IsolateTrainingOutput {
  final List<double> trainedFlat;
  final double lossBefore;
  final double lossAfter;

  IsolateTrainingOutput({
    required this.trainedFlat,
    required this.lossBefore,
    required this.lossAfter,
  });

  double get deltaLoss => lossAfter - lossBefore;
  bool get improved => lossAfter < lossBefore;
}

/// Launch training in a background isolate using Flutter's `compute()`.
///
/// Usage:
/// ```dart
/// final output = await runBackgroundTraining(IsolateTrainingTask(
///   globalFlat: bootstrap.globalFlat,
///   xData: features,
///   yData: labels,
/// ));
/// ```
Future<IsolateTrainingOutput> runBackgroundTraining(
    IsolateTrainingTask task) async {
  return await compute(_trainIsolateEntryPoint, task);
}

/// The entry point executed inside the background isolate.
/// Must be a top-level or static function for `compute()`.
IsolateTrainingOutput _trainIsolateEntryPoint(IsolateTrainingTask task) {
  final model = SoftmaxClassifier();
  model.setFlatParameters(task.globalFlat);

  final result = model.train(
    xList: task.xData,
    yList: task.yData,
    epochs: task.epochs,
    lr: task.lr,
    batchSize: task.batchSize,
  );

  return IsolateTrainingOutput(
    trainedFlat: model.getFlatParameters().toList(),
    lossBefore: result.lossBefore,
    lossAfter: result.lossAfter,
  );
}
