import { Platform } from 'react-native';

export type PreviewResponse = {
  device_id: string;
  region: string;
  summary: Record<string, unknown>;
  update: Record<string, unknown>;
  insights: {
    category_totals: Record<string, number>;
    anomalies: Array<{ category: string; amount: number; reason: string }>;
    recurring: Array<{ vendor: string; category: string; amount: number; period_days: number; kind: string }>;
    forecast_total: number;
  };
  diagnostics: {
    training_examples: number;
    validation_examples: number;
    delta_norm: number;
    round_id: number;
    model_version: number;
  };
};

// Set EXPO_PUBLIC_API_BASE_URL to the computer's LAN address for a physical phone.
export const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL || (Platform.OS === 'android' ? 'http://10.0.2.2:5000' : 'http://127.0.0.1:5000');

async function request(path: string, init?: RequestInit) {
  try {
    return await fetch(`${API_BASE_URL}${path}`, init);
  } catch {
    throw new Error(`Backend unavailable at ${API_BASE_URL}. Set EXPO_PUBLIC_API_BASE_URL for a physical phone.`);
  }
}

export async function getBootstrap() {
  const response = await request('/api/mobile/bootstrap');
  if (!response.ok) throw new Error('Could not load model from backend');
  return response.json();
}

export async function getStatus() {
  const response = await request('/api/mobile/status');
  if (!response.ok) throw new Error('Backend is unavailable');
  return response.json() as Promise<{ round_id: number; model_version: number; pending_updates: number }>;
}

export async function previewTransactions(deviceId: string, region: string, records: unknown[]) {
  const response = await request('/api/mobile/local-preview', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ device_id: deviceId, region, records }),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Preview failed');
  return data as PreviewResponse;
}

export async function uploadPreview(preview: PreviewResponse) {
  const headers = { 'Content-Type': 'application/json' };
  const summary = await request('/api/mobile/summary', {
    method: 'POST', headers, body: JSON.stringify(preview.summary),
  });
  if (!summary.ok) throw new Error('Summary upload failed');
  const update = await request('/api/mobile/update', {
    method: 'POST', headers,
    body: JSON.stringify({ ...preview.update, device_id: preview.device_id, region: preview.region }),
  });
  const data = await update.json();
  if (!update.ok) throw new Error(data.error || 'Model update upload failed');
  return data;
}

export async function uploadLocalResult(result: { summary: Record<string, unknown>; update: Record<string, unknown> }) {
  const headers = { 'Content-Type': 'application/json' };
  const summary = await request('/api/mobile/summary', { method: 'POST', headers, body: JSON.stringify(result.summary) });
  if (!summary.ok) throw new Error('Summary upload failed');
  const update = await request('/api/mobile/update', { method: 'POST', headers, body: JSON.stringify(result.update) });
  const data = await update.json();
  if (!update.ok) throw new Error(data.error || 'Model update upload failed');
  return data;
}

export async function advanceRound() {
  const response = await request('/api/mobile/round/advance', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Round advance failed');
  return data;
}
