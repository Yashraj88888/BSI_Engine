export const CHANNELS = ['UPI', 'CARD', 'NETBANKING', 'WALLET', 'CASH'] as const;
export const CATEGORIES = ['Food', 'Groceries', 'Transport', 'Shopping', 'Utilities', 'Entertainment', 'Health', 'Rent', 'Transfer', 'Income', 'Misc'] as const;
export const FEATURE_DIM = 143;
export const N_CLASSES = 11;
export const PARAMS_LEN = 1584;
export const VENDOR_HASH_DIM = 128;

export type Category = typeof CATEGORIES[number];
export type Channel = typeof CHANNELS[number];
export type TransactionInput = {
  ts?: string;
  amount?: number;
  vendor?: string;
  channel?: string;
  category?: string;
  is_credit?: boolean;
  sms?: string;
};
export type Transaction = {
  ts: string;
  amount: number;
  vendor: string;
  channel: Channel;
  category: Category;
  is_credit: boolean;
};
