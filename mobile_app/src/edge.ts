import md5 from 'md5';
import { CATEGORIES, CHANNELS, FEATURE_DIM, Transaction, TransactionInput, VENDOR_HASH_DIM, Category, Channel } from './contract';

const amountPattern = /(?:rs\.?|inr)\s*([0-9][0-9,]*\.?[0-9]{0,2})/i;
const creditPattern = /credit|received|credited/i;
const channelPattern = /\b(UPI|CARD|NETBANKING|WALLET|CASH|IMPS)\b/i;
const vendorPattern = /(?:to|from|for)\s+([A-Za-z0-9][A-Za-z0-9 &'.\-]{1,30}?)(?:\s+(?:on|via|\(|txn|[0-9]{2}[-/]))/i;

export function parseSms(text: string) {
  const amountMatch = text.match(amountPattern);
  const channelMatch = text.match(channelPattern);
  const vendorMatch = text.match(vendorPattern);
  const amount = amountMatch ? Number(amountMatch[1].replace(/,/g, '')) : undefined;
  let channel = (channelMatch?.[1] || 'UPI').toUpperCase();
  if (channel === 'IMPS') channel = 'NETBANKING';
  return { amount, vendor: vendorMatch?.[1].trim() || 'Unknown', channel: (CHANNELS.includes(channel as Channel) ? channel : 'UPI') as Channel, is_credit: creditPattern.test(text) };
}

export function normalize(input: TransactionInput): Transaction {
  const parsed = input.sms ? parseSms(input.sms) : undefined;
  const category = CATEGORIES.includes(input.category as Category) ? input.category as Category : 'Misc';
  const amount = parsed?.amount && parsed.amount > 0 ? parsed.amount : Number(input.amount || 0);
  return { ts: input.ts || new Date().toISOString(), amount, vendor: parsed?.vendor || input.vendor || 'Unknown', channel: parsed?.channel || (CHANNELS.includes(input.channel as Channel) ? input.channel as Channel : 'UPI'), is_credit: input.is_credit ?? parsed?.is_credit ?? category === 'Income', category };
}

export function featureVector(transaction: Transaction): number[] {
  const vector = new Array<number>(FEATURE_DIM).fill(0);
  const date = new Date(transaction.ts);
  const amount = Math.max(transaction.amount, 1);
  const hour = date.getHours() + date.getMinutes() / 60;
  const jsDay = date.getDay();
  const day = (jsDay + 6) % 7;
  vector[0] = Math.log1p(amount) / 12;
  vector[1] = amount - Math.floor(amount);
  vector[2] = Math.sin(2 * Math.PI * hour / 24);
  vector[3] = Math.cos(2 * Math.PI * hour / 24);
  vector[4] = Math.sin(2 * Math.PI * day / 7);
  vector[5] = Math.cos(2 * Math.PI * day / 7);
  vector[6] = day >= 5 ? 1 : 0;
  vector[7] = date.getDate() / 31;
  vector[8] = Math.abs(amount - Math.round(amount / 10) * 10) < 1e-6 ? 1 : 0;
  vector[9] = transaction.is_credit ? 1 : 0;
  const hash = parseInt(md5(transaction.vendor.trim().toLowerCase()).slice(-8), 16) % VENDOR_HASH_DIM;
  vector[10 + hash] = 1;
  const channelIndex = CHANNELS.indexOf(transaction.channel);
  if (channelIndex >= 0) vector[10 + VENDOR_HASH_DIM + channelIndex] = 1;
  return vector;
}

export function categoryTotals(transactions: Transaction[]) {
  return transactions.filter((t) => !t.is_credit).reduce<Record<string, number>>((totals, t) => { totals[t.category] = (totals[t.category] || 0) + t.amount; return totals; }, {});
}

export function localSummary(transactions: Transaction[], deviceId: string, region: string) {
  const hour = new Array<number>(24).fill(0); const dow = new Array<number>(7).fill(0); const totals = categoryTotals(transactions);
  let spend = 0; let income = 0;
  transactions.forEach((t) => { if (t.is_credit) income += t.amount; else { spend += t.amount; const d = new Date(t.ts); hour[d.getHours()] += t.amount; dow[(d.getDay() + 6) % 7] += t.amount; } });
  return { device_id: deviceId, region, category_totals: totals, hour_histogram: hour, dow_histogram: dow, n_transactions: transactions.length, total_spend: spend, total_income: income, anomaly_count: 0, recurring_monthly: 0, forecast_next_30d: spend, split_events: [] };
}

export function localSignals(transactions: Transaction[]) {
  const debits = transactions.filter((transaction) => !transaction.is_credit);
  const anomalies: Array<{ category: string; amount: number; reason: string }> = [];
  const byCategory = new Map<string, number[]>();
  debits.forEach((transaction) => byCategory.set(transaction.category, [...(byCategory.get(transaction.category) || []), transaction.amount]));
  debits.forEach((transaction) => {
    const values = byCategory.get(transaction.category) || [];
    const sorted = values.slice().sort((a, b) => a - b); const median = sorted[Math.floor(sorted.length / 2)] || 0;
    const deviations = sorted.map((value) => Math.abs(value - median)).sort((a, b) => a - b);
    const mad = deviations[Math.floor(deviations.length / 2)] || 1;
    if (Math.abs(transaction.amount - median) / mad > 3) anomalies.push({ category: transaction.category, amount: transaction.amount, reason: 'Unusually large for this category' });
  });
  const vendors = new Map<string, Transaction[]>();
  debits.forEach((transaction) => vendors.set(transaction.vendor, [...(vendors.get(transaction.vendor) || []), transaction]));
  const recurring = [...vendors.entries()].filter(([, rows]) => rows.length >= 3).map(([vendor, rows]) => ({ vendor, category: rows[0].category, amount: rows.reduce((sum, row) => sum + row.amount, 0) / rows.length, period_days: 30, kind: 'recurring' }));
  return { anomalies, recurring };
}
