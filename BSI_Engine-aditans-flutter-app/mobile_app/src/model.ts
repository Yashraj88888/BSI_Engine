import { FEATURE_DIM, N_CLASSES, PARAMS_LEN } from './contract';

function softmax(logits: number[]) {
  const max = Math.max(...logits); const exp = logits.map((value) => Math.exp(value - max)); const total = exp.reduce((sum, value) => sum + value, 0);
  return exp.map((value) => value / total);
}

export class SoftmaxModel {
  weights: number[];
  bias: number[];

  constructor(flat?: number[]) {
    this.weights = new Array(FEATURE_DIM * N_CLASSES).fill(0);
    this.bias = new Array(N_CLASSES).fill(0);
    if (flat) this.setFlat(flat);
    else {
      let seed = 42;
      for (let i = 0; i < this.weights.length; i += 1) { seed = (1664525 * seed + 1013904223) >>> 0; this.weights[i] = (((seed / 4294967296) * 2) - 1) * 0.01; }
    }
  }

  getFlat() { return [...this.weights, ...this.bias]; }
  setFlat(flat: number[]) { if (flat.length !== PARAMS_LEN) throw new Error(`Expected ${PARAMS_LEN} model parameters`); this.weights = flat.slice(0, FEATURE_DIM * N_CLASSES); this.bias = flat.slice(FEATURE_DIM * N_CLASSES); }
  probabilities(features: number[]) { const logits = this.bias.slice(); for (let c = 0; c < N_CLASSES; c += 1) for (let f = 0; f < FEATURE_DIM; f += 1) logits[c] += features[f] * this.weights[f * N_CLASSES + c]; return softmax(logits); }
  predict(features: number[]) { return this.probabilities(features).indexOf(Math.max(...this.probabilities(features))); }

  train(features: number[][], labels: number[], epochs: number, learningRate: number) {
    for (let epoch = 0; epoch < epochs; epoch += 1) for (let row = 0; row < features.length; row += 1) {
      const x = features[row]; const probabilities = this.probabilities(x);
      for (let c = 0; c < N_CLASSES; c += 1) { const error = probabilities[c] - (labels[row] === c ? 1 : 0); for (let f = 0; f < FEATURE_DIM; f += 1) this.weights[f * N_CLASSES + c] -= learningRate * error * x[f] / Math.max(1, features.length); this.bias[c] -= learningRate * error / Math.max(1, features.length); }
    }
  }
}

export function categoryIndex(category: string) { return ['Food', 'Groceries', 'Transport', 'Shopping', 'Utilities', 'Entertainment', 'Health', 'Rent', 'Transfer', 'Income', 'Misc'].indexOf(category); }
