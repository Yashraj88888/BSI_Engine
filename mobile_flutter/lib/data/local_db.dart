/// SQLCipher Encrypted Database Helper (§3.2)
///
/// Manages an AES-256 encrypted SQLite database using `sqflite` +
/// `sqlcipher_flutter_libs`.  The encryption passphrase is retrieved
/// from the hardware keystore via [SecureKeyService].
///
/// NOTE: This requires `sqflite` and `sqlcipher_flutter_libs` in
/// pubspec.yaml.  On first run the database file is created with
/// SQLCipher encryption.

import 'package:path/path.dart';
import 'package:sqflite_sqlcipher/sqflite.dart';
import '../core/secure_storage.dart';
import 'models/transaction.dart';

class EncryptedDatabaseHelper {
  static final EncryptedDatabaseHelper instance =
      EncryptedDatabaseHelper._init();
  static Database? _database;

  EncryptedDatabaseHelper._init();

  /// Lazily initializes and returns the encrypted database.
  Future<Database> get database async {
    if (_database != null) return _database!;
    _database = await _initDB('bsi_edge_encrypted.db');
    return _database!;
  }

  Future<Database> _initDB(String filePath) async {
    final dbPath = await getDatabasesPath();
    final path = join(dbPath, filePath);
    final password = await SecureKeyService.getDatabasePassphrase();

    return await openDatabase(
      path,
      password: password, // SQLCipher AES-256 encryption
      version: 1,
      onCreate: _createDB,
    );
  }

  Future<void> _createDB(Database db, int version) async {
    await db.execute('''
      CREATE TABLE transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        vendor TEXT NOT NULL,
        amount REAL NOT NULL,
        channel TEXT NOT NULL,
        category TEXT NOT NULL,
        region TEXT NOT NULL,
        is_credit INTEGER NOT NULL,
        is_split INTEGER NOT NULL DEFAULT 0,
        raw_sms TEXT,
        is_anomaly INTEGER NOT NULL DEFAULT 0
      )
    ''');
    // Index for common queries
    await db.execute(
        'CREATE INDEX idx_tx_timestamp ON transactions(timestamp DESC)');
    await db.execute(
        'CREATE INDEX idx_tx_category ON transactions(category)');
  }

  /// Insert a transaction and return its auto-generated id.
  Future<int> insertTransaction(TransactionTx tx) async {
    final db = await instance.database;
    return await db.insert('transactions', tx.toMap());
  }

  /// Insert multiple transactions in a single batch.
  Future<void> insertBatch(List<TransactionTx> txns) async {
    final db = await instance.database;
    final batch = db.batch();
    for (final tx in txns) {
      batch.insert('transactions', tx.toMap());
    }
    await batch.commit(noResult: true);
  }

  /// Retrieve all transactions ordered newest-first.
  Future<List<TransactionTx>> getAllTransactions() async {
    final db = await instance.database;
    final result = await db.query('transactions', orderBy: 'timestamp DESC');
    return result.map((json) => TransactionTx.fromMap(json)).toList();
  }

  /// Retrieve debit-only transactions (for training / insights).
  Future<List<TransactionTx>> getDebitTransactions() async {
    final db = await instance.database;
    final result = await db.query(
      'transactions',
      where: 'is_credit = ?',
      whereArgs: [0],
      orderBy: 'timestamp ASC',
    );
    return result.map((json) => TransactionTx.fromMap(json)).toList();
  }

  /// Count total transactions.
  Future<int> count() async {
    final db = await instance.database;
    final result =
        await db.rawQuery('SELECT COUNT(*) as cnt FROM transactions');
    return Sqflite.firstIntValue(result) ?? 0;
  }

  /// Update a transaction's category (after model prediction).
  Future<void> updateCategory(int id, String category) async {
    final db = await instance.database;
    await db.update(
      'transactions',
      {'category': category},
      where: 'id = ?',
      whereArgs: [id],
    );
  }

  /// Mark a transaction as anomalous.
  Future<void> markAnomaly(int id, bool isAnomaly) async {
    final db = await instance.database;
    await db.update(
      'transactions',
      {'is_anomaly': isAnomaly ? 1 : 0},
      where: 'id = ?',
      whereArgs: [id],
    );
  }

  /// Delete all transactions (for testing).
  Future<void> deleteAll() async {
    final db = await instance.database;
    await db.delete('transactions');
  }

  /// Close the database connection.
  Future<void> close() async {
    final db = await instance.database;
    await db.close();
    _database = null;
  }
}
