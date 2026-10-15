import { CATEGORIES, TransactionInput, Transaction } from './contract';
import { categoryTotals, featureVector, localSignals, localSummary, normalize } from './edge';
import { categoryIndex, SoftmaxModel } from './model';
import { loadTransactions, saveTransactions } from './localStore';

export type LocalResult = {
  transactions: Transaction[];
  summary: ReturnType<typeof localSummary>;
  diagnostics: { training_examples: number; validation_examples: number; loss_before: number; loss_after: number; delta_norm_before_clipping: number; delta_norm_after_clipping: number; noise_multiplier: number; round_id: number; model_version: number };
  update: Record<string, unknown>;
  insights: { category_totals: Record<string, number>; anomalies: Array<{ category: string; amount: number; reason: string }>; recurring: Array<{ vendor: string; category: string; amount: number; period_days: number; kind: string }>; forecast_total: number };
};

function loss(model: SoftmaxModel, features: number[][], labels: number[]) { if (!features.length) return 0; return -features.reduce((sum, row, i) => sum + Math.log(Math.max(model.probabilities(row)[labels[i]], 1e-12)), 0) / features.length; }
function gaussian() { const u = Math.max(Math.random(), 1e-12); const v = Math.max(Math.random(), 1e-12); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }

export async function processLocally(inputs: TransactionInput[], deviceId: string, region: string, bootstrap: any): Promise<LocalResult> {
  const transactions = inputs.map(normalize); await saveTransactions(transactions);
  const stored = await loadTransactions(); const split = stored.length > 1 ? Math.max(1, Math.floor(stored.length * 0.2)) : 0;
  const validation = stored.slice(0, split); const training = stored.slice(split);
  const trainX = training.map(featureVector); const trainY = training.map((t) => categoryIndex(t.category));
  const valX = validation.map(featureVector); const valY = validation.map((t) => categoryIndex(t.category));
  const global = (bootstrap.global_flat as number[]).slice(); const model = new SoftmaxModel(global); const before = loss(model, trainX, trainY);
  model.train(trainX, trainY, Number(bootstrap.config.local_epochs || 10), Number(bootstrap.config.local_lr || 0.6));
  const rawDelta = model.getFlat().map((value, i) => value - global[i]); const rawNorm = Math.sqrt(rawDelta.reduce((sum, value) => sum + value * value, 0));
  const clipNorm = Number(bootstrap.config.dp_clip_norm || 2); const scale = rawNorm > clipNorm ? clipNorm / rawNorm : 1; const clipped = rawDelta.map((value) => value * scale);
  const noiseMultiplier = Number(bootstrap.config.dp_noise_multiplier || 1.2); const noisy = bootstrap.config.dp_mode === 'distributed' ? clipped.map((value) => value + gaussian() * clipNorm * noiseMultiplier) : clipped;
  const summary = localSummary(stored, deviceId, region); const signals = localSignals(stored);
  summary.anomaly_count = signals.anomalies.length;
  summary.recurring_monthly = signals.recurring.reduce((sum, row) => sum + row.amount, 0);
  const confusion = Array.from({ length: CATEGORIES.length }, () => new Array(CATEGORIES.length).fill(0)); valX.forEach((row, i) => { const prediction = model.predict(row); confusion[valY[i]][prediction] += 1; });
  return { transactions: stored, summary, diagnostics: { training_examples: trainX.length, validation_examples: valX.length, loss_before: before, loss_after: loss(model, trainX, trainY), delta_norm_before_clipping: rawNorm, delta_norm_after_clipping: Math.sqrt(clipped.reduce((sum, value) => sum + value * value, 0)), noise_multiplier: noiseMultiplier, round_id: bootstrap.round_id, model_version: bootstrap.model_version }, update: { device_id: deviceId, region, round_id: bootstrap.round_id, model_version: bootstrap.model_version, n_examples: trainX.length, feature_dim: bootstrap.config.feature_dim, n_classes: bootstrap.config.n_classes, params_len: bootstrap.config.params_len, delta_flat: noisy, clip_norm: clipNorm, noise_multiplier: noiseMultiplier, dp_mode: bootstrap.config.dp_mode, app_version: '0.1.0', eval_examples: valX.length, confusion_matrix: confusion }, insights: { category_totals: categoryTotals(stored), anomalies: signals.anomalies, recurring: signals.recurring, forecast_total: summary.forecast_next_30d } };
}
