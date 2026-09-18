import * as SecureStore from 'expo-secure-store';
import * as CryptoJS from 'crypto-js';
import { openDatabaseSync } from 'expo-sqlite';
import { Transaction } from './contract';

const db = openDatabaseSync('bsi_local.db');
const KEY_NAME = 'bsi-local-key';
let keyPromise: Promise<string> | undefined;

async function storageKey() {
  if (!keyPromise) keyPromise = SecureStore.getItemAsync(KEY_NAME).then(async (existing) => {
    if (existing) return existing;
    const key = `${Date.now()}-${Math.random()}-${Math.random()}`;
    await SecureStore.setItemAsync(KEY_NAME, key);
    return key;
  });
  return keyPromise;
}

export async function initStore() { db.execSync('CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)'); }
export async function saveTransactions(transactions: Transaction[]) {
  await initStore(); const key = await storageKey();
  db.runSync('DELETE FROM transactions');
  transactions.forEach((transaction) => db.runSync('INSERT INTO transactions (payload) VALUES (?)', CryptoJS.AES.encrypt(JSON.stringify(transaction), key).toString()));
}
export async function loadTransactions(): Promise<Transaction[]> {
  await initStore(); const key = await storageKey();
  const rows = db.getAllSync<{ payload: string }>('SELECT payload FROM transactions ORDER BY id');
  return rows.map((row) => JSON.parse(CryptoJS.AES.decrypt(row.payload, key).toString(CryptoJS.enc.Utf8)) as Transaction);
}
